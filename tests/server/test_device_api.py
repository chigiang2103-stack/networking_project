import uuid
from datetime import datetime, timedelta

from app import models as m
from app.clock import utcnow

PW = "mat-khau-demo-1"


def _hb(day="2026-11-11", used=600, version=1, wall=None, state="active"):
    wall = wall or utcnow()
    return {"policy_version": version, "day": day, "used_today_sec": used, "state": state,
            "wall_time": wall.strftime("%Y-%m-%dT%H:%M:%SZ"), "queue_len": 0}


def _ev(**kw):
    e = {"idem_key": str(uuid.uuid4()), "ts": "2026-11-11T08:00:00Z", "type": "app_start",
         "subject": "notepad.exe"}
    e.update(kw)
    return e


def _post(client, device, path, body):
    return client.post(f"/api/device/{path}", json=body, headers=device["headers"])


def test_heartbeat_returns_latest_version_and_server_time(client, parent_client, device):
    pol = parent_client.get(f"/api/children/{device['child_id']}/policy").json()
    body = {k: pol["body"][k] for k in ("quota", "schedule", "apps", "domains")}
    assert parent_client.put(f"/api/children/{device['child_id']}/policy",
                             json={**body, "base_version": 1}).status_code == 200
    r = _post(client, device, "heartbeat", _hb())
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["latest_version"] == 2 and j["server_time"].endswith("Z")
    assert j["commands"] == [] and j["replies"] == []


def test_heartbeat_upserts_daily_usage(client, device, db):
    _post(client, device, "heartbeat", _hb(used=600))
    _post(client, device, "heartbeat", _hb(used=900))
    db.expire_all()
    rows = db.query(m.DailyUsage).filter_by(device_id=device["device_id"]).all()
    assert len(rows) == 1 and rows[0].used_sec == 900


def test_heartbeat_records_clock_skew(client, device, db):
    _post(client, device, "heartbeat", _hb(wall=utcnow() - timedelta(hours=3)))
    db.expire_all()
    skew = db.get(m.Device, device["device_id"]).clock_skew_sec
    assert abs(skew + 10800) <= 5


def test_heartbeat_delivers_pending_commands_once_marked_delivered(client, parent_client, device, db):
    parent_client.post(f"/api/devices/{device['device_id']}/commands", json={"type": "lock_now"})
    j = _post(client, device, "heartbeat", _hb()).json()
    assert [c["type"] for c in j["commands"]] == ["lock_now"]
    db.expire_all()
    assert db.query(m.Command).one().delivered_at is not None
    assert db.query(m.Command).one().acked_at is None


def test_events_resend_same_batch_counts_duplicates(client, device):
    body = {"events": [_ev() for _ in range(3)]}
    assert _post(client, device, "events", body).json() == {"accepted": 3, "duplicates": 0}
    assert _post(client, device, "events", body).json() == {"accepted": 0, "duplicates": 3}


def test_events_mixed_new_and_duplicate(client, device):
    old = [_ev(), _ev()]
    _post(client, device, "events", {"events": old})
    r = _post(client, device, "events", {"events": old + [_ev()]})
    assert r.json() == {"accepted": 1, "duplicates": 2}


def test_event_z_timestamp_stored_as_naive_utc(client, device, db):
    e = _ev(ts="2026-11-11T08:00:00Z")
    assert _post(client, device, "events", {"events": [e]}).status_code == 200
    e2 = _ev(ts="2026-11-11T15:00:00+07:00")
    _post(client, device, "events", {"events": [e2]})
    db.expire_all()
    got = {r.idem_key: r.ts for r in db.query(m.Event)}
    assert got[e["idem_key"]] == datetime(2026, 11, 11, 8, 0, 0)
    assert got[e["idem_key"]].tzinfo is None
    assert got[e2["idem_key"]] == datetime(2026, 11, 11, 8, 0, 0)


def test_events_take_device_and_child_from_token(client, device, db):
    r = _post(client, device, "events", {"events": [_ev(device_id=999)]})
    assert r.status_code == 422  # body cannot carry ids
    _post(client, device, "events", {"events": [_ev()]})
    ev = db.query(m.Event).one()
    assert (ev.device_id, ev.child_id) == (device["device_id"], device["child_id"])


def test_events_over_100_422(client, device):
    assert _post(client, device, "events", {"events": [_ev() for _ in range(101)]}).status_code == 422


def test_event_subject_full_url_422(client, device):
    assert _post(client, device, "events", {"events": [_ev(subject="https://a.vn/x")]}).status_code == 422


def test_event_type_not_in_enum_422(client, device):
    assert _post(client, device, "events", {"events": [_ev(type="keystroke")]}).status_code == 422


def test_get_policy_returns_signed_policy(client, device):
    j = client.get("/api/device/policy", headers=device["headers"]).json()
    assert j["version"] == 1 and j["signature"] and j["body"]["child_id"] == device["child_id"]


def test_device_endpoints_need_token(client):
    assert client.get("/api/device/policy").status_code == 401


def test_device_audit_unknown_action_422(client, device):
    assert _post(client, device, "audit", {"action": "format_disk", "detail": {}}).status_code == 422


def test_device_audit_recorded(client, device, db):
    r = _post(client, device, "audit", {"action": "clock_tamper", "detail": {"skew": 3}})
    assert r.status_code == 204
    row = db.query(m.AuditLog).filter_by(action="clock_tamper").one()
    assert row.actor == f"device:{device['device_id']}"


def test_uninstall_wrong_password_403_then_correct_revokes(client, device, db):
    assert _post(client, device, "uninstall", {"parent_password": "sai-mat-khau-1"}).status_code == 403
    r = _post(client, device, "uninstall", {"parent_password": PW})
    assert r.status_code == 200 and r.json() == {"ok": True}
    db.expire_all()
    assert db.get(m.Device, device["device_id"]).revoked_at is not None
    assert db.query(m.AuditLog).filter_by(action="uninstall").count() == 1
    assert client.get("/api/device/policy", headers=device["headers"]).status_code == 401


def test_heartbeat_groups_feed_the_group_report(client, parent_client, device):
    from app.clock import utcnow, vn_day
    day = vn_day(utcnow()).isoformat()
    hb = {**_hb(day=day, used=1800), "groups_sec": {"education": 900, "game": 300}}
    assert client.post("/api/device/heartbeat", json=hb, headers=device["headers"]).status_code == 200
    r = parent_client.get(f"/api/children/{device['child_id']}/reports", params={"range": "week"}).json()
    assert r["groups_today"] == {"education": 900, "game": 300}
    pct = {x["group"]: x["pct"] for x in r["by_group"]}
    assert pct == {"education": 50, "game": 17, "other": 33}


def _second_device(parent_client, device, fp="b" * 64):
    code = parent_client.post(f"/api/children/{device['child_id']}/enroll-codes",
                              json={"guardian_confirmed": True}).json()["code"]
    j = parent_client.post("/api/enroll", json={"code": code, "fp_hash": fp, "device_name": "Laptop"}).json()
    return {"device_id": j["device_id"], "headers": {"Authorization": f"Bearer {j['access_token']}"}}


NOTHING = {"used_sec": 0, "groups_sec": {}, "bonus_min": 0, "no_limit": False}


def test_heartbeat_tells_what_the_child_used_on_other_computers(client, parent_client, device):
    from app.clock import vn_day
    day = vn_day(utcnow()).isoformat()
    laptop = _second_device(parent_client, device)
    assert _post(client, device, "heartbeat", _hb(day=day) | {"groups_sec": {"game": 300}}).json()["elsewhere"] == NOTHING
    parent_client.post(f"/api/devices/{device['device_id']}/commands", json={"type": "add_minutes", "minutes": 15})
    r = _post(client, laptop, "heartbeat", _hb(day=day, used=60)).json()
    assert r["elsewhere"] == {"used_sec": 600, "groups_sec": {"game": 300}, "bonus_min": 15, "no_limit": False}
    parent_client.post(f"/api/devices/{laptop['device_id']}/commands", json={"type": "lift_limit"})
    r = _post(client, device, "heartbeat", _hb(day=day)).json()
    assert r["elsewhere"] == {"used_sec": 60, "groups_sec": {}, "bonus_min": 0, "no_limit": True}


def test_elsewhere_ignores_other_days_other_children_and_the_same_machine_paired_again(client, parent_client, device):
    from app.clock import vn_day
    today = vn_day(utcnow())
    _post(client, device, "heartbeat", _hb(day=(today - timedelta(days=1)).isoformat(), used=500))
    other = parent_client.post("/api/children", json={"nickname": "Bi", "birth_year": 2016}).json()["id"]
    sibling = _second_device(parent_client, {"child_id": other}, "c" * 64)
    _post(client, sibling, "heartbeat", _hb(day=today.isoformat(), used=700))
    _post(client, device, "heartbeat", _hb(day=today.isoformat(), used=300))
    again = _second_device(parent_client, device, "a" * 64)  # keeps its own count on disk, so not counted twice
    assert _post(client, again, "heartbeat", _hb(day=today.isoformat(), used=300)).json()["elsewhere"] == NOTHING


def test_wrong_uninstall_passwords_never_lock_the_parent_login(client, parent_client, device, db):
    client.app.state.auth_bucket.capacity = 100  # not what is tested here
    client.app.state.auth_bucket._state.clear()
    codes = [_post(client, device, "uninstall", {"parent_password": f"sai-mat-khau-{i}"}).status_code for i in range(6)]
    assert codes == [403] * 5 + [423]
    assert _post(client, device, "uninstall", {"parent_password": PW}).status_code == 423  # guessing is stopped
    assert client.post("/api/auth/login", json={"email": "ph@ogk.lab", "password": PW}).status_code == 200
    items = parent_client.get(f"/api/children/{device['child_id']}/audit").json()["items"]
    assert [i["action"] for i in items].count("uninstall_denied") == 5  # the parent sees every try
    for row in db.query(m.AuditLog).filter_by(action="uninstall_denied"):
        row.ts -= timedelta(minutes=16)
    db.commit()
    assert _post(client, device, "uninstall", {"parent_password": PW}).status_code == 200


def test_paused_control_is_shown_to_the_parent_until_it_runs_again(client, parent_client, device):
    paused = lambda: parent_client.get(f"/api/children/{device['child_id']}/devices").json()[0]["paused"]  # noqa: E731
    assert paused() is False
    assert _post(client, device, "heartbeat", _hb(state="paused")).status_code == 200
    assert paused() is True
    _post(client, device, "heartbeat", _hb(state="active"))
    assert paused() is False
