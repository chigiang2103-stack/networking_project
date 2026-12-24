import secrets
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .. import models as m
from ..config import Settings
from ..errors import AuthError, NotFound
from ..security import policy_sign, tokens
from . import audit

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_TTL = timedelta(minutes=10)
ACCESS_TTL = timedelta(minutes=15)


def _norm(code: str) -> str:
    return code.replace("-", "").strip().upper()


def create_code(db: Session, child: m.Child, created_by: int, now) -> str:
    raw = "".join(secrets.choice(CODE_ALPHABET) for _ in range(8))
    db.add(m.EnrollCode(code_hash=tokens.sha256_hex(raw), child_id=child.id,
                        created_by=created_by, expires_at=now + CODE_TTL,
                        guardian_confirmed=True))
    db.commit()
    return f"{raw[:4]}-{raw[4:]}"


def _issue_pair(device: m.Device, settings: Settings) -> tuple[str, str, str]:
    access = tokens.issue(settings.jwt_sk, "device", device.id, ACCESS_TTL)
    refresh, refresh_hash = tokens.new_opaque()
    return access, refresh, refresh_hash


def enroll(db: Session, code: str, fp_hash: str, name: str, settings: Settings, now,
           ip: str | None = None) -> dict:
    row = db.get(m.EnrollCode, tokens.sha256_hex(_norm(code)))
    if row is None or row.used_at is not None or row.expires_at <= now:
        raise ValueError("Mã ghép đôi không hợp lệ hoặc đã hết hạn")
    # atomic single use: only one concurrent enroll can flip used_at from NULL
    won = db.execute(update(m.EnrollCode).where(m.EnrollCode.code_hash == row.code_hash,
                                                m.EnrollCode.used_at.is_(None)).values(used_at=now))
    if won.rowcount != 1:
        raise ValueError("Mã ghép đôi không hợp lệ hoặc đã hết hạn")
    dev = m.Device(child_id=row.child_id, name=name, fingerprint_hash=fp_hash.lower(),
                   refresh_hash="")
    db.add(dev)
    db.flush()
    access, refresh, dev.refresh_hash = _issue_pair(dev, settings)
    # The enrollment row is the recorded guardian consent (NĐ 13/2023).
    audit.record(db, actor="system", action="device.enroll", child_id=row.child_id,
                 target=f"device:{dev.id}", ip=ip, new={"guardian_confirmed": True, "name": name})
    db.commit()
    return {"device_id": dev.id, "access_token": access, "refresh_token": refresh,
            "policy_pubkey": policy_sign.public_key_b64(settings.policy_sk),
            "server_time": now.strftime("%Y-%m-%dT%H:%M:%SZ")}


def rotate_refresh(db: Session, raw: str, settings: Settings, now, ip: str | None = None) -> dict:
    h = tokens.sha256_hex(raw)
    dev = db.scalar(select(m.Device).where(m.Device.refresh_hash == h))
    reused = None if dev else db.scalar(select(m.Device).where(m.Device.prev_refresh_hash == h))
    if reused is not None and reused.pending_jti:
        dev = reused  # the new pair was never used: the reply got lost, so this is a retry, not a theft
    if dev is not None and dev.revoked_at is None:
        access, refresh, dev.refresh_hash = _issue_pair(dev, settings)
        dev.prev_refresh_hash = h
        dev.pending_jti = tokens.verify(settings.jwt_sk, access, "device")["jti"]
        db.commit()
        return {"access_token": access, "refresh_token": refresh}
    if reused is not None and reused.revoked_at is None:
        reused.revoked_at = now
        audit.record(db, actor="system", action="device.refresh_reuse",
                     child_id=reused.child_id, target=f"device:{reused.id}", ip=ip)
        db.commit()
        err = AuthError("invalid")
        err.revoked_device_id = reused.id  # router closes the live socket
        raise err
    raise AuthError("invalid")


def get_owned_device(db: Session, owner_id: int, device_id: int) -> m.Device:
    dev = db.scalar(select(m.Device).join(m.Child, m.Child.id == m.Device.child_id)
                    .where(m.Device.id == device_id, m.Child.parent_id == owner_id))
    if dev is None:
        raise NotFound()
    return dev


def list_devices(db: Session, child_id: int) -> list[m.Device]:
    return list(db.scalars(select(m.Device).where(m.Device.child_id == child_id)
                           .order_by(m.Device.id)))


def latest_active(db: Session, child_id: int) -> m.Device | None:
    """The computer the child used last, among those still paired."""
    return db.scalars(select(m.Device).where(m.Device.child_id == child_id, m.Device.revoked_at.is_(None))
                      .order_by(m.Device.last_seen.desc().nulls_last(), m.Device.id.desc())).first()


def revoke(db: Session, dev: m.Device, actor: str, ip: str | None, now) -> None:
    if dev.revoked_at is None:
        dev.revoked_at = now
    audit.record(db, actor=actor, action="device.revoke", child_id=dev.child_id,
                 target=f"device:{dev.id}", ip=ip)
    db.commit()
