import time
from datetime import datetime

from app import models as m
from ogk_core.domain_rules import decide
from ogk_core.policy import accept  # noqa: F401
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
from harness import wait_for  # noqa: E402


def _device(server, parent):
    return parent.devices()[0]


def test_pairing_heartbeat_and_signed_policy_v1(server, parent, make_agent):
    ag = make_agent(sync_interval=0.2, ws=False)
    # enroll() already stored the verified v1 policy and the server's public key
    assert ag.store.get_secret("policy_pubkey") and ag.store.get_secret("device_id")
    assert ag.pm.version == 1 and ag.pm.fallback is False
    assert wait_for(lambda: _device(server, parent)["applied_version"] == 1 and _device(server, parent)["last_seen"])
    with server.db() as db:
        dev = db.query(m.Device).one()
        assert dev.applied_version == 1 and dev.last_seen is not None


def test_policy_change_reaches_agent_within_5s_via_ws(server, parent, make_agent):
    parent.put_policy(block_categories=[])  # v2: open schedule, social sites allowed
    ag = make_agent(sync_interval=60)  # heartbeat cannot help: only the WS push can be this fast
    assert wait_for(lambda: ag.wsc.connected, 5) and ag.pm.version == 2
    assert decide("tiktok.com", ag.pm.effective(), ag.categories).action != "block"
    t0 = time.monotonic()
    parent.put_policy(block_categories=["social"])
    assert wait_for(lambda: decide("tiktok.com", ag.pm.effective(), ag.categories).action == "block", 5)
    latency = time.monotonic() - t0
    assert ag.pm.version == 3 and latency < 5, latency


def test_lock_now_over_ws_disconnects_kid_session_and_is_acked(server, parent, make_agent):
    parent.put_policy()
    ag = make_agent(sync_interval=60)
    assert wait_for(lambda: ag.wsc.connected, 5)
    dev = _device(server, parent)["id"]
    r = parent.command(dev, "lock_now")
    assert r["delivered"] is True
    assert wait_for(lambda: 1 in ag.adapter.disconnected, 5)
    assert ag.handled == [r["id"]]

    def acked():
        with server.db() as db:
            return db.get(m.Command, r["id"]).acked_at is not None
    assert wait_for(acked, 5)


def test_lock_now_without_ws_arrives_by_heartbeat_once_and_is_acked_by_next_heartbeat(server, parent, make_agent):
    parent.put_policy()
    ag = make_agent(ws=False, sync_interval=60)
    ag.call(ag.sync.run_once())  # settled; nothing pending
    dev = _device(server, parent)["id"]
    r = parent.command(dev, "lock_now")
    assert r["delivered"] is False  # no WS
    ag.call(ag.sync.run_once())
    assert wait_for(lambda: 1 in ag.adapter.disconnected, 5)
    assert ag.handled == [r["id"]]
    ag.call(ag.sync.run_once())  # carries acks=[id]
    ag.call(ag.sync.run_once())  # server no longer resends
    assert ag.handled == [r["id"]] and ag.cmds.pending_acks == []
    with server.db() as db:
        assert db.get(m.Command, r["id"]).acked_at is not None


def test_offline_keeps_counting_queues_events_then_syncs_without_duplicates(server, parent, make_agent):
    parent.put_policy()
    ag = make_agent(ws=False, sync_interval=60)
    ag.call(ag.sync.run_once())
    ag.offline = True
    before = ag.st.used_today_sec
    for i in range(3):
        ag.events.record("app_start", f"game{i}.exe")
    ag.call(ag.sync.run_once())
    assert ag.sync.online is False
    assert wait_for(lambda: ag.st.used_today_sec > before, 5)  # clock keeps running offline
    assert ag.store.queue_len() >= 3

    def n_events():
        with server.db() as db:
            return db.query(m.Event).filter(m.Event.type == "app_start").count()
    assert n_events() == 0
    ag.offline = False
    ag.call(ag.sync.run_once())
    assert ag.sync.online is True and n_events() == 3 and ag.store.queue_len() == 0

    # replay the same batch (response lost): server must dedup
    evs = [{"idem_key": e.idem_key, "ts": e.ts.strftime("%Y-%m-%dT%H:%M:%SZ"), "type": e.type,
            "subject": e.subject, "duration_sec": e.duration_sec, "policy_id": None}
           for e in _all_events(server)]
    res = ag.call(ag.api.post_events(evs))
    assert res["duplicates"] == len(evs) and res["accepted"] == 0
    assert n_events() == 3


def _all_events(server):
    with server.db() as db:
        return db.query(m.Event).filter(m.Event.type == "app_start").all()
