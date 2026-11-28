import ipaddress
import unittest

from dispatcher.protocol import SocksProtocolError, parse_request_packet


class SocksProtocolTests(unittest.TestCase):
    def test_domain_request(self):
        host = b"example.com"
        packet = b"\x05\x01\x00\x03" + bytes([len(host)]) + host + b"\x01\xbb"
        parsed = parse_request_packet(packet)
        self.assertEqual(parsed.host, "example.com")
        self.assertEqual(parsed.port, 443)

    def test_ipv4_request(self):
        packet = b"\x05\x01\x00\x01" + ipaddress.IPv4Address("1.1.1.1").packed + b"\x00\x35"
        parsed = parse_request_packet(packet)
        self.assertEqual(parsed.host, "1.1.1.1")
        self.assertEqual(parsed.port, 53)

    def test_ipv6_request(self):
        packet = b"\x05\x01\x00\x04" + ipaddress.IPv6Address("2001:db8::1").packed + b"\x01\xbb"
        parsed = parse_request_packet(packet)
        self.assertEqual(parsed.port, 443)
        self.assertEqual(ipaddress.ip_address(parsed.host), ipaddress.IPv6Address("2001:db8::1"))

    def test_rejects_bind(self):
        with self.assertRaises(SocksProtocolError):
            parse_request_packet(b"\x05\x02\x00\x01\x7f\x00\x00\x01\x00\x50")

    def test_rejects_port_zero(self):
        with self.assertRaises(SocksProtocolError):
            parse_request_packet(b"\x05\x01\x00\x01\x7f\x00\x00\x01\x00\x00")


if __name__ == "__main__":
    unittest.main()
