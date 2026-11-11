"""F2: app matching, hash first then name."""
import hashlib
from dataclasses import dataclass


@dataclass
class AppDecision:
    blocked: bool
    group: str | None = None
    reason: str | None = None


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _hit(rules: list[dict], name: str, sha: str | None) -> bool:
    return any((sha and r.get("sha256") and r["sha256"].lower() == sha) or
               (r.get("name") and r["name"].lower() == name) for r in rules)


def match_app(name: str, sha256: str | None, policy_body: dict) -> AppDecision:
    """allow beats block; hash match is independent of file name."""
    name, sha = name.lower(), sha256.lower() if sha256 else None
    apps = policy_body["apps"]
    group = apps.get("group_of", {}).get(sha) if sha else None
    if _hit(apps.get("allow", []), name, sha):
        return AppDecision(False, group)
    if _hit(apps.get("block", []), name, sha):
        return AppDecision(True, group, "Ứng dụng này đã bị phụ huynh chặn")
    return AppDecision(False, group)
