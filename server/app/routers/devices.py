from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as DbSession

from ..clock import utcnow
from ..db import get_db
from ..security.sessions_csrf import current_parent, current_parent_csrf
from ..services import children, enrollment

router = APIRouter()


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ") if t else None


@router.get("/api/children/{child_id}/devices")
def list_devices(child_id: int, parent=Depends(current_parent), db: DbSession = Depends(get_db)):
    children.get_child(db, parent.id, child_id)
    return [{"id": d.id, "name": d.name, "last_seen": _iso(d.last_seen),
             "applied_version": d.applied_version, "clock_skew_sec": d.clock_skew_sec,
             "revoked": d.revoked_at is not None}
            for d in enrollment.list_devices(db, child_id)]


@router.delete("/api/devices/{device_id}", status_code=204)
def delete_device(device_id: int, request: Request, parent=Depends(current_parent_csrf),
                  db: DbSession = Depends(get_db)):
    dev = enrollment.get_owned_device(db, parent.id, device_id)
    enrollment.revoke(db, dev, f"parent:{parent.id}",
                      request.client.host if request.client else None, utcnow())
