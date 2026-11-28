import unittest
from types import SimpleNamespace
from unittest.mock import patch

from dispatcher.pool import TorPool, resolve_control_address


class FakeBackend:
    def __init__(self, name, active=0, healthy=True):
        self.name = name
        self.healthy = healthy
        self.state = SimpleNamespace(active=active, status=lambda: {})

    @property
    def active(self):
        return self.state.active


class PoolSelectionTests(unittest.IsolatedAsyncioTestCase):
    async def test_least_connections_and_cap(self):
        pool = TorPool([], "x" * 32, 2, 10)
        a = FakeBackend("a", active=0)
        b = FakeBackend("b", active=1)
        c = FakeBackend("c", active=2)
        pool.backends = [a, b, c]

        selected = await pool.acquire()
        self.assertIs(selected, a)
        selected2 = await pool.acquire()
        self.assertIs(selected2, b)
        selected3 = await pool.acquire()
        self.assertIs(selected3, a)
        selected4 = await pool.acquire()
        self.assertIsNone(selected4)

        await pool.release(a)
        selected5 = await pool.acquire()
        self.assertIs(selected5, a)

    async def test_no_healthy_backend(self):
        pool = TorPool([], "x" * 32, 2, 10)
        pool.backends = [FakeBackend("a", healthy=False)]
        self.assertIsNone(await pool.acquire())


class ControlAddressResolutionTests(unittest.TestCase):
    @patch("dispatcher.pool.socket.gethostbyname", return_value="172.22.0.11")
    def test_resolves_docker_service_hostname_to_ipv4(self, gethostbyname):
        self.assertEqual(resolve_control_address("tor01"), "172.22.0.11")
        gethostbyname.assert_called_once_with("tor01")

    @patch("dispatcher.pool.socket.gethostbyname", side_effect=OSError("DNS lookup failed"))
    def test_reports_unresolvable_backend_hostname(self, gethostbyname):
        with self.assertRaisesRegex(ConnectionError, "tor01"):
            resolve_control_address("tor01")


if __name__ == "__main__":
    unittest.main()
