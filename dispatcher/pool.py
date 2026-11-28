from __future__ import annotations

import asyncio
import socket
from dataclasses import dataclass, field
from typing import Any

from .config import BackendConfig


def resolve_control_address(host: str) -> str:
    """Resolve a Docker service hostname to an IPv4 address for Stem."""
    try:
        return socket.gethostbyname(host)
    except OSError as exc:
        raise ConnectionError(f"Unable to resolve Tor backend host {host!r}: {exc}") from exc


@dataclass
class BackendState:
    config: BackendConfig
    active: int = 0
    healthy: bool = False
    bootstrapped: bool = False
    last_error: str | None = None
    last_check: float | None = None
    controller: Any = None
    stream_to_circuit: dict[str, str] = field(default_factory=dict)
    circuit_streams: dict[str, set[str]] = field(default_factory=dict)
    username_circuits: dict[str, set[str]] = field(default_factory=dict)
    seen_usernames: set[str] = field(default_factory=set)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def status(self) -> dict[str, Any]:
        return {
            "name": self.config.name,
            "host": self.config.host,
            "healthy": self.healthy,
            "bootstrapped": self.bootstrapped,
            "active_connections": self.active,
            "max_connections": 0,  # populated by pool status
            "last_error": self.last_error,
        }


class TorBackend:
    def __init__(self, config: BackendConfig, password: str, loop: asyncio.AbstractEventLoop):
        self.state = BackendState(config=config)
        self.password = password
        self.loop = loop
        self._monitor_task: asyncio.Task | None = None
        self._stopping = False

    @property
    def name(self) -> str:
        return self.state.config.name

    @property
    def active(self) -> int:
        return self.state.active

    @property
    def healthy(self) -> bool:
        return self.state.healthy and self.state.bootstrapped

    async def start(self, interval: float) -> None:
        self._monitor_task = asyncio.create_task(self._monitor(interval), name=f"monitor-{self.name}")

    async def stop(self) -> None:
        self._stopping = True
        if self._monitor_task:
            self._monitor_task.cancel()
            await asyncio.gather(self._monitor_task, return_exceptions=True)
        controller = self.state.controller
        if controller is not None:
            try:
                await asyncio.to_thread(controller.close)
            except Exception:
                pass

    async def _connect_controller(self) -> None:
        from stem.control import Controller, EventType

        cfg = self.state.config
        # Stem's ControlPort validates `address` as an IP literal and rejects
        # Docker DNS names such as "tor01". Resolve the service name first.
        control_address = await asyncio.to_thread(resolve_control_address, cfg.host)
        controller = await asyncio.to_thread(
            Controller.from_port, address=control_address, port=cfg.control_port
        )
        await asyncio.to_thread(controller.authenticate, password=self.password)
        await asyncio.to_thread(
            controller.add_event_listener, self._on_tor_event, EventType.STREAM, EventType.CIRC
        )
        self.state.controller = controller

    async def _monitor(self, interval: float) -> None:
        while not self._stopping:
            try:
                controller = self.state.controller
                alive = False
                if controller is not None:
                    try:
                        alive = await asyncio.to_thread(controller.is_alive)
                    except Exception:
                        alive = False
                if not alive:
                    if controller is not None:
                        try:
                            await asyncio.to_thread(controller.close)
                        except Exception:
                            pass
                    self.state.controller = None
                    await self._connect_controller()
                    controller = self.state.controller

                bootstrap = await asyncio.to_thread(controller.get_info, "status/bootstrap-phase")
                self.state.bootstrapped = "PROGRESS=100" in bootstrap or "tag=done" in bootstrap.lower()
                reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(self.state.config.host, self.state.config.socks_port),
                    timeout=3,
                )
                writer.close()
                await writer.wait_closed()
                self.state.healthy = True
                self.state.last_error = None
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.state.healthy = False
                self.state.bootstrapped = False
                self.state.last_error = f"{type(exc).__name__}: {exc}"[:240]
            await asyncio.sleep(interval)

    def _on_tor_event(self, event) -> None:
        try:
            self.loop.call_soon_threadsafe(self._apply_tor_event, event)
        except RuntimeError:
            return

    def _apply_tor_event(self, event) -> None:
        event_type = str(getattr(event, "type", getattr(event, "event_type", ""))).upper()
        if event_type == "STREAM":
            stream_id = str(getattr(event, "id", ""))
            status = str(getattr(event, "status", ""))
            circ_id = str(getattr(event, "circ_id", "0"))
            username = getattr(event, "socks_username", None)
            if circ_id and circ_id != "0" and stream_id:
                self.state.stream_to_circuit[stream_id] = circ_id
                self.state.circuit_streams.setdefault(circ_id, set()).add(stream_id)
                if username:
                    self.state.seen_usernames.add(str(username))
                    self.state.username_circuits.setdefault(str(username), set()).add(circ_id)
            elif username:
                self.state.seen_usernames.add(str(username))
            if status in {"CLOSED", "FAILED"} and stream_id:
                old_circ = self.state.stream_to_circuit.pop(stream_id, None)
                if old_circ:
                    streams = self.state.circuit_streams.setdefault(old_circ, set())
                    streams.discard(stream_id)
                    if not streams:
                        asyncio.create_task(self._close_if_unused(old_circ))
        elif event_type == "CIRC":
            status = str(getattr(event, "status", ""))
            circ_id = str(getattr(event, "id", ""))
            if status in {"CLOSED", "FAILED"} and circ_id:
                self.state.circuit_streams.pop(circ_id, None)
                for username, circuits in list(self.state.username_circuits.items()):
                    circuits.discard(circ_id)
                    if not circuits:
                        self.state.username_circuits.pop(username, None)

    async def _close_if_unused(self, circuit_id: str) -> None:
        # Let adjacent STREAM CLOSED events arrive before asking Tor to close.
        await asyncio.sleep(0.05)
        if self.state.circuit_streams.get(circuit_id):
            return
        controller = self.state.controller
        if controller is None:
            return
        try:
            reply = await asyncio.to_thread(controller.msg, f"CLOSECIRCUIT {circuit_id} IfUnused")
            if not reply.is_ok() and "unrecognized" not in str(reply).lower():
                # A busy/vanished circuit is harmless here; Tor remains authoritative.
                pass
        except Exception as exc:
            self.state.last_error = f"circuit close: {type(exc).__name__}: {exc}"[:240]

    async def close_for_username(self, username: str) -> None:
        # STREAM events are asynchronous. Wait briefly until Tor reports this
        # SOCKS identity; the STREAM CLOSED callback performs the actual close.
        for _ in range(20):
            if username in self.state.seen_usernames:
                circuits = set(self.state.username_circuits.get(username, set()))
                for circuit_id in circuits:
                    if not self.state.circuit_streams.get(circuit_id):
                        await self._close_if_unused(circuit_id)
                self.state.seen_usernames.discard(username)
                return
            await asyncio.sleep(0.05)


class TorPool:
    def __init__(self, configs, password: str, max_connections_per_backend: int, health_interval: float):
        loop = asyncio.get_running_loop()
        self.backends = [TorBackend(cfg, password, loop) for cfg in configs]
        self.max_connections_per_backend = max_connections_per_backend
        self.health_interval = health_interval
        self._lock = asyncio.Lock()
        self._cursor = 0
        self.total_connections = 0
        self.failed_connections = 0

    async def start(self) -> None:
        for backend in self.backends:
            await backend.start(self.health_interval)

    async def stop(self) -> None:
        await asyncio.gather(*(backend.stop() for backend in self.backends), return_exceptions=True)

    async def acquire(self) -> TorBackend | None:
        async with self._lock:
            count = len(self.backends)
            candidates = [
                (idx, backend)
                for idx, backend in enumerate(self.backends)
                if backend.healthy and backend.active < self.max_connections_per_backend
            ]
            if not candidates:
                return None
            ordered = sorted(
                candidates,
                key=lambda item: (item[1].active, (item[0] - self._cursor) % count),
            )
            idx, selected = ordered[0]
            selected.state.active += 1
            self._cursor = (idx + 1) % count
            self.total_connections += 1
            return selected

    async def release(self, backend: TorBackend, failed: bool = False) -> None:
        async with self._lock:
            backend.state.active = max(0, backend.state.active - 1)
            if failed:
                self.failed_connections += 1

    async def record_failure(self) -> None:
        async with self._lock:
            self.failed_connections += 1

    def status(self) -> dict:
        return {
            "ready": any(backend.healthy for backend in self.backends),
            "total_connections": self.total_connections,
            "failed_connections": self.failed_connections,
            "max_connections_per_backend": self.max_connections_per_backend,
            "backends": [
                {**backend.state.status(), "max_connections": self.max_connections_per_backend}
                for backend in self.backends
            ],
        }
