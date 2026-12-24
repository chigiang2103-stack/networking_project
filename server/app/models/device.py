from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from ..clock import utcnow
from ..db import Base


class Device(Base):
    __tablename__ = "device"
    id: Mapped[int] = mapped_column(primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(64))
    fingerprint_hash: Mapped[str] = mapped_column(String(64))
    refresh_hash: Mapped[str] = mapped_column(String(64))
    prev_refresh_hash: Mapped[str | None] = mapped_column(String(64))
    # jti of the access token sent with the newest refresh token, until the device first uses it
    pending_jti: Mapped[str | None] = mapped_column(String(32))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_seen: Mapped[datetime | None] = mapped_column(DateTime)
    applied_version: Mapped[int | None]
    clock_skew_sec: Mapped[int | None]
    paused: Mapped[bool] = mapped_column(default=False)  # control stopped: the tray icon cannot be shown (NT1)


class EnrollCode(Base):
    __tablename__ = "enroll_code"
    code_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child.id", ondelete="CASCADE"))
    created_by: Mapped[int]
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    used_at: Mapped[datetime | None] = mapped_column(DateTime)
    guardian_confirmed: Mapped[bool]


class Command(Base):
    __tablename__ = "command"
    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[int] = mapped_column(ForeignKey("device.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(16))
    minutes: Mapped[int | None]
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime)
    acked_at: Mapped[datetime | None] = mapped_column(DateTime)


class DailyUsage(Base):
    __tablename__ = "daily_usage"
    device_id: Mapped[int] = mapped_column(
        ForeignKey("device.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    child_id: Mapped[int] = mapped_column(ForeignKey("child.id", ondelete="CASCADE"))
    used_sec: Mapped[int] = mapped_column(default=0)
    groups_json: Mapped[str | None]  # {"game": 1200, …} seconds per group, from the heartbeat
