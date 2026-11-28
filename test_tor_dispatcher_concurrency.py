#!/usr/bin/env python3
"""
Concurrent SOCKS5 dispatcher test.
Opens N independent SOCKS5 CONNECT sessions through 127.0.0.1:9050,
holds successful tunnels open, and samples the dispatcher's /status API.
Uses only Python's standard library.
"""
from __future__ import annotations

import concurrent.futures
import json
import socket
import struct
import threading
import time
import urllib.request
from collections import Counter

PROXY_HOST = "127.0.0.1"
PROXY_PORT = 9050
STATUS_URL = "http://127.0.0.1:9080/status"
TARGET_HOST = "example.com"
TARGET_PORT = 443
CONCURRENCY = 8
HOLD_SECONDS = 12
CONNECT_TIMEOUT = 45
TEST_TIMEOUT = 100


def recv_exact(sock: socket.socket, size: int) -> bytes:
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise ConnectionError("proxy closed connection during SOCKS5 handshake")
        data.extend(chunk)
    return bytes(data)


def read_socks_reply(sock: socket.socket) -> tuple[int, str]:
    head = recv_exact(sock, 4)
    ver, rep, _rsv, atyp = head
    if ver != 5:
        raise ConnectionError(f"unexpected SOCKS version: {ver}")
    if atyp == 1:
        addr = socket.inet_ntop(socket.AF_INET, recv_exact(sock, 4))
    elif atyp == 3:
        length = recv_exact(sock, 1)[0]
        addr = recv_exact(sock, length).decode("idna", "replace")
    elif atyp == 4:
        addr = socket.inet_ntop(socket.AF_INET6, recv_exact(sock, 16))
    else:
        raise ConnectionError(f"unexpected SOCKS address type: {atyp}")
    port = struct.unpack("!H", recv_exact(sock, 2))[0]
    return rep, f"{addr}:{port}"


def worker(request_id: int, start_gate: threading.Event) -> dict:
    start_gate.wait()
    started = time.monotonic()
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(CONNECT_TIMEOUT)
    try:
        sock.connect((PROXY_HOST, PROXY_PORT))

        # Dispatcher accepts no-auth from its local client.
        sock.sendall(b"\x05\x01\x00")
        method = recv_exact(sock, 2)
        if method != b"\x05\x00":
            raise ConnectionError(f"dispatcher selected unexpected auth method: {method.hex()}")

        host = TARGET_HOST.encode("idna")
        request = (
            b"\x05\x01\x00\x03"
            + bytes([len(host)])
            + host
            + struct.pack("!H", TARGET_PORT)
        )
        sock.sendall(request)

        rep, bound = read_socks_reply(sock)
        if rep != 0:
            raise ConnectionError(f"SOCKS CONNECT rejected: REP=0x{rep:02x}, bound={bound}")

        # Keep the TCP stream open so active_connections remains observable.
        time.sleep(HOLD_SECONDS)
        return {
            "request": request_id,
            "ok": True,
            "bound": bound,
            "elapsed_seconds": round(time.monotonic() - started, 2),
        }
    except Exception as exc:
        return {
            "request": request_id,
            "ok": False,
            "error": f"{type(exc).__name__}: {exc}",
            "elapsed_seconds": round(time.monotonic() - started, 2),
        }
    finally:
        try:
            sock.close()
        except Exception:
            pass


def get_status() -> dict:
    with urllib.request.urlopen(STATUS_URL, timeout=3) as response:
        return json.loads(response.read().decode("utf-8"))


def main() -> int:
    print(f"Starting {CONCURRENCY} concurrent SOCKS5 CONNECT sessions")
    print(f"Target: {TARGET_HOST}:{TARGET_PORT}; hold: {HOLD_SECONDS}s")
    initial = get_status()
    ready = [b for b in initial.get("backends", []) if b.get("healthy") and b.get("bootstrapped")]
    print(f"Healthy and bootstrapped backends: {len(ready)}/{len(initial.get('backends', []))}")
    if not initial.get("ready") or not ready:
        print("Dispatcher is not ready. Start/fix the Tor pool before this test.")
        return 2

    gate = threading.Event()
    results = []
    max_active = 0
    seen_nodes: set[str] = set()
    peak_distribution: dict[str, int] = {}
    start = time.monotonic()

    with concurrent.futures.ThreadPoolExecutor(max_workers=CONCURRENCY) as executor:
        futures = [
            executor.submit(worker, i + 1, gate)
            for i in range(CONCURRENCY)
        ]
        gate.set()

        last_print = 0.0
        while time.monotonic() - start < TEST_TIMEOUT:
            try:
                status = get_status()
                backends = status.get("backends", [])
                distribution = {
                    str(b.get("name")): int(b.get("active_connections", 0))
                    for b in backends
                }
                total = sum(distribution.values())
                max_active = max(max_active, total)
                for name, count in distribution.items():
                    if count > 0:
                        seen_nodes.add(name)
                if total > sum(peak_distribution.values()):
                    peak_distribution = distribution.copy()

                now = time.monotonic()
                if now - last_print >= 1:
                    print(
                        f"active={total}; nodes_seen={len(seen_nodes)}/"
                        f"{len(backends)}; distribution={distribution}"
                    )
                    last_print = now
            except Exception as exc:
                print(f"Status API error: {type(exc).__name__}: {exc}")

            if all(f.done() for f in futures):
                break
            time.sleep(0.25)

        for future in futures:
            try:
                results.append(future.result(timeout=1))
            except concurrent.futures.TimeoutError:
                results.append({"ok": False, "error": "worker did not finish before test timeout"})

    print("\nRequest results:")
    for result in sorted(results, key=lambda x: x.get("request", 0)):
        print(json.dumps(result, ensure_ascii=False))

    counts = Counter("success" if r.get("ok") else "failure" for r in results)
    print("\nSummary:")
    print(f"Successful SOCKS CONNECT: {counts['success']}/{CONCURRENCY}")
    print(f"Peak active connections: {max_active}")
    print(f"Nodes observed with active connections: {len(seen_nodes)}/{len(ready)}")
    print(f"Nodes observed: {', '.join(sorted(seen_nodes)) or '(none)'}")
    print(f"Peak sampled distribution: {peak_distribution}")

    final = get_status()
    final_dist = {
        b.get("name"): b.get("active_connections")
        for b in final.get("backends", [])
    }
    print(f"Final active connections: {final_dist}")

    if counts["success"] == CONCURRENCY and max_active >= CONCURRENCY and len(seen_nodes) >= min(CONCURRENCY, len(ready)):
        print("PASS: concurrent sessions reached the dispatcher and were distributed across the pool.")
        return 0
    print("INCONCLUSIVE/FAIL: inspect per-request errors and dispatcher logs before changing the balancer.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
