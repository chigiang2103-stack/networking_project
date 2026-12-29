import asyncio
import logging
from datetime import timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from .. import models as m
from ..clock import utcnow

log = logging.getLogger(__name__)


def purge(db: Session, now, days: int = 90) -> dict[str, int]:
    cutoff = now - timedelta(days=days)
    out = {name: db.execute(delete(model).where(col < cutoff)).rowcount
           for name, model, col in (("event", m.Event, m.Event.ts),
                                    ("kid_request", m.KidRequest, m.KidRequest.created_at),
                                    ("task", m.Task, m.Task.created_at),
                                    ("command", m.Command, m.Command.created_at),
                                    ("audit_log", m.AuditLog, m.AuditLog.ts))}
    out["daily_usage"] = db.execute(
        delete(m.DailyUsage).where(m.DailyUsage.day < cutoff.date())).rowcount
    out["session"] = db.execute(delete(m.Session).where(m.Session.expires_at < now)).rowcount
    db.commit()
    return out


async def run_forever(app) -> None:
    while True:
        # shortcut: purge chạy đồng bộ trong event loop; đủ nhanh với dữ liệu cỡ lab.
        try:
            with app.state.SessionLocal() as db:
                purge(db, utcnow())
        except Exception:  # a transient SQLite error must not kill the job for good
            log.exception("retention purge failed")
        await asyncio.sleep(24 * 3600)
