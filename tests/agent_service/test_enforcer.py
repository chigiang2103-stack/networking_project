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


def make(tmp_path, adapter, store, clock, fc, notices, audit, events, policy=None):
    p = tmp_path / "d.json"
    body = {**DEFAULT, **(policy or {})}
    p.write_text(json.dumps(body))
    pm = PolicyManager(store, clock, str(p), notices, audit.add)
    st = ScreenTime()
    cmds = CommandHandler(store, st, events)
    idle = IdleTracker(fc.monotonic)
    enf = Enforcer(adapter, pm, st, cmds, events, notices, store, clock, idle, monotonic=fc.monotonic)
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
    assert n[0]["kind"] == "blocked_app" and n[0]["can_appeal"] and "game.exe" in n[0]["title"]


def test_quota_grace_then_disconnect(env, adapter, store, fc):
    enf, *_ = env({"quota": {"weekday_min": 3, "weekend_min": 3, "groups": {}}})
    run(enf, fc, 181)
    assert enf.status_info["state"] == "grace" and adapter.disconnected == []
    run(enf, fc, 60)
    assert adapter.disconnected and "locked" in types(store)
    assert types(store).count("locked") == 1


def test_relocked_session_disconnected_again(env, adapter, fc):
    enf, *_ = env({"quota": {"weekday_min": 1, "weekend_min": 1, "groups": {}}})
    run(enf, fc, 130)
    n = len(adapter.disconnected)
    assert n >= 1
    run(enf, fc, 2)
    assert len(adapter.disconnected) > n  # session fake stays unlocked -> disconnected each tick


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
    run(enf, fc, 1)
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
    assert 20 in adapter.killed and "app_start" in types(store)
    assert any(n["kind"] == "blocked_app" for n in notices.drain())


def test_app_start_stop_only_for_relevant(env, adapter, store, fc):
    enf, *_ = env({"apps": {"block": [], "allow": [{"name": "calc.exe"}], "group_of": {}}})
    adapter.add_proc(1, "svchost.exe")
    adapter.add_proc(2, "calc.exe")
    run(enf, fc, 2)
    adapter.procs[1] = []
    run(enf, fc, 1)
    evs = store.pending_events(100)
    assert [(e["type"], e["subject"]) for e in evs] == [("app_start", "calc.exe"), ("app_stop", "calc.exe")]
    assert evs[1]["duration_sec"] >= 1
