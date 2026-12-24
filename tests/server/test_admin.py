from app import models as m

NEW = {"email": "Moi@OGK.lab", "password": "mat-khau-moi-99"}


def test_parent_cannot_use_admin_api(parent_client):
    assert parent_client.get("/api/admin/parents").status_code == 403
    assert parent_client.post("/api/admin/parents", json=NEW).status_code == 403


def test_admin_api_needs_login_and_csrf(client, admin_client):
    assert client.get("/api/admin/parents").status_code == 401
    del admin_client.headers["X-CSRF-Token"]
    assert admin_client.post("/api/admin/parents", json=NEW).status_code == 403


def test_admin_has_no_access_to_child_data(admin_client, device):
    cid = device["child_id"]
    for path in ("/api/children", f"/api/children/{cid}", f"/api/children/{cid}/reports",
                 f"/api/children/{cid}/devices", f"/api/children/{cid}/requests"):
        assert admin_client.get(path).status_code == 403, path
    assert admin_client.post("/api/children", json={"nickname": "X", "birth_year": 2017}).status_code == 403


def test_admin_creates_parent_who_can_then_log_in(admin_client, client, db):
    r = admin_client.post("/api/admin/parents", json=NEW)
    assert r.status_code == 201 and r.json()["email"] == "moi@ogk.lab" and r.json()["role"] == "parent"
    assert client.post("/api/auth/login", json=NEW).status_code == 200
    log = db.query(m.AuditLog).filter_by(action="account.create").one()
    assert log.actor == f"admin:{admin_client.parent_id}" and NEW["password"] not in (log.new_json or "")


def test_duplicate_email_409_and_weak_password_422(admin_client):
    assert admin_client.post("/api/admin/parents", json=NEW).status_code == 201
    assert admin_client.post("/api/admin/parents", json={**NEW, "email": "moi@ogk.lab"}).status_code == 409
    assert admin_client.post("/api/admin/parents", json={"email": "b@ogk.lab", "password": "ngan"}).status_code == 422
    assert admin_client.post("/api/admin/parents", json={"email": "khong-phai-email",
                                                         "password": "mat-khau-moi-99"}).status_code == 422


def test_list_shows_accounts_without_child_details(admin_client, device):
    rows = admin_client.get("/api/admin/parents").json()
    parent = next(r for r in rows if r["email"] == "ph@ogk.lab")
    assert set(parent) == {"id", "email", "role", "created_at", "children"} and parent["children"] == 1


def test_admin_can_read_me_and_log_out(admin_client):
    assert admin_client.get("/api/auth/me").json()["role"] == "admin"
    assert admin_client.post("/api/auth/logout").status_code == 204


def test_change_password(parent_client, client, app):
    from fastapi.testclient import TestClient
    old, new = "mat-khau-demo-1", "mat-khau-cua-rieng-toi"
    other = TestClient(app, base_url="https://testserver")
    other.post("/api/auth/login", json={"email": "ph@ogk.lab", "password": old})
    url = "/api/auth/password"
    assert parent_client.post(url, json={"old_password": "sai-mat-khau", "new_password": new}).status_code == 400
    assert parent_client.post(url, json={"old_password": old, "new_password": "ngan"}).status_code == 422
    assert parent_client.post(url, json={"old_password": old, "new_password": new}).status_code == 204
    assert parent_client.get("/api/auth/me").status_code == 200  # this session stays
    assert other.get("/api/auth/me").status_code == 401  # every other session is closed
    assert client.post("/api/auth/login", json={"email": "ph@ogk.lab", "password": old}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "ph@ogk.lab", "password": new}).status_code == 200
