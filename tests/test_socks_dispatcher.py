import asyncio
import unittest
from types import SimpleNamespace

from dispatcher.socks_server import handle_socks_client
from dispatcher.protocol import success_reply


class FakeBackend:
    def __init__(self, port):
        self.name = "fake-tor"
        self.state = SimpleNamespace(config=SimpleNamespace(host="127.0.0.1", socks_port=port))
        self.closed_usernames = []

    async def close_for_username(self, username):
        self.closed_usernames.append(username)


class FakePool:
    def __init__(self, backend):
        self.backend = backend
        self.released = []

    async def acquire(self):
        return self.backend

    async def release(self, backend, failed=False):
        self.released.append((backend, failed))


async def fake_tor_socks(reader, writer):
    try:
        greeting = await reader.readexactly(3)
        if greeting != b"\x05\x01\x02":
            return
        writer.write(b"\x05\x02")
        await writer.drain()
        version = await reader.readexactly(1)
        ulen = (await reader.readexactly(1))[0]
        await reader.readexactly(ulen)
        plen = (await reader.readexactly(1))[0]
        await reader.readexactly(plen)
        if version != b"\x01":
            return
        writer.write(b"\x01\x00")
        await writer.drain()
        head = await reader.readexactly(4)
        if head[3] == 3:
            length = (await reader.readexactly(1))[0]
            tail = await reader.readexactly(length + 2)
        elif head[3] == 1:
            tail = await reader.readexactly(6)
        else:
            tail = await reader.readexactly(18)
        _ = head + tail
        writer.write(success_reply())
        await writer.drain()
        while True:
            data = await reader.read(4096)
            if not data:
                break
            writer.write(data)
            await writer.drain()
    except (asyncio.IncompleteReadError, ConnectionError):
        pass
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except Exception:
            pass


class SocksDispatcherIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_connect_auth_and_tunnel(self):
        tor_server = await asyncio.start_server(fake_tor_socks, "127.0.0.1", 0)
        tor_port = tor_server.sockets[0].getsockname()[1]
        backend = FakeBackend(tor_port)
        pool = FakePool(backend)

        dispatcher = await asyncio.start_server(
            lambda r, w: handle_socks_client(r, w, pool, 3), "127.0.0.1", 0
        )
        dispatcher_port = dispatcher.sockets[0].getsockname()[1]

        try:
            reader, writer = await asyncio.open_connection("127.0.0.1", dispatcher_port)
            writer.write(b"\x05\x01\x00")
            await writer.drain()
            self.assertEqual(await reader.readexactly(2), b"\x05\x00")

            host = b"example.com"
            request = b"\x05\x01\x00\x03" + bytes([len(host)]) + host + b"\x00\x50"
            writer.write(request)
            await writer.drain()
            self.assertEqual(await reader.readexactly(10), success_reply())

            writer.write(b"hello")
            await writer.drain()
            self.assertEqual(await reader.readexactly(5), b"hello")

            writer.close()
            await writer.wait_closed()
            await asyncio.sleep(0.05)
            self.assertEqual(len(pool.released), 1)
            self.assertFalse(pool.released[0][1])
            self.assertEqual(len(backend.closed_usernames), 1)
        finally:
            dispatcher.close()
            tor_server.close()
            await asyncio.gather(dispatcher.wait_closed(), tor_server.wait_closed())


if __name__ == "__main__":
    unittest.main()
