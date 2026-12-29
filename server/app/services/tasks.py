from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from .. import models as m
from ..errors import Conflict, NotFound
from . import audit, children, commands, enrollment

MAX_UNFINISHED = 20
REWARDED = "Nhiệm vụ này đã được thưởng rồi"


def to_out(t: m.Task) -> dict:
    iso = lambda v: v.strftime("%Y-%m-%dT%H:%M:%SZ") if v else None  # noqa: E731
    return {"id": t.id, "title": t.title, "kind": t.kind, "minutes": t.minutes, "status": t.status,
            "created_at": iso(t.created_at), "done_at": iso(t.done_at), "resolved_at": iso(t.resolved_at)}


def list_for_child(db: Session, child_id: int) -> list[m.Task]:
    """Unfinished first, so the limit only ever cuts off old rewarded ones."""
    return list(db.scalars(select(m.Task).where(m.Task.child_id == child_id)
                           .order_by(m.Task.status == "approved", m.Task.id.desc()).limit(50)))


def create(db: Session, owner_id: int, child_id: int, title: str, kind: str, minutes: int, now,
           ip: str | None = None) -> m.Task:
    children.get_child(db, owner_id, child_id)
    unfinished = db.scalar(select(func.count()).where(m.Task.child_id == child_id, m.Task.status != "approved"))
    if unfinished >= MAX_UNFINISHED:
        raise Conflict(f"Bé đang có {MAX_UNFINISHED} nhiệm vụ chưa xong, hãy xác nhận hoặc xóa bớt trước")
    t = m.Task(child_id=child_id, title=title, kind=kind, minutes=minutes, created_at=now)
    db.add(t)
    db.flush()
    audit.record(db, actor=f"parent:{owner_id}", action="task.create", child_id=child_id, target=f"task:{t.id}",
                 ip=ip, new={"title": title, "kind": kind, "minutes": minutes})
    db.commit()
    return t


def _owned(db: Session, owner_id: int, task_id: int) -> m.Task:
    t = db.scalar(select(m.Task).join(m.Child, m.Child.id == m.Task.child_id)
                  .where(m.Task.id == task_id, m.Child.parent_id == owner_id))
    if t is None:
        raise NotFound()
    return t


def _move(db: Session, t: m.Task, allowed: tuple[str, ...], **values) -> bool:
    """Conditional update: of two requests that arrive together only one moves the task, so a rewarded
    task can neither be rewarded again nor become unfinished again."""
    return db.execute(update(m.Task).where(m.Task.id == t.id, m.Task.status.in_(allowed))
                      .values(**values)).rowcount == 1


def mark_done(db: Session, child_id: int, task_id: int, now) -> m.Task:
    t = db.scalar(select(m.Task).where(m.Task.id == task_id, m.Task.child_id == child_id))
    if t is None:
        raise NotFound()
    if not _move(db, t, ("open",), status="done", done_at=now):
        raise Conflict("Nhiệm vụ này không còn chờ em làm nữa")
    audit.record(db, actor=f"child:{child_id}", action="task.done", child_id=child_id, target=f"task:{t.id}",
                 new={"title": t.title})
    db.commit()
    return t


def send_back(db: Session, owner_id: int, task_id: int, ip: str | None = None) -> m.Task:
    t = _owned(db, owner_id, task_id)
    if not _move(db, t, ("done",), status="open", done_at=None):
        raise Conflict(REWARDED if t.status == "approved" else "Bé chưa báo làm xong nhiệm vụ này")
    audit.record(db, actor=f"parent:{owner_id}", action="task.return", child_id=t.child_id, target=f"task:{t.id}",
                 ip=ip, new={"title": t.title})
    db.commit()
    return t


async def approve(db: Session, owner_id: int, task_id: int, hub, now, ip: str | None = None) -> tuple[m.Task, bool]:
    """Returns the task and whether the minutes reached the computer right away."""
    t = _owned(db, owner_id, task_id)
    if not _move(db, t, ("open", "done"), status="approved", resolved_at=now):
        raise Conflict(REWARDED)
    dev = enrollment.latest_active(db, t.child_id)
    if dev is None:
        db.rollback()
        raise Conflict("Bé không còn máy nào được ghép đôi nên chưa cho thêm giờ được")
    audit.record(db, actor=f"parent:{owner_id}", action="task.approve", child_id=t.child_id, target=f"task:{t.id}",
                 ip=ip, new={"title": t.title, "minutes": t.minutes})
    cmd = commands.create(db, dev, "add_minutes", t.minutes, now)  # commits all three together
    delivered = await hub.send(dev.id, commands.to_msg(cmd))
    if delivered:
        cmd.delivered_at = now
        db.commit()
    return t, delivered


def remove(db: Session, owner_id: int, task_id: int, ip: str | None = None) -> None:
    t = _owned(db, owner_id, task_id)
    if db.execute(delete(m.Task).where(m.Task.id == t.id, m.Task.status != "approved")).rowcount != 1:
        raise Conflict(REWARDED)
    audit.record(db, actor=f"parent:{owner_id}", action="task.delete", child_id=t.child_id, target=f"task:{t.id}",
                 ip=ip, old={"title": t.title, "kind": t.kind, "minutes": t.minutes})
    db.commit()
