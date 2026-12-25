import json
import threading

import pytest

from service.config import load_config
from service.store import Store


def test_config_missing_key_names_key(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"server_url": "https://x", "ca_file": "a", "data_dir": "d", "assets_dir": "s"}))
    with pytest.raises(ValueError, match="spki_sha256"):
        load_config(str(p))


def test_config_ok_defaults(tmp_path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"server_url": "https://x", "spki_sha256": "ab", "ca_file": "a",
                             "data_dir": "d", "assets_dir": "s", "extra": 1}))
    c = load_config(str(p))
    assert (c.dns_port, c.local_port) == (53, 47600)


def test_store_policy_roundtrip(store):
    assert store.load_policy() is None
    store.save_policy(3, {"version": 3}, "sig", "2026-11-11T00:00:00Z")
    assert store.load_policy() == (3, {"version": 3}, "sig", "2026-11-11T00:00:00Z")


def test_store_usage_roundtrip(store):
    st = {"day": "2026-11-11", "used_sec": 12.5, "bonus_sec": 60.0, "grace_sec": 3.0,
          "warned": [10, 5], "group_used": {"game": 7.0}, "limit_sec": 100}
    store.save_screentime(st)
    got = store.load_screentime("2026-11-11")
    assert got["used_sec"] == 12.5 and got["warned"] == [5, 10] or sorted(got["warned"]) == [5, 10]
    assert got["group_used"] == {"game": 7.0} and got["bonus_sec"] == 60.0
    assert store.load_screentime("2026-11-12") is None


def test_store_event_queue_order_and_sent(store):
    for i in range(3):
        store.enqueue_event({"idem_key": f"k{i}", "n": i})
    store.enqueue_event({"idem_key": "k0", "n": 99})  # duplicate ignored
    assert [e["n"] for e in store.pending_events(2)] == [0, 1]
    store.mark_sent(["k0", "k1"])
    assert [e["idem_key"] for e in store.pending_events()] == ["k2"]
    assert store.queue_len() == 1


def test_store_secrets_go_through_protect(store, adapter):
    store.set_secret("refresh_token", "tok")
    assert store.get_secret("refresh_token") == "tok"
    raw = store._all("SELECT v FROM secrets")[0][0]
    assert b"tok" not in bytes(raw) and bytes(raw) == adapter.protect(b"tok")
    assert store.get_secret("nope") is None


def test_wipe_local_only_usage_and_queue(store):
    store.save_screentime({"day": "d", "used_sec": 1, "bonus_sec": 0, "grace_sec": 0, "warned": [],
                           "group_used": {}})
    store.enqueue_event({"idem_key": "a"})
    store.save_policy(1, {}, "s", "t")
    store.set_secret("device_id", "7")
    store.mark_cmd(5)
    store.wipe_local()
    assert store.load_screentime("d") is None and store.queue_len() == 0
    assert store.load_policy() is not None and store.get_secret("device_id") == "7" and store.cmd_seen(5)


def test_store_threads(store):
    def w(i):
        for j in range(20):
            store.enqueue_event({"idem_key": f"{i}-{j}"})
    ts = [threading.Thread(target=w, args=(i,)) for i in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert store.queue_len() == 80


def test_lift_limit_survives_a_restart(store):
    from datetime import date
    from ogk_core.screentime import ScreenTime
    day = date(2026, 11, 11)
    st = ScreenTime({"day": day.isoformat()})
    st.lift_limit(day)
    store.save_screentime(st.to_state())
    again = ScreenTime(store.load_screentime(day.isoformat()))
    r = again.tick(9999, day=day, unlocked=True, idle_sec=0, groups_running=set(),
                   quota={"weekday_min": 1, "weekend_min": 1, "groups": {}}, is_weekend=False)
    assert (r.state, r.remaining_sec) == ("ok", None)


def test_lift_limit_is_not_carried_to_the_next_day(store):
    from datetime import date
    from ogk_core.screentime import ScreenTime
    st = ScreenTime({"day": "2026-11-11"})
    st.lift_limit(date(2026, 11, 11))
    store.save_screentime(st.to_state())
    st.day = "2026-11-12"
    store.save_screentime(st.to_state())
    assert store.load_screentime("2026-11-12")["no_limit_day"] is None


def test_lift_limit_just_before_rollover_is_kept_for_the_new_day(store):
    from datetime import date
    from ogk_core.screentime import ScreenTime
    st = ScreenTime({"day": "2026-11-11"})
    st.lift_limit(date(2026, 11, 12))  # trusted clock is already on the 12th, no tick yet
    store.save_screentime(st.to_state())
    assert store.load_screentime("2026-11-12")["no_limit_day"] == "2026-11-12"


def test_granted_time_is_on_disk_before_the_command_counts_as_done(store, events):
    from ogk_core.screentime import ScreenTime
    from service.commands import CommandHandler
    st = ScreenTime({"day": "2026-11-11"})
    CommandHandler(store, st, events).handle({"cmd_id": 1, "type": "add_minutes", "minutes": 5})
    assert store.load_screentime("2026-11-11")["bonus_sec"] == 300  # a crash now must not lose it


def test_time_from_other_computers_survives_a_restart(store):
    from datetime import date
    from ogk_core.screentime import ScreenTime
    day, quota = date(2026, 11, 11), {"weekday_min": 3, "weekend_min": 3, "groups": {"game": 1}}
    tick = dict(day=day, unlocked=True, idle_sec=0, groups_running=set(), quota=quota, is_weekend=False)
    st = ScreenTime()
    st.tick(1, **tick)
    st.set_elsewhere(day, used_sec=170, groups_sec={"game": 60}, bonus_min=1)
    store.save_screentime(st.to_state())
    again = ScreenTime(store.load_screentime(day.isoformat())).tick(1, **tick)
    assert again.remaining_sec == 180 + 60 - 170 - 2 and again.blocked_groups == {"game"}
