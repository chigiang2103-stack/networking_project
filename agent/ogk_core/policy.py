"""Policy verification (Ed25519 over canonical JSON) and expiry fallback."""
import base64
import json
from datetime import datetime, timedelta

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

DEFAULT_AUTHOR = "Chính sách mặc định"


def author_label(policy: dict) -> str:
    """Who set the rules, in words a child reads; never the raw actor id ("parent:1", "system")."""
    return "Bố/Mẹ" if "parent:" in str(policy.get("author", "")) else "OGK (luật mặc định)"


class PolicyRejected(Exception):
    pass


def canonical(body: dict) -> bytes:
    """Must match the server's canonical form byte for byte."""
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def verify_signature(pubkey_b64: str, body: dict, signature_b64: str) -> bool:
    try:
        Ed25519PublicKey.from_public_bytes(base64.b64decode(pubkey_b64)).verify(
            base64.b64decode(signature_b64), canonical(body))
        return True
    except (InvalidSignature, ValueError):
        return False


def accept(new_body: dict, signature: str, pubkey_b64: str, child_id: int, current_version: int) -> None:
    """Raise PolicyRejected unless signature, child_id and version (strictly newer) are all valid."""
    if not verify_signature(pubkey_b64, new_body, signature):
        raise PolicyRejected("sai chữ ký")
    if new_body.get("child_id") != child_id:
        raise PolicyRejected("sai child_id")
    if new_body.get("version", 0) <= current_version:
        raise PolicyRejected("phiên bản không mới hơn")


def effective(cached_body: dict | None, now: datetime, default_input: dict,
              confirmed: datetime | None = None) -> tuple[dict, bool]:
    """Return (policy, is_fallback). Fallback when no cache, or when both issued_at and the last time the
    server confirmed this version are older than expires_after_days."""
    if cached_body is not None:
        issued = datetime.fromisoformat(cached_body["issued_at"].replace("Z", ""))
        if now - max(issued, confirmed or issued) <= timedelta(days=cached_body.get("expires_after_days", 7)):
            return cached_body, False
    return {**default_input, "version": 0, "author": DEFAULT_AUTHOR}, True


def load_default(path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)
