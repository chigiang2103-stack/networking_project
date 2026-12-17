"""WebSocket channel for emergency commands (spec 3.3)."""
import asyncio
import json
import logging
import random
import time

import websockets

log = logging.getLogger("ogk.ws")
STABLE_SEC = 30


class WsClient:
    def __init__(self, config, api, commands, on_policy_changed, connect=websockets.connect,
                 sleep=asyncio.sleep, rng=random.random, monotonic=time.monotonic):
        u = config.server_url.rstrip("/")
        self.url = ("wss://" + u[8:] if u.startswith("https://") else "ws://" + u[7:]) + "/ws/device"
        self.api, self.cmds, self.on_policy_changed = api, commands, on_policy_changed
        self._connect, self._sleep, self._rng, self._mono = connect, sleep, rng, monotonic
        self.connected = False

    async def _session(self) -> int | None:
        await self.api.ensure_pin()
        if self.api.access is None and not await self.api.refresh():
            return None
        kw = {"ssl": self.api.ssl_context} if self.url.startswith("wss") and self.api.ssl_context else {}
        async with self._connect(self.url, **kw) as ws:
            await ws.send(json.dumps({"token": self.api.access}))
            self.connected = True
            try:
                async for raw in ws:
                    try:
                        await self._on_message(ws, json.loads(raw))
                    except (ValueError, KeyError, TypeError):
                        continue  # a malformed message must not drop the channel
            except websockets.ConnectionClosed:
                pass
            finally:
                self.connected = False
            return ws.close_code

    async def _on_message(self, ws, msg: dict) -> None:
        if "cmd_id" in msg:
            self.cmds.handle(msg)
            await ws.send(json.dumps({"ack": msg["cmd_id"]}))  # ack repeats too, so the server stops resending
            self.cmds.acked(msg["cmd_id"])
        elif msg.get("type") == "policy_changed":
            await self.on_policy_changed()

    async def run(self) -> None:
        backoff = 1.0
        while True:
            try:
                if self.api.revoked:
                    await self._sleep(30)
                    continue
                t0 = self._mono()
                code = await self._session()
                if code == 4401:
                    self.api.access = None  # next session refreshes first
                if self._mono() - t0 >= STABLE_SEC:
                    backoff = 1.0  # only a connection that lived a while counts as healthy
            except asyncio.CancelledError:
                raise
            except Exception as e:
                log.debug("ws error: %r", e)
            await self._sleep(backoff * (0.5 + self._rng()))
            backoff = min(30.0, backoff * 2)
