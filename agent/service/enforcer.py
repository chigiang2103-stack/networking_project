"""Once-a-second enforcement: apps, screen time, schedule, locking (spec 4.2, 4.3)."""
import asyncio
import logging
import os
import threading
import time

from ogk_core import app_rules, schedule
from ogk_core.clock import vn_day, vn_local
from ogk_core.screentime import GRACE_SEC, IDLE_LIMIT_SEC, ScreenTime

log = logging.getLogger("ogk.enforcer")
IDLE_STALE_SEC = 15
SCHEDULE_GRACE_SEC = 3  # must stay <= 5s (spec 4.3)
SAVE_EVERY_SEC = 10
NOTICE_GAP_SEC = 60


class IdleTracker:
    """Last idle report from the tray; a silent tray counts as active (fail-safe)."""

    def __init__(self, monotonic=time.monotonic):
        self._mono, self._lock = monotonic, threading.Lock()
        self._value, self._at = 0.0, None

    def report(self, idle_sec: float) -> None:
        with self._lock:
            self._value, self._at = float(idle_sec), self._mono()

    def get(self) -> float:
        with self._lock:
            if self._at is None or self._mono() - self._at > IDLE_STALE_SEC:
                return 0.0
            return self._value


class Enforcer:
    def __init__(self, adapter, policy, screentime: ScreenTime, commands, events, notices, store,
                 clock, idle: IdleTracker, paused=lambda: False, monotonic=time.monotonic):
        self.a, self.policy, self.st, self.cmds = adapter, policy, screentime, commands
        self.events, self.notices, self.store, self.clock = events, notices, store, clock
        self.idle, self.paused, self._mono = idle, paused, monotonic
        self._last_tick: float | None = None
        self._last_save = -1e18
        self._known: dict[int, dict] = {}  # pid -> {name, group, start, relevant, killed}
        self._hash_cache: dict[tuple, str] = {}
        self._lock_reason: str | None = None
        self._sched_since: float | None = None
        self._grace_noticed = False
        self.status_info = {"remaining_sec": None, "state": "ok", "grace_left_sec": None}

    # ---- helpers ----
    def _sha(self, p) -> str | None:
        if not p.exe:
            return None
        try:
            stt = os.stat(p.exe)
            key = (p.exe, stt.st_size, stt.st_mtime)
            if key not in self._hash_cache:
                self._hash_cache[key] = app_rules.sha256_file(p.exe)
            return self._hash_cache[key]
        except OSError:
            return None

    @staticmethod
    def _relevant(name: str, sha: str | None, group: str | None, policy: dict) -> bool:
        apps = policy["apps"]
        rules = apps.get("block", []) + apps.get("allow", [])
        return group is not None or any(
            r.get("name", "").lower() == name or (sha and r.get("sha256") == sha) for r in rules)

    def _scan(self, sids: list[int], policy: dict) -> set[str]:
        """Update the process table; kill blocked apps; return groups currently running."""
        now = self._mono()
        seen: set[int] = set()
        for sid in sids:
            for p in self.a.list_processes(sid):
                seen.add(p.pid)
                if p.pid in self._known:
                    continue
                name = p.name.lower()
                sha = self._sha(p)
                d = app_rules.match_app(name, sha, policy)
                ent = {"name": name, "group": d.group, "start": now, "killed": d.blocked,
                       "relevant": self._relevant(name, sha, d.group, policy)}
                self._known[p.pid] = ent
                if d.blocked:
                    self.a.kill_tree(p.pid)
                    self.events.record("blocked_app", name)
                    self.notices.push(
                        "blocked_app", f"Ứng dụng {name} tạm thời không mở được",
                        f"{d.reason}. Luật do {policy.get('author', 'Bố/Mẹ')} đặt. "
                        "Nếu em nghĩ bị chặn nhầm, em bấm nút bên dưới nhé.",
                        subject=name, can_appeal=True, key=f"app:{name}", min_interval=NOTICE_GAP_SEC)
                elif ent["relevant"]:
                    self.events.record("app_start", name)
        for pid in [k for k in self._known if k not in seen]:
            ent = self._known.pop(pid)
            if ent["relevant"] and not ent["killed"]:
                self.events.record("app_stop", ent["name"], int(now - ent["start"]))
        return {e["group"] for e in self._known.values() if e["group"] and not e["killed"]}

    def _kill_groups(self, groups: set[str], policy: dict) -> None:
        for pid, ent in self._known.items():
            if ent["group"] in groups:
                self.a.kill_tree(pid)
                if not ent["killed"]:
                    ent["killed"] = True
                    self.events.record("blocked_app", ent["name"])
                    self.notices.push(
                        "blocked_app", f"Hết giờ cho nhóm {ent['group']}",
                        f"Em đã dùng hết thời gian cho nhóm {ent['group']} hôm nay. "
                        f"Luật do {policy.get('author', 'Bố/Mẹ')} đặt. "
                        "Nếu cần thêm giờ, em bấm nút xin thêm giờ nhé.",
                        subject=ent["name"], can_appeal=False, key=f"grp:{ent['group']}",
                        min_interval=NOTICE_GAP_SEC)

    # ---- main tick ----
    def tick(self) -> None:
        now_m = self._mono()
        delta = 0.0 if self._last_tick is None else min(max(now_m - self._last_tick, 0.0), 10.0)
        self._last_tick = now_m
        if self.paused():
            self.status_info = {"remaining_sec": None, "state": "paused", "grace_left_sec": None}
            return
        policy = self.policy.effective()
        now = self.clock.now()
        local = vn_local(now)
        kids = [s for s in self.a.sessions() if not s.is_admin]  # admin = parent, never touched
        groups = self._scan([s.session_id for s in kids], policy)
        unlocked = any(not s.locked for s in kids)
        res = self.st.tick(delta, day=vn_day(now), unlocked=unlocked, idle_sec=self.idle.get(),
                           groups_running=groups, quota=policy["quota"],
                           is_weekend=schedule.is_weekend(local))
        for w in res.warnings:
            self.events.record("quota_warning", f"{w}min")
            self.notices.push("quota_warning", f"Còn {w} phút nữa nhé",
                              f"Hôm nay em còn {w} phút dùng máy. Luật do "
                              f"{policy.get('author', 'Bố/Mẹ')} đặt.")
        if res.blocked_groups:
            self._kill_groups(res.blocked_groups, policy)

        # ---- lock decision ----
        reason = None
        if self.cmds.force_locked:
            reason = "parent"
        elif res.state == "locked":
            reason = "quota"
        elif not schedule.is_allowed(policy["schedule"], local):
            if self._sched_since is None:
                self._sched_since = now_m
                self.notices.push("grace", "Sắp hết giờ dùng máy",
                                  "Bây giờ ngoài khung giờ được dùng máy. Máy sẽ khóa sau ít giây. "
                                  f"Luật do {policy.get('author', 'Bố/Mẹ')} đặt.")
            if now_m - self._sched_since >= SCHEDULE_GRACE_SEC:
                reason = "schedule"
        else:
            self._sched_since = None
        if res.state == "grace" and not self._grace_noticed:
            self._grace_noticed = True
            self.notices.push("grace", "Hết giờ dùng máy hôm nay",
                              f"Em đã dùng hết thời gian. Máy sẽ khóa sau {GRACE_SEC} giây. "
                              f"Luật do {policy.get('author', 'Bố/Mẹ')} đặt. Em lưu bài lại nhé.")
        elif res.state == "ok":
            self._grace_noticed = False

        changed = reason != self._lock_reason
        if reason and changed:
            text = {"quota": "Em đã dùng hết thời gian hôm nay.",
                    "schedule": "Bây giờ ngoài khung giờ được dùng máy.",
                    "parent": "Bố/Mẹ đã khóa máy."}[reason]
            self.events.record("locked", reason)
            self.notices.push("locked", "Máy đang khóa", f"{text} Luật do "
                              f"{policy.get('author', 'Bố/Mẹ')} đặt.")
        self._lock_reason = reason
        if reason:
            for s in kids:
                if not s.locked:
                    self.a.disconnect_session(s.session_id)

        # ---- status for the tray ----
        if reason:
            state = "locked"
        else:
            state = res.state
        grace_left = max(0, int(GRACE_SEC - self.st.grace_sec)) if state == "grace" else None
        self.status_info = {"remaining_sec": res.remaining_sec, "state": state, "grace_left_sec": grace_left}

        if changed or now_m - self._last_save >= SAVE_EVERY_SEC:
            self._last_save = now_m
            self.store.save_screentime(self.st.to_state())
            self.store.set_last_trusted(now.isoformat(timespec="seconds") + "Z")

    def heartbeat_state(self) -> str:
        if self.status_info["state"] == "locked":
            return "locked"
        return "idle" if self.idle.get() >= IDLE_LIMIT_SEC else "active"

    async def run(self, interval: float = 1.0) -> None:
        while True:
            try:
                self.tick()
            except Exception:
                log.exception("enforcer tick failed")
            await asyncio.sleep(interval)
