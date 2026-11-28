#!/usr/bin/env python3
"""
Testa concorrência SOCKS5, balanceamento e liberação de conexões.

O teste faz uma requisição HTTPS real com Connection: close. Isso evita
deixar o servidor remoto aguardando um ClientHello que nunca será enviado.
Após receber EOF do servidor, mantém o socket local aberto por alguns segundos
para que o Dispatcher continue contabilizando a sessão. Em seguida fecha o
socket e verifica se active_connections retorna a zero.

Requer o pacote certifi, já instalado no ambiente do usuário.
"""
from __future__ import annotations

import concurrent.futures
import json
import socket
import ssl
import struct

try:
    import certifi
except ImportError as exc:
    raise SystemExit(
        "Dependência ausente: certifi. Instale com: python -m pip install certifi"
    ) from exc
import threading
import time
import urllib.request

PROXY = ("127.0.0.1", 9050)
STATUS_URL = "http://127.0.0.1:9080/status"
TARGET_HOST = "example.com"
TARGET_PORT = 443
REQUESTS = 8
HOLD_AFTER_EOF = 6
CONNECT_TIMEOUT = 60
TEST_TIMEOUT = 120
CLEANUP_TIMEOUT = 30


def recv_exact(sock: socket.socket, size: int) -> bytes:
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise ConnectionError("proxy fechou durante o handshake SOCKS5")
        data.extend(chunk)
    return bytes(data)


def read_socks_reply(sock: socket.socket) -> tuple[int, str]:
    ver, rep, _rsv, atyp = recv_exact(sock, 4)
    if ver != 5:
        raise ConnectionError(f"versão SOCKS inesperada: {ver}")
    if atyp == 1:
        address = socket.inet_ntop(socket.AF_INET, recv_exact(sock, 4))
    elif atyp == 3:
        size = recv_exact(sock, 1)[0]
        address = recv_exact(sock, size).decode("idna", "replace")
    elif atyp == 4:
        address = socket.inet_ntop(socket.AF_INET6, recv_exact(sock, 16))
    else:
        raise ConnectionError(f"ATYP inesperado: {atyp}")
    port = struct.unpack("!H", recv_exact(sock, 2))[0]
    return rep, f"{address}:{port}"


def status() -> dict:
    with urllib.request.urlopen(STATUS_URL, timeout=4) as response:
        return json.loads(response.read().decode("utf-8"))


def one_request(request_id: int, gate: threading.Event) -> dict:
    gate.wait()
    started = time.monotonic()
    raw = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    raw.settimeout(CONNECT_TIMEOUT)
    tls = None
    received = 0
    bound = ""
    try:
        raw.connect(PROXY)

        raw.sendall(b"\x05\x01\x00")
        if recv_exact(raw, 2) != b"\x05\x00":
            raise ConnectionError("Dispatcher não aceitou SOCKS5 sem autenticação")

        host = TARGET_HOST.encode("idna")
        raw.sendall(
            b"\x05\x01\x00\x03"
            + bytes([len(host)])
            + host
            + struct.pack("!H", TARGET_PORT)
        )
        rep, bound = read_socks_reply(raw)
        if rep != 0:
            raise ConnectionError(f"SOCKS CONNECT recusado: REP=0x{rep:02x}")

        # Use the Mozilla CA bundle explicitly. Python's ssl module does not
        # automatically use certifi merely because the package is installed.
        context = ssl.create_default_context(cafile=certifi.where())
        tls = context.wrap_socket(raw, server_hostname=TARGET_HOST)
        tls.settimeout(CONNECT_TIMEOUT)

        request = (
            f"GET / HTTP/1.1\r\n"
            f"Host: {TARGET_HOST}\r\n"
            "User-Agent: tor-proxy-dispatcher-test/1.0\r\n"
            "Connection: close\r\n\r\n"
        ).encode("ascii")
        tls.sendall(request)

        # Ler até o servidor remoto fechar a conexão HTTP.
        while True:
            chunk = tls.recv(65536)
            if not chunk:
                break
            received += len(chunk)

        # Manter o lado cliente aberto após o EOF remoto para observar
        # active_connections, sem manter o servidor remoto aguardando dados.
        time.sleep(HOLD_AFTER_EOF)

        return {
            "request": request_id,
            "ok": True,
            "bound": bound,
            "response_bytes": received,
            "elapsed_seconds": round(time.monotonic() - started, 2),
        }
    except Exception as exc:
        return {
            "request": request_id,
            "ok": False,
            "error": f"{type(exc).__name__}: {exc}",
            "response_bytes": received,
            "elapsed_seconds": round(time.monotonic() - started, 2),
        }
    finally:
        try:
            if tls is not None:
                tls.close()
            else:
                raw.close()
        except Exception:
            pass


def main() -> int:
    initial = status()
    backends = initial.get("backends", [])
    ready_backends = [
        b for b in backends if b.get("healthy") and b.get("bootstrapped")
    ]
    print(f"Backends saudáveis: {len(ready_backends)}/{len(backends)}")
    print(f"CA bundle: {certifi.where()}")
    if not initial.get("ready") or len(ready_backends) != len(backends):
        print("Dispatcher não está pronto com todos os Nodes.")
        return 2

    gate = threading.Event()
    results = []
    seen_nodes: set[str] = set()
    peak_total = 0
    peak_distribution: dict[str, int] = {}
    start = time.monotonic()

    print(
        f"Abrindo {REQUESTS} conexões HTTPS simultâneas para "
        f"{TARGET_HOST}:{TARGET_PORT}"
    )

    with concurrent.futures.ThreadPoolExecutor(max_workers=REQUESTS) as executor:
        futures = [
            executor.submit(one_request, index + 1, gate)
            for index in range(REQUESTS)
        ]
        gate.set()

        while time.monotonic() - start < TEST_TIMEOUT:
            current = status()
            distribution = {
                str(b["name"]): int(b.get("active_connections", 0))
                for b in current.get("backends", [])
            }
            total = sum(distribution.values())
            peak_total = max(peak_total, total)
            for name, count in distribution.items():
                if count:
                    seen_nodes.add(name)
            if total > sum(peak_distribution.values()):
                peak_distribution = distribution.copy()

            print(
                f"Ativas={total}; Nodes usados={len(seen_nodes)}/{len(backends)}; "
                f"distribuição={distribution}"
            )

            if all(future.done() for future in futures):
                break
            time.sleep(0.5)

        for future in futures:
            try:
                results.append(future.result(timeout=1))
            except concurrent.futures.TimeoutError:
                results.append({
                    "ok": False,
                    "error": "timeout aguardando worker",
                })

    print("\nResultados:")
    for result in sorted(results, key=lambda item: item.get("request", 0)):
        print(json.dumps(result, ensure_ascii=False))

    success = sum(1 for result in results if result.get("ok"))
    print("\nResumo de concorrência:")
    print(f"HTTPS concluído: {success}/{REQUESTS}")
    print(f"Pico de conexões ativas: {peak_total}")
    print(f"Nodes observados: {len(seen_nodes)}/{len(backends)}")
    print(f"Distribuição de pico: {peak_distribution}")

    print(f"\nAguardando active_connections chegar a zero (até {CLEANUP_TIMEOUT}s)...")
    deadline = time.monotonic() + CLEANUP_TIMEOUT
    final_status = status()
    while time.monotonic() < deadline:
        final_status = status()
        total = sum(
            int(backend.get("active_connections", 0))
            for backend in final_status.get("backends", [])
        )
        print(f"Conexões contabilizadas: {total}")
        if total == 0:
            break
        time.sleep(1)

    final_distribution = {
        backend["name"]: backend.get("active_connections", 0)
        for backend in final_status.get("backends", [])
    }
    print(f"Distribuição final: {final_distribution}")

    cleanup_ok = all(value == 0 for value in final_distribution.values())
    distribution_ok = len(seen_nodes) == len(backends)
    concurrency_ok = peak_total >= REQUESTS
    if success == REQUESTS and distribution_ok and concurrency_ok and cleanup_ok:
        print("PASS: concorrência, distribuição e liberação confirmadas.")
        return 0

    print(
        "INCOMPLETE: confira os resultados individuais, a distribuição "
        "e as conexões remanescentes."
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
