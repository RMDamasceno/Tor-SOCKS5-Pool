from __future__ import annotations

import asyncio
import secrets
import string
import logging

from .pool import TorPool, TorBackend
from .protocol import SocksProtocolError, read_request, read_backend_reply, error_reply

log = logging.getLogger("tor_dispatcher.socks")


def _credential(length: int = 24) -> str:
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


async def _read_exactly(reader: asyncio.StreamReader, size: int, timeout: float = 30) -> bytes:
    return await asyncio.wait_for(reader.readexactly(size), timeout=timeout)


async def _pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    while True:
        data = await reader.read(65536)
        if not data:
            break
        writer.write(data)
        await writer.drain()
    try:
        writer.write_eof()
        await writer.drain()
    except (AttributeError, OSError, RuntimeError):
        pass


async def _tunnel(client_reader, client_writer, upstream_reader, upstream_writer) -> None:
    # Preserve TCP half-close semantics: a client may finish sending its HTTP
    # request while still expecting the upstream response.
    tasks = (
        asyncio.create_task(_pipe(client_reader, upstream_writer)),
        asyncio.create_task(_pipe(upstream_reader, client_writer)),
    )
    await asyncio.gather(*tasks, return_exceptions=True)


async def _connect_backend(backend: TorBackend, username: str, password: str, timeout: float):
    cfg = backend.state.config
    reader, writer = await asyncio.wait_for(
        asyncio.open_connection(cfg.host, cfg.socks_port), timeout=timeout
    )
    try:
        # Ask the Tor SOCKS listener for RFC1929 username/password auth.
        writer.write(b"\x05\x01\x02")
        await writer.drain()
        method = await _read_exactly(reader, 2, timeout)
        if method != b"\x05\x02":
            raise SocksProtocolError(f"Tor backend rejected username/password auth at {backend.name}")
        u = username.encode("ascii")
        p = password.encode("ascii")
        writer.write(b"\x01" + bytes([len(u)]) + u + bytes([len(p)]) + p)
        await writer.drain()
        auth_reply = await _read_exactly(reader, 2, timeout)
        if auth_reply != b"\x01\x00":
            raise SocksProtocolError(f"Tor backend authentication failed at {backend.name}")
        return reader, writer
    except Exception:
        writer.close()
        await writer.wait_closed()
        raise


async def handle_socks_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, pool: TorPool, connect_timeout: float = 30) -> None:
    backend: TorBackend | None = None
    upstream_writer: asyncio.StreamWriter | None = None
    username = _credential()
    password = _credential()
    failed = False
    replied = False
    try:
        greeting = await _read_exactly(reader, 2, connect_timeout)
        if greeting[0] != 0x05:
            writer.write(b"\x05\xff")
            await writer.drain()
            return
        methods = await _read_exactly(reader, greeting[1], connect_timeout)
        if 0x00 not in methods:
            writer.write(b"\x05\xff")
            await writer.drain()
            return
        writer.write(b"\x05\x00")
        await writer.drain()

        request = await asyncio.wait_for(read_request(reader), timeout=connect_timeout)
        backend = await pool.acquire()
        if backend is None:
            await pool.record_failure()
            writer.write(error_reply(0x04))
            await writer.drain()
            replied = True
            failed = True
            return

        upstream_reader, upstream_writer = await _connect_backend(backend, username, password, connect_timeout)
        upstream_writer.write(request.raw)
        await upstream_writer.drain()
        response = await read_backend_reply(upstream_reader)
        writer.write(response)
        await writer.drain()
        replied = True
        if response[1] != 0x00:
            failed = True
            return

        await _tunnel(reader, writer, upstream_reader, upstream_writer)
    except (asyncio.IncompleteReadError, asyncio.TimeoutError, ConnectionError, OSError, SocksProtocolError) as exc:
        failed = True
        log.debug("SOCKS request failed: %s", exc)
        if not replied and not writer.is_closing():
            code = exc.reply_code if isinstance(exc, SocksProtocolError) else 0x04
            try:
                writer.write(error_reply(code))
                await writer.drain()
            except Exception:
                pass
    except Exception:
        failed = True
        log.exception("Unexpected SOCKS handler error")
        if not replied and not writer.is_closing():
            try:
                writer.write(error_reply(0x01))
                await writer.drain()
            except Exception:
                pass
    finally:
        if upstream_writer is not None:
            upstream_writer.close()
            try:
                await upstream_writer.wait_closed()
            except Exception:
                pass
        if backend is not None:
            if upstream_writer is not None:
                await backend.close_for_username(username)
            await pool.release(backend, failed=failed)
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass


async def start_socks_server(pool: TorPool, host: str, port: int, connect_timeout: float = 30):
    return await asyncio.start_server(
        lambda r, w: handle_socks_client(r, w, pool, connect_timeout),
        host,
        port,
        limit=65536,
        reuse_address=True,
    )
