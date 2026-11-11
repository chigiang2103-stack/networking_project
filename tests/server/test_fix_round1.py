import re
import time
from datetime import datetime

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


def _hb(**kw):
    b = {"policy_version": 1, "day": "2026-11-11", "used_today_sec": 0, "state": "active",
         "wall_time": utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), "queue_len": 0}
    b.update(kw)
    return b


def _wait(db, pred, timeout=2.0):
    end = time.time() + timeout
    while time.time() < end:
        db.expire_all()
        if pred():
            return True
        time.sleep(0.05)
    return False


# 1
def test_refresh_reuse_closes_open_ws(client, device):
    client.post("/api/device/token/refresh", json={"refresh_token": device["refresh"]})
    ws, s = _open(client, device)
    try:
        assert client.post("/api/device/token/refresh",
                           json={"refresh_token": device["refresh"]}).status_code == 401
        with pytest.raises(WebSocketDisconnect) as e:
            s.receive_json()
        assert e.value.code == 4401
    finally:
        ws.__exit__(None, None, None)


def test_uninstall_closes_open_ws(client, device):
    ws, s = _open(client, device)
    try:
        r = client.post("/api/device/uninstall", json={"parent_password": "mat-khau-demo-1"},
                        headers=device["headers"])
        assert r.status_code == 200
        with pytest.raises(WebSocketDisconnect) as e:
            s.receive_json()
        assert e.value.code == 4401
    finally:
        ws.__exit__(None, None, None)


def test_command_to_revoked_device_409(parent_client, device):
    parent_client.delete(f"/api/devices/{device['device_id']}")
    r = parent_client.post(f"/api/devices/{device['device_id']}/commands", json={"type": "lock_now"})
    assert r.status_code == 409


# 2
def test_non_ascii_csrf_header_403(parent_client):
    r = parent_client.post("/api/auth/logout", headers={"X-CSRF-Token": "é".encode("latin-1")})
    assert r.status_code == 403


# 3
def test_unknown_email_runs_a_hash_verify(db, monkeypatch):
    from app.errors import AuthError
    from app.security import passwords
    from app.services import accounts
    calls = []
    real = passwords.verify_password
    monkeypatch.setattr(passwords, "verify_password", lambda h, p: calls.append(1) or real(h, p))
    with pytest.raises(AuthError):
        accounts.authenticate(db, "nobody@ogk.lab", "whatever-password", utcnow())
    assert calls == [1]


# 4
def test_login_10000_char_password_422(client):
    r = client.post("/api/auth/login", json={"email": "a@ogk.lab", "password": "x" * 10000})
    assert r.status_code == 422
    r = client.post("/api/auth/login", json={"email": "a" * 300 + "@ogk.lab", "password": "x"})
    assert r.status_code == 422


# 5
def test_enroll_refresh_reuse_and_child_delete_audits_have_ip(client, parent_client, device, db):
    client.post("/api/device/token/refresh", json={"refresh_token": device["refresh"]})
    client.post("/api/device/token/refresh", json={"refresh_token": device["refresh"]})
    parent_client.delete(f"/api/children/{device['child_id']}")
    db.expire_all()
    for action in ("device.enroll", "device.refresh_reuse", "child.delete"):
        row = db.query(m.AuditLog).filter_by(action=action).one()
        assert row.ip, action


# 6
def test_enroll_code_marking_is_conditional_update(db, settings, parent_client, device):
    from app.services import enrollment
    child = db.get(m.Child, device["child_id"])
    code = enrollment.create_code(db, child, parent_client.parent_id, utcnow())
    # simulate a concurrent winner: used_at set behind this session's back
    row = db.get(m.EnrollCode, enrollment.tokens.sha256_hex(enrollment._norm(code)))
    db.expire(row)
    db.execute(m.EnrollCode.__table__.update().values(used_at=utcnow()))
    with pytest.raises(ValueError):
        enrollment.enroll(db, code, "c" * 64, "PC", settings, utcnow())


# 7
def test_delete_child_closes_device_ws(client, parent_client, device):
    ws, s = _open(client, device)
    try:
        assert parent_client.delete(f"/api/children/{device['child_id']}").status_code == 204
        with pytest.raises(WebSocketDisconnect) as e:
            s.receive_json()
        assert e.value.code == 4401
    finally:
        ws.__exit__(None, None, None)


# 8
def test_second_ws_connection_closes_first(client, device):
    ws1, s1 = _open(client, device)
    try:
        ws2, s2 = _open(client, device)
        try:
            with pytest.raises(WebSocketDisconnect) as e:
                s1.receive_json()
            assert e.value.code == 4401
        finally:
            ws2.__exit__(None, None, None)
    finally:
        ws1.__exit__(None, None, None)


def test_ws_ack_true_is_not_a_cmd_id(client, parent_client, device, db):
    ws, s = _open(client, device)
    try:
        cid = parent_client.post(f"/api/devices/{device['device_id']}/commands",
                                 json={"type": "lock_now"}).json()["id"]
        assert cid == 1
        s.receive_json()
        s.send_json({"ack": True})
        s.send_json({"token": "x"})  # message without ack key must not kill the loop
        s.send_json({"ack": cid})
        assert _wait(db, lambda: db.get(m.Command, cid).acked_at is not None)
    finally:
        ws.__exit__(None, None, None)


# 9
def test_birth_year_bounds(parent_client):
    y = datetime.now().year
    assert parent_client.post("/api/children", json={"nickname": "a", "birth_year": y - 17}).status_code == 201
    assert parent_client.post("/api/children", json={"nickname": "a", "birth_year": y + 1}).status_code == 422
    assert parent_client.post("/api/children", json={"nickname": "a", "birth_year": y}).status_code == 201


# 11
_EXCLUDED = {"/api/auth/login", "/api/enroll", "/api/kid/session"}


def _write_routes(app):
    # FastAPI wraps included routers, so enumerate the routes via the generated OpenAPI paths.
    out = []
    for path, ops in app.openapi()["paths"].items():
        if path in _EXCLUDED or path.startswith("/api/device/"):
            continue
        out += [(m.upper(), path) for m in sorted(ops) if m.upper() in ("POST", "PUT", "PATCH", "DELETE")]
    return out


def test_write_routes_are_discovered(app):
    assert len(_write_routes(app)) >= 10


def test_every_parent_write_route_requires_csrf(app, parent_client, device):
    sess = {"ogk_session": parent_client.cookies.get("ogk_session")}
    assert sess["ogk_session"]
    from fastapi.testclient import TestClient
    bare = TestClient(app, base_url="https://testserver")  # cookie, but no CSRF/Origin headers
    bare.cookies.set("ogk_session", sess["ogk_session"])
    bad = []
    for meth, path in _write_routes(app):
        url = re.sub(r"\{[^}]+\}", "1", path)
        assert "{" not in url, url
        r = bare.request(meth, url, json={})
        if r.status_code != 403:
            bad.append((meth, path, r.status_code))
    assert not bad, bad


# 12
def test_heartbeat_acks_stop_command_repeating(client, parent_client, device, db):
    cid = parent_client.post(f"/api/devices/{device['device_id']}/commands",
                             json={"type": "lock_now"}).json()["id"]
    h = device["headers"]
    first = client.post("/api/device/heartbeat", json=_hb(), headers=h).json()
    assert [c["cmd_id"] for c in first["commands"]] == [cid]
    again = client.post("/api/device/heartbeat", json=_hb(), headers=h).json()
    assert [c["cmd_id"] for c in again["commands"]] == [cid]  # not acked yet
    second = client.post("/api/device/heartbeat", json=_hb(acks=[cid]), headers=h).json()
    assert second["commands"] == []
    db.expire_all()
    assert db.get(m.Command, cid).acked_at is not None


def test_heartbeat_ack_of_foreign_command_ignored(client, parent_client, device, db):
    other = parent_client.post("/api/children", json={"nickname": "Bo", "birth_year": 2015}).json()["id"]
    code = parent_client.post(f"/api/children/{other}/enroll-codes",
                              json={"guardian_confirmed": True}).json()["code"]
    d2 = client.post("/api/enroll", json={"code": code, "fp_hash": "b" * 64, "device_name": "B"}).json()
    cid = parent_client.post(f"/api/devices/{d2['device_id']}/commands", json={"type": "lock_now"}).json()["id"]
    client.post("/api/device/heartbeat", json=_hb(acks=[cid]), headers=device["headers"])
    db.expire_all()
    assert db.get(m.Command, cid).acked_at is None


def test_heartbeat_acks_max_100(client, device):
    r = client.post("/api/device/heartbeat", json=_hb(acks=list(range(101))), headers=device["headers"])
    assert r.status_code == 422
