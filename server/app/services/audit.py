import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..clock import utcnow


def _dump(v: dict | None) -> str | None:
    return None if v is None else json.dumps(v, ensure_ascii=False, sort_keys=True)


def record(db: Session, *, actor: str, action: str, child_id: int | None = None,
           target: str = "", ip: str | None = None, old: dict | None = None,
           new: dict | None = None) -> None:
    """Adds a row; the caller commits so it shares the caller's transaction."""
    db.add(m.AuditLog(ts=utcnow(), actor=actor, ip=ip, action=action, child_id=child_id,
                      target=target, old_json=_dump(old), new_json=_dump(new)))


def list_for_child(db: Session, child_id: int, page: int, size: int = 50):
    rows = db.scalars(
        select(m.AuditLog).where(m.AuditLog.child_id == child_id)
        .order_by(m.AuditLog.id.desc()).offset((page - 1) * size).limit(size + 1)
    ).all()
    return list(rows[:size]), len(rows) > size
