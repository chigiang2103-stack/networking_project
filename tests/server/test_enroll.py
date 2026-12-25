from datetime import timedelta

import pytest
from fastapi import Depends

from app import models as m
from app.clock import utcnow
from app.security import policy_sign
from app.security.device_auth import current_device
from app.services import enrollment

FP = "b" * 64


def _code(pc, child_id):
    return pc.post(f"/api/children/{child_id}/enroll-codes", json={"guardian_confirmed": True}).json()["code"]


def _child(pc):
    return pc.post("/api/children", json={"nickname": "An", "birth_year": 2017}).json()["id"]


@pytest.fixture
def whoami(app):
    @app.get("/_whoami")
    def _w(d=Depends(current_device)):
        return {"id": d.id}
    return "/_whoami"


def test_enroll_happy_path_returns_tokens_and_pubkey(parent_client, client, settings, db):
    cid = _child(parent_client)
    code = _code(parent_client, cid)
    assert len(code) == 9 and code[4] == "-"
    r = client.post("/api/enroll", json={"code": code, "fp_hash": FP, "device_name": "PC"})
    assert r.status_code == 200
    j = r.json()
    assert j["policy_pubkey"] == policy_sign.public_key_b64(settings.policy_sk)
    assert j["access_token"] and j["refresh_token"] and j["device_id"] and j["server_time"]
    assert db.query(m.AuditLog).filter_by(action="device.enroll", child_id=cid).count() == 1


def test_code_requires_guardian_confirmation_422(parent_client):
    cid = _child(parent_client)
    assert parent_client.post(f"/api/children/{cid}/enroll-codes", json={"guardian_confirmed": False}).status_code == 422
    assert parent_client.post(f"/api/children/{cid}/enroll-codes", json={}).status_code == 422


def test_code_expires_after_10_minutes(parent_client, db, settings):
    cid = _child(parent_client)
    code = _code(parent_client, cid)
    with pytest.raises(ValueError):
        enrollment.enroll(db, code, FP, "PC", settings, utcnow() + timedelta(minutes=10, seconds=1))
    # lowercase / no dash still normalizes while valid
    assert enrollment.enroll(db, code.replace("-", "").lower(), FP, "PC", settings, utcnow())


def test_code_single_use_400(parent_client, client):
    code = _code(parent_client, _child(parent_client))
    body = {"code": code, "fp_hash": FP, "device_name": "PC"}
    assert client.post("/api/enroll", json=body).status_code == 200
    assert client.post("/api/enroll", json=body).status_code == 400
    assert client.post("/api/enroll", json={**body, "code": "ZZZZ-ZZZZ"}).status_code == 400


def test_refresh_rotates_and_old_refresh_reuse_revokes_device(client, device, whoami):
    r1 = client.post("/api/device/token/refresh", json={"refresh_token": device["refresh"]})
    assert r1.status_code == 200
    new = r1.json()
    assert new["refresh_token"] != device["refresh"]
    h = {"Authorization": f"Bearer {new['access_token']}"}
    assert client.get(whoami, headers=h).status_code == 200
    assert client.post("/api/device/token/refresh", json={"refresh_token": device["refresh"]}).status_code == 401
    assert client.get(whoami, headers=h).status_code == 401
    assert client.post("/api/device/token/refresh", json={"refresh_token": new["refresh_token"]}).status_code == 401


def _refresh(client, token):
    return client.post("/api/device/token/refresh", json={"refresh_token": token})


def test_refresh_reuse_is_audited(client, device, db, whoami):
    new = _refresh(client, device["refresh"]).json()
    client.get(whoami, headers={"Authorization": f"Bearer {new['access_token']}"})  # the reply arrived
    _refresh(client, device["refresh"])
    assert db.query(m.AuditLog).filter_by(action="device.refresh_reuse").count() == 1


def test_lost_refresh_reply_can_be_retried_with_the_old_token(client, device, db, whoami):
    _refresh(client, device["refresh"])  # rotated on the server, reply lost on the way back
    r = _refresh(client, device["refresh"])
    assert r.status_code == 200
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get(whoami, headers=h).status_code == 200
    assert _refresh(client, r.json()["refresh_token"]).status_code == 200
    assert db.query(m.AuditLog).filter_by(action="device.refresh_reuse").count() == 0


def test_retry_after_lost_reply_kills_the_pair_that_was_lost(client, device, whoami):
    lost = _refresh(client, device["refresh"]).json()
    _refresh(client, device["refresh"])
    assert _refresh(client, lost["refresh_token"]).status_code == 401


def test_new_token_used_on_websocket_also_ends_the_retry_window(client, device):
    new = _refresh(client, device["refresh"]).json()
    with client.websocket_connect("/ws/device") as ws:
        ws.send_json({"token": new["access_token"]})
        ws.send_json({"ack": 999999})
        assert _refresh(client, device["refresh"]).status_code == 401


def test_revoked_device_token_401(parent_client, client, device, whoami):
    assert client.get(whoami, headers=device["headers"]).status_code == 200
    assert parent_client.delete(f"/api/devices/{device['device_id']}").status_code == 204
    assert client.get(whoami, headers=device["headers"]).status_code == 401
    assert client.get(whoami).status_code == 401


def test_list_devices(parent_client, device):
    ds = parent_client.get(f"/api/children/{device['child_id']}/devices").json()
    assert ds[0]["name"] == "PC-An" and ds[0]["revoked"] is False


def test_other_parent_cannot_list_or_delete_device_404(other_parent_client, device):
    assert other_parent_client.get(f"/api/children/{device['child_id']}/devices").status_code == 404
    assert other_parent_client.delete(f"/api/devices/{device['device_id']}").status_code == 404


def test_fp_hash_must_be_64_hex_422(parent_client, client):
    code = _code(parent_client, _child(parent_client))
    assert client.post("/api/enroll", json={"code": code, "fp_hash": "abc", "device_name": "PC"}).status_code == 422
