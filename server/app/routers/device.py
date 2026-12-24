from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session as DbSession

from .. import models as m
from ..clock import utcnow
from ..db import get_db
from ..errors import AuthError
from ..schemas import DeviceAuditIn, EventBatch, HeartbeatIn, KidRequestIn, UninstallIn
from .kid import make_link
from ..security.device_auth import current_device
from ..security.ratelimit import limit_auth
from ..services import accounts, audit, enrollment, events, heartbeat, policy
from ..services import requests as kid_requests

router = APIRouter(prefix="/api/device")


def _ip(request: Request):
    return request.client.host if request.client else None


@router.post("/heartbeat")
def post_heartbeat(body: HeartbeatIn, request: Request, dev=Depends(current_device),
                   db: DbSession = Depends(get_db)):
    return heartbeat.handle(db, dev, body, utcnow(), request.app.state.settings.data_key)


@router.get("/policy")
def get_policy(dev=Depends(current_device), db: DbSession = Depends(get_db)):
    return policy.as_out(policy.current(db, dev.child_id))


@router.post("/events")
def post_events(body: EventBatch, dev=Depends(current_device), db: DbSession = Depends(get_db)):
    accepted, duplicates = events.ingest(db, dev, body.events)
    return {"accepted": accepted, "duplicates": duplicates}


@router.post("/audit", status_code=204)
def post_audit(body: DeviceAuditIn, request: Request, dev=Depends(current_device),
               db: DbSession = Depends(get_db)):
    audit.record(db, actor=f"device:{dev.id}", action=body.action, child_id=dev.child_id,
                 target=f"device:{dev.id}", ip=_ip(request), new=body.detail)
    db.commit()


@router.post("/uninstall", dependencies=[Depends(limit_auth)])
async def uninstall(body: UninstallIn, request: Request, dev=Depends(current_device),
              db: DbSession = Depends(get_db)):
    child = db.get(m.Child, dev.child_id)
    owner = db.get(m.Parent, child.parent_id)
    try:
        accounts.confirm_uninstall(db, owner, dev, body.parent_password, utcnow(), _ip(request))
    except AuthError as e:
        if e.code == "locked":
            raise HTTPException(423, "Nhập sai nhiều lần, thử lại sau 15 phút") from e
        raise HTTPException(403, "Mật khẩu phụ huynh không đúng") from e
    audit.record(db, actor=f"device:{dev.id}", action="uninstall", child_id=dev.child_id,
                 target=f"device:{dev.id}", ip=_ip(request))
    enrollment.revoke(db, dev, f"device:{dev.id}", _ip(request), utcnow())
    await request.app.state.hub.close(dev.id)
    return {"ok": True}


@router.post("/requests")
def post_request(body: KidRequestIn, dev=Depends(current_device), db: DbSession = Depends(get_db)):
    try:
        r = kid_requests.create(db, dev, body.type, body.subject, body.minutes, utcnow())
    except kid_requests.TooMany as e:
        raise HTTPException(429, "Quá nhiều yêu cầu đang chờ") from e
    return {"id": r.id}


@router.post("/kid-link")
def kid_link(request: Request, dev=Depends(current_device)):
    return {"url": make_link(request.app.state.settings, dev.child_id)}
