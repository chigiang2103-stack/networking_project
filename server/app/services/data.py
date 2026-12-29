from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .. import models as m
from . import audit, children, commands


async def wipe_child(db: Session, owner_id: int, child_id: int, actor: str, ip: str | None,
                     hub, now) -> dict:
    child = children.get_child(db, owner_id, child_id)
    counts = {name: db.execute(delete(model).where(model.child_id == child.id)).rowcount
              for name, model in (("events", m.Event), ("requests", m.KidRequest),
                                  ("tasks", m.Task), ("daily_usage", m.DailyUsage))}
    audit.record(db, actor=actor, action="child.data_wipe", child_id=child.id,
                 target=f"child:{child.id}", ip=ip, new=counts)
    devs = list(db.scalars(select(m.Device).where(m.Device.child_id == child.id,
                                                  m.Device.revoked_at.is_(None))))
    cmds = [commands.create(db, d, "wipe_local", None, now) for d in devs]  # commits
    db.commit()
    for d, c in zip(devs, cmds):
        if await hub.send(d.id, commands.to_msg(c)):
            c.delivered_at = now
    db.commit()
    return counts
