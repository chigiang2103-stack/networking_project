from datetime import date, timedelta

from ogk_core.screentime import ScreenTime

D = date(2026, 11, 11)


def run(st, n, *, day=D, unlocked=True, idle=0, groups=frozenset(), quota=None, weekend=False, step=1):
    quota = quota or {"weekday_min": 3, "weekend_min": 5, "groups": {}}
    r = None
    for _ in range(n):
        r = st.tick(step, day=day, unlocked=unlocked, idle_sec=idle, groups_running=set(groups),
                    quota=quota, is_weekend=weekend)
    return r


def test_locks_after_quota_plus_60s_grace():
    st = ScreenTime()
    assert run(st, 179).state == "ok"
    assert run(st, 1).state == "grace"
    assert run(st, 59).state == "grace"
    assert run(st, 1).state == "locked"


def test_idle_5min_or_more_does_not_count():
    st = ScreenTime()
    run(st, 10, idle=300)
    assert st.used_today_sec == 0
    run(st, 10, idle=299)
    assert st.used_today_sec == 10


def test_locked_session_does_not_count():
    st = ScreenTime()
    run(st, 10, unlocked=False)
    assert st.used_today_sec == 0


def test_group_counters_are_independent():
    st = ScreenTime()
    q = {"weekday_min": 90, "weekend_min": 90, "groups": {}}
    run(st, 10, groups={"game"}, quota=q)
    run(st, 5, groups={"game", "social"}, quota=q)
    run(st, 3, quota=q)
    assert st.used_today_sec == 18
    assert st.group_used == {"game": 15, "social": 5}


def test_group_budget_blocks_group_without_locking():
    st = ScreenTime()
    q = {"weekday_min": 90, "weekend_min": 90, "groups": {"game": 1, "education": None}}
    r = run(st, 59, groups={"game", "education"}, quota=q)
    assert r.blocked_groups == set()
    r = run(st, 1, groups={"game", "education"}, quota=q)
    assert r.blocked_groups == {"game"} and r.state == "ok"


def test_warnings_10_5_1_exactly_once():
    st = ScreenTime()
    q = {"weekday_min": 11, "weekend_min": 11, "groups": {}}
    seen = []
    for _ in range(11 * 60):
        seen += st.tick(1, day=D, unlocked=True, idle_sec=0, groups_running=set(), quota=q,
                        is_weekend=False).warnings
    assert seen == [10, 5, 1]


def test_add_bonus_extends_and_unlocks():
    st = ScreenTime()
    run(st, 250)
    assert run(st, 1).state == "locked"
    st.add_bonus(5)
    r = run(st, 1)
    assert r.state == "ok" and r.remaining_sec == 5 * 60 - 1


def test_weekend_quota_used():
    st = ScreenTime()
    assert run(st, 4 * 60, weekend=True).state == "ok"


def test_new_vn_day_resets_counters():
    st = ScreenTime()
    run(st, 100)
    st.add_bonus(10)
    run(st, 1, day=date(2026, 11, 12))
    assert st.used_today_sec == 1 and st.bonus_sec == 0


def test_state_roundtrip_keeps_usage():
    st = ScreenTime()
    run(st, 100, groups={"game"})
    st2 = ScreenTime(st.to_state())
    assert st2.used_today_sec == 100 and st2.group_used == {"game": 100}
    assert run(st2, 1).remaining_sec == 79


def test_short_quota_gives_one_warning_not_three():
    st = ScreenTime()
    q = {"weekday_min": 3, "weekend_min": 3, "groups": {}}
    seen = []
    for _ in range(3 * 60):
        seen += st.tick(1, day=D, unlocked=True, idle_sec=0, groups_running=set(), quota=q,
                        is_weekend=False).warnings
    assert seen == [5, 1]  # "10 phút" is never announced for a 3-minute day


def test_lift_limit_today_never_locks_but_keeps_counting():
    st = ScreenTime()
    q = {"weekday_min": 1, "weekend_min": 1, "groups": {"game": 1}}
    st.lift_limit(D)
    for _ in range(300):
        r = st.tick(1, day=D, unlocked=True, idle_sec=0, groups_running={"game"}, quota=q, is_weekend=False)
    assert r.state == "ok" and r.remaining_sec is None and not r.blocked_groups
    assert st.used_today_sec == 300
    nxt = st.tick(1, day=D + timedelta(days=1), unlocked=True, idle_sec=0, groups_running=set(), quota=q, is_weekend=False)
    assert nxt.remaining_sec == 59  # the next day has its limit again


def test_time_used_on_another_computer_counts_towards_the_same_limit():
    st = ScreenTime()
    assert run(st, 60).remaining_sec == 120  # quota 3 minutes
    st.set_elsewhere(D, used_sec=100)
    r = run(st, 1)
    assert r.remaining_sec == 19 and st.used_today_sec == 61  # own time stays its own
    assert run(st, 19).state == "grace"
    assert st.used_today_sec == 80


def test_minutes_granted_on_another_computer_reopen_this_one():
    st = ScreenTime()
    run(st, 60)
    st.set_elsewhere(D, used_sec=120)
    assert run(st, 60).state == "locked"
    st.set_elsewhere(D, used_sec=120, bonus_min=6)
    assert run(st, 1).state == "ok"
    r = run(st, 59)
    assert r.remaining_sec == 300 and r.warnings == [5]  # said again: there was more time in between


def test_group_budget_is_shared_between_computers():
    st = ScreenTime()
    q = {"weekday_min": 90, "weekend_min": 90, "groups": {"game": 1}}
    assert run(st, 30, groups={"game"}, quota=q).blocked_groups == set()
    st.set_elsewhere(D, used_sec=30, groups_sec={"game": 30})
    assert run(st, 1, quota=q).blocked_groups == {"game"}


def test_no_limit_today_applies_to_every_computer_and_ends_with_the_day():
    st = ScreenTime()
    run(st, 1)
    st.set_elsewhere(D, used_sec=9999, no_limit=True)
    assert run(st, 1).remaining_sec is None
    assert run(st, 1, day=D + timedelta(days=1)).remaining_sec == 179  # nothing carried over
    st.set_elsewhere(D, used_sec=9999)  # a late answer about yesterday
    assert run(st, 1, day=D + timedelta(days=1)).remaining_sec == 178
