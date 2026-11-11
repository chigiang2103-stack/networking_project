import base64
import json
from datetime import datetime

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from ogk_core.policy import canonical

SK = Ed25519PrivateKey.generate()
PUB_B64 = base64.b64encode(SK.public_key().public_bytes(
    serialization.Encoding.Raw, serialization.PublicFormat.Raw)).decode()


def signed(version=2, child_id=3, issued="2026-11-11T02:00:00Z", **over):
    body = {"schema": 1, "child_id": child_id, "version": version, "issued_at": issued,
            "expires_after_days": 7, "author": "Mẹ (parent:1)",
            "quota": {"weekday_min": 60, "weekend_min": 60, "groups": {}},
            "schedule": ["1" * 48] * 7,
            "apps": {"block": [], "allow": [], "group_of": {}},
            "domains": {"block": [], "allow": [], "block_categories": [], "safesearch": False,
                        "block_doh": False}, **over}
    return body, base64.b64encode(SK.sign(canonical(body))).decode()
