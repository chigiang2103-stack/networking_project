import os

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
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
    return create_app(settings)


@pytest.fixture
def client(app):
    return TestClient(app, base_url="https://testserver")


@pytest.fixture
def db(app):
    with app.state.SessionLocal() as s:
        yield s
