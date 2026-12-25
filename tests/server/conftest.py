import os

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app import models  # noqa: F401  (register tables)
from app.db import Base
from app.main import create_app


@pytest.fixture
def settings():
    return Settings(
        db_url="sqlite://",
        origin="https://testserver",
        policy_sk=os.urandom(32),
        jwt_sk=os.urandom(32),
        data_key=os.urandom(32),
        run_jobs=False,
    )


@pytest.fixture
def app(settings):
    app = create_app(settings)
    Base.metadata.create_all(app.state.SessionLocal.kw["bind"])
    return app


@pytest.fixture
def client(app):
    return TestClient(app, base_url="https://testserver")


@pytest.fixture
def db(app):
    with app.state.SessionLocal() as s:
        yield s


@pytest.fixture
def make_parent(db):
    """Callable (email, password) -> Parent, bound to the test db."""
    from app.services import accounts

    def _make(email="ph@ogk.lab", password="mat-khau-demo-1", **kw):
        return accounts.create_parent(db, email, password, **kw)

    return _make


def _logged_in(app, make_parent, email, password, **kw):
    parent = make_parent(email, password, **kw)
    c = TestClient(app, base_url="https://testserver")
    r = c.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    c.headers.update({"X-CSRF-Token": r.json()["csrf_token"], "Origin": "https://testserver"})
    c.parent_id = parent.id
    return c


@pytest.fixture
def parent_client(app, make_parent):
    return _logged_in(app, make_parent, "ph@ogk.lab", "mat-khau-demo-1")


@pytest.fixture
def other_parent_client(app, make_parent):
    return _logged_in(app, make_parent, "khac@ogk.lab", "mat-khau-demo-2")


@pytest.fixture
def admin_client(app, make_parent):
    return _logged_in(app, make_parent, "qt@ogk.lab", "mat-khau-demo-3", role="admin")


FP = "a" * 64


@pytest.fixture
def device(parent_client):
    """A fully enrolled device (via the API) of a fresh child of parent_client."""
    cid = parent_client.post("/api/children", json={"nickname": "An", "birth_year": 2017}).json()["id"]
    code = parent_client.post(f"/api/children/{cid}/enroll-codes",
                              json={"guardian_confirmed": True}).json()["code"]
    r = parent_client.post("/api/enroll", json={"code": code, "fp_hash": FP, "device_name": "PC-An"})
    assert r.status_code == 200, r.text
    j = r.json()
    return {"device_id": j["device_id"], "child_id": cid, "access": j["access_token"],
            "refresh": j["refresh_token"], "headers": {"Authorization": f"Bearer {j['access_token']}"}}
