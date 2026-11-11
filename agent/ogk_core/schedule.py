"""Weekly schedule: 7 rows (Mon=0) x 48 half-hour cells of '0'/'1'."""
from datetime import datetime


def is_allowed(schedule: list[str], vn_local: datetime) -> bool:
    return schedule[vn_local.weekday()][vn_local.hour * 2 + vn_local.minute // 30] == "1"


def is_weekend(vn_local: datetime) -> bool:
    return vn_local.weekday() >= 5
