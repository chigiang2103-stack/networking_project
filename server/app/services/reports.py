import builtins
import csv
import io
import json
from collections import Counter
from datetime import date, datetime, time, timedelta
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models as m
from ..clock import vn_day


def commands_on(db: Session, child_id: int, day: date) -> list[m.Command]:
    """Commands the parent sent to any computer of the child on that Vietnam day."""
    start = datetime.combine(day, time()) - timedelta(hours=7)  # 00:00 in Vietnam, as naive UTC
    return [c for c in db.scalars(select(m.Command).join(m.Device, m.Device.id == m.Command.device_id)
                                  .where(m.Device.child_id == child_id, m.Command.created_at >= start))
            if vn_day(c.created_at) == day]


def elsewhere(db: Session, device: m.Device, day: date) -> dict:
    """Use and granted time of that day on the child's other computers, so one limit covers all of them."""
    # the same machine paired again still has its own count on disk: it is not another computer
    others = set(db.scalars(select(m.Device.id).where(
        m.Device.child_id == device.child_id, m.Device.fingerprint_hash != device.fingerprint_hash)))
    used, groups = 0, Counter()
    for sec, raw in db.execute(select(m.DailyUsage.used_sec, m.DailyUsage.groups_json).where(
            m.DailyUsage.device_id.in_(others), m.DailyUsage.day == day)):
        used += sec
        groups.update(json.loads(raw) if raw else {})
    cmds = [c for c in commands_on(db, device.child_id, day) if c.device_id in others]
    return {"used_sec": used, "groups_sec": dict(groups),
            "bonus_min": sum(c.minutes or 0 for c in cmds if c.type == "add_minutes"),
            "no_limit": any(c.type == "lift_limit" for c in cmds)}


def today_limit_sec(db: Session, child_id: int, today: date) -> int | None:
    """Today's limit as the computer applies it: quota of the day + "add_minutes" sent today;
    None once the parent sent "lift_limit" today. Days are Vietnam days (UTC+7)."""
    pol = db.scalars(select(m.Policy).where(m.Policy.child_id == child_id)
                     .order_by(m.Policy.version.desc())).first()
    quota = json.loads(pol.body_json)["quota"] if pol else {"weekday_min": 0, "weekend_min": 0}
    cmds = commands_on(db, child_id, today)
    if any(c.type == "lift_limit" for c in cmds):
        return None
    base = quota["weekend_min" if today.weekday() >= 5 else "weekday_min"]
    return (base + sum(c.minutes or 0 for c in cmds if c.type == "add_minutes")) * 60


def use_by_slot(db: Session, child_id: int, today: date) -> list[int]:
    """Seconds of use in each half hour of today (Vietnam time). An app_stop covers the seconds before its ts."""
    start = datetime.combine(today, time()) - timedelta(hours=7)  # 00:00 in Vietnam, as naive UTC
    out = [0] * 48
    for ts, dur in db.execute(select(m.Event.ts, m.Event.duration_sec).where(
            m.Event.child_id == child_id, m.Event.type == "app_stop", m.Event.duration_sec > 0,
            m.Event.ts > start, m.Event.ts <= start + timedelta(days=1))):
        end = (ts - start).total_seconds()
        for i in range(max(0, int((end - dur) // 1800)), min(48, int(end // 1800) + 1)):
            out[i] += max(0, int(min(end, (i + 1) * 1800) - max(end - dur, i * 1800)))
    return [min(s, 1800) for s in out]


def summary(db: Session, child_id: int, range: Literal["day", "week"], today: date) -> dict:
    first = today if range == "day" else today - timedelta(days=6)
    usage = dict(db.execute(
        select(m.DailyUsage.day, func.sum(m.DailyUsage.used_sec))
        .where(m.DailyUsage.child_id == child_id, m.DailyUsage.day >= first,
               m.DailyUsage.day <= today).group_by(m.DailyUsage.day)).all())
    days = [{"day": (d := first + timedelta(days=i)).isoformat(), "used_sec": int(usage.get(d, 0))}
            for i in builtins.range((today - first).days + 1)]  # `range` is shadowed by the param
    # shortcut: UTC+7 cố định vì Việt Nam không có giờ mùa hè.
    vn = func.date(m.Event.ts, "+7 hours")
    in_range = [m.Event.child_id == child_id, vn >= first.isoformat(), vn <= today.isoformat()]
    dur = func.sum(func.coalesce(m.Event.duration_sec, 0))
    top_apps = db.execute(select(m.Event.subject, dur.label("d")).where(*in_range, m.Event.type == "app_stop")
                          .group_by(m.Event.subject).order_by(dur.desc(), m.Event.subject).limit(10)).all()
    cnt = func.count()
    top_domains = db.execute(select(m.Event.subject, cnt.label("c")).where(*in_range, m.Event.type == "domain_query")
                             .group_by(m.Event.subject).order_by(cnt.desc(), m.Event.subject).limit(10)).all()
    blocked = {t: db.scalar(select(func.count()).where(*in_range, m.Event.type == t))
               for t in ("blocked_app", "blocked_domain")}
    pending = db.scalar(select(func.count()).where(m.KidRequest.child_id == child_id,
                                                   m.KidRequest.status == "pending"))
    # seconds per group over the range, as the computers reported them in heartbeats
    groups: dict[str, int] = {}
    groups_today: dict[str, int] = {}
    per_day: dict[str, dict[str, int]] = {}
    for day, raw in db.execute(select(m.DailyUsage.day, m.DailyUsage.groups_json).where(
            m.DailyUsage.child_id == child_id, m.DailyUsage.day >= first, m.DailyUsage.day <= today,
            m.DailyUsage.groups_json.is_not(None))):
        for g, sec in json.loads(raw).items():
            groups[g] = groups.get(g, 0) + int(sec)
            per_day.setdefault(day.isoformat(), {})
            per_day[day.isoformat()][g] = per_day[day.isoformat()].get(g, 0) + int(sec)
            if day == today:
                groups_today[g] = groups_today.get(g, 0) + int(sec)
    for d in days:
        d["groups"] = per_day.get(d["day"], {})
    total = sum(d["used_sec"] for d in days)
    by_group = sorted(({"group": g, "sec": s} for g, s in groups.items()), key=lambda x: -x["sec"])
    other = total - sum(groups.values())
    if other > 0:  # time in apps/sites that belong to no group
        by_group.append({"group": "other", "sec": other})
    whole = sum(x["sec"] for x in by_group) or 1
    for x in by_group:
        x["pct"] = round(100 * x["sec"] / whole)
    return {"range": range, "days": days,
            "top_apps": [{"subject": s, "duration_sec": int(d)} for s, d in top_apps],
            "top_domains": [{"subject": s, "count": c} for s, c in top_domains],
            "blocked": {"apps": blocked["blocked_app"], "domains": blocked["blocked_domain"]},
            "pending_requests": pending, "limit_today_sec": today_limit_sec(db, child_id, today),
            "by_group": by_group, "groups_today": groups_today,
            "use_by_slot": use_by_slot(db, child_id, today)}


def _cell(v):
    # CSV injection: a leading = + - @ tab CR would run as a formula in Excel
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def to_csv(s: dict) -> str:
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["ngay", "phut_su_dung"])
    w.writerows([d["day"], round(d["used_sec"] / 60)] for d in s["days"])
    w.writerow([])
    w.writerow(["ung_dung", "phut"])
    w.writerows([_cell(a["subject"]), round(a["duration_sec"] / 60)] for a in s["top_apps"])
    w.writerow([])
    w.writerow(["ten_mien", "so_lan"])
    w.writerows([_cell(d["subject"]), d["count"]] for d in s["top_domains"])
    return "﻿" + out.getvalue()


def audit_out(rows, page: int, has_more: bool) -> dict:
    load = lambda j: json.loads(j) if j else None  # noqa: E731
    return {"items": [{"ts": r.ts.strftime("%Y-%m-%dT%H:%M:%SZ"), "actor": r.actor, "ip": r.ip,
                       "action": r.action, "target": r.target, "old": load(r.old_json),
                       "new": load(r.new_json)} for r in rows],
            "page": page, "has_more": has_more}
