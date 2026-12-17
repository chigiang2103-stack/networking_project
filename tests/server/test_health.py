import pytest


def test_health_returns_ok_and_server_time(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert "T" in r.json()["server_time"]


def test_missing_key_env_raises(monkeypatch):
    from app.config import load_settings

    monkeypatch.delenv("OGK_POLICY_SK", raising=False)
    with pytest.raises(RuntimeError, match="OGK_POLICY_SK"):
        load_settings()
