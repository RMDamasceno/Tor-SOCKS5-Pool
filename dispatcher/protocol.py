from __future__ import annotations

import ipaddress
import struct
from dataclasses import dataclass


class SocksProtocolError(Exception):
    def __init__(self, message: str, reply_code: int = 0x01):
        super().__init__(message)
        self.reply_code = reply_code


@dataclass(frozen=True)
class SocksRequest:
    raw: bytes
    command: int
    host: str
    port: int


def parse_request_packet(packet: bytes) -> SocksRequest:
    """Parse one complete SOCKS5 request packet (VER..DST.PORT)."""
    if len(packet) < 4 or packet[0] != 0x05:
        raise SocksProtocolError("Invalid SOCKS5 request")
    command, reserved, atyp = packet[1], packet[2], packet[3]
    if reserved != 0:
        raise SocksProtocolError("Invalid SOCKS5 reserved field")
    if command != 0x01:
        raise SocksProtocolError("Only CONNECT is supported", 0x07)

    offset = 4
    if atyp == 0x01:
        needed = offset + 4 + 2
        if len(packet) != needed:
            raise SocksProtocolError("Invalid IPv4 request length")
        host = str(ipaddress.IPv4Address(packet[offset:offset + 4]))
        offset += 4
    elif atyp == 0x04:
        needed = offset + 16 + 2
        if len(packet) != needed:
            raise SocksProtocolError("Invalid IPv6 request length")
        host = str(ipaddress.IPv6Address(packet[offset:offset + 16]))
        offset += 16
    elif atyp == 0x03:
        if len(packet) < offset + 1:
            raise SocksProtocolError("Missing domain length")
        length = packet[offset]
        offset += 1
        if length == 0 or len(packet) != offset + length + 2:
            raise SocksProtocolError("Invalid domain request length")
        try:
            host = packet[offset:offset + length].decode("idna")
        except UnicodeError as exc:
            raise SocksProtocolError("Invalid domain name") from exc
        offset += length
    else:
        raise SocksProtocolError("Unsupported address type", 0x08)

    port = struct.unpack("!H", packet[offset:offset + 2])[0]
    if port == 0:
        raise SocksProtocolError("Destination port cannot be zero", 0x02)
    return SocksRequest(raw=packet, command=command, host=host, port=port)


async def read_request(reader) -> SocksRequest:
    head = await reader.readexactly(4)
    atyp = head[3]
    if atyp == 0x01:
        tail = await reader.readexactly(6)
    elif atyp == 0x04:
        tail = await reader.readexactly(18)
    elif atyp == 0x03:
        length = (await reader.readexactly(1))[0]
        if length == 0:
            raise SocksProtocolError("Empty domain name")
        tail = bytes([length]) + await reader.readexactly(length + 2)
    else:
        raise SocksProtocolError("Unsupported address type", 0x08)
    return parse_request_packet(head + tail)


def success_reply() -> bytes:
    return b"\x05\x00\x00\x01\x00\x00\x00\x00\x00\x00"


def error_reply(code: int) -> bytes:
    return bytes((0x05, code & 0xFF, 0x00, 0x01, 0, 0, 0, 0, 0, 0))


async def read_backend_reply(reader) -> bytes:
    head = await reader.readexactly(4)
    if head[0] != 0x05:
        raise SocksProtocolError("Invalid response from Tor backend", 0x01)
    atyp = head[3]
    if atyp == 0x01:
        tail = await reader.readexactly(6)
    elif atyp == 0x04:
        tail = await reader.readexactly(18)
    elif atyp == 0x03:
        length = (await reader.readexactly(1))[0]
        tail = bytes([length]) + await reader.readexactly(length + 2)
    else:
        raise SocksProtocolError("Invalid address type in Tor response", 0x01)
    return head + tail
