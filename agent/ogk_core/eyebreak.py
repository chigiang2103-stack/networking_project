"""20-20-20 eye rest: a reminder after every 20 minutes of unbroken use."""
from .screentime import IDLE_LIMIT_SEC

EYE_EVERY_SEC = 20 * 60


class EyeBreak:
    def __init__(self):
        self.used_sec = 0.0

    def tick(self, delta_sec: float, in_use: bool) -> bool:
        """True when a reminder is due. A reminder, or any break in use, starts the count again from zero."""
        if delta_sec >= IDLE_LIMIT_SEC:  # no tick for that long: the computer was asleep
            in_use = False
        self.used_sec = self.used_sec + delta_sec if in_use else 0.0
        due = self.used_sec >= EYE_EVERY_SEC
        if due:
            self.used_sec = 0.0
        return due
