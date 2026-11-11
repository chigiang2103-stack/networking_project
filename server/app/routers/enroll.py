from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session as DbSession

from ..clock import utcnow
from ..errors import AuthError
from ..db import get_db
from ..schemas import EnrollCodeIn, EnrollIn, RefreshIn
from ..security.ratelimit import limit_auth
from ..security.sessions_csrf import current_parent_csrf
from ..services import children, enrollment

router = APIRouter()


@router.post("/api/children/{child_id}/enroll-codes")
def make_code(child_id: int, body: EnrollCodeIn, parent=Depends(current_parent_csrf),
              db: DbSession = Depends(get_db)):
    child = children.get_child(db, parent.id, child_id)
    now = utcnow()
    code = enrollment.create_code(db, child, parent.id, now)
    return {"code": code, "expires_at": (now + enrollment.CODE_TTL).strftime("%Y-%m-%dT%H:%M:%SZ")}


@router.post("/api/enroll", dependencies=[Depends(limit_auth)])
def enroll(body: EnrollIn, request: Request, db: DbSession = Depends(get_db)):
    try:
        return enrollment.enroll(db, body.code, body.fp_hash, body.device_name,
                                 request.app.state.settings, utcnow(),
                                 request.client.host if request.client else None)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e


@router.post("/api/device/token/refresh")
async def refresh(body: RefreshIn, request: Request, db: DbSession = Depends(get_db)):
    try:
        return enrollment.rotate_refresh(db, body.refresh_token, request.app.state.settings,
                                         utcnow(), request.client.host if request.client else None)
    except AuthError as e:
        if getattr(e, "revoked_device_id", None):
            await request.app.state.hub.close(e.revoked_device_id)
        raise
