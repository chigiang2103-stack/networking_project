import uuid

from app import models as m


def _hb():
    return {"policy_version": 1, "day": "2026-11-11", "used_today_sec": 0, "state": "active",
            "wall_time": "2026-11-11T08:00:00Z", "queue_len": 0}


def _ask(client, device, **body):
    return client.post("/api/device/requests", json=body, headers=device["headers"])


def _more(client, device, minutes=30):
    return _ask(client, device, type="more_time", subject="hoc bai", minutes=minutes).json()["id"]


def test_device_creates_request_parent_lists_it(client, parent_client, device):
    rid = _more(client, device)
    items = parent_client.get(f"/api/children/{device['child_id']}/requests").json()
    assert len(items) == 1 and items[0]["id"] == rid
    assert items[0]["status"] == "pending" and items[0]["minutes"] == 30
    assert items[0]["reply"] is None and items[0]["resolved_at"] is None
    assert parent_client.get(f"/api/children/{device['child_id']}/requests?status=approved").json() == []


def test_more_time_without_minutes_422(client, device):
    assert _ask(client, device, type="more_time", subject="x").status_code == 422
    assert _ask(client, device, type="more_time", subject="x", minutes=4).status_code == 422


def test_wrong_block_subject_must_be_domain_422(client, device):
    assert _ask(client, device, type="wrong_block", subject="https://a.example/x").status_code == 422


def test_approve_more_time_creates_add_minutes_command(client, parent_client, device, db):
    rid = _more(client, device, 30)
    r = parent_client.patch(f"/api/requests/{rid}", json={"status": "approved", "minutes": 45})
    assert r.status_code == 200 and r.json()["status"] == "approved"
    db.expire_all()
    c = db.query(m.Command).one()
    assert (c.type, c.minutes, c.device_id) == ("add_minutes", 45, device["device_id"])


def test_approve_wrong_block_adds_domain_to_allow_new_version(client, parent_client, device):
    rid = _ask(client, device, type="wrong_block", subject="hoc.example").json()["id"]
    assert parent_client.patch(f"/api/requests/{rid}", json={"status": "approved"}).status_code == 200
    pol = parent_client.get(f"/api/children/{device['child_id']}/policy").json()
    assert pol["version"] == 2 and "hoc.example" in pol["body"]["domains"]["allow"]
    assert pol["body"]["author"].startswith("parent:")


def test_deny_creates_no_command(client, parent_client, device, db):
    rid = _more(client, device)
    parent_client.patch(f"/api/requests/{rid}", json={"status": "denied"})
    assert db.query(m.Command).count() == 0


def test_resolve_twice_409(client, parent_client, device):
    rid = _more(client, device)
    assert parent_client.patch(f"/api/requests/{rid}", json={"status": "denied"}).status_code == 200
    assert parent_client.patch(f"/api/requests/{rid}", json={"status": "approved"}).status_code == 409


def test_other_parent_patch_404(client, other_parent_client, device):
    rid = _more(client, device)
    assert other_parent_client.patch(f"/api/requests/{rid}", json={"status": "denied"}).status_code == 404
    assert other_parent_client.get(f"/api/children/{device['child_id']}/requests").status_code == 404


def test_reply_appears_in_next_heartbeat_replies(client, parent_client, device, db):
    rid = _more(client, device)
    parent_client.patch(f"/api/requests/{rid}", json={"status": "denied", "reply": "Học bài xong đã"})
    reps = client.post("/api/device/heartbeat", json=_hb(), headers=device["headers"]).json()["replies"]
    assert reps == [{"id": rid, "status": "denied", "reply": "Học bài xong đã"}]
    # stored encrypted
    assert "Học" not in db.query(m.KidRequest).one().reply_enc


def test_approving_a_wrong_block_notifies_only_after_the_policy_is_saved(app, client, parent_client, device, monkeypatch):
    rid = _ask(client, device, type="wrong_block", subject="hoc.example").json()["id"]
    commits, seen = [], []
    from sqlalchemy import event
    event.listen(app.state.SessionLocal.kw["bind"], "commit", lambda conn: commits.append(1))

    async def spy(device_id, msg):
        seen.append((msg["type"], len(commits)))
        return True
    monkeypatch.setattr(app.state.hub, "send", spy)
    parent_client.patch(f"/api/requests/{rid}", json={"status": "approved"})
    assert [t for t, _ in seen] == ["policy_changed"] and seen[0][1] >= 1


def _second_device(parent_client, device):
    code = parent_client.post(f"/api/children/{device['child_id']}/enroll-codes",
                              json={"guardian_confirmed": True}).json()["code"]
    return parent_client.post("/api/enroll", json={"code": code, "fp_hash": "c" * 64,
                                                   "device_name": "PC2"}).json()["device_id"]


def test_time_asked_on_a_removed_machine_goes_to_the_childs_other_machine(client, parent_client, device, db):
    rid = _more(client, device)
    other = _second_device(parent_client, device)
    parent_client.delete(f"/api/devices/{device['device_id']}")
    assert parent_client.patch(f"/api/requests/{rid}", json={"status": "approved"}).status_code == 200
    assert db.query(m.Command).one().device_id == other


def test_time_cannot_be_granted_when_no_machine_is_left(client, parent_client, device, db):
    rid = _more(client, device)
    parent_client.delete(f"/api/devices/{device['device_id']}")
    r = parent_client.patch(f"/api/requests/{rid}", json={"status": "approved"})
    assert r.status_code == 409 and "máy" in r.json()["detail"]
    db.expire_all()
    assert db.query(m.Command).count() == 0 and db.query(m.KidRequest).one().status == "pending"
    assert parent_client.patch(f"/api/requests/{rid}", json={"status": "denied"}).status_code == 200


def test_wrong_block_domain_is_stored_normalised(client, parent_client, device):
    rid = _ask(client, device, type="wrong_block", subject=" Thu-Vien.Example ").json()["id"]
    parent_client.patch(f"/api/requests/{rid}", json={"status": "approved"})
    pol = parent_client.get(f"/api/children/{device['child_id']}/policy").json()
    assert pol["body"]["domains"]["allow"] == ["thu-vien.example"]
