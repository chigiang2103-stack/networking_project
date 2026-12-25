import json
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..schemas import HeartbeatIn
from ..security import field_crypto
from . import commands, policy, reports


def handle(db: Session, device: m.Device, hb: HeartbeatIn, now, data_key: bytes) -> dict:
    device.last_seen = now
    device.applied_version = hb.policy_version
    device.paused = hb.state == "paused"
    device.clock_skew_sec = round((hb.wall_time - now).total_seconds())
    row = db.get(m.DailyUsage, (device.id, hb.day))
    if row is None:
        row = m.DailyUsage(device_id=device.id, day=hb.day, child_id=device.child_id,
                           used_sec=hb.used_today_sec)
        db.add(row)
    else:
        row.used_sec = hb.used_today_sec
    if hb.groups_sec:
        row.groups_json = json.dumps(hb.groups_sec, sort_keys=True)
    for cmd_id in hb.acks:
        commands.ack(db, device.id, cmd_id, now)  # only this device's commands
    pend = commands.pending(db, device.id, now)
    ids = [c.id for c in pend]
    replies = db.scalars(select(m.KidRequest).where(
        m.KidRequest.device_id == device.id, m.KidRequest.resolved_at >= now - timedelta(hours=24)))
    out = {"latest_version": policy.current(db, device.child_id).version,
           "server_time": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
           "elsewhere": reports.elsewhere(db, device, hb.day),
           "commands": [commands.to_msg(c) for c in pend],
           "replies": [{"id": r.id, "status": r.status,
                        "reply": field_crypto.decrypt(data_key, r.reply_enc) if r.reply_enc else None}
                       for r in replies]}
    if ids:
        commands.mark_delivered(db, ids, now)  # commits
    else:
        db.commit()
    return out
