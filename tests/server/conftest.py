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
