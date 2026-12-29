import json

from app import models as m
from app.clock import utcnow
from app.security import policy_sign


def _mk(c, nick="Bé An", year=2017):
    r = c.post("/api/children", json={"nickname": nick, "birth_year": year})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _put(c, cid, base, **over):
    body = json.load(open("data/default_policy.json"))
    body.update(over)
    return c.put(f"/api/children/{cid}/policy", json={**body, "base_version": base})


def test_create_child_gets_policy_v1_from_default(parent_client, settings):
    cid = _mk(parent_client)
    p = parent_client.get(f"/api/children/{cid}/policy").json()
    assert p["version"] == 1 and p["body"]["quota"]["weekday_min"] == 90
    assert p["body"]["child_id"] == cid and p["body"]["author"] == "system"
    assert policy_sign.verify(policy_sign.public_key_b64(settings.policy_sk), p["body"], p["signature"])


def test_adult_birth_year_rejected_422(parent_client):
    r = parent_client.post("/api/children", json={"nickname": "X", "birth_year": utcnow().year - 18})
    assert r.status_code == 422


def test_nickname_encrypted_at_rest(parent_client, db):
    cid = _mk(parent_client, "Bé An")
    assert "Bé An" not in db.get(m.Child, cid).nickname_enc
    assert parent_client.get(f"/api/children/{cid}").json()["nickname"] == "Bé An"
    cid2 = _mk(parent_client, "Bé An")
    assert db.get(m.Child, cid).nickname_enc != db.get(m.Child, cid2).nickname_enc
    import os, pytest
    from cryptography.exceptions import InvalidTag
    from app.security import field_crypto
    with pytest.raises(InvalidTag):
        field_crypto.decrypt(os.urandom(32), db.get(m.Child, cid).nickname_enc)


def test_patch_and_list(parent_client):
    cid = _mk(parent_client)
    assert parent_client.patch(f"/api/children/{cid}", json={"nickname": "Bin"}).json()["nickname"] == "Bin"
    assert [c["nickname"] for c in parent_client.get("/api/children").json()] == ["Bin"]


def test_other_parent_gets_404(parent_client, other_parent_client):
    cid = _mk(parent_client)
    o = other_parent_client
    assert o.get(f"/api/children/{cid}").status_code == 404
    assert o.get(f"/api/children/{cid}/policy").status_code == 404
    assert _put(o, cid, 1).status_code == 404
    assert o.delete(f"/api/children/{cid}").status_code == 404
    assert o.get("/api/children").json() == []
    assert parent_client.get(f"/api/children/{cid}").status_code == 200


def test_delete_child_removes_it(parent_client):
    cid = _mk(parent_client)
    assert parent_client.delete(f"/api/children/{cid}").status_code == 204
    assert parent_client.get(f"/api/children/{cid}").status_code == 404


def test_put_policy_increments_version_and_audits_old_new(parent_client, db):
    cid = _mk(parent_client)
    r = _put(parent_client, cid, 1)
    assert r.status_code == 200 and r.json()["version"] == 2
    a = db.query(m.AuditLog).filter_by(action="policy.update", child_id=cid).one()
    assert json.loads(a.old_json)["version"] == 1 and json.loads(a.new_json)["version"] == 2
    assert a.actor == f"parent:{parent_client.parent_id}"


def test_stale_base_version_409(parent_client):
    cid = _mk(parent_client)
    assert _put(parent_client, cid, 1).status_code == 200
    assert _put(parent_client, cid, 1).status_code == 409
    assert parent_client.get(f"/api/children/{cid}/policy").json()["version"] == 2


def test_invalid_schedule_422(parent_client):
    cid = _mk(parent_client)
    sched = ["0" * 48] * 6 + ["0" * 47]
    assert _put(parent_client, cid, 1, schedule=sched).status_code == 422


def test_domain_with_scheme_422(parent_client):
    cid = _mk(parent_client)
    d = {"block": ["https://a.vn"], "allow": [], "block_categories": [], "safesearch": True, "block_doh": True}
    assert _put(parent_client, cid, 1, domains=d).status_code == 422


def test_category_cannot_be_blocked_and_limited(parent_client):
    cid = _mk(parent_client)
    dom = json.load(open("data/default_policy.json"))["domains"]
    bad = _put(parent_client, cid, 1, domains={**dom, "block_categories": ["social"], "limit_categories": ["social"]})
    assert bad.status_code == 422
    assert _put(parent_client, cid, 1, domains={**dom, "limit_categories": ["inappropriate"]}).status_code == 422
    ok = _put(parent_client, cid, 1, domains={**dom, "block_categories": [], "limit_categories": ["social"]})
    assert ok.status_code == 200, ok.text


def test_group_window_validated(parent_client):
    cid = _mk(parent_client)
    q = json.load(open("data/default_policy.json"))["quota"]
    bad = _put(parent_client, cid, 1, quota={**q, "windows": {"game": {"days": "0000011", "start": "20:00", "end": "19:00"}}})
    assert bad.status_code == 422
    ok = _put(parent_client, cid, 1, quota={**q, "windows": {"game": {"days": "0000011", "start": "19:00", "end": "20:00"}}})
    assert ok.status_code == 200, ok.text


def test_eye_break_is_on_by_default_and_off_stays_off(client, parent_client, device, settings):
    cid, pub = device["child_id"], policy_sign.public_key_b64(settings.policy_sk)
    assert _put(parent_client, cid, 1).json()["body"]["quota"]["eye_break"] is True  # a page that does not send it
    q = json.load(open("data/default_policy.json"))["quota"]
    assert _put(parent_client, cid, 2, quota={**q, "eye_break": False}).status_code == 200
    # approving a wrong block writes a new version from the stored one
    rid = client.post("/api/device/requests", json={"type": "wrong_block", "subject": "hoc.example"},
                      headers=device["headers"]).json()["id"]
    parent_client.patch(f"/api/requests/{rid}", json={"status": "approved"})
    for r in (parent_client.get(f"/api/children/{cid}/policy"),
              client.get("/api/device/policy", headers=device["headers"])):
        p = r.json()
        assert p["version"] == 4 and p["body"]["quota"]["eye_break"] is False
        assert policy_sign.verify(pub, p["body"], p["signature"])


def test_stored_policy_without_eye_break_is_served_as_it_was_signed(client, device, settings, db):
    p = client.get("/api/device/policy", headers=device["headers"]).json()
    assert "eye_break" not in p["body"]["quota"] and p["body"] == json.loads(db.query(m.Policy).one().body_json)
    assert policy_sign.verify(policy_sign.public_key_b64(settings.policy_sk), p["body"], p["signature"])
