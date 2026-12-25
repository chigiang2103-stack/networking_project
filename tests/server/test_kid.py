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
    for path in ("today", "week", "audit", "me"):
        assert client.post(f"/api/kid/{path}").status_code == 405
        assert client.delete(f"/api/kid/{path}").status_code == 405


def test_kid_cookie_flags(client, parent_client, device):
    r = client.post("/api/kid/session", json={"token": _link(parent_client, device)})
    sc = r.headers["set-cookie"].lower()
    assert sc.startswith("ogk_kid=")
    for flag in ("httponly", "secure", "samesite=lax", "max-age=43200"):
        assert flag in sc


KID_ORIGIN = {"Origin": "https://testserver"}


def test_kid_consent_recorded_once_and_visible_to_parent(client, parent_client, device):
    client.post("/api/kid/session", json={"token": _link(parent_client, device)})
    assert client.get("/api/kid/me").json()["consent_at"] is None
    assert client.post("/api/kid/consent").status_code == 403  # no Origin header
    first = client.post("/api/kid/consent", headers=KID_ORIGIN).json()["consent_at"]
    assert client.post("/api/kid/consent", headers=KID_ORIGIN).json()["consent_at"] == first
    child = parent_client.get(f"/api/children/{device['child_id']}").json()
    assert child["consent_at"] == first
    acts = [i["action"] for i in parent_client.get(f"/api/children/{device['child_id']}/audit").json()["items"]]
    assert acts.count("child.consent") == 1


def test_kid_web_request_reaches_parent_and_approval_sends_minutes(client, parent_client, device, db):
    from app import models as m
    client.post("/api/kid/session", json={"token": _link(parent_client, device)})
    r = client.post("/api/kid/requests", headers=KID_ORIGIN,
                    json={"type": "more_time", "subject": "Con làm nốt bài tập nhóm", "minutes": 30})
    assert r.status_code == 201, r.text
    assert client.post("/api/kid/requests", json={"type": "more_time", "subject": "x", "minutes": 15}).status_code == 403
    assert client.post("/api/kid/requests", headers=KID_ORIGIN,
                       json={"type": "wrong_block", "subject": "https://a.example/x"}).status_code == 422
    rid = r.json()["id"]
    pending = parent_client.get(f"/api/children/{device['child_id']}/requests").json()
    assert pending[0]["id"] == rid and pending[0]["subject"] == "Con làm nốt bài tập nhóm"
    ok = parent_client.patch(f"/api/requests/{rid}", json={"status": "approved", "reply": "Ừ con"})
    assert ok.status_code == 200
    mine = client.get("/api/kid/requests").json()
    assert mine[0]["status"] == "approved" and mine[0]["reply"] == "Ừ con"
    cmd = db.query(m.Command).filter_by(device_id=device["device_id"], type="add_minutes").one()
    assert cmd.minutes == 30
    me = client.get("/api/kid/me").json()
    pol = parent_client.get(f"/api/children/{device['child_id']}/policy").json()["body"]["quota"]
    assert me["limit_sec"] in ((pol["weekday_min"] + 30) * 60, (pol["weekend_min"] + 30) * 60)


def test_kid_request_without_device_409(client, parent_client):
    cid = parent_client.post("/api/children", json={"nickname": "Bin", "birth_year": 2016}).json()["id"]
    r = parent_client.post(f"/api/children/{cid}/kid-link")
    client.post("/api/kid/session", json={"token": _token(r.json()["url"])})
    assert client.get("/api/kid/me").json()["has_device"] is False
    r = client.post("/api/kid/requests", headers=KID_ORIGIN, json={"type": "more_time", "subject": "x", "minutes": 15})
    assert r.status_code == 409


def test_lift_limit_today_shows_no_limit_to_kid(client, parent_client, device):
    client.post("/api/kid/session", json={"token": _link(parent_client, device)})
    assert client.get("/api/kid/me").json()["limit_sec"] is not None
    r = parent_client.post(f"/api/devices/{device['device_id']}/commands", json={"type": "lift_limit"})
    assert r.status_code == 200
    assert client.get("/api/kid/me").json()["limit_sec"] is None


def test_kid_sees_the_same_report_as_the_parent(client, parent_client, device):
    client.post("/api/kid/session", json={"token": _link(parent_client, device)})
    base = f"/api/children/{device['child_id']}/reports?range="
    assert client.get("/api/kid/today").json() == parent_client.get(base + "day").json()
    assert client.get("/api/kid/week").json() == parent_client.get(base + "week").json()
    assert len(client.get("/api/kid/me").json()["use_by_slot"]) == 48
