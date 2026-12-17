from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models as m
from ..config import Settings
from ..errors import NotFound
from ..security import field_crypto
from . import audit, policy


def get_child(db: Session, owner_id: int, child_id: int) -> m.Child:
    c = db.scalar(select(m.Child).where(m.Child.id == child_id, m.Child.parent_id == owner_id))
    if c is None:
        raise NotFound()
    return c


def _check_age(birth_year: int, now) -> None:
    if now.year - birth_year >= 18:
        raise ValueError("Chỉ hỗ trợ trẻ dưới 18 tuổi")


def create_child(db: Session, owner_id: int, nickname: str, birth_year: int,
                 settings: Settings, now) -> m.Child:
    _check_age(birth_year, now)
    c = m.Child(parent_id=owner_id, nickname_enc=field_crypto.encrypt(settings.data_key, nickname),
                birth_year=birth_year, created_at=now)
    db.add(c)
    db.flush()
    policy.create_version(db, c, policy.load_default_input(), "system", settings.policy_sk, now)
    db.commit()
    return c


def list_children(db: Session, owner_id: int) -> list[m.Child]:
    return list(db.scalars(select(m.Child).where(m.Child.parent_id == owner_id)
                           .order_by(m.Child.id)))


def update_child(db: Session, owner_id: int, child_id: int, settings: Settings, now,
                 nickname: str | None = None, birth_year: int | None = None) -> m.Child:
    c = get_child(db, owner_id, child_id)
    if birth_year is not None:
        _check_age(birth_year, now)
        c.birth_year = birth_year
    if nickname is not None:
        c.nickname_enc = field_crypto.encrypt(settings.data_key, nickname)
    db.commit()
    return c


def delete_child(db: Session, owner_id: int, child_id: int, ip: str | None = None) -> None:
    c = get_child(db, owner_id, child_id)
    audit.record(db, actor=f"parent:{owner_id}", action="child.delete", child_id=c.id,
                 ip=ip)
    db.delete(c)
    db.commit()


def to_out(c: m.Child, settings: Settings) -> dict:
    return {"id": c.id, "nickname": field_crypto.decrypt(settings.data_key, c.nickname_enc),
            "birth_year": c.birth_year,
            "consent_at": c.consent_at.strftime("%Y-%m-%dT%H:%M:%SZ") if c.consent_at else None}
