"""Seed demo data / generate keys. Run from server/: `python seed.py [--gen-env | --demo-data | --new-passwords]`."""
import base64
import csv
import json
import os
import secrets
import sys
import uuid
from datetime import datetime, time, timedelta
from pathlib import Path

from sqlalchemy import delete, select

from app import models as m
from app.clock import utcnow, vn_day
from app.config import load_settings
from app.db import make_sessionmaker
from app.security import passwords
from app.services import accounts, audit, children, enrollment, requests, tasks

DEMO_EMAIL, DEMO_PASSWORD = "demo@ogk.lab", "Demo-OGK-2026"
ADMIN_EMAIL, ADMIN_PASSWORD = "admin@ogk.lab", "Admin-OGK-2026"
DEFAULT_CSV = Path(__file__).resolve().parent.parent / "data" / "categories.csv"


def gen_env() -> str:
    keys = "".join(f"{k}={base64.b64encode(os.urandom(32)).decode()}\n"
                   for k in ("OGK_POLICY_SK", "OGK_JWT_SK", "OGK_DATA_KEY"))
    return keys + "OGK_ORIGIN=https://ogk.lab\n"


def ensure_accounts(db, demo: bool = False, renew: bool = False) -> list[str]:
    """Create the parent and admin accounts; returns the lines to show. The passwords in README are only for the
    local preview (--demo-data); a real install gets random ones, shown this one time."""
    out = []
    for label, email, public, role in (("Phụ huynh", DEMO_EMAIL, DEMO_PASSWORD, "parent"),
                                       ("Quản trị", ADMIN_EMAIL, ADMIN_PASSWORD, "admin")):
        p = db.scalar(select(m.Parent).where(m.Parent.email == email))
        pw = public if demo else secrets.token_urlsafe(12)
        if p is None:
            accounts.create_parent(db, email, pw, role=role)
        elif renew:
            p.pw_hash, p.failed_count, p.locked_until = passwords.hash_password(pw), 0, None
            db.execute(delete(m.Session).where(m.Session.parent_id == p.id))
            audit.record(db, actor="system", action="account.password", target=f"parent:{p.id}")
            db.commit()
        elif passwords.verify_password(p.pw_hash, public):
            out.append(f"{label}: {email} / {public} (mật khẩu công khai trong README, đổi bằng --new-passwords)")
            continue
        else:
            out.append(f"{label}: {email} (giữ mật khẩu đang dùng; quên thì chạy lại với --new-passwords)")
            continue
        out.append(f"{label}: {email} / {pw}")
    return out


def seed(db, settings, categories_csv: Path, demo: bool = False, renew: bool = False) -> str:
    print("\n".join(ensure_accounts(db, demo, renew)))
    parent = db.scalar(select(m.Parent).where(m.Parent.email == DEMO_EMAIL))
    child = db.scalar(select(m.Child).where(m.Child.parent_id == parent.id))
    if child is None:
        child = children.create_child(db, parent.id, "An", 2017, settings, utcnow())
    if categories_csv.exists():
        with categories_csv.open(encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                db.merge(m.Category(domain=row["domain"].strip().lower(),
                                    category=row["category"].strip()))
        db.commit()
    return enrollment.create_code(db, child, parent.id, utcnow())


DEMO_DEVICE = "Máy demo (dữ liệu mẫu)"


def demo_data(db) -> bool:
    """Fake device + a week of made-up activity so the dashboard has something to show without a
    Windows agent. For looking at the UI only: these are NOT measurements. Neutral `.example` names."""
    child = db.scalar(select(m.Child).order_by(m.Child.id))
    if child is None or db.scalar(select(m.Device).where(m.Device.name == DEMO_DEVICE)):
        return False
    now = utcnow()
    dev = m.Device(child_id=child.id, name=DEMO_DEVICE, fingerprint_hash="0" * 64,
                   refresh_hash=uuid.uuid4().hex * 2, last_seen=now, applied_version=1, clock_skew_sec=0)
    db.add(dev)
    db.flush()
    # shortcut: made-up use ends by 20:30 so it stays inside the default schedule (06:00-21:00);
    # seeded before about 10:00 it still starts too early, seed later in the day for a demo
    last_use = min(now, datetime.combine(vn_day(now), time(20, 30)) - timedelta(hours=7))
    used = (48, 95, 120, 60, 85, 30, 75)  # minutes per day, today first
    for back, minutes in enumerate(used):
        split = {"education": minutes * 33, "entertainment": minutes * 15, "game": minutes * 6}  # seconds
        db.add(m.DailyUsage(device_id=dev.id, child_id=child.id, day=vn_day(now) - timedelta(days=back),
                            used_sec=minutes * 60, groups_json=json.dumps(split)))

    def ev(type, subject, back_hours, duration=None):
        db.add(m.Event(idem_key=str(uuid.uuid4()), ts=last_use - timedelta(hours=back_hours), device_id=dev.id,
                       child_id=child.id, type=type, subject=subject, duration_sec=duration))
    for i, (app, percent) in enumerate((("scratch.exe", 45), ("mspaint.exe", 30), ("minecraft.exe", 10))):
        for day in range(3):
            ev("app_stop", app, day * 24 + i + 1, used[day] * 60 * percent // 100)
    for dom, n in (("hoc-toan.example", 9), ("thu-vien.example", 6), ("video.example", 4), ("tro-choi.example", 2)):
        for k in range(n):
            ev("domain_query", dom, k * 5 + 1)
    for k in range(3):
        ev("blocked_domain", "blocked-sim-01.example", k * 20 + 2)
    ev("blocked_app", "game.exe", 3)
    requests.create(db, dev, "more_time", "Em xin thêm giờ làm bài", 15, now)
    requests.create(db, dev, "wrong_block", "thu-vien.example", None, now)
    given = now - timedelta(hours=2)
    tasks.create(db, child.parent_id, child.id, "Gấp quần áo của em", "chore", 15, given)
    reading = tasks.create(db, child.parent_id, child.id, "Đọc 10 trang sách", "study", 20, given)
    tasks.mark_done(db, child.id, reading.id, now)
    db.commit()
    return True


if __name__ == "__main__":
    if "--gen-env" in sys.argv:
        print(gen_env(), end="")
        sys.exit(0)
    settings = load_settings()
    with make_sessionmaker(settings.db_url)() as session:
        code = seed(session, settings, DEFAULT_CSV, demo="--demo-data" in sys.argv, renew="--new-passwords" in sys.argv)
        if "--demo-data" in sys.argv:
            print("Đã thêm dữ liệu mẫu (không phải số đo thật)." if demo_data(session)
                  else "Dữ liệu mẫu đã có sẵn.")
    print(f"Mã ghép đôi (10 phút): {code}")
