from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..errors import AuthError
from ..security import passwords

MAX_FAILS = 5
LOCK = timedelta(minutes=15)
_DUMMY_HASH = passwords.hash_password("dummy-password-for-timing")


def create_parent(db: Session, email: str, password: str) -> m.Parent:
    passwords.check_password_policy(password)
    p = m.Parent(email=email.strip().lower(), pw_hash=passwords.hash_password(password))
    db.add(p)
    db.commit()
    return p


def authenticate(db: Session, email: str, password: str, now) -> m.Parent:
    p = db.scalar(select(m.Parent).where(m.Parent.email == email.strip().lower()))
    if p is None:
        passwords.verify_password(_DUMMY_HASH, password)  # equalise timing with a real account
        raise AuthError("invalid")
    if p.locked_until and p.locked_until > now:
        raise AuthError("locked")
    if not passwords.verify_password(p.pw_hash, password):
        p.failed_count += 1
        if p.failed_count >= MAX_FAILS:
            p.locked_until = now + LOCK
            p.failed_count = 0
        db.commit()
        raise AuthError("invalid")
    p.failed_count = 0
    db.commit()
    return p
