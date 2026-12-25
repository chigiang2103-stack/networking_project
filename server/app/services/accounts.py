from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models as m
from ..errors import AuthError, Conflict
from ..security import passwords
from . import audit

MAX_FAILS = 5
LOCK = timedelta(minutes=15)
_DUMMY_HASH = passwords.hash_password("dummy-password-for-timing")


def create_parent(db: Session, email: str, password: str, role: str = "parent") -> m.Parent:
    passwords.check_password_policy(password)
    p = m.Parent(email=email.strip().lower(), pw_hash=passwords.hash_password(password), role=role)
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


def confirm_uninstall(db: Session, owner: m.Parent, device: m.Device, password: str, now, ip: str | None) -> None:
    """Parent password typed on the child's computer. Wrong tries stop uninstalling on that computer for a while and
    never lock the parent's own login; the audit log counts them, so the parent sees each one."""
    actor, action = f"device:{device.id}", "uninstall_denied"
    tries = db.scalar(select(func.count()).select_from(m.AuditLog).where(
        m.AuditLog.child_id == device.child_id, m.AuditLog.actor == actor, m.AuditLog.action == action,
        m.AuditLog.ts > now - LOCK))
    if tries >= MAX_FAILS:
        raise AuthError("locked")
    if not passwords.verify_password(owner.pw_hash, password):
        audit.record(db, actor=actor, action=action, child_id=device.child_id, target=actor, ip=ip)
        db.commit()
        raise AuthError("invalid")


def admin_create_parent(db: Session, admin: m.Parent, email: str, password: str, ip: str | None) -> m.Parent:
    try:
        p = create_parent(db, email, password)
    except IntegrityError as e:
        db.rollback()
        raise Conflict("Email này đã có tài khoản") from e
    audit.record(db, actor=f"admin:{admin.id}", action="account.create", target=f"parent:{p.id}", ip=ip,
                 new={"email": p.email})
    db.commit()
    return p


def list_accounts(db: Session) -> list[dict]:
    """Accounts and how many children each has; nothing about the children themselves."""
    rows = db.execute(select(m.Parent, func.count(m.Child.id)).outerjoin(m.Child, m.Child.parent_id == m.Parent.id)
                      .group_by(m.Parent.id).order_by(m.Parent.id))
    return [to_out(p, n) for p, n in rows]


def to_out(p: m.Parent, children: int) -> dict:
    return {"id": p.id, "email": p.email, "role": p.role, "created_at": p.created_at, "children": children}


def change_password(db: Session, account: m.Parent, keep_session: str, old: str, new: str, now,
                    ip: str | None) -> None:
    passwords.check_password_policy(new)
    authenticate(db, account.email, old, now)  # wrong guesses count towards the same lock as login
    account.pw_hash = passwords.hash_password(new)
    db.execute(delete(m.Session).where(m.Session.parent_id == account.id, m.Session.id_hash != keep_session))
    audit.record(db, actor=f"{account.role}:{account.id}", action="account.password",
                 target=f"parent:{account.id}", ip=ip)
    db.commit()
