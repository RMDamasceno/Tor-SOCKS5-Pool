from __future__ import annotations

import asyncio
import logging
import signal

from .api_server import start_api_server
from .config import load_config
from .pool import TorPool
from .socks_server import start_socks_server

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
log = logging.getLogger("tor_dispatcher")


async def run() -> None:
    cfg = load_config()
    pool = TorPool(cfg.backends, cfg.control_password, cfg.max_connections_per_backend, cfg.health_interval_seconds)
    await pool.start()

    socks_server = await start_socks_server(pool, cfg.listen_host, cfg.listen_port, cfg.connect_timeout_seconds)
    api_server = await start_api_server(pool, cfg.api_host, cfg.api_port)
    log.info("SOCKS5 dispatcher listening on %s:%s", cfg.listen_host, cfg.listen_port)
    log.info("Status API listening on %s:%s", cfg.api_host, cfg.api_port)

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            pass

    async def log_status():
        while not stop.is_set():
            status = pool.status()
            healthy = sum(1 for b in status["backends"] if b["healthy"])
            log.info("Tor pool: %s/%s healthy; active=%s", healthy, len(status["backends"]), sum(b["active_connections"] for b in status["backends"]))
            try:
                await asyncio.wait_for(stop.wait(), timeout=30)
            except asyncio.TimeoutError:
                pass

    status_task = asyncio.create_task(log_status())
    try:
        await stop.wait()
    finally:
        socks_server.close()
        api_server.close()
        await asyncio.gather(socks_server.wait_closed(), api_server.wait_closed())
        status_task.cancel()
        await asyncio.gather(status_task, return_exceptions=True)
        await pool.stop()


def main() -> None:
    asyncio.run(run())


if __name__ == "__main__":
    main()
