import sqlite3
import subprocess

import pytest
from sqlalchemy.exc import IntegrityError

from app import models as m
from app.clock import utcnow
from app.db import Base


def _child_device(db):
    p = m.Parent(email="a@x.vn", pw_hash="h")
    db.add(p)
    db.flush()
    c = m.Child(parent_id=p.id, nickname_enc="x", birth_year=2017)
    db.add(c)
    db.flush()
    d = m.Device(child_id=c.id, name="pc", fingerprint_hash="f" * 64, refresh_hash="r" * 64)
    db.add(d)
    db.flush()
    return c, d


def test_event_idem_key_unique(db):
    c, d = _child_device(db)
    for _ in range(2):
        db.add(m.Event(idem_key="k1", ts=utcnow(), device_id=d.id, child_id=c.id,
                       type="locked", subject="-"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_policy_version_unique_per_child(db):
    c, _ = _child_device(db)
    for _ in range(2):
        db.add(m.Policy(child_id=c.id, version=1, body_json="{}", signature="s", created_by="system"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_alembic_head_matches_models(tmp_path):
    url = f"sqlite:///{tmp_path}/t.db"
    subprocess.run([".venv/bin/alembic", "-c", "server/alembic.ini", "upgrade", "head"],
                   check=True, env={"OGK_DB_URL": url, "PATH": ""})
    con = sqlite3.connect(tmp_path / "t.db")
    tables = {r[0] for r in con.execute(
        "select name from sqlite_master where type='table' and name!='alembic_version'")}
    assert tables == set(Base.metadata.tables)
    for name, table in Base.metadata.tables.items():
        assert {r[1] for r in con.execute(f"pragma table_info('{name}')")} == set(table.columns.keys()), name
