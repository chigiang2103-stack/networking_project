import uuid
from datetime import date, datetime, timedelta

from app import models as m
from app.services import audit, reports

TODAY = date(2026, 11, 11)


def _ev(db, device, type, subject, ts="2026-11-11T05:00:00", dur=None):
    db.add(m.Event(idem_key=str(uuid.uuid4()), ts=datetime.fromisoformat(ts),
                   device_id=device["device_id"], child_id=device["child_id"],
                   type=type, subject=subject, duration_sec=dur))
    db.commit()


def _get(pc, device, **q):
    q.setdefault("today", TODAY.isoformat())
    return pc.get(f"/api/children/{device['child_id']}/reports", params=q)


def test_week_has_7_days_and_sums_usage_across_devices(parent_client, device, db):
    d2 = m.Device(child_id=device["child_id"], name="PC2", fingerprint_hash="b" * 64, refresh_hash="x")
    db.add(d2)
    db.flush()
    for dev_id, sec in ((device["device_id"], 600), (d2.id, 300)):
        db.add(m.DailyUsage(device_id=dev_id, day=TODAY, child_id=device["child_id"], used_sec=sec))
    db.commit()
    j = _get(parent_client, device, range="week").json()
    assert [d["day"] for d in j["days"]] == [(TODAY - timedelta(days=i)).isoformat() for i in range(6, -1, -1)]
    assert j["days"][-1]["used_sec"] == 900
    assert all(d["used_sec"] == 0 for d in j["days"][:-1])
    assert len(_get(parent_client, device, range="day").json()["days"]) == 1


def test_top_apps_sums_app_stop_and_limits_10(parent_client, device, db):
    for i in range(12):
        _ev(db, device, "app_stop", f"app{i:02d}.exe", dur=100 + i)
    _ev(db, device, "app_stop", "app00.exe", dur=1000)  # app00 total 1100 -> first
    _ev(db, device, "app_start", "app00.exe", dur=99999)  # ignored: not app_stop
    top = _get(parent_client, device).json()["top_apps"]
    assert len(top) == 10 and top[0] == {"subject": "app00.exe", "duration_sec": 1100}
    rest = [t["duration_sec"] for t in top[1:]]
    assert rest == sorted(rest, reverse=True) and rest[0] == 111


def test_top_domains_counts_domain_query(parent_client, device, db):
    for s in ("a.example", "a.example", "b.example"):
        _ev(db, device, "domain_query", s)
    assert _get(parent_client, device).json()["top_domains"] == [
        {"subject": "a.example", "count": 2}, {"subject": "b.example", "count": 1}]


def test_blocked_counts(parent_client, device, db):
    _ev(db, device, "blocked_app", "x.exe")
    _ev(db, device, "blocked_domain", "x.example")
    _ev(db, device, "blocked_domain", "y.example")
    assert _get(parent_client, device).json()["blocked"] == {"apps": 1, "domains": 2}


def test_vn_day_boundary(parent_client, device, db):
    _ev(db, device, "domain_query", "in.example", ts="2026-11-10T16:30:00")  # VN 23:30 on 10th
    _ev(db, device, "domain_query", "next.example", ts="2026-11-10T17:30:00")  # VN 00:30 on 11th
    on10 = _get(parent_client, device, today="2026-11-10").json()["top_domains"]
    on11 = _get(parent_client, device, today="2026-11-11").json()["top_domains"]
    assert [d["subject"] for d in on10] == ["in.example"]
    assert [d["subject"] for d in on11] == ["next.example"]


def test_pending_requests_counted(client, parent_client, device):
    client.post("/api/device/requests", headers=device["headers"],
                json={"type": "more_time", "subject": "x", "minutes": 10})
    assert _get(parent_client, device).json()["pending_requests"] == 1


def test_csv_has_bom_and_headers(parent_client, device, db):
    _ev(db, device, "app_stop", "a.exe", dur=120)
    r = _get(parent_client, device, format="csv")
    assert r.headers["content-type"] == "text/csv; charset=utf-8"
    assert r.headers["content-disposition"] == 'attachment; filename="ogk-day-2026-11-11.csv"'
    text = r.content.decode("utf-8")
    assert text.startswith("﻿ngay,phut_su_dung")
    assert "\n\nung_dung,phut\na.exe,2\n\nten_mien,so_lan" in text
    assert reports.to_csv({"days": [], "top_apps": [], "top_domains": []}).startswith("﻿")


def test_report_other_parent_404(other_parent_client, device):
    assert _get(other_parent_client, device).status_code == 404


def test_audit_pagination_and_other_parent_404(parent_client, other_parent_client, device, db):
    for i in range(51):
        audit.record(db, actor="system", action=f"t{i}", child_id=device["child_id"], new={"i": i})
    db.commit()
    url = f"/api/children/{device['child_id']}/audit"
    p1 = parent_client.get(url).json()
    assert len(p1["items"]) == 50 and p1["has_more"] is True and p1["page"] == 1
    assert p1["items"][0]["action"] == "t50" and p1["items"][0]["new"] == {"i": 50}
    p2 = parent_client.get(url, params={"page": 2}).json()
    assert p2["has_more"] is False and len(p2["items"]) >= 1  # + the device.enroll row
    assert other_parent_client.get(url).status_code == 404


def test_report_day_out_of_range_is_rejected_not_a_crash(parent_client, device):
    for rng in ("day", "week"):
        assert _get(parent_client, device, range=rng, today="0001-01-01").status_code == 422
        assert _get(parent_client, device, range=rng, today="9999-12-31").status_code == 200


def _slots(db, device, range="day"):
    return {i: s for i, s in enumerate(reports.summary(db, device["child_id"], range, TODAY)["use_by_slot"]) if s}


def test_use_by_slot_places_todays_use_on_the_24_hour_strip(parent_client, device, db):
    # Vietnam midnight of TODAY is 2026-11-10T17:00:00 UTC; an app_stop covers the seconds before its ts
    _ev(db, device, "app_stop", "a.exe", ts="2026-11-11T01:32:00", dur=300)  # 08:27-08:32 in Vietnam
    _ev(db, device, "app_stop", "b.exe", ts="2026-11-10T17:05:00", dur=600)  # began before midnight
    _ev(db, device, "app_stop", "c.exe", ts="2026-11-10T16:59:00", dur=600)  # yesterday
    assert _slots(db, device) == {0: 300, 16: 180, 17: 120}
    assert _slots(db, device, "week") == {0: 300, 16: 180, 17: 120}  # always about today
    assert len(reports.summary(db, device["child_id"], "day", TODAY)["use_by_slot"]) == 48


def test_use_by_slot_never_exceeds_the_half_hour(parent_client, device, db):
    for _ in range(3):
        _ev(db, device, "app_stop", "a.exe", ts="2026-11-11T03:30:00", dur=1500)
    assert _slots(db, device) == {20: 1800}
