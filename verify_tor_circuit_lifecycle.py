#!/usr/bin/env python3
"""
End-to-end Tor circuit lifecycle check.

Run inside the dispatcher container:
  Get-Content .\verify_tor_circuit_lifecycle.py -Raw |
    docker compose exec -T dispatcher python -

The script opens one SOCKS5 CONNECT session, identifies the Tor STREAM and
circuit assigned to it, closes the client socket, then verifies that:
1) the Tor STREAM disappears;
2) the associated circuit disappears after the dispatcher's CLOSECIRCUIT
   IfUnused request; and
3) the dispatcher's active connection counters return to zero.

This checks one isolated SOCKS session. It does not claim that Tor will assign
a globally unique exit IP or that every circuit in the Tor process is removed.
"""
from __future__ import annotations

import json
import os
import socket
import struct
import time
import urllib.request

from stem.control import Controller

SOCKS_HOST = "127.0.0.1"
SOCKS_PORT = 9050
API_STATUS_URL = "http://127.0.0.1:8080/status"
TARGET_HOST = "example.com"
TARGET_PORT = 443
STREAM_DISCOVERY_TIMEOUT = 30
STREAM_CLOSE_TIMEOUT = 15
CIRCUIT_CLOSE_TIMEOUT = 20
COUNTER_CLOSE_TIMEOUT = 20
POLL_INTERVAL = 0.25


def read_exact(sock: socket.socket, count: int) -> bytes:
    data = bytearray()
    while len(data) < count:
        chunk = sock.recv(count - len(data))
        if not chunk:
            raise ConnectionError("SOCKS socket closed during handshake")
        data.extend(chunk)
    return bytes(data)


def socks_connect() -> socket.socket:
    sock = socket.create_connection((SOCKS_HOST, SOCKS_PORT), timeout=30)
    sock.settimeout(30)

    sock.sendall(b"\x05\x01\x00")
    if read_exact(sock, 2) != b"\x05\x00":
        raise RuntimeError("Dispatcher did not accept SOCKS5 no-auth method")

    host = TARGET_HOST.encode("idna")
    request = (
        b"\x05\x01\x00\x03"
        + bytes([len(host)])
        + host
        + struct.pack("!H", TARGET_PORT)
    )
    sock.sendall(request)

    head = read_exact(sock, 4)
    version, reply, _reserved, atyp = head
    if version != 5:
        raise RuntimeError(f"Unexpected SOCKS version: {version}")

    if atyp == 1:
        read_exact(sock, 4)
    elif atyp == 3:
        read_exact(sock, read_exact(sock, 1)[0])
    elif atyp == 4:
        read_exact(sock, 16)
    else:
        raise RuntimeError(f"Unexpected SOCKS address type: {atyp}")
    read_exact(sock, 2)

    if reply != 0:
        raise RuntimeError(f"SOCKS CONNECT failed with REP=0x{reply:02x}")

    return sock


def open_controllers(password: str) -> dict[str, Controller]:
    controllers = {}
    for index in range(1, 9):
        name = f"tor{index:02d}"
        address = socket.gethostbyname(name)
        controller = Controller.from_port(address=address, port=9051)
        controller.authenticate(password=password)
        controllers[name] = controller
    return controllers


def snapshot(controllers: dict[str, Controller]):
    before_streams = {}
    before_circuits = {}
    for name, controller in controllers.items():
        before_streams[name] = {stream.id for stream in controller.get_streams()}
        before_circuits[name] = {circuit.id for circuit in controller.get_circuits()}
    return before_streams, before_circuits


def find_new_stream(controllers, before_streams, before_circuits):
    for name, controller in controllers.items():
        for stream in controller.get_streams():
            if stream.id in before_streams[name]:
                continue
            circuit_id = str(stream.circ_id)
            if circuit_id and circuit_id != "0":
                return {
                    "node": name,
                    "stream_id": str(stream.id),
                    "circuit_id": circuit_id,
                    "stream_status": str(stream.status),
                    "target": str(stream.target),
                    "circuit_was_preexisting": circuit_id in before_circuits[name],
                }
    return None


def all_streams(controllers):
    return {
        name: [
            {
                "id": str(stream.id),
                "status": str(stream.status),
                "circ_id": str(stream.circ_id),
                "target": str(stream.target),
            }
            for stream in controller.get_streams()
        ]
        for name, controller in controllers.items()
    }


def status_counters():
    with urllib.request.urlopen(API_STATUS_URL, timeout=4) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return {
        backend["name"]: int(backend.get("active_connections", 0))
        for backend in payload.get("backends", [])
    }


def main() -> int:
    password = os.environ.get("TOR_CONTROL_PASSWORD")
    if not password:
        print("ERROR: TOR_CONTROL_PASSWORD is not set in dispatcher container")
        return 2

    controllers = {}
    client = None
    try:
        controllers = open_controllers(password)
        before_streams, before_circuits = snapshot(controllers)
        print("Connected to 8 Tor ControlPorts.")
        print("Opening one SOCKS5 CONNECT session...")

        client = socks_connect()
        print(f"SOCKS CONNECT accepted: {TARGET_HOST}:{TARGET_PORT}")

        deadline = time.monotonic() + STREAM_DISCOVERY_TIMEOUT
        association = None
        while time.monotonic() < deadline:
            association = find_new_stream(
                controllers, before_streams, before_circuits
            )
            if association:
                break
            time.sleep(POLL_INTERVAL)

        if not association:
            print("FAIL: could not associate the test SOCKS session with a Tor STREAM.")
            print(json.dumps(all_streams(controllers), indent=2))
            return 1

        print("Observed Tor association:")
        print(json.dumps(association, indent=2))

        client.close()
        client = None
        print("Client socket closed. Waiting for STREAM and circuit cleanup...")

        node = association["node"]
        stream_id = association["stream_id"]
        circuit_id = association["circuit_id"]
        controller = controllers[node]

        stream_deadline = time.monotonic() + STREAM_CLOSE_TIMEOUT
        stream_closed = False
        while time.monotonic() < stream_deadline:
            active_ids = {str(stream.id) for stream in controller.get_streams()}
            if stream_id not in active_ids:
                stream_closed = True
                break
            time.sleep(POLL_INTERVAL)

        print(f"STREAM {stream_id} closed: {stream_closed}")
        if not stream_closed:
            print("FAIL: Tor still reports the test STREAM.")
            return 1

        circuit_deadline = time.monotonic() + CIRCUIT_CLOSE_TIMEOUT
        circuit_closed = False
        while time.monotonic() < circuit_deadline:
            active_circuits = {
                str(circuit.id) for circuit in controller.get_circuits()
            }
            if circuit_id not in active_circuits:
                circuit_closed = True
                break
            time.sleep(POLL_INTERVAL)

        print(f"Circuit {circuit_id} closed: {circuit_closed}")

        counter_deadline = time.monotonic() + COUNTER_CLOSE_TIMEOUT
        counters = {}
        while time.monotonic() < counter_deadline:
            counters = status_counters()
            if all(value == 0 for value in counters.values()):
                break
            time.sleep(POLL_INTERVAL)

        counters_zero = bool(counters) and all(
            value == 0 for value in counters.values()
        )
        print("Dispatcher counters:")
        print(json.dumps(counters, indent=2))

        if circuit_closed and counters_zero:
            print("PASS: STREAM closed, its circuit closed, and Dispatcher counters returned to zero.")
            return 0

        print("INCOMPLETE: connection cleanup passed only in part.")
        if not circuit_closed:
            print(
                "The STREAM closed but its circuit remained. Inspect Dispatcher "
                "CLOSECIRCUIT handling and Tor ControlPort logs."
            )
        if not counters_zero:
            print(
                "Dispatcher counters did not return to zero. Inspect the "
                "SOCKS handler cleanup path."
            )
        return 1

    finally:
        if client is not None:
            client.close()
        for controller in controllers.values():
            try:
                controller.close()
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
