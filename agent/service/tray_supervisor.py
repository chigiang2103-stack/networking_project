"""Keeps the tray alive in every child session; pauses enforcement if it cannot (NT1)."""
import asyncio
import logging
import time

log = logging.getLogger("ogk.tray")
MAX_FAILS = 3


class TraySupervisor:
    def __init__(self, adapter, audit, retry_sec: float = 60, monotonic=time.monotonic):
        self.a, self.audit, self.retry_sec, self._mono = adapter, audit, retry_sec, monotonic
        self.paused = False
        self._fails = 0
        self._next_try = 0.0

    def tick(self) -> None:
        # locked/disconnected sessions have no desktop to show a tray on, so they are skipped
        need = [s.session_id for s in self.a.sessions()
                if not s.is_admin and not s.locked and not self.a.tray_running(s.session_id)]
        if not need:
            self.paused, self._fails = False, 0
            return
        if self.paused and self._mono() < self._next_try:
            return
        for sid in need:
            try:
                ok = self.a.start_tray(sid)
            except Exception:
                ok = False
            if ok:
                self._fails, self.paused = 0, False
            else:
                self._fails += 1
                if self._fails >= MAX_FAILS and not self.paused:
                    self.paused = True
                    self.audit("tray_missing", {})
                if self.paused:
                    self._next_try = self._mono() + self.retry_sec

    async def run(self, interval: float = 5) -> None:
        while True:
            try:
                self.tick()
            except Exception:
                log.exception("tray supervisor failed")
            await asyncio.sleep(interval)
