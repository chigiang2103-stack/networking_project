"""Once-a-second enforcement: apps, screen time, schedule, locking (spec 4.2, 4.3)."""
import asyncio
import logging
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from ogk_core import app_rules, schedule
from ogk_core.clock import vn_day, vn_local
from ogk_core.domain_rules import CATEGORY_LABELS
from ogk_core.eyebreak import EYE_EVERY_SEC, EyeBreak
from ogk_core.policy import author_label
from ogk_core.screentime import GRACE_SEC, IDLE_LIMIT_SEC, ScreenTime

log = logging.getLogger("ogk.enforcer")
IDLE_STALE_SEC = 15
SCHEDULE_GRACE_SEC = 2  # grace + LOCK_DELAY_TICKS must stay within 5 ticks (spec 4.3)
LOCK_DELAY_TICKS = 2  # the notice goes out first so the child sees why the screen locks
SAVE_EVERY_SEC = 10
NOTICE_GAP_SEC = 60
APP_FLUSH_SEC = 300  # app minutes reach the report at most this late
# Windows' own surfaces: having them in front is not "using an app"
SHELL_APPS = frozenset({"explorer.exe", "lockapp.exe", "logonui.exe", "searchhost.exe", "searchapp.exe",
                        "startmenuexperiencehost.exe", "shellexperiencehost.exe", "textinputhost.exe"})


class IdleTracker:
    """Last idle report from the tray; a silent tray counts as active (fail-safe)."""

    def __init__(self, monotonic=time.monotonic):
        self._mono, self._lock = monotonic, threading.Lock()
        self._value, self._at, self._last_input = 0.0, None, float("-inf")
        self._fg: int | None = None

    def report(self, idle_sec: float, fg_pid: int | None = None) -> None:
        with self._lock:
            now = self._mono()
            # the moment of the last input never moves backwards, so a report claiming more idle
            # time than has passed since an earlier report is clamped (forged /idle, see THREATMODEL)
            self._last_input = max(self._last_input, now - float(idle_sec))
            self._value, self._at = now - self._last_input, now
            self._fg = fg_pid

    def foreground(self) -> int | None:
        """pid of the window in front, from the latest report; None when unknown or the tray went silent."""
        with self._lock:
            if self._at is None or self._mono() - self._at > IDLE_STALE_SEC:
                return None
            return self._fg

    def get(self) -> float:
        with self._lock:
            if self._at is None or self._mono() - self._at > IDLE_STALE_SEC:
                return 0.0
            return self._value


class Enforcer:
    def __init__(self, adapter, policy, screentime: ScreenTime, commands, events, notices, store,
                 clock, idle: IdleTracker, paused=lambda: False, monotonic=time.monotonic,
                 executor=None):
        self.a, self.policy, self.st, self.cmds = adapter, policy, screentime, commands
        self.events, self.notices, self.store, self.clock = events, notices, store, clock
        self.idle, self.paused, self._mono = idle, paused, monotonic
        self._last_tick: float | None = None
        self._last_save = -1e18
        self._known: dict[int, dict] = {}  # pid -> {name, group, blocked, killed, …}
        self._app_use: dict[str, float] = {}  # app name -> seconds in front, not reported yet
        self._app_use_age = 0.0
        self._hash_cache: dict[tuple, str | None] = {}
        self._hash_jobs: dict[tuple, object] = {}
        self._policy_ver = None
        self._executor = executor or ThreadPoolExecutor(max_workers=1, thread_name_prefix="ogk-hash")
        self._lock_age = 0
        self._lock_reason: str | None = None
        self._sched_since: float | None = None
        self._grace_noticed = False
        self._no_limit_noticed = False
        self.eyes = EyeBreak()
        self.blocked_groups: frozenset[str] = frozenset()  # read by the DNS proxy ("Hạn chế" categories)
        self.web_groups = lambda: set()  # set by the runtime to DnsProxy.web_groups
        self.status_info = {"remaining_sec": None, "state": "ok", "grace_left_sec": None}

    # ---- helpers ----
    @staticmethod
    def _needs_hash(policy: dict) -> bool:
        apps = policy["apps"]
        return any(len(k) == 64 for k in apps.get("group_of", {})) or any(
            r.get("sha256") for r in apps.get("block", []) + apps.get("allow", []))

    def _hash_key(self, p):
        if not p.exe:
            return None
        try:
            stt = os.stat(p.exe)
        except OSError:
            return None
        return (p.exe, stt.st_size, stt.st_mtime)

    def _request_hash(self, key) -> None:
        if key in self._hash_cache or key in self._hash_jobs:
            return

        def job():
            try:
                return app_rules.sha256_file(key[0])
            except OSError:
                return None
        self._hash_jobs[key] = self._executor.submit(job)  # never hash on the event loop

    def _collect_hashes(self) -> None:
        for key, fut in list(self._hash_jobs.items()):
            if fut.done():
                del self._hash_jobs[key]
                self._hash_cache[key] = fut.result()

    def _evaluate(self, pid: int, ent: dict, policy: dict) -> None:
        """(Re)decide one process; used on first sight, on policy change and when its hash arrives."""
        sha = self._hash_cache.get(ent["key"]) if ent["key"] else None
        d = app_rules.match_app(ent["name"], sha, policy, ent["exe"])
        ent["group"] = d.group
        if d.blocked and not ent["blocked"]:
            ent["blocked"] = True
            self.events.record("blocked_app", ent["name"])
            self.notices.push(
                "blocked_app", f"Ứng dụng {ent['name']} tạm thời không mở được",
                f"{d.reason}. Luật do {author_label(policy)} đặt. "
                "Nếu em nghĩ bị chặn nhầm, em nói với bố mẹ nhé.",
                subject=ent["name"], can_appeal=False, key=f"app:{ent['name']}", min_interval=NOTICE_GAP_SEC)
        elif not d.blocked:
            ent["blocked"] = False

    def _scan(self, sids: list[int], policy: dict) -> set[str]:
        """Update the process table; kill blocked apps; return groups currently running."""
        self._collect_hashes()
        version = policy.get("version")
        reeval = version != self._policy_ver
        self._policy_ver = version
        hashing = self._needs_hash(policy)
        seen: set[int] = set()
        for sid in sids:
            for p in self.a.list_processes(sid):
                seen.add(p.pid)
                ent = self._known.get(p.pid)
                if ent is None:
                    key = self._hash_key(p) if hashing else None
                    if key:
                        self._request_hash(key)
                    ent = self._known[p.pid] = {"name": p.name.lower(), "group": None, "killed": False,
                                                "blocked": False, "key": key, "exe": p.exe}
                    self._evaluate(p.pid, ent, policy)
                elif reeval or (ent["key"] and ent["key"] in self._hash_cache and not ent.get("hashed")):
                    if hashing and ent["key"] is None:  # first seen when no rule needed a hash
                        ent["key"] = self._hash_key(p)
                        if ent["key"]:
                            self._request_hash(ent["key"])
                    ent["hashed"] = bool(ent["key"] in self._hash_cache)
                    self._evaluate(p.pid, ent, policy)
                if ent["blocked"]:
                    self.a.kill_tree(p.pid)  # retried every tick while the pid is still alive
                    ent["killed"] = True
        for pid in [k for k in self._known if k not in seen]:
            del self._known[pid]
        return {e["group"] for e in self._known.values() if e["group"] and not e["killed"]}

    def _count_app_use(self, delta: float, in_use: bool) -> None:
        """Seconds per app for the report: only the window in front while the child is at the computer."""
        # shortcut: Store (UWP) apps all show up as applicationframehost.exe; look up the hosted window in the
        # tray if the family uses many of them
        ent = self._known.get(self.idle.foreground()) if in_use else None
        if ent and not ent["killed"] and ent["name"] not in SHELL_APPS:
            if ent["name"] not in self._app_use:
                self.events.record("app_start", ent["name"])
            self._app_use[ent["name"]] = self._app_use.get(ent["name"], 0.0) + delta
        self._app_use_age += delta
        if not in_use or self._app_use_age >= APP_FLUSH_SEC:
            self.flush_app_use()

    def flush_app_use(self) -> None:
        for name, sec in self._app_use.items():
            self.events.record("app_stop", name, round(sec))
        self._app_use, self._app_use_age = {}, 0.0

    def _kill_groups(self, groups: set[str], policy: dict, closed: set[str] = frozenset()) -> None:
        """Close apps of groups whose budget is used up or whose window is closed right now."""
        for pid, ent in self._known.items():
            if ent["group"] in groups:
                self.a.kill_tree(pid)
                if not ent["killed"]:
                    ent["killed"] = True
                    g = ent["group"]
                    label = CATEGORY_LABELS.get(g, g)
                    self.events.record("blocked_app", ent["name"])
                    if g in closed:
                        w = policy["quota"]["windows"][g]
                        title, body = (f"Nhóm {label} đang ngoài giờ",
                                       f"Nhóm {label} chỉ dùng được từ {w['start']} đến {w['end']}. ")
                    else:
                        title, body = (f"Hết giờ cho nhóm {label}",
                                       f"Em đã dùng hết thời gian cho nhóm {label} hôm nay. ")
                    self.notices.push(
                        "blocked_app", title,
                        body + f"Luật do {author_label(policy)} đặt. "
                        "Nếu cần thêm giờ, em bấm nút xin thêm giờ nhé.",
                        subject=ent["name"], can_appeal=False, key=f"grp:{g}",
                        min_interval=NOTICE_GAP_SEC)

    # ---- main tick ----
    def tick(self) -> None:
        now_m = self._mono()
        gap = 0.0 if self._last_tick is None else max(now_m - self._last_tick, 0.0)
        delta = min(gap, 10.0)
        self._last_tick = now_m
        if self.paused():
            self.flush_app_use()
            self.eyes.tick(gap, in_use=False)
            self.status_info = {"remaining_sec": None, "state": "paused", "grace_left_sec": None}
            return
        policy = self.policy.effective()
        now = self.clock.now()
        local = vn_local(now)
        kids = [s for s in self.a.sessions() if not s.is_admin]  # admin = parent, never touched
        groups = self._scan([s.session_id for s in kids], policy) | self.web_groups()
        unlocked = any(not s.locked for s in kids)
        idle_sec = self.idle.get()
        in_use = unlocked and idle_sec < IDLE_LIMIT_SEC
        self._count_app_use(delta, in_use)
        res = self.st.tick(delta, day=vn_day(now), unlocked=unlocked, idle_sec=idle_sec,
                           groups_running=groups, quota=policy["quota"],
                           is_weekend=schedule.is_weekend(local))
        for w in res.warnings:
            self.events.record("quota_warning", f"{w}min")
            self.notices.push("quota_warning", f"Còn {w} phút nữa nhé",
                              f"Hôm nay em còn {w} phút dùng máy. Luật do "
                              f"{author_label(policy)} đặt.")
        closed = {g for g, w in policy["quota"].get("windows", {}).items() if not schedule.in_window(w, local)}
        self.blocked_groups = frozenset(res.blocked_groups) | closed
        if self.blocked_groups:
            self._kill_groups(set(self.blocked_groups), policy, closed)
        if res.remaining_sec is None and not self._no_limit_noticed:  # every parent action is shown to the child
            self.notices.push("info", "Hôm nay không giới hạn giờ",
                              "Bố/Mẹ đã bỏ giới hạn thời gian cho riêng hôm nay. Khung giờ được dùng máy vẫn như cũ.")
        self._no_limit_noticed = res.remaining_sec is None
        for minutes in self.cmds.granted:
            self.notices.push("info", "Em được thêm giờ",
                              f"Bố/Mẹ vừa cho em thêm {minutes} phút dùng máy hôm nay.")
        self.cmds.granted.clear()

        # ---- lock decision ----
        reason = None
        if self.cmds.force_locked:
            reason = "parent"
        elif self.cmds.on_break(now):
            reason = "break"
        elif res.state == "locked":
            reason = "quota"
        sched_ok = schedule.is_allowed(policy["schedule"], local)
        if sched_ok:
            self._sched_since = None  # reset whatever branch decides the lock, so the next one warns again
        elif reason is None:
            if self._sched_since is None:
                self._sched_since = now_m
                self.notices.push("schedule", "Sắp hết giờ dùng máy",
                                  "Bây giờ ngoài khung giờ được dùng máy. Máy sẽ khóa sau ít giây. "
                                  f"Luật do {author_label(policy)} đặt.")
            if now_m - self._sched_since >= SCHEDULE_GRACE_SEC:
                reason = "schedule"
        if res.state == "grace" and not self._grace_noticed:
            self._grace_noticed = True
            self.notices.push("grace", "Hết giờ dùng máy hôm nay",
                              f"Em đã dùng hết thời gian. Máy sẽ khóa sau {GRACE_SEC} giây. "
                              f"Luật do {author_label(policy)} đặt. Em lưu bài lại nhé.")
        elif res.state == "ok":
            self._grace_noticed = False

        changed = reason != self._lock_reason
        if reason and changed:
            text = {"quota": "Em đã dùng hết thời gian hôm nay.",
                    "schedule": "Bây giờ ngoài khung giờ được dùng máy.",
                    "parent": "Bố/Mẹ đã khóa máy.",
                    "break": "Giờ nghỉ giải lao: Bố/Mẹ cho em nghỉ mắt một lát, máy tự mở lại sau {} phút."}[reason]
            if reason == "break":
                text = text.format(max(1, round((self.cmds.break_until - now).total_seconds() / 60)))
            self.events.record("locked", reason)
            self.notices.push("locked", "Máy đang khóa", f"{text} Luật do "
                              f"{author_label(policy)} đặt.")
        self._lock_reason = reason
        self._lock_age = 0 if (changed or not reason) else self._lock_age + 1
        if reason and self._lock_age >= LOCK_DELAY_TICKS:
            for s in kids:
                if not s.locked:
                    self.a.disconnect_session(s.session_id)

        # ---- eye rest: only shown on the screen, never recorded ----
        if self.eyes.tick(gap, in_use and sched_ok and not reason and res.state == "ok"
                          and policy["quota"].get("eye_break", True)):
            self.notices.push("eye_break", "Cho mắt nghỉ một chút",
                              f"Em đã dùng máy liền {EYE_EVERY_SEC // 60} phút. Em nhìn ra xa khoảng 6 mét "
                              "trong 20 giây cho mắt đỡ mỏi nhé.")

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
        if self.paused():
            return "paused"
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
