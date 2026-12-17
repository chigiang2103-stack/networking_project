import base64

import seed
from app import models as m


def test_seed_is_idempotent(db, settings, tmp_path):
    c1 = seed.seed(db, settings, tmp_path / "missing.csv")
    c2 = seed.seed(db, settings, tmp_path / "missing.csv")
    assert db.query(m.Parent).count() == 1 and db.query(m.Child).count() == 1
    assert c1 != c2 and len(c1) == 9 and c1[4] == "-"
    assert db.query(m.Policy).count() == 1


def test_seed_loads_categories_csv(db, settings, tmp_path):
    f = tmp_path / "c.csv"
    f.write_text("domain,category\na.example,education\nb.example,game\nc.example,social\n")
    seed.seed(db, settings, f)
    seed.seed(db, settings, f)
    assert db.query(m.Category).count() == 3


def test_seed_default_csv_is_the_repo_file():
    assert seed.DEFAULT_CSV.name == "categories.csv" and seed.DEFAULT_CSV.exists()


def test_gen_env_has_three_32_byte_keys():
    lines = seed.gen_env().strip().splitlines()
    assert [l.split("=")[0] for l in lines] == ["OGK_POLICY_SK", "OGK_JWT_SK", "OGK_DATA_KEY", "OGK_ORIGIN"]
    assert all(len(base64.b64decode(l.split("=", 1)[1])) == 32 for l in lines[:3])
    assert lines[3] == "OGK_ORIGIN=https://ogk.lab"


def test_demo_data_added_once(db, settings, tmp_path):
    from sqlalchemy import func, select

    from app import models as m
    seed.seed(db, settings, tmp_path / "missing.csv")
    assert seed.demo_data(db) and not seed.demo_data(db)
    assert db.scalar(select(func.count()).select_from(m.DailyUsage)) == 7
    assert db.scalar(select(func.count()).select_from(m.KidRequest)) == 2
