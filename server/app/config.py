import base64
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    db_url: str
    origin: str
    policy_sk: bytes
    jwt_sk: bytes
    data_key: bytes
    run_jobs: bool = True


def _key(name: str) -> bytes:
    raw = os.environ.get(name)
    if not raw:
        raise RuntimeError(f"Thiếu biến môi trường {name}")
    key = base64.b64decode(raw)
    if len(key) != 32:
        raise RuntimeError(f"{name} phải là base64 của 32 byte")
    return key


def load_settings() -> Settings:
    return Settings(
        db_url=os.environ.get("OGK_DB_URL", "sqlite:///./ogk.db"),
        origin=os.environ.get("OGK_ORIGIN", "https://ogk.lab"),
        policy_sk=_key("OGK_POLICY_SK"),
        jwt_sk=_key("OGK_JWT_SK"),
        data_key=_key("OGK_DATA_KEY"),
    )
