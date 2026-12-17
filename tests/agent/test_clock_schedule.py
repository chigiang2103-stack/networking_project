from datetime import datetime, timedelta

from ogk_core.clock import TrustedClock, vn_day, vn_local
from ogk_core.exempt import is_exempt
from ogk_core.schedule import is_allowed, is_weekend


class Fake:
    def __init__(self):
        self.mono = 1000.0
        self.wall = datetime(2026, 11, 11, 8, 0, 0)


def mk(f):
    return TrustedClock(monotonic=lambda: f.mono, wall=lambda: f.wall)


def test_setting_wall_clock_back_3h_keeps_trusted_now_and_flags_tamper():
    f = Fake(); c = mk(f)
    c.sync(datetime(2026, 11, 11, 8, 0, 0))
    f.mono += 60; f.wall += timedelta(seconds=60)
    before = c.now()
    f.wall -= timedelta(hours=3)
    assert c.now() == before
    assert c.is_tampered()


def test_small_skew_is_not_tamper():
    f = Fake(); c = mk(f)
    c.sync(datetime(2026, 11, 11, 8, 0, 0))
    f.wall += timedelta(seconds=100)
    assert not c.is_tampered()
    assert c.skew_sec() == 100


def test_unsynced_clock_uses_wall():
    f = Fake(); c = mk(f)
    assert c.now() == f.wall


def test_restore_never_goes_before_last_trusted_time():
    f = Fake(); c = mk(f)
    last = f.wall + timedelta(hours=5)
    c.restore(last)
    assert c.now() == last
    f.mono += 10
    assert c.now() == last + timedelta(seconds=10)
    c.restore(f.wall - timedelta(days=1))  # wall ahead of an old trusted time
    assert c.now() == f.wall


def test_vn_day_rolls_over_at_17_utc():
    assert vn_day(datetime(2026, 11, 11, 16, 59)).day == 11
    assert vn_day(datetime(2026, 11, 11, 17, 0)).day == 12
    assert vn_local(datetime(2026, 11, 11, 17, 0)).hour == 0


SCHED = ["000000000000111111111111111111111111111111000000"] * 7


def test_schedule_half_hour_boundary():
    assert not is_allowed(SCHED, datetime(2026, 11, 11, 5, 59))
    assert is_allowed(SCHED, datetime(2026, 11, 11, 6, 0))
    s = ["0" * 15 + "1" + "0" * 32] * 7  # only cell 15 = 07:30-08:00
    assert not is_allowed(s, datetime(2026, 11, 11, 7, 29))
    assert is_allowed(s, datetime(2026, 11, 11, 7, 30))


def test_schedule_sunday_end_vs_monday_start():
    s = ["0" * 48] * 6 + ["0" * 47 + "1"]  # Sunday last cell only
    assert is_allowed(s, datetime(2026, 11, 15, 23, 59))  # Sunday
    assert not is_allowed(s, datetime(2026, 11, 16, 0, 0))  # Monday


def test_weekend():
    assert is_weekend(datetime(2026, 11, 14)) and is_weekend(datetime(2026, 11, 15))
    assert not is_weekend(datetime(2026, 11, 13)) and not is_weekend(datetime(2026, 11, 16))


def test_exempt_matches_self_and_subdomains_only():
    assert is_exempt("edu.vn") and is_exempt("abc.edu.vn.") and is_exempt("A.MOET.gov.vn")
    assert is_exempt("tongdai111.vn")
    assert not is_exempt("notedu.vn") and not is_exempt("edu.vn.evil.com")


def test_group_window_days_and_hours():
    from datetime import datetime
    from ogk_core.schedule import in_window
    w = {"days": "0000011", "start": "19:00", "end": "20:00"}
    sat = datetime(2026, 11, 14, 19, 30)  # Saturday
    assert in_window(w, sat)
    assert not in_window(w, sat.replace(hour=20))  # end is exclusive
    assert not in_window(w, datetime(2026, 11, 11, 19, 30))  # Wednesday
