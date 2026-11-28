from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class BackendConfig:
    name: str
    host: str
    socks_port: int
    control_port: int


@dataclass(frozen=True)
class AppConfig:
    listen_host: str
    listen_port: int
    api_host: str
    api_port: int
    max_connections_per_backend: int
    connect_timeout_seconds: float
    health_interval_seconds: float
    control_password: str
    backends: tuple[BackendConfig, ...]


def load_config(path: str | Path = "/app/config/settings.yaml") -> AppConfig:
    raw: dict[str, Any] = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    password = os.environ.get("TOR_CONTROL_PASSWORD", "")
    if len(password) < 20:
        raise ValueError("TOR_CONTROL_PASSWORD must be set and contain at least 20 characters")

    backends = tuple(
        BackendConfig(
            name=str(item["name"]),
            host=str(item["host"]),
            socks_port=int(item.get("socks_port", 9050)),
            control_port=int(item.get("control_port", 9051)),
        )
        for item in raw.get("backends", [])
    )
    if not backends:
        raise ValueError("At least one Tor backend must be configured")
    if len({b.name for b in backends}) != len(backends):
        raise ValueError("Tor backend names must be unique")

    return AppConfig(
        listen_host=str(raw.get("listen_host", "0.0.0.0")),
        listen_port=int(raw.get("listen_port", 9050)),
        api_host=str(raw.get("api_host", "0.0.0.0")),
        api_port=int(raw.get("api_port", 8080)),
        max_connections_per_backend=int(raw.get("max_connections_per_backend", 5)),
        connect_timeout_seconds=float(raw.get("connect_timeout_seconds", 30)),
        health_interval_seconds=float(raw.get("health_interval_seconds", 10)),
        control_password=password,
        backends=backends,
    )
