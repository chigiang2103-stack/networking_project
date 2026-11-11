"""Seed demo data / generate keys. Run from server/: `python seed.py [--gen-env]`."""
import base64
import csv
import os
import sys
from pathlib import Path

from sqlalchemy import select

from app import models as m
from app.clock import utcnow
from app.config import load_settings
from app.db import make_sessionmaker
from app.services import accounts, children, enrollment

DEMO_EMAIL, DEMO_PASSWORD = "demo@ogk.lab", "Demo-OGK-2026"
DEFAULT_CSV = Path(__file__).resolve().parent.parent / "data" / "categories.csv"


def gen_env() -> str:
    keys = "".join(f"{k}={base64.b64encode(os.urandom(32)).decode()}\n"
                   for k in ("OGK_POLICY_SK", "OGK_JWT_SK", "OGK_DATA_KEY"))
    return keys + "OGK_ORIGIN=https://ogk.lab\n"


def seed(db, settings, categories_csv: Path) -> str:
    parent = db.scalar(select(m.Parent).where(m.Parent.email == DEMO_EMAIL))
    if parent is None:
        parent = accounts.create_parent(db, DEMO_EMAIL, DEMO_PASSWORD)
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


if __name__ == "__main__":
    if "--gen-env" in sys.argv:
        print(gen_env(), end="")
        sys.exit(0)
    settings = load_settings()
    with make_sessionmaker(settings.db_url)() as session:
        code = seed(session, settings, DEFAULT_CSV)
    print(f"Tài khoản: {DEMO_EMAIL} / {DEMO_PASSWORD}\nMã ghép đôi (10 phút): {code}")
