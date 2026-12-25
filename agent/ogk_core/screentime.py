"""F1: per-day screen-time counter with group budgets, warnings and 60s grace before lock."""
from dataclasses import dataclass, field
from datetime import date

IDLE_LIMIT_SEC = 300
GRACE_SEC = 60
WARN_MINUTES = (10, 5, 1)


@dataclass
class TickResult:
    state: str  # "ok" | "grace" | "locked"
    remaining_sec: int | None  # None: no time limit today (lift_limit)
    warnings: list[int] = field(default_factory=list)
    blocked_groups: set[str] = field(default_factory=set)


class ScreenTime:
    def __init__(self, state: dict | None = None):
        s = state or {}
        self.day: str | None = s.get("day")
        self.used_sec: float = s.get("used_sec", 0.0)
        self.group_used: dict[str, float] = dict(s.get("group_used", {}))
        self.bonus_sec: float = s.get("bonus_sec", 0.0)
        self.warned: list[int] = list(s.get("warned", []))
        self.grace_sec: float = s.get("grace_sec", 0.0)
        self._limit_sec = s.get("limit_sec")  # last known total limit, for add_bonus bookkeeping
        # today's use and granted minutes on the child's other computers, from the server: limits are per child
        self.else_used: float = s.get("else_used", 0.0)
        self.else_bonus: float = s.get("else_bonus", 0.0)
        self.else_groups: dict[str, float] = dict(s.get("else_groups", {}))
        self.no_limit_day: str | None = s.get("no_limit_day")  # lift_limit: the VN day with no limit

    @property
    def used_today_sec(self) -> int:
        return int(self.used_sec)

    def to_state(self) -> dict:
        return {"day": self.day, "used_sec": self.used_sec, "group_used": dict(self.group_used),
                "bonus_sec": self.bonus_sec, "warned": list(self.warned),
                "grace_sec": self.grace_sec, "limit_sec": self._limit_sec, "no_limit_day": self.no_limit_day,
                "else_used": self.else_used, "else_bonus": self.else_bonus, "else_groups": dict(self.else_groups)}

    def lift_limit(self, day: date) -> None:
        """lift_limit command: no time limits (total or group) for the rest of that Vietnam day."""
        self.no_limit_day = day.isoformat()
        self.grace_sec = 0.0

    def add_bonus(self, minutes: float) -> None:
        """add_minutes command: extend today's total quota; re-arms warnings now out of range."""
        self.bonus_sec += minutes * 60
        self._rearm()

    def set_elsewhere(self, day: date, used_sec: int = 0, groups_sec: dict | None = None, bonus_min: int = 0,
                      no_limit: bool = False) -> None:
        """Heartbeat answer about the child's other computers.
        shortcut: a computer without network only knows the last answer; nothing better is possible offline."""
        if self.day != day.isoformat():
            return  # around midnight: the next heartbeat brings the new day's numbers
        self.else_used, self.else_bonus, self.else_groups = used_sec, bonus_min * 60, dict(groups_sec or {})
        if no_limit:
            self.lift_limit(day)
        self._rearm()

    def _total(self, limit_sec: float) -> float:
        """Seconds this computer may be used today."""
        return limit_sec + self.bonus_sec + self.else_bonus - self.else_used

    def _rearm(self) -> None:
        """The time left changed from outside: warnings now out of range may be given again."""
        if self._limit_sec is not None:
            remaining = self._total(self._limit_sec) - self.used_sec
            self.warned = [m for m in self.warned if remaining <= m * 60]
            if remaining > 0:
                self.grace_sec = 0.0

    def tick(self, delta_sec: float, *, day: date, unlocked: bool, idle_sec: float,
             groups_running: set[str], quota: dict, is_weekend: bool) -> TickResult:
        if self.day != day.isoformat():
            # a lift_limit that arrived just before midnight rollover is for the new day
            self.__init__({"day": day.isoformat(), "no_limit_day": self.no_limit_day})
        if self.no_limit_day == self.day:
            if unlocked and idle_sec < IDLE_LIMIT_SEC:  # still counted, so reports stay true
                self.used_sec += delta_sec
                for g in groups_running:
                    self.group_used[g] = self.group_used.get(g, 0.0) + delta_sec
            return TickResult("ok", None)
        limit = quota["weekend_min" if is_weekend else "weekday_min"] * 60
        self._limit_sec = limit
        total = self._total(limit)
        if total - self.used_sec <= 0:
            self.grace_sec += delta_sec  # grace runs on elapsed time, idle or not
        elif unlocked and idle_sec < IDLE_LIMIT_SEC:
            self.used_sec = min(self.used_sec + delta_sec, total)
            for g in groups_running:
                self.group_used[g] = self.group_used.get(g, 0.0) + delta_sec
        remaining = total - self.used_sec
        warnings = [m for m in WARN_MINUTES if 0 < remaining <= m * 60 and m not in self.warned]
        self.warned += warnings
        warnings = warnings[-1:]  # several thresholds crossed at once: announce only the nearest
        if remaining > 0:
            state = "ok"
        else:
            state = "locked" if self.grace_sec >= GRACE_SEC else "grace"
        blocked = {g for g, m in quota.get("groups", {}).items()
                   if m is not None and self.group_used.get(g, 0.0) + self.else_groups.get(g, 0.0) >= m * 60}
        return TickResult(state, int(max(0, remaining)), warnings, blocked)
