from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..clock import utcnow
from ..db import Base


class Event(Base):
    __tablename__ = "event"
    __table_args__ = (Index("ix_event_child_ts", "child_id", "ts"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    idem_key: Mapped[str] = mapped_column(String(36), unique=True)
    ts: Mapped[datetime] = mapped_column(DateTime)
    device_id: Mapped[int] = mapped_column(ForeignKey("device.id", ondelete="CASCADE"))
    child_id: Mapped[int] = mapped_column(ForeignKey("child.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(24))
    subject: Mapped[str] = mapped_column(String(253))
    duration_sec: Mapped[int | None]
    policy_id: Mapped[int | None]


class KidRequest(Base):
    __tablename__ = "kid_request"
    id: Mapped[int] = mapped_column(primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child.id", ondelete="CASCADE"))
    device_id: Mapped[int] = mapped_column(ForeignKey("device.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(16))
    subject: Mapped[str] = mapped_column(String(253))
    minutes: Mapped[int | None]
    status: Mapped[str] = mapped_column(String(16), default="pending")
    reply_enc: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)


class Task(Base):
    __tablename__ = "task"
    id: Mapped[int] = mapped_column(primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(8))
    minutes: Mapped[int]
    status: Mapped[str] = mapped_column(String(8), default="open")  # open -> done (child) -> approved (parent)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    done_at: Mapped[datetime | None] = mapped_column(DateTime)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    actor: Mapped[str]
    ip: Mapped[str | None]
    action: Mapped[str]
    # no FK: audit rows must outlive a deleted child
    child_id: Mapped[int | None] = mapped_column(index=True)
    target: Mapped[str] = mapped_column(default="")
    old_json: Mapped[str | None] = mapped_column(Text)
    new_json: Mapped[str | None] = mapped_column(Text)
