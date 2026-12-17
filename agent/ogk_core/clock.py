"""Trusted clock (spec 3.4): server time + monotonic delta, immune to wall-clock changes."""
import time
from datetime import date, datetime, timedelta, timezone

VN_OFFSET = timedelta(hours=7)
TAMPER_THRESHOLD_SEC = 120


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def vn_local(dt: datetime) -> datetime:
    """Naive UTC -> naive Vietnam local time (UTC+7)."""
    return dt + VN_OFFSET


def vn_day(dt: datetime) -> date:
    """Vietnam calendar day of a naive UTC datetime."""
    return vn_local(dt).date()


class TrustedClock:
    def __init__(self, monotonic=time.monotonic, wall=_utc_now):
        self._mono, self._wall = monotonic, wall
        self._base: datetime | None = None
        self._mono_base = 0.0

    def sync(self, server_time: datetime) -> None:
        """Anchor trusted time to server_time (naive UTC) at the current monotonic reading."""
        self._base, self._mono_base = server_time, self._mono()

    def now(self) -> datetime:
        """Trusted naive-UTC now; falls back to wall clock before any sync."""
        if self._base is None:
            return self._wall()
        return self._base + timedelta(seconds=self._mono() - self._mono_base)

    def skew_sec(self) -> float:
        """wall - trusted, in seconds."""
        return (self._wall() - self.now()).total_seconds()

    def is_tampered(self) -> bool:
        return abs(self.skew_sec()) > TAMPER_THRESHOLD_SEC

    def restore(self, last_trusted_time: datetime) -> None:
        """Offline restart: anchor at max(wall, last_trusted_time); never goes back in time."""
        self.sync(max(self._wall(), last_trusted_time))
