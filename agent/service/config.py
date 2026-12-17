import json
from dataclasses import dataclass

_REQUIRED = ("server_url", "spki_sha256", "ca_file", "data_dir", "assets_dir")


@dataclass(frozen=True)
class AgentConfig:
    server_url: str
    spki_sha256: str
    ca_file: str
    data_dir: str
    assets_dir: str
    dns_port: int = 53
    local_port: int = 47600


def load_config(path: str) -> AgentConfig:
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    for k in _REQUIRED:
        if k not in raw:
            raise ValueError(f"config thiếu khóa bắt buộc: {k}")
    known = AgentConfig.__dataclass_fields__
    return AgentConfig(**{k: v for k, v in raw.items() if k in known})
