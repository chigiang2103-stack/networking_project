import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models as m
from ..errors import Conflict
from ..security import policy_sign

# server/app/services/policy.py -> repo root
_DEFAULT = Path(__file__).resolve().parents[3] / "data" / "default_policy.json"


def load_default_input() -> dict:
    return json.loads(_DEFAULT.read_text(encoding="utf-8"))


def current(db: Session, child_id: int) -> m.Policy:
    return db.scalars(select(m.Policy).where(m.Policy.child_id == child_id)
                      .order_by(m.Policy.version.desc())).first()


def create_version(db: Session, child: m.Child, data: dict, author: str, sk: bytes, now,
                   base_version: int | None = None) -> m.Policy:
    """Flushes only; the caller commits (so audit shares the transaction)."""
    cur = current(db, child.id)
    cur_v = cur.version if cur else 0
    if base_version is not None and base_version != cur_v:
        raise Conflict("Chính sách đã được thay đổi ở nơi khác, hãy tải lại")
    body = {**data, "schema": 1, "child_id": child.id, "version": cur_v + 1,
            "issued_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "expires_after_days": 7,
            "author": author}
    p = m.Policy(child_id=child.id, version=cur_v + 1,
                 body_json=json.dumps(body, ensure_ascii=False, sort_keys=True),
                 signature=policy_sign.sign(sk, body), created_by=author, created_at=now)
    db.add(p)
    try:
        db.flush()
    except IntegrityError as e:
        db.rollback()
        raise Conflict("Chính sách đã được thay đổi ở nơi khác, hãy tải lại") from e
    return p


def as_out(p: m.Policy) -> dict:
    return {"version": p.version, "body": json.loads(p.body_json), "signature": p.signature}
