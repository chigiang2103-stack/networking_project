import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


class TokenError(Exception):
    pass


def _priv(sk: bytes) -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(sk)


def issue(sk: bytes, typ: str, sub: int, ttl: timedelta) -> str:
    now = datetime.now(timezone.utc)
    claims = {"typ": typ, "sub": str(sub), "iat": now, "exp": now + ttl, "jti": uuid.uuid4().hex}
    return jwt.encode(claims, _priv(sk), algorithm="EdDSA")


def verify(sk: bytes, token: str, typ: str) -> dict:
    pub = _priv(sk).public_key()
    try:
        claims = jwt.decode(token, pub, algorithms=["EdDSA"], options={"require": ["exp", "sub"]})
    except jwt.PyJWTError as e:
        raise TokenError(str(e)) from e
    if claims.get("typ") != typ:
        raise TokenError("wrong token type")
    return claims


def sha256_hex(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def new_opaque() -> tuple[str, str]:
    raw = secrets.token_urlsafe(32)
    return raw, sha256_hex(raw)
