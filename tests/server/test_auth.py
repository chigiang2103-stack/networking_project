from datetime import timedelta

import pytest

from app import models as m
from app.clock import utcnow
from app.errors import AuthError
from app.services import accounts

PW = "mat-khau-demo-1"


def test_login_sets_secure_httponly_lax_cookie(client, make_parent):
    make_parent()
    r = client.post("/api/auth/login", json={"email": "ph@ogk.lab", "password": PW})
    assert r.status_code == 200 and r.json()["csrf_token"]
    sc = r.headers["set-cookie"].lower()
    for part in ("httponly", "secure", "samesite=lax", "max-age=43200", "ogk_session="):
        assert part in sc


def test_five_wrong_passwords_lock_15_minutes(db, make_parent):
    make_parent()
    now = utcnow()
    for _ in range(5):
        with pytest.raises(AuthError) as e:
            accounts.authenticate(db, "ph@ogk.lab", "sai-mat-khau-1", now)
        assert e.value.code == "invalid"
    with pytest.raises(AuthError) as e:
        accounts.authenticate(db, "ph@ogk.lab", PW, now)
    assert e.value.code == "locked"
    assert accounts.authenticate(db, "ph@ogk.lab", PW, now + timedelta(minutes=15, seconds=1))


def test_login_locked_returns_423(client, make_parent):
    make_parent()
    for _ in range(5):
        assert client.post("/api/auth/login", json={"email": "ph@ogk.lab", "password": "sai-mat-khau-1"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "ph@ogk.lab", "password": PW}).status_code == 423


def test_logout_kills_session_server_side(parent_client):
    old = parent_client.cookies.get("ogk_session")
    assert parent_client.get("/api/auth/me").status_code == 200
    assert parent_client.post("/api/auth/logout").status_code == 204
    parent_client.cookies.set("ogk_session", old)
    assert parent_client.get("/api/auth/me").status_code == 401


def test_expired_session_401(parent_client, db):
    for s in db.query(m.Session).all():
        s.expires_at = utcnow() - timedelta(seconds=1)
    db.commit()
    assert parent_client.get("/api/auth/me").status_code == 401


def test_me_returns_csrf(parent_client):
    j = parent_client.get("/api/auth/me").json()
    assert j["email"] == "ph@ogk.lab" and j["role"] == "parent" and j["csrf_token"]


def test_write_without_csrf_403(parent_client):
    del parent_client.headers["X-CSRF-Token"]
    assert parent_client.post("/api/auth/logout").status_code == 403


def test_write_with_wrong_origin_403(parent_client):
    parent_client.headers["Origin"] = "https://evil.example"
    assert parent_client.post("/api/auth/logout").status_code == 403


def test_eleventh_login_in_a_minute_429(client, make_parent):
    make_parent()
    codes = [client.post("/api/auth/login", json={"email": "ph@ogk.lab", "password": PW}).status_code
             for _ in range(11)]
    assert codes[:10] == [200] * 10 and codes[10] == 429
