import os
from datetime import timedelta

import pytest

from app.security import field_crypto, passwords, policy_sign, tokens


def test_password_hash_is_argon2id_and_verifies():
    h = passwords.hash_password("dung-mat-khau-10")
    assert h.startswith("$argon2id$")
    assert passwords.verify_password(h, "dung-mat-khau-10")
    assert not passwords.verify_password(h, "sai-mat-khau-10")


def test_password_policy_min_10():
    with pytest.raises(ValueError):
        passwords.check_password_policy("123456789")


def test_field_crypto_roundtrip_and_random_nonce():
    k = os.urandom(32)
    a, b = field_crypto.encrypt(k, "Bé An"), field_crypto.encrypt(k, "Bé An")
    assert a != b and field_crypto.decrypt(k, a) == "Bé An"


def test_token_wrong_typ_and_expired_rejected():
    sk = os.urandom(32)
    t = tokens.issue(sk, "device", 7, timedelta(minutes=15))
    assert tokens.verify(sk, t, "device")["sub"] == "7"
    with pytest.raises(tokens.TokenError):
        tokens.verify(sk, t, "kid_session")
    with pytest.raises(tokens.TokenError):
        tokens.verify(sk, tokens.issue(sk, "device", 7, timedelta(seconds=-1)), "device")


def test_policy_signature_detects_tamper():
    sk = os.urandom(32)
    body = {"version": 1, "quota": {"weekday_min": 90}}
    sig = policy_sign.sign(sk, body)
    pk = policy_sign.public_key_b64(sk)
    assert policy_sign.verify(pk, body, sig)
    assert not policy_sign.verify(pk, {**body, "version": 2}, sig)
