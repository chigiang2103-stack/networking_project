import uuid
from datetime import date, datetime, timedelta

from app import models as m
from app.clock import utcnow
from app.jobs import retention


def _fill(db, device, ts=None):
    ts = ts or utcnow()
    db.add(m.Event(idem_key=str(uuid.uuid4()), ts=ts, device_id=device["device_id"],
                   child_id=device["child_id"], type="app_start", subject="a.exe"))
    db.add(m.KidRequest(child_id=device["child_id"], device_id=device["device_id"],
                        type="more_time", subject="x", minutes=10, created_at=ts))
    db.add(m.Task(child_id=device["child_id"], title="x", kind="other", minutes=10, created_at=ts))
    db.add(m.DailyUsage(device_id=device["device_id"], day=ts.date(),
                        child_id=device["child_id"], used_sec=5))
    db.commit()


def _second_child(parent_client):
    cid = parent_client.post("/api/children", json={"nickname": "Bo", "birth_year": 2015}).json()["id"]
    code = parent_client.post(f"/api/children/{cid}/enroll-codes",
                              json={"guardian_confirmed": True}).json()["code"]
    j = parent_client.post("/api/enroll", json={"code": code, "fp_hash": "b" * 64,
                                                "device_name": "PC-Bo"}).json()
    return {"device_id": j["device_id"], "child_id": cid}


def test_wipe_deletes_only_that_child(parent_client, device, db):
    other = _second_child(parent_client)
    _fill(db, device)
    _fill(db, other)
    r = parent_client.delete(f"/api/children/{device['child_id']}/data")
    assert r.status_code == 200
    assert r.json() == {"deleted": {"events": 1, "requests": 1, "tasks": 1, "daily_usage": 1}}
    db.expire_all()
    for model in (m.Event, m.KidRequest, m.Task, m.DailyUsage):
        assert db.query(model).filter_by(child_id=device["child_id"]).count() == 0
        assert db.query(model).filter_by(child_id=other["child_id"]).count() == 1


def test_wipe_creates_wipe_local_and_single_audit_row(parent_client, device, db):
    _fill(db, device)
    parent_client.delete(f"/api/children/{device['child_id']}/data")
    db.expire_all()
    assert [c.type for c in db.query(m.Command).filter_by(device_id=device["device_id"])] == ["wipe_local"]
    rows = db.query(m.AuditLog).filter_by(action="child.data_wipe").all()
    assert len(rows) == 1 and '"events": 1' in rows[0].new_json


def test_wipe_other_parent_404(other_parent_client, device):
    assert other_parent_client.delete(f"/api/children/{device['child_id']}/data").status_code == 404


def test_wipe_local_delivered_via_heartbeat_when_ws_offline(client, parent_client, device):
    parent_client.delete(f"/api/children/{device['child_id']}/data")
    hb = {"policy_version": 1, "day": "2026-11-11", "used_today_sec": 0, "state": "active",
          "wall_time": utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), "queue_len": 0}
    cmds = client.post("/api/device/heartbeat", json=hb, headers=device["headers"]).json()["commands"]
    assert [c["type"] for c in cmds] == ["wipe_local"]


def test_purge_removes_91_day_old_keeps_89_day_old(parent_client, device, db):
    now = utcnow()
    for age in (91, 89):
        ts = now - timedelta(days=age)
        _fill(db, device, ts)
        db.add(m.Command(device_id=device["device_id"], type="lock_now", created_at=ts))
        db.add(m.AuditLog(ts=ts, actor="system", action=f"old{age}", child_id=device["child_id"]))
    db.commit()
    out = retention.purge(db, now)
    assert out == {"event": 1, "kid_request": 1, "task": 1, "command": 1, "audit_log": 1, "daily_usage": 1,
                   "session": 0}
    db.expire_all()
    assert db.query(m.Event).count() == 1 and db.query(m.KidRequest).count() == 1 and db.query(m.Task).count() == 1
    assert db.query(m.Command).count() == 1 and db.query(m.DailyUsage).count() == 1
    assert db.query(m.AuditLog).filter_by(action="old91").count() == 0
    assert db.query(m.AuditLog).filter_by(action="old89").count() == 1


def test_purge_removes_expired_sessions_and_keeps_live_ones(parent_client, db):
    now = utcnow()
    db.add(m.Session(id_hash="old", parent_id=parent_client.parent_id, csrf_token="x",
                     expires_at=now - timedelta(seconds=1)))
    db.commit()
    retention.purge(db, now)
    db.expire_all()
    assert db.get(m.Session, "old") is None
    assert parent_client.get("/api/auth/me").status_code == 200
