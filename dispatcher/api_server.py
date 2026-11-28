from __future__ import annotations

import asyncio
import json
import time

from .pool import TorPool


async def _response(writer, status: int, body: bytes, content_type: str = "application/json; charset=utf-8"):
    phrases = {200: "OK", 404: "Not Found", 405: "Method Not Allowed", 503: "Service Unavailable"}
    head = (
        f"HTTP/1.1 {status} {phrases.get(status, 'Error')}\r\n"
        f"Content-Type: {content_type}\r\n"
        f"Content-Length: {len(body)}\r\n"
        "Connection: close\r\n"
        "Cache-Control: no-store\r\n\r\n"
    ).encode("ascii")
    writer.write(head + body)
    await writer.drain()


async def handle_api(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, pool: TorPool):
    try:
        line = await asyncio.wait_for(reader.readline(), timeout=3)
        parts = line.decode("ascii", "replace").strip().split()
        if len(parts) != 3:
            await _response(writer, 404, b'{"error":"not found"}')
            return
        method, path, _ = parts
        while True:
            header = await asyncio.wait_for(reader.readline(), timeout=3)
            if header in (b"\r\n", b"\n", b""):
                break
        if method != "GET":
            await _response(writer, 405, b'{"error":"method not allowed"}')
            return
        status = pool.status()
        if path in ("/healthz", "/"):
            await _response(writer, 200, b'{"status":"ok"}')
        elif path == "/readyz":
            ready = bool(status["ready"])
            body = json.dumps({"ready": ready}, separators=(",", ":")).encode()
            await _response(writer, 200 if ready else 503, body)
        elif path == "/status":
            body = json.dumps({"timestamp": time.time(), **status}, indent=2).encode()
            await _response(writer, 200 if status["ready"] else 503, body)
        elif path == "/metrics":
            lines = [
                "# HELP tor_dispatcher_backend_active_connections Active SOCKS session reservations per Tor backend",
                "# TYPE tor_dispatcher_backend_active_connections gauge",
            ]
            for backend in status["backends"]:
                lines.append(f'tor_dispatcher_backend_active_connections{{backend="{backend["name"]}"}} {backend["active_connections"]}')
            lines.extend([
                "# HELP tor_dispatcher_backend_healthy Whether the backend ControlPort is connected and SOCKSPort accepts TCP connections",
                "# TYPE tor_dispatcher_backend_healthy gauge",
            ])
            for backend in status["backends"]:
                lines.append(f'tor_dispatcher_backend_healthy{{backend="{backend["name"]}"}} {1 if backend["healthy"] else 0}')
            lines.extend([
                "# HELP tor_dispatcher_total_connections Total SOCKS sessions reserved to a Tor backend since Dispatcher start",
                "# TYPE tor_dispatcher_total_connections counter",
                f'tor_dispatcher_total_connections {status["total_connections"]}',
                "# HELP tor_dispatcher_failed_connections Total sessions failed after backend reservation or rejected because no backend was available",
                "# TYPE tor_dispatcher_failed_connections counter",
                f'tor_dispatcher_failed_connections {status["failed_connections"]}',
            ])
            await _response(writer, 200, ("\n".join(lines) + "\n").encode(), "text/plain; version=0.0.4; charset=utf-8")
        else:
            await _response(writer, 404, b'{"error":"not found"}')
    except (asyncio.TimeoutError, ConnectionError, OSError):
        pass
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass


async def start_api_server(pool: TorPool, host: str, port: int):
    return await asyncio.start_server(lambda r, w: handle_api(r, w, pool), host, port, limit=8192)
