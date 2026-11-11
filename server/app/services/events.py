from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from .. import models as m
from ..schemas import EventIn


def ingest(db: Session, device: m.Device, events: list[EventIn]) -> tuple[int, int]:
    accepted = 0
    for e in events:
        # device_id/child_id come from the token, never from the body.
        r = db.execute(insert(m.Event).values(
            idem_key=str(e.idem_key), ts=e.ts, device_id=device.id, child_id=device.child_id,
            type=e.type, subject=e.subject, duration_sec=e.duration_sec, policy_id=e.policy_id,
        ).on_conflict_do_nothing(index_elements=["idem_key"]))
        accepted += r.rowcount
    db.commit()
    return accepted, len(events) - accepted
