"""Small HTTP health server used by Render web services."""
from __future__ import annotations

import logging
import os

from aiohttp import web


class HealthServer:
    def __init__(self) -> None:
        self.runner: web.AppRunner | None = None

    async def start(self) -> bool:
        raw_port = os.getenv("PORT", "").strip()
        if not raw_port:
            return False

        try:
            port = int(raw_port)
        except ValueError as exc:
            raise RuntimeError("PORT must be a number") from exc

        app = web.Application()
        app.router.add_get("/", self._health)
        app.router.add_get("/health", self._health)

        self.runner = web.AppRunner(app, access_log=None)
        await self.runner.setup()
        site = web.TCPSite(self.runner, host="0.0.0.0", port=port)
        await site.start()
        logging.info("Health server listening on 0.0.0.0:%s", port)
        return True

    async def close(self) -> None:
        if self.runner is not None:
            await self.runner.cleanup()
            self.runner = None

    async def _health(self, _: web.Request) -> web.Response:
        return web.json_response({"status": "ok", "service": "meal-picker"})
