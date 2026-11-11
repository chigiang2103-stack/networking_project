from datetime import timedelta
from urllib.parse import parse_qs, urlparse

from app.security import tokens


def _token(url):
    return parse_qs(urlparse(url).query)["t"][0]


def _link(pc, device):
    r = pc.post(f"/api/children/{device['child_id']}/kid-link")
    assert r.status_code == 200, r.text
    assert r.json()["url"].startswith("https://testserver/kid?t=")
    return _token(r.json()["url"])


def test_kid_link_token_is_single_use(client, parent_client, device):
    t = _link(parent_client, device)
    assert client.post("/api/kid/session", json={"token": t}).status_code == 204
    assert client.post("/api/kid/session", json={"token": t}).status_code == 401


def test_device_can_request_kid_link(client, device):
    r = client.post("/api/device/kid-link", headers=device["headers"])
    assert r.status_code == 200
    assert client.post("/api/kid/session", json={"token": _token(r.json()["url"])}).status_code == 204


def test_kid_link_expired_401(client, settings, device):
    t = tokens.issue(settings.jwt_sk, "kid_link", device["child_id"], timedelta(seconds=-1))
    assert client.post("/api/kid/session", json={"token": t}).status_code == 401


def test_kid_link_wrong_type_401(client, settings, device):
    t = tokens.issue(settings.jwt_sk, "kid_session", device["child_id"], timedelta(minutes=5))
    assert client.post("/api/kid/session", json={"token": t}).status_code == 401


def test_other_parent_cannot_make_kid_link_404(other_parent_client, device):
    assert other_parent_client.post(f"/api/children/{device['child_id']}/kid-link").status_code == 404


def test_kid_today_equals_parent_day_report(client, parent_client, device):
    client.post("/api/kid/session", json={"token": _link(parent_client, device)})
    kid = client.get("/api/kid/today")
    parent = parent_client.get(f"/api/children/{device['child_id']}/reports", params={"range": "day"})
    assert kid.status_code == 200 and kid.json() == parent.json()
    wk = client.get("/api/kid/week").json()
    assert len(wk["days"]) == 7
    assert client.get("/api/kid/audit").json()["items"][0]["action"] == "device.enroll"


def test_kid_endpoints_without_cookie_401(client):
    for p in ("today", "week", "audit"):
        assert client.get(f"/api/kid/{p}").status_code == 401


def test_kid_cookie_cannot_call_parent_api_401(client, parent_client, device):
    client.post("/api/kid/session", json={"token": _link(parent_client, device)})
    assert client.cookies.get("ogk_kid")
    assert client.get("/api/children").status_code == 401
    assert client.get(f"/api/children/{device['child_id']}/reports").status_code == 401


def test_kid_has_no_write_routes(client, parent_client, device):
    client.post("/api/kid/session", json={"token": _link(parent_client, device)})
    for path in ("today", "week", "audit"):
        assert client.post(f"/api/kid/{path}").status_code == 405
        assert client.delete(f"/api/kid/{path}").status_code == 405


def test_kid_cookie_flags(client, parent_client, device):
    r = client.post("/api/kid/session", json={"token": _link(parent_client, device)})
    sc = r.headers["set-cookie"].lower()
    assert sc.startswith("ogk_kid=")
    for flag in ("httponly", "secure", "samesite=lax", "max-age=43200"):
        assert flag in sc
