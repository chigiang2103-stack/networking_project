from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m

CommandType = Literal["lock_now", "unlock", "add_minutes", "take_break", "lift_limit", "wipe_local"]


def create(db: Session, device: m.Device, type: CommandType, minutes: int | None, now) -> m.Command:
    c = m.Command(device_id=device.id, type=type, minutes=minutes, created_at=now)
    db.add(c)
    db.commit()
    return c


def pending(db: Session, device_id: int) -> list[m.Command]:
    return list(db.scalars(select(m.Command).where(
        m.Command.device_id == device_id, m.Command.acked_at.is_(None)).order_by(m.Command.id)))


def mark_delivered(db: Session, ids: list[int], now) -> None:
    for c in db.scalars(select(m.Command).where(m.Command.id.in_(ids))):
        c.delivered_at = now
    db.commit()


def ack(db: Session, device_id: int, cmd_id: int, now) -> None:
    c = db.scalar(select(m.Command).where(m.Command.id == cmd_id, m.Command.device_id == device_id))
    if c is not None and c.acked_at is None:
        c.acked_at = now
        c.delivered_at = c.delivered_at or now
        db.commit()


def to_msg(c: m.Command) -> dict:
    return {"cmd_id": c.id, "type": c.type, "minutes": c.minutes}
