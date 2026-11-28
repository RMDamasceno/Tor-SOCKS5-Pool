import asyncio
import unittest

from dispatcher.api_server import handle_api


class FakePool:
    def __init__(self, ready=True):
        self._status = {
            "ready": ready,
            "total_connections": 3,
            "failed_connections": 1,
            "max_connections_per_backend": 5,
            "backends": [
                {
                    "name": "tor01",
                    "healthy": True,
                    "bootstrapped": True,
                    "active_connections": 2,
                    "max_connections": 5,
                    "last_error": None,
                }
            ],
        }

    def status(self):
        return self._status


class ApiServerTests(unittest.IsolatedAsyncioTestCase):
    async def _request(self, pool, path):
        server = await asyncio.start_server(
            lambda reader, writer: handle_api(reader, writer, pool),
            "127.0.0.1",
            0,
        )
        port = server.sockets[0].getsockname()[1]
        try:
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(f"GET {path} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode())
            await writer.drain()
            response = await reader.read()
            writer.close()
            await writer.wait_closed()
            return response.decode("utf-8")
        finally:
            server.close()
            await server.wait_closed()

    async def test_metrics_describe_reservations_and_counters(self):
        response = await self._request(FakePool(), "/metrics")
        self.assertIn("HTTP/1.1 200 OK", response)
        self.assertIn(
            "Active SOCKS session reservations per Tor backend",
            response,
        )
        self.assertIn(
            "Whether the backend ControlPort is connected and SOCKSPort accepts TCP connections",
            response,
        )
        self.assertIn(
            "Total SOCKS sessions reserved to a Tor backend since Dispatcher start",
            response,
        )
        self.assertIn(
            'tor_dispatcher_backend_active_connections{backend="tor01"} 2',
            response,
        )
        self.assertIn("tor_dispatcher_total_connections 3", response)
        self.assertIn(
            "Total sessions failed after backend reservation or rejected because no backend was available",
            response,
        )
        self.assertIn("tor_dispatcher_failed_connections 1", response)

    async def test_readyz_returns_503_when_pool_is_not_ready(self):
        response = await self._request(FakePool(ready=False), "/readyz")
        self.assertIn("HTTP/1.1 503 Service Unavailable", response)
        self.assertIn('{"ready":false}', response)


if __name__ == "__main__":
    unittest.main()
