import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def encrypt(key: bytes, plaintext: str) -> str:
    nonce = os.urandom(12)
    ct = AESGCM(key).encrypt(nonce, plaintext.encode(), None)
    return base64.urlsafe_b64encode(nonce + ct).decode()


def decrypt(key: bytes, token: str) -> str:
    raw = base64.urlsafe_b64decode(token)
    return AESGCM(key).decrypt(raw[:12], raw[12:], None).decode()
