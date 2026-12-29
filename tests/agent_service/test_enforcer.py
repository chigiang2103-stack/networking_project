import json
from datetime import datetime, timedelta

import pytest

from fake_adapter import FakeClock
from ogk_core.screentime import ScreenTime
from service.adapter import SessionInfo
from service.commands import CommandHandler
from service.enforcer import Enforcer, IdleTracker
from service.policy_manager import PolicyManager

DEFAULT = {"quota": {"weekday_min": 90, "weekend_min": 120, "groups": {}},
           "schedule": ["0" * 12 + "1" * 30 + "0" * 6] * 7,
           "apps": {"block": [], "allow": [], "group_of": {}},
           "domains": {"block": [], "allow": [], "block_categories": [], "safesearch": False,
                       "block_doh": False}}


class SyncExec:
    """Runs hash jobs inline so tests stay deterministic."""
    def submit(self, fn):
        from concurrent.futures import Future
        f = Future()
        f.set_result(fn())
        return f


def make(tmp_path, adapter, store, clock, fc, notices, audit, events, policy=None):
    p = tmp_path / "d.json"
    body = {**DEFAULT, **(policy or {})}
    p.write_text(json.dumps(body))
    pm = PolicyManager(store, clock, str(p), notices, audit.add)
    st = ScreenTime()
    cmds = CommandHandler(store, st, events, now=clock.now)
    idle = IdleTracker(fc.monotonic)
    enf = Enforcer(adapter, pm, st, cmds, events, notices, store, clock, idle, monotonic=fc.monotonic, executor=SyncExec())
    return enf, st, cmds, idle


def run(enf, fc, n):
    for _ in range(n):
        fc.advance(1)
        enf.tick()


@pytest.fixture
def env(tmp_path, adapter, store, clock, fc, notices, audit, events):
    def build(policy=None):
        enf, st, cmds, idle = make(tmp_path, adapter, store, clock, fc, notices, audit, events, policy)
        return enf, st, cmds, idle
    return build


def types(store):
    return [e["type"] for e in store.pending_events(1000)]


def test_blocked_app_killed_with_event_and_notice(env, adapter, store, fc, notices):
    enf, *_ = env({"apps": {"block": [{"name": "game.exe"}], "allow": [], "group_of": {}}})
    adapter.add_proc(10, "Game.exe")
    run(enf, fc, 1)
    assert adapter.killed == [10]
    assert "blocked_app" in types(store)
    n = [x for x in notices.drain() if x["kind"] != "fallback"]
    assert n[0]["kind"] == "blocked_app" and not n[0]["can_appeal"] and "game.exe" in n[0]["title"]


def test_quota_grace_then_disconnect(env, adapter, store, fc):
    enf, *_ = env({"quota": {"weekday_min": 3, "weekend_min": 3, "groups": {}}})
    run(enf, fc, 181)
    assert enf.status_info["state"] == "grace" and adapter.disconnected == []
    run(enf, fc, 62)  # 60s grace + the 2-tick notice delay
    assert adapter.disconnected and "locked" in types(store)
    assert types(store).count("locked") == 1


def test_relocked_session_disconnected_again(env, adapter, fc):
    enf, *_ = env({"quota": {"weekday_min": 1, "weekend_min": 1, "groups": {}}})
    run(enf, fc, 130)
    assert len(adapter.disconnected) == 1 and adapter.session_list[0].locked
    run(enf, fc, 5)
    assert len(adapter.disconnected) == 1  # still locked: nothing to do
    adapter.session_list = [SessionInfo(1, "kid", False, False)]  # child logs back in
    run(enf, fc, 1)
    assert len(adapter.disconnected) == 2  # re-disconnected on the very next tick


def test_outside_schedule_disconnects_within_5_ticks(env, adapter, fc):
    enf, *_ = env({"schedule": ["0" * 48] * 7})
    run(enf, fc, 5)
    assert adapter.disconnected


def test_admin_session_never_touched(env, adapter, fc):
    enf, *_ = env({"schedule": ["0" * 48] * 7, "apps": {"block": [{"name": "game.exe"}], "allow": [],
                                                       "group_of": {}}})
    adapter.session_list = [SessionInfo(2, "parent", True, False)]
    adapter.add_proc(10, "game.exe", sid=2)
    run(enf, fc, 10)
    assert adapter.disconnected == [] and adapter.killed == []


def test_silent_tray_still_counts(env, fc):
    enf, st, _, idle = env()
    idle.report(1000)  # was idle...
    fc.advance(30)     # ...but tray went silent
    run(enf, fc, 20)
    assert st.used_today_sec >= 19


def test_idle_cannot_grow_faster_than_time(fc):
    idle = IdleTracker(fc.monotonic)
    idle.report(2)
    fc.advance(5)
    idle.report(1e9)  # forged: 5 seconds ago the user was active
    assert idle.get() == pytest.approx(7)


def test_fresh_idle_report_stops_counting(env, fc):
    enf, st, _, idle = env()
    for _ in range(10):
        idle.report(400)
        run(enf, fc, 1)
    assert st.used_today_sec == 0


def test_lock_now_and_unlock(env, adapter, fc):
    enf, _, cmds, _ = env()
    run(enf, fc, 1)
    assert adapter.disconnected == []
    assert cmds.handle({"cmd_id": 1, "type": "lock_now"})
    run(enf, fc, 3)
    assert adapter.disconnected
    cmds.handle({"cmd_id": 2, "type": "unlock"})
    adapter.disconnected.clear()
    run(enf, fc, 3)
    assert adapter.disconnected == []


def test_add_minutes_extends_and_logs(env, adapter, store, fc):
    enf, st, cmds, _ = env({"quota": {"weekday_min": 1, "weekend_min": 1, "groups": {}}})
    run(enf, fc, 59)
    cmds.handle({"cmd_id": 3, "type": "add_minutes", "minutes": 10})
    run(enf, fc, 120)
    assert adapter.disconnected == [] and enf.status_info["state"] == "ok"
    assert "override_granted" in types(store)
    assert not cmds.handle({"cmd_id": 3, "type": "add_minutes", "minutes": 10})


def test_paused_does_nothing(env, adapter, fc):
    enf, *_ = env({"schedule": ["0" * 48] * 7, "apps": {"block": [{"name": "game.exe"}], "allow": [],
                                                       "group_of": {}}})
    enf.paused = lambda: True
    adapter.add_proc(10, "game.exe")
    run(enf, fc, 10)
    assert adapter.killed == [] and adapter.disconnected == [] and enf.status_info["state"] == "paused"


def test_group_budget_exhausted_kills_group(env, adapter, store, fc, notices):
    enf, *_ = env({"quota": {"weekday_min": 90, "weekend_min": 90, "groups": {"game": 1}},
                   "apps": {"block": [], "allow": [{"name": "g.exe"}], "group_of": {}}})
    # group via sha: use a real file so the hash is computed
    import hashlib
    exe = store._adapter.data_dir() + "/g.exe"
    open(exe, "wb").write(b"abc")
    sha = hashlib.sha256(b"abc").hexdigest()
    enf.policy._default["apps"] = {"block": [], "allow": [], "group_of": {sha: "game"}}
    adapter.add_proc(20, "g.exe", exe=exe)
    run(enf, fc, 70)
    assert 20 in adapter.killed
    assert any(n["kind"] == "blocked_app" for n in notices.drain())


def use(enf, idle, fc, pid, sec, away=False):
    """Window `pid` is in front for `sec` seconds; the tray reports every 5 s. away: nobody touches the computer."""
    for i in range(sec):
        if i % 5 == 0:
            idle.report(i if away else 0, pid)
        run(enf, fc, 1)


def app_seconds(store):
    out = {}
    for e in store.pending_events(1000):
        if e["type"] == "app_stop":
            out[e["subject"]] = out.get(e["subject"], 0) + e["duration_sec"]
    return out


def test_app_time_counts_only_the_window_in_front_even_without_rules(env, adapter, store, fc):
    enf, _, _, idle = env()  # no app rule at all: the report must still name what was used
    adapter.add_proc(1, "svchost.exe")
    adapter.add_proc(2, "Paint.exe")
    adapter.add_proc(3, "chrome.exe")
    adapter.add_proc(4, "chrome.exe")  # helper process of the same browser: not a second app
    use(enf, idle, fc, 2, 60)
    use(enf, idle, fc, 3, 30)
    enf.flush_app_use()
    got = app_seconds(store)
    assert set(got) == {"paint.exe", "chrome.exe"}
    assert got["paint.exe"] == pytest.approx(60, abs=1) and got["chrome.exe"] == pytest.approx(30, abs=1)
    assert types(store).count("app_start") == 2


def test_app_time_stops_while_locked_or_idle(env, adapter, store, fc):
    enf, _, _, idle = env()
    adapter.add_proc(2, "game.exe")
    use(enf, idle, fc, 2, 60)
    adapter.session_list = [SessionInfo(1, "kid", False, True)]  # screen locked, the game keeps running
    use(enf, idle, fc, 2, 600)
    assert app_seconds(store)["game.exe"] == pytest.approx(60, abs=1)
    adapter.session_list = [SessionInfo(1, "kid", False, False)]
    use(enf, idle, fc, 2, 900, away=True)  # counts for 5 minutes like the daily quota does, then stops
    assert app_seconds(store)["game.exe"] == pytest.approx(60 + 300, abs=6)


def test_app_time_reaches_the_report_within_five_minutes(env, adapter, store, fc):
    enf, _, _, idle = env()
    adapter.add_proc(2, "game.exe")
    use(enf, idle, fc, 2, 302)
    assert app_seconds(store)["game.exe"] == pytest.approx(300, abs=2)


def test_app_time_ignores_shell_unknown_pid_and_silent_tray(env, adapter, store, fc):
    enf, _, _, idle = env()
    adapter.add_proc(1, "explorer.exe")
    adapter.add_proc(2, "game.exe")
    use(enf, idle, fc, 1, 20)
    use(enf, idle, fc, 999, 20)  # forged or already closed
    idle.report(0, 2)
    run(enf, fc, 100)  # the tray went silent after one report
    enf.flush_app_use()
    assert set(app_seconds(store)) == {"game.exe"} and app_seconds(store)["game.exe"] <= 16


def test_notice_precedes_disconnect_by_two_ticks(env, adapter, fc, notices):
    enf, _, cmds, _ = env()
    run(enf, fc, 1)
    notices.drain()
    cmds.handle({"cmd_id": 1, "type": "lock_now"})
    run(enf, fc, 1)
    assert [n["kind"] for n in notices.drain()] == ["locked"] and adapter.disconnected == []
    run(enf, fc, 1)
    assert adapter.disconnected == []
    run(enf, fc, 1)
    assert adapter.disconnected


def test_rule_arriving_later_kills_running_app_and_kill_is_retried(env, adapter, store, fc):
    enf, *_ = env()
    adapter.add_proc(10, "game.exe")
    run(enf, fc, 2)
    assert adapter.killed == []
    enf.policy._default = {**enf.policy._default,
                           "apps": {"block": [{"name": "game.exe"}], "allow": [], "group_of": {}}}
    enf.policy._body = {**enf.policy._default, "version": 5, "issued_at": "2026-11-11T03:00:00Z",
                        "author": "x"}
    run(enf, fc, 1)
    assert adapter.killed == [10]
    # kill that does not take effect: process stays -> tried again
    adapter.add_proc(11, "game.exe")
    adapter.kill_tree = lambda pid: adapter.killed.append(pid)  # fails to remove it
    run(enf, fc, 3)
    assert adapter.killed.count(11) >= 2
    assert types(store).count("blocked_app") == 2


def test_no_hashing_without_sha_rules(env, adapter, fc, monkeypatch):
    import ogk_core.app_rules as ar
    calls = []
    monkeypatch.setattr(ar, "sha256_file", lambda p: calls.append(p) or "x")
    enf, *_ = env()
    open(adapter.data_dir() + "/a.exe", "wb").write(b"1")
    adapter.add_proc(1, "a.exe", exe=adapter.data_dir() + "/a.exe")
    run(enf, fc, 3)
    assert calls == []


def test_schedule_warning_repeats_after_other_lock(env, adapter, fc, notices):
    enf, st, cmds, _ = env({"schedule": ["0" * 48] * 7})
    run(enf, fc, 1)
    # not "grace": that kind opens a 60 second countdown, and this lock comes after about 5 seconds
    assert [n["kind"] for n in notices.drain() if n["kind"] in ("grace", "schedule")] == ["schedule"]
    enf.policy._default["schedule"] = ["1" * 48] * 7  # now allowed again
    run(enf, fc, 1)
    enf.policy._default["schedule"] = ["0" * 48] * 7
    run(enf, fc, 1)
    assert [n["kind"] for n in notices.drain() if n["kind"] in ("grace", "schedule")] == ["schedule"]


def test_sha_rule_arriving_later_catches_renamed_running_exe(env, adapter, store, fc, notices):
    import hashlib
    exe = adapter.data_dir() + "/game.exe"
    open(exe, "wb").write(b"forbidden-bytes")
    sha = hashlib.sha256(b"forbidden-bytes").hexdigest()
    enf, *_ = env()  # no sha256 rules yet
    adapter.add_proc(30, "notepad.exe", exe=exe)
    run(enf, fc, 2)
    assert adapter.killed == []
    enf.policy._body = {**enf.policy._default, "version": 6, "issued_at": "2026-11-11T03:00:00Z",
                        "author": "x", "apps": {"block": [{"name": "other.exe", "sha256": sha}],
                                                "allow": [], "group_of": {}}}
    run(enf, fc, 3)
    assert 30 in adapter.killed and "blocked_app" in types(store)
    assert any(n["kind"] == "blocked_app" for n in notices.drain())


def test_take_break_locks_then_reopens_by_itself(tmp_path, adapter, store, clock, fc, notices, audit, events):
    enf, _, cmds, _ = make(tmp_path, adapter, store, clock, fc, notices, audit, events)
    run(enf, fc, 1)
    assert cmds.handle({"cmd_id": 7, "type": "take_break", "minutes": 1})
    run(enf, fc, 3)
    assert adapter.disconnected and any("nghỉ" in n["message"] for n in notices.drain())
    assert CommandHandler(store, enf.st, events, now=clock.now).break_until == cmds.break_until  # survives restart
    adapter.disconnected.clear()
    run(enf, fc, 61)
    assert enf.status_info["state"] != "locked"
    adapter.disconnected.clear()
    run(enf, fc, 3)
    assert adapter.disconnected == []


def test_lift_limit_tells_the_child_once(env, fc, notices):
    enf, st, cmds, _ = env({"quota": {"weekday_min": 1, "weekend_min": 1, "groups": {}}})
    cmds.handle({"cmd_id": 8, "type": "lift_limit"})
    run(enf, fc, 120)
    titles = [n["title"] for n in notices.drain()]
    assert titles.count("Hôm nay không giới hạn giờ") == 1 and enf.status_info["remaining_sec"] is None
    assert enf.status_info["state"] == "ok"


def test_limited_web_group_counts_and_blocks(env, fc):
    enf, st, _, _ = env({"quota": {"weekday_min": 90, "weekend_min": 90, "groups": {"social": 1}}})
    enf.web_groups = lambda: {"social"}
    run(enf, fc, 61)
    assert enf.blocked_groups == {"social"}


def test_group_window_closes_grouped_app_and_its_web_group(env, adapter, fc, notices):
    # fake clock is 10:00 on a Wednesday in Vietnam: the game window (weekend evenings) is closed
    enf, *_ = env({"quota": {"weekday_min": 90, "weekend_min": 90, "groups": {},
                             "windows": {"game": {"days": "0000011", "start": "19:00", "end": "20:00"}}},
                   "apps": {"block": [], "allow": [], "group_of": {"puzzle.exe": "game"}}})
    adapter.add_proc(30, "puzzle.exe")
    run(enf, fc, 2)
    assert 30 in adapter.killed and "game" in enf.blocked_groups
    assert any("ngoài giờ" in n["title"] and "19:00" in n["message"] for n in notices.drain())


def test_blocked_game_renamed_to_explorer_is_killed(env, adapter, fc, tmp_path):
    import hashlib
    game = tmp_path / "explorer.exe"
    game.write_bytes(b"game")
    sha = hashlib.sha256(b"game").hexdigest()
    enf, *_ = env({"apps": {"block": [{"name": "game.exe", "sha256": sha}], "allow": [], "group_of": {}}})
    adapter.add_proc(10, "explorer.exe", exe=str(game))
    run(enf, fc, 2)
    assert 10 in adapter.killed


def test_heartbeat_says_when_control_is_paused(env, adapter):
    enf, *_ = env()
    assert enf.heartbeat_state() == "active"
    enf.paused = lambda: True
    assert enf.heartbeat_state() == "paused"


def eye(notices):
    return [n for n in notices.drain() if n["kind"] == "eye_break"]


def test_eye_break_every_20_minutes_without_recording_anything(env, store, fc, notices):
    enf, *_ = env()  # no eye_break in the policy, like every policy stored before the field existed: on
    run(enf, fc, 1200)  # the first tick only starts the clock, so this is one second short of 20 minutes
    assert eye(notices) == []
    run(enf, fc, 1)
    (n,) = eye(notices)
    assert n["title"] == "Cho mắt nghỉ một chút"
    assert all(s in n["message"] for s in ("20 phút", "6 mét", "20 giây"))
    run(enf, fc, 1200)
    assert len(eye(notices)) == 1
    assert types(store) == []


def test_eye_break_counts_through_pauses_shorter_than_the_idle_limit(env, fc, notices):
    enf, _, _, idle = env()
    for _ in range(5):  # a video: the mouse moves only once every 290 s
        use(enf, idle, fc, None, 290, away=True)
    assert len(eye(notices)) == 1


@pytest.mark.parametrize("stop", ["locked", "idle", "paused", "asleep"])
def test_eye_break_starts_from_zero_after_a_real_break(env, adapter, fc, notices, stop):
    enf, _, _, idle = env()
    run(enf, fc, 1200)
    if stop == "locked":
        adapter.session_list = [SessionInfo(1, "kid", False, True)]
    elif stop == "idle":
        idle.report(300)
    elif stop == "paused":
        enf.paused = lambda: True
    else:
        fc.advance(3600)  # no tick at all while the computer sleeps
    run(enf, fc, 1)
    adapter.session_list = [SessionInfo(1, "kid", False, False)]
    idle.report(0)
    enf.paused = lambda: False
    run(enf, fc, 1199)
    assert eye(notices) == []
    run(enf, fc, 1)
    assert len(eye(notices)) == 1


def test_eye_break_off_counts_nothing(env, fc, notices):
    quota = {"weekday_min": 90, "weekend_min": 90, "groups": {}}
    enf, *_ = env({"quota": {**quota, "eye_break": False}})
    run(enf, fc, 1300)
    assert eye(notices) == []
    enf.policy._default["quota"] = {**quota, "eye_break": True}  # switched on: a full 20 minutes from here
    run(enf, fc, 1199)
    assert eye(notices) == []
    run(enf, fc, 1)
    assert len(eye(notices)) == 1


@pytest.mark.parametrize("why", ["grace", "schedule", "lock_now", "take_break"])
def test_no_eye_break_when_the_computer_is_about_to_lock(env, fc, notices, why):
    enf, _, cmds, _ = env({"quota": {"weekday_min": 20 if why == "grace" else 90, "weekend_min": 90, "groups": {}}})
    run(enf, fc, 1200)  # the reminder is due with the next tick
    if why == "schedule":
        enf.policy._default["schedule"] = ["0" * 48] * 7
    elif why != "grace":
        cmds.handle({"cmd_id": 1, "type": why, "minutes": 15})
    run(enf, fc, 70)
    assert eye(notices) == []


def test_child_hears_once_about_each_add_minutes_command(env, fc, notices):
    def told():
        return [n["message"] for n in notices.drain() if (n["kind"], n["title"]) == ("info", "Em được thêm giờ")]
    enf, _, cmds, _ = env()
    cmds.handle({"cmd_id": 3, "type": "add_minutes", "minutes": 10})
    cmds.handle({"cmd_id": 4, "type": "add_minutes", "minutes": 5})
    run(enf, fc, 3)
    assert told() == ["Bố/Mẹ vừa cho em thêm 10 phút dùng máy hôm nay.",
                      "Bố/Mẹ vừa cho em thêm 5 phút dùng máy hôm nay."]
    cmds.handle({"cmd_id": 3, "type": "add_minutes", "minutes": 10})  # the server sends it again
    run(enf, fc, 1)
    enf, _, cmds, _ = env()  # the service restarts on the same data
    cmds.handle({"cmd_id": 4, "type": "add_minutes", "minutes": 5})
    run(enf, fc, 1)
    assert told() == []
