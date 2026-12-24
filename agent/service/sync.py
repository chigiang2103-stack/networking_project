"""Heartbeat loop: clock sync, policy fetch, commands, replies, event upload, queued requests."""
import asyncio
import logging
import time
from datetime import timedelta

from ogk_core.clock import vn_day
from ogk_core.events import new_event

from .api_client import ApiError, parse_utc

log = logging.getLogger("ogk.sync")
BATCH = 100
TAMPER_GAP_SEC = 600
_REPLY_TEXT = {"approved": "Bố/Mẹ đã đồng ý", "denied": "Bố/Mẹ chưa đồng ý"}


class SyncLoop:
    def __init__(self, api, store, clock, policy_manager, commands, notices, audit, screentime,
                 events, state_fn=lambda: "active", interval: float = 60, monotonic=time.monotonic):
        self.api, self.store, self.clock, self.pm, self.cmds = api, store, clock, policy_manager, commands
        self.notices, self.audit, self.st, self.events = notices, audit, screentime, events
        self.state_fn, self.interval, self._mono = state_fn, interval, monotonic
        self.online = False
        self._seen_replies: set[int] = set()
        self._last_tamper = -1e18
        self._revoked_noticed = False
        self.wake = asyncio.Event()

    # ---- pieces ----
    async def sync_policy(self) -> None:
        pol = await self.api.get_policy()
        self.pm.apply(pol["body"], pol["signature"])

    async def on_policy_pushed(self) -> None:
        """WS policy_changed: fetch now, then heartbeat at once so the server sees the new applied version."""
        await self.sync_policy()
        self.wake.set()

    async def _flush_audit(self) -> None:
        items = self.audit.drain()
        for i, (action, detail) in enumerate(items):
            try:
                await self.api.post_audit(action, detail)
            except Exception:
                for a, d in items[i:]:
                    self.audit.add(a, d)
                raise

    async def _push_events(self) -> None:
        for _ in range(20):
            batch = self.store.pending_events(BATCH)
            if not batch:
                return
            try:
                await self.api.post_events(batch)  # other errors -> rows stay unsent, retried next round
            except ApiError as e:
                if e.status not in (400, 422):
                    raise
                log.warning("server rejected an event batch (%s); dropping it", e.status)
            self.store.mark_sent([e["idem_key"] for e in batch])

    async def _push_requests(self) -> None:
        for rid, r in self.store.list_requests():
            try:
                await self.api.post_request(r["type"], r["subject"], r.get("minutes"))
            except ApiError as e:
                if e.status not in (400, 422, 429):
                    raise
                log.warning("server rejected a queued request (%s); dropping it", e.status)
            self.store.delete_request(rid)

    async def submit_request(self, type: str, subject: str, minutes: int | None) -> bool:
        """Send a child's request now, or queue it for later. Returns True when queued."""
        self.events.record("unlock_request", subject)
        try:
            await self.api.post_request(type, subject, minutes)
            return False
        except Exception:
            self.store.add_request({"type": type, "subject": subject, "minutes": minutes})
            return True

    def _handle_replies(self, replies: list[dict]) -> None:
        for r in replies:
            if r["id"] in self._seen_replies:
                continue
            self._seen_replies.add(r["id"])
            head = _REPLY_TEXT.get(r.get("status"), "Bố/Mẹ đã trả lời")
            self.notices.push("reply", head, r.get("reply") or head, subject=None)

    # ---- one round ----
    async def run_once(self) -> None:
        if self.api.revoked:
            self.online = False
            if not self._revoked_noticed:
                self._revoked_noticed = True
                self.notices.push("info", "Máy này đã được gỡ khỏi tài khoản",
                                  "Máy không còn kết nối với Bố/Mẹ nên đang dùng luật đã lưu trên máy. "
                                  "Nhờ Bố/Mẹ ghép đôi lại máy này nhé.")
            return
        try:
            now = self.clock.now()
            wall = now + timedelta(seconds=self.clock.skew_sec())
            hb = {"policy_version": self.pm.version, "day": vn_day(now).isoformat(),
                  "used_today_sec": self.st.used_today_sec, "state": self.state_fn(),
                  "wall_time": wall.isoformat(timespec="seconds") + "Z",
                  "queue_len": self.store.queue_len(),
                  "groups_sec": {g: min(int(s), 86400) for g, s in list(self.st.group_used.items())[:20]}}
            acks = list(self.cmds.pending_acks[:100])
            if acks:
                hb["acks"] = acks
            resp = await self.api.heartbeat(hb)
            for a in acks:
                self.cmds.acked(a)
            self.online = True
            self.clock.sync(parse_utc(resp["server_time"]))
            self.store.save_sync(resp["server_time"], self._mono(), resp["server_time"])
            if self.clock.is_tampered() and self._mono() - self._last_tamper >= TAMPER_GAP_SEC:
                self._last_tamper = self._mono()
                self.audit.add("clock_tamper", {"skew_sec": round(self.clock.skew_sec())})
            self.st.set_elsewhere(vn_day(now), **(resp.get("elsewhere") or {}))
            if resp.get("latest_version") == self.pm.version:
                self.pm.confirm()
            for c in resp.get("commands", []):  # before anything that can fail: lock_now must not wait
                self.cmds.handle(c)
            self._handle_replies(resp.get("replies", []))
            errors = 0
            steps = [self._maybe_policy(resp.get("latest_version", 0)), self._flush_audit,
                     self._push_events, self._push_requests]  # independent: one failure blocks no other
            for step in steps:
                try:
                    await step() if callable(step) else await step
                except Exception as e:
                    errors += 1
                    self._log_failure(e)
            self.online = errors == 0
        except Exception as e:
            self._log_failure(e)
            self.online = False

    @staticmethod
    def _log_failure(e: Exception) -> None:
        if not isinstance(e, (ApiError, OSError)) and "httpx" not in type(e).__module__:
            log.exception("sync step failed")

    def _maybe_policy(self, latest: int):
        async def step():
            if latest > self.pm.version:
                await self.sync_policy()
        return step

    async def run(self) -> None:
        while True:
            await self.run_once()
            try:
                await asyncio.wait_for(self.wake.wait(), self.interval)
            except asyncio.TimeoutError:
                pass
            self.wake.clear()
