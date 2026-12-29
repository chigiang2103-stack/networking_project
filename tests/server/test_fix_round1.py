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
    new = client.post("/api/device/token/refresh", json={"refresh_token": device["refresh"]}).json()
    ws, s = _open(client, {**device, "access": new["access_token"]})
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
    new = client.post("/api/device/token/refresh", json={"refresh_token": device["refresh"]}).json()
    client.get("/api/device/policy", headers={"Authorization": f"Bearer {new['access_token']}"})
    client.post("/api/device/token/refresh", json={"refresh_token": device["refresh"]})
    parent_client.delete(f"/api/children/{device['child_id']}")
    db.expire_all()
    for action in ("device.enroll", "device.refresh_reuse", "child.delete"):
        row = db.query(m.AuditLog).filter_by(action=action).one()
        assert row.ip, action


# 6
def test_enroll_code_marking_is_conditional_update(app, db, settings, parent_client, device):
    from sqlalchemy import text
    from app.services import enrollment
    child = db.get(m.Child, device["child_id"])
    code = enrollment.create_code(db, child, parent_client.parent_id, utcnow())
    h = enrollment.tokens.sha256_hex(enrollment._norm(code))
    row = db.get(m.EnrollCode, h)  # strong ref: the identity map is weak
    assert row.used_at is None
    # a concurrent winner marks the code used behind the ORM's back
    with app.state.SessionLocal() as other:
        other.execute(text("UPDATE enroll_code SET used_at = :t WHERE code_hash = :h"),
                      {"t": utcnow(), "h": h})
        other.commit()
    assert row.used_at is None  # still stale in memory
    before = db.query(m.Device).count()
    with pytest.raises(ValueError):
        enrollment.enroll(db, code, "c" * 64, "PC", settings, utcnow())
    assert db.query(m.Device).count() == before


# round 2 / A
def test_session_cookie_secure_even_on_http_origin(settings):
    import dataclasses
    from fastapi.testclient import TestClient
    from app import models  # noqa: F401
    from app.db import Base
    from app.main import create_app
    from app.services import accounts
    app = create_app(dataclasses.replace(settings, origin="http://localhost:3000"))
    Base.metadata.create_all(app.state.SessionLocal.kw["bind"])
    with app.state.SessionLocal() as s:
        accounts.create_parent(s, "ph@ogk.lab", "mat-khau-demo-1")
    r = TestClient(app, base_url="https://testserver").post(
        "/api/auth/login", json={"email": "ph@ogk.lab", "password": "mat-khau-demo-1"})
    assert r.status_code == 200 and "secure" in r.headers["set-cookie"].lower()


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
# kid writes are guarded by the kid cookie + Origin instead (tests/server/test_kid.py, test_tasks.py)
_EXCLUDED = {"/api/auth/login", "/api/enroll", "/api/kid/session", "/api/kid/consent", "/api/kid/requests",
             "/api/kid/tasks/{task_id}/done"}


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


# 13
def test_csv_injection_cells_are_prefixed():
    from app.services import reports
    s = {"days": [], "top_apps": [{"subject": '=HYPERLINK("http://x")', "duration_sec": 60},
                                  {"subject": "ok.exe", "duration_sec": 60}],
         "top_domains": [{"subject": "@evil", "count": 1}, {"subject": "-1+1", "count": 1},
                         {"subject": "\tx", "count": 1}]}
    text = reports.to_csv(s)
    assert "\"'=HYPERLINK(" in text and "'@evil," in text and "'-1+1," in text and "'\tx," in text
    assert "\nok.exe,1\n" in text


# 15
def test_kid_jti_claim_is_atomic(client, parent_client, device):
    from concurrent.futures import ThreadPoolExecutor
    from urllib.parse import parse_qs, urlparse
    url = parent_client.post(f"/api/children/{device['child_id']}/kid-link").json()["url"]
    t = parse_qs(urlparse(url).query)["t"][0]
    with ThreadPoolExecutor(8) as ex:
        codes = list(ex.map(lambda _: client.post("/api/kid/session", json={"token": t}).status_code,
                            range(8)))
    assert codes.count(204) == 1


# 16
def test_ca_keys_created_0600(tmp_path, monkeypatch):
    import importlib.util
    import stat
    from pathlib import Path
    spec = importlib.util.spec_from_file_location(
        "mk", Path(__file__).resolve().parents[2] / "scripts" / "make_ca.py")
    mk = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mk)
    seen = []
    real = mk.os.open
    monkeypatch.setattr(mk.os, "open", lambda p, f, mode=0o777: seen.append(mode) or real(p, f, mode))
    mk.build(tmp_path, "10.0.0.1")
    assert seen == [0o600, 0o600]
    assert stat.S_IMODE((tmp_path / "ca.key").stat().st_mode) == 0o600


# 17
def test_event_duration_over_a_day_422_and_huge_ts_422(client, device):
    import uuid
    base = {"idem_key": str(uuid.uuid4()), "type": "app_stop", "subject": "a.exe"}
    h = device["headers"]
    r = client.post("/api/device/events", headers=h, json={"events": [{**base, "ts": "2026-11-11T08:00:00Z", "duration_sec": 86401}]})
    assert r.status_code == 422
    r = client.post("/api/device/events", headers=h, json={"events": [{**base, "ts": "0001-01-01T00:00:00+14:00"}]})
    assert r.status_code == 422


def test_event_foreign_policy_id_stored_as_null(client, device, db):
    import uuid
    ok = {"idem_key": str(uuid.uuid4()), "ts": "2026-11-11T08:00:00Z", "type": "app_start",
          "subject": "a.exe", "policy_id": 1}
    own = db.query(m.Policy).filter_by(child_id=device["child_id"]).one().id
    bad = {**ok, "idem_key": str(uuid.uuid4()), "policy_id": own + 999}
    good = {**ok, "idem_key": str(uuid.uuid4()), "policy_id": own}
    client.post("/api/device/events", headers=device["headers"], json={"events": [bad, good]})
    db.expire_all()
    got = {e.idem_key: e.policy_id for e in db.query(m.Event)}
    assert got[bad["idem_key"]] is None and got[good["idem_key"]] == own


# 18
def test_retention_job_survives_purge_error(app, monkeypatch):
    import asyncio
    from app.jobs import retention
    calls = []

    def boom(*a, **k):
        calls.append(1)
        raise RuntimeError("database is locked")

    async def fast_sleep(_):
        if len(calls) >= 2:
            raise asyncio.CancelledError
    monkeypatch.setattr(retention, "purge", boom)
    monkeypatch.setattr(retention.asyncio, "sleep", fast_sleep)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(retention.run_forever(app))
    assert len(calls) == 2


# 19
def test_21st_pending_request_429(client, device):
    body = {"type": "more_time", "subject": "x", "minutes": 10}
    codes = [client.post("/api/device/requests", json=body, headers=device["headers"]).status_code
             for _ in range(21)]
    assert codes[:20] == [200] * 20 and codes[20] == 429


# 20 / 21
def test_caddyfile_uses_handle_blocks_and_lan_ip_default():
    from pathlib import Path
    t = (Path(__file__).resolve().parents[2] / "deploy" / "Caddyfile").read_text()
    assert "handle @api {" in t and "{$OGK_LAN_IP:" in t and "handle {" in t
