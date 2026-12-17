"""Weekly schedule: 7 rows (Mon=0) x 48 half-hour cells of '0'/'1'."""
from datetime import datetime


def is_allowed(schedule: list[str], vn_local: datetime) -> bool:
    return schedule[vn_local.weekday()][vn_local.hour * 2 + vn_local.minute // 30] == "1"


def is_weekend(vn_local: datetime) -> bool:
    return vn_local.weekday() >= 5


def in_window(window: dict, vn_local: datetime) -> bool:
    """Group window {"days": "1111100", "start": "19:00", "end": "20:00"} (Mon first, end exclusive)."""
    if window.get("days", "1111111")[vn_local.weekday()] != "1":
        return False
    return window["start"] <= vn_local.strftime("%H:%M") < window["end"]
