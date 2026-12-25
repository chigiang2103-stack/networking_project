from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as DbSession

from ..clock import utcnow
from ..db import get_db
from ..errors import Conflict
from ..schemas import CommandIn
from ..security.sessions_csrf import current_parent, current_parent_csrf
from ..services import audit, children, commands, enrollment

router = APIRouter()


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ") if t else None


@router.get("/api/children/{child_id}/devices")
def list_devices(child_id: int, parent=Depends(current_parent), db: DbSession = Depends(get_db)):
    children.get_child(db, parent.id, child_id)
    return [{"id": d.id, "name": d.name, "last_seen": _iso(d.last_seen),
             "applied_version": d.applied_version, "clock_skew_sec": d.clock_skew_sec, "paused": d.paused,
             "revoked": d.revoked_at is not None}
            for d in enrollment.list_devices(db, child_id)]


@router.delete("/api/devices/{device_id}", status_code=204)
async def delete_device(device_id: int, request: Request, parent=Depends(current_parent_csrf),
                  db: DbSession = Depends(get_db)):
    dev = enrollment.get_owned_device(db, parent.id, device_id)
    enrollment.revoke(db, dev, f"parent:{parent.id}",
                      request.client.host if request.client else None, utcnow())
    await request.app.state.hub.close(device_id)


@router.post("/api/devices/{device_id}/commands")
async def send_command(device_id: int, body: CommandIn, request: Request,
                       parent=Depends(current_parent_csrf), db: DbSession = Depends(get_db)):
    dev = enrollment.get_owned_device(db, parent.id, device_id)
    if dev.revoked_at is not None:
        raise Conflict("Thiết bị đã bị thu hồi")
    now = utcnow()
    cmd = commands.create(db, dev, body.type, body.minutes, now)
    audit.record(db, actor=f"parent:{parent.id}", action=f"command.{body.type}",
                 child_id=dev.child_id, target=f"device:{dev.id}",
                 ip=request.client.host if request.client else None)
    delivered = await request.app.state.hub.send(dev.id, commands.to_msg(cmd))
    if delivered:
        cmd.delivered_at = now
    db.commit()
    return {"id": cmd.id, "delivered": delivered}
