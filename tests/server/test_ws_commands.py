import time
from datetime import timedelta

import pytest
from starlette.websockets import WebSocketDisconnect

from app import models as m
from app.clock import utcnow
from app.services import commands


def _open(client, device):
    ws = client.websocket_connect("/ws/device")
    s = ws.__enter__()
    s.send_json({"token": device["access"]})
    return ws, s


def _wait(db, pred, timeout=2.0):
    end = time.time() + timeout
    while time.time() < end:
        db.expire_all()
        if pred():
            return True
        time.sleep(0.05)
    return False


def _cmd(pc, device, **body):
    return pc.post(f"/api/devices/{device['device_id']}/commands", json=body)


def test_ws_bad_token_closed_4401(client):
    with pytest.raises(WebSocketDisconnect) as e:
        with client.websocket_connect("/ws/device") as ws:
            ws.send_json({"token": "garbage"})
            ws.receive_json()
    assert e.value.code == 4401


def test_lock_now_arrives_over_ws_and_ack_sets_acked_at(client, parent_client, device, db):
    ws, s = _open(client, device)
    try:
        r = _cmd(parent_client, device, type="lock_now")
        assert r.status_code == 200 and r.json()["delivered"] is True
        msg = s.receive_json()
        assert msg["type"] == "lock_now" and msg["cmd_id"] == r.json()["id"]
        s.send_json({"ack": msg["cmd_id"]})
        assert _wait(db, lambda: db.get(m.Command, msg["cmd_id"]).acked_at is not None)
        assert db.get(m.Command, msg["cmd_id"]).delivered_at is not None
    finally:
        ws.__exit__(None, None, None)


def test_command_without_ws_is_not_delivered(parent_client, device, db):
    r = _cmd(parent_client, device, type="add_minutes", minutes=15)
    assert r.status_code == 200 and r.json()["delivered"] is False
    assert [c.id for c in commands.pending(db, device["device_id"], utcnow())] == [r.json()["id"]]
    assert db.query(m.AuditLog).filter_by(action="command.add_minutes").count() == 1


def test_policy_put_pushes_policy_changed(client, parent_client, device):
    import json
    ws, s = _open(client, device)
    try:
        body = json.load(open("data/default_policy.json"))
        r = parent_client.put(f"/api/children/{device['child_id']}/policy", json={**body, "base_version": 1})
        assert r.status_code == 200
        assert s.receive_json() == {"type": "policy_changed", "version": 2}
    finally:
        ws.__exit__(None, None, None)


def test_delete_device_closes_open_ws(client, parent_client, device):
    ws, s = _open(client, device)
    try:
        assert _cmd(parent_client, device, type="unlock").json()["delivered"] is True
        s.receive_json()
        assert parent_client.delete(f"/api/devices/{device['device_id']}").status_code == 204
        with pytest.raises(WebSocketDisconnect) as e:
            s.receive_json()
        assert e.value.code == 4401
    finally:
        ws.__exit__(None, None, None)


def test_revoked_device_token_rejected_on_ws(client, parent_client, device):
    parent_client.delete(f"/api/devices/{device['device_id']}")
    with pytest.raises(WebSocketDisconnect) as e:
        with client.websocket_connect("/ws/device") as ws:
            ws.send_json({"token": device["access"]})
            ws.receive_json()
    assert e.value.code == 4401


def test_add_minutes_without_minutes_422(parent_client, device):
    assert _cmd(parent_client, device, type="add_minutes").status_code == 422
    assert _cmd(parent_client, device, type="add_minutes", minutes=241).status_code == 422
    assert _cmd(parent_client, device, type="wipe_local").status_code == 422


def test_command_other_parent_404(other_parent_client, device):
    assert _cmd(other_parent_client, device, type="lock_now").status_code == 404


def test_take_break_needs_minutes_and_lift_limit_does_not(parent_client, device):
    url = f"/api/devices/{device['device_id']}/commands"
    assert parent_client.post(url, json={"type": "take_break"}).status_code == 422
    assert parent_client.post(url, json={"type": "take_break", "minutes": 15}).status_code == 200
    assert parent_client.post(url, json={"type": "lift_limit"}).status_code == 200


def _hb_cmds(client, device):
    hb = {"policy_version": 1, "day": "2026-11-11", "used_today_sec": 0, "state": "active",
          "wall_time": "2026-11-11T08:00:00Z", "queue_len": 0}
    r = client.post("/api/device/heartbeat", json=hb, headers=device["headers"])
    return [c["type"] for c in r.json()["commands"]]


def _aged(db, device, age, *types):
    for t in types:
        db.add(m.Command(device_id=device["device_id"], type=t, created_at=utcnow() - age,
                         minutes=15 if t in ("add_minutes", "take_break") else None))
    db.commit()


def test_commands_about_today_are_not_delivered_on_a_later_day(client, device, db):
    _aged(db, device, timedelta(days=1), "add_minutes", "lift_limit")
    assert _hb_cmds(client, device) == []


def test_break_that_is_already_over_is_not_delivered(client, device, db):
    _aged(db, device, timedelta(minutes=16), "take_break")
    assert _hb_cmds(client, device) == []


def test_lock_unlock_and_wipe_wait_for_the_machine_however_long(client, device, db):
    _aged(db, device, timedelta(days=3), "lock_now", "unlock", "wipe_local")
    assert _hb_cmds(client, device) == ["lock_now", "unlock", "wipe_local"]


def test_fresh_commands_are_delivered(client, device, db):
    _aged(db, device, timedelta(seconds=1), "add_minutes", "lift_limit", "take_break")
    assert _hb_cmds(client, device) == ["add_minutes", "lift_limit", "take_break"]
