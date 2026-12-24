from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .. import models as m
from ..db import get_db
from . import tokens


def device_for_token(db: Session, jwt_sk: bytes, token: str) -> m.Device | None:
    """The active device behind an access token; None when the token is bad or the device was revoked."""
    try:
        claims = tokens.verify(jwt_sk, token, "device")
    except tokens.TokenError:
        return None
    dev = db.get(m.Device, int(claims["sub"]))
    if dev is None or dev.revoked_at is not None:
        return None
    if dev.pending_jti and dev.pending_jti == claims.get("jti"):
        dev.pending_jti = None  # the newest pair arrived: from now on the previous refresh token is a reuse
        db.commit()
    return dev


def current_device(request: Request, db: Session = Depends(get_db)) -> m.Device:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise HTTPException(401, "Thiếu token thiết bị")
    dev = device_for_token(db, request.app.state.settings.jwt_sk, auth[7:].strip())
    if dev is None:
        raise HTTPException(401, "Token không hợp lệ hoặc thiết bị đã bị thu hồi")
    return dev
