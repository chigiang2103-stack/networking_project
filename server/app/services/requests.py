import json
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models as m
from ..config import Settings
from ..errors import Conflict, NotFound
from ..security import field_crypto
from . import audit, children, commands, enrollment, policy

MAX_PENDING = 20


class TooMany(Exception):
    pass


_POLICY_KEYS = ("quota", "schedule", "apps", "domains")


def create(db: Session, device: m.Device, type: Literal["more_time", "wrong_block"],
           subject: str, minutes: int | None, now) -> m.KidRequest:
    if type == "more_time" and (minutes is None or not 5 <= minutes <= 120):
        raise ValueError("more_time cần 5..120 phút")
    pending = db.scalar(select(func.count()).where(m.KidRequest.device_id == device.id,
                                                   m.KidRequest.status == "pending"))
    if pending >= MAX_PENDING:
        raise TooMany()
    r = m.KidRequest(child_id=device.child_id, device_id=device.id, type=type, subject=subject,
                     minutes=minutes, created_at=now)
    db.add(r)
    db.commit()
    return r


def list_for_child(db: Session, owner_id: int, child_id: int, status: str | None) -> list[m.KidRequest]:
    children.get_child(db, owner_id, child_id)
    q = select(m.KidRequest).where(m.KidRequest.child_id == child_id)
    if status:
        q = q.where(m.KidRequest.status == status)
    return list(db.scalars(q.order_by(m.KidRequest.id.desc())))


def to_out(r: m.KidRequest, data_key: bytes) -> dict:
    iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%SZ") if t else None  # noqa: E731
    return {"id": r.id, "type": r.type, "subject": r.subject, "minutes": r.minutes,
            "status": r.status,
            "reply": field_crypto.decrypt(data_key, r.reply_enc) if r.reply_enc else None,
            "created_at": iso(r.created_at), "resolved_at": iso(r.resolved_at)}


async def resolve(db: Session, owner_id: int, req_id: int, status: Literal["approved", "denied"],
                  reply: str | None, minutes: int | None, settings: Settings, hub, now,
                  ip: str | None = None) -> m.KidRequest:
    req = db.scalar(select(m.KidRequest).join(m.Child, m.Child.id == m.KidRequest.child_id)
                    .where(m.KidRequest.id == req_id, m.Child.parent_id == owner_id))
    if req is None:
        raise NotFound()
    if req.status != "pending":
        raise Conflict("Yêu cầu đã được xử lý")
    more_time = status == "approved" and req.type == "more_time"
    if more_time:
        dev = db.get(m.Device, req.device_id)
        if dev.revoked_at is not None:  # asked on a machine that was removed since
            dev = enrollment.latest_active(db, req.child_id)
        if dev is None:
            raise Conflict("Bé không còn máy nào được ghép đôi nên chưa cho thêm giờ được")
    req.status = status
    req.resolved_at = now
    if reply:
        req.reply_enc = field_crypto.encrypt(settings.data_key, reply)
    actor = f"parent:{owner_id}"
    audit.record(db, actor=actor, action="request.resolve", child_id=req.child_id,
                 target=f"request:{req.id}", ip=ip, new={"status": status, "type": req.type})
    push, changed = None, None
    if more_time:
        cmd = commands.create(db, dev, "add_minutes", minutes or req.minutes, now)  # commits
        push = (dev.id, commands.to_msg(cmd), cmd)
    elif status == "approved" and req.type == "wrong_block":
        child = children.get_child(db, owner_id, req.child_id)
        cur = policy.current(db, child.id)
        data = {k: v for k, v in json.loads(cur.body_json).items() if k in _POLICY_KEYS}
        if req.subject not in data["domains"]["allow"]:
            data["domains"]["allow"].append(req.subject)
        new = policy.create_version(db, child, data, actor, settings.policy_sk, now)
        audit.record(db, actor=actor, action="policy.update", child_id=child.id,
                     target=f"policy v{new.version}", ip=ip)
        changed = new.version
    db.commit()
    if changed:  # after the commit: the machine fetches the policy the moment it hears about it
        for d in enrollment.list_devices(db, req.child_id):
            if d.revoked_at is None:
                await hub.send(d.id, {"type": "policy_changed", "version": changed})
    if push:
        if await hub.send(push[0], push[1]):
            push[2].delivered_at = now
            db.commit()
    return req
