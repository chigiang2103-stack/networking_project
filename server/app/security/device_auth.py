from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .. import models as m
from ..db import get_db
from . import tokens


def current_device(request: Request, db: Session = Depends(get_db)) -> m.Device:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise HTTPException(401, "Thiếu token thiết bị")
    try:
        claims = tokens.verify(request.app.state.settings.jwt_sk, auth[7:].strip(), "device")
    except tokens.TokenError as e:
        raise HTTPException(401, "Token thiết bị không hợp lệ") from e
    dev = db.get(m.Device, int(claims["sub"]))
    if dev is None or dev.revoked_at is not None:
        raise HTTPException(401, "Thiết bị đã bị thu hồi")
    return dev
