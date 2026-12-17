import base64
import json

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat


def canonical(body: dict) -> bytes:
    return json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def sign(sk: bytes, body: dict) -> str:
    return base64.b64encode(Ed25519PrivateKey.from_private_bytes(sk).sign(canonical(body))).decode()


def public_key_b64(sk: bytes) -> str:
    pub = Ed25519PrivateKey.from_private_bytes(sk).public_key()
    return base64.b64encode(pub.public_bytes(Encoding.Raw, PublicFormat.Raw)).decode()


def verify(pk_b64: str, body: dict, sig: str) -> bool:
    try:
        Ed25519PublicKey.from_public_bytes(base64.b64decode(pk_b64)).verify(
            base64.b64decode(sig), canonical(body)
        )
        return True
    except (InvalidSignature, ValueError):
        return False
