import hmac
from datetime import timedelta

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session as DbSession

from .. import models as m
from ..clock import utcnow
from ..db import get_db
from .tokens import new_opaque, sha256_hex

SESSION_COOKIE = "ogk_session"
SESSION_TTL = timedelta(hours=12)


def create_session(db: DbSession, parent_id: int, ip: str, now) -> tuple[str, str]:
    raw, h = new_opaque()
    csrf, _ = new_opaque()
    db.add(m.Session(id_hash=h, parent_id=parent_id, csrf_token=csrf, ip=ip,
                     expires_at=now + SESSION_TTL))
    db.commit()
    return raw, csrf


def destroy_session(db: DbSession, raw: str) -> None:
    row = db.get(m.Session, sha256_hex(raw))
    if row:
        db.delete(row)
        db.commit()


def _load(request: Request, db: DbSession) -> tuple[m.Parent, m.Session]:
    raw = request.cookies.get(SESSION_COOKIE)
    row = db.get(m.Session, sha256_hex(raw)) if raw else None
    if row is None or row.expires_at <= utcnow():
        raise HTTPException(401, "Chưa đăng nhập")
    parent = db.get(m.Parent, row.parent_id)
    if parent is None:
        raise HTTPException(401, "Chưa đăng nhập")
    return parent, row


def current_account(request: Request, db: DbSession = Depends(get_db)) -> m.Parent:
    """Whoever is logged in, parent or admin."""
    return _load(request, db)[0]


def current_session(request: Request, db: DbSession = Depends(get_db)) -> m.Session:
    return _load(request, db)[1]


def current_account_csrf(request: Request, db: DbSession = Depends(get_db)) -> m.Parent:
    parent, row = _load(request, db)
    sent = request.headers.get("x-csrf-token", "")
    if not hmac.compare_digest(sent.encode(), row.csrf_token.encode()):
        raise HTTPException(403, "CSRF token không hợp lệ")
    if request.headers.get("origin") != request.app.state.settings.origin:
        raise HTTPException(403, "Origin không hợp lệ")
    return parent


def _need(role: str, account: m.Parent) -> m.Parent:
    if account.role != role:
        raise HTTPException(403, "Tài khoản này không có quyền dùng chức năng này")
    return account


def current_parent(account: m.Parent = Depends(current_account)) -> m.Parent:
    return _need("parent", account)


def current_parent_csrf(account: m.Parent = Depends(current_account_csrf)) -> m.Parent:
    return _need("parent", account)


def current_admin(account: m.Parent = Depends(current_account)) -> m.Parent:
    return _need("admin", account)


def current_admin_csrf(account: m.Parent = Depends(current_account_csrf)) -> m.Parent:
    return _need("admin", account)
