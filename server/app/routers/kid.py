import json
import time
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from .. import models as m
from ..clock import utcnow, vn_day
from ..config import Settings
from ..db import get_db
from ..schemas import KidRequestIn, KidSessionIn
from ..security import tokens
from ..services import audit, children, enrollment, policy, reports, tasks
from ..services import requests as kid_requests

router = APIRouter(prefix="/api/kid")
KID_COOKIE = "ogk_kid"


def make_link(settings: Settings, child_id: int) -> str:
    t = tokens.issue(settings.jwt_sk, "kid_link", child_id, timedelta(minutes=5))
    return f"{settings.origin}/kid?t={t}"


@router.post("/session", status_code=204)
def start_session(body: KidSessionIn, request: Request, response: Response):
    st = request.app.state
    try:
        claims = tokens.verify(st.settings.jwt_sk, body.token, "kid_link")
    except tokens.TokenError as e:
        raise HTTPException(401, "Liên kết không hợp lệ hoặc đã hết hạn") from e
    now = time.time()
    # shortcut: danh sách jti đã dùng nằm trong RAM, mất khi restart (token chỉ sống 5 phút); chuyển sang bảng DB nếu chạy nhiều worker.
    for j in [j for j, exp in st.used_jti.items() if exp < now]:
        del st.used_jti[j]
    exp = float(claims["exp"])
    # setdefault is atomic under the GIL: only the first of two concurrent posts sees its own value
    if st.used_jti.setdefault(claims["jti"], exp) is not exp:
        raise HTTPException(401, "Liên kết đã được dùng")
    session = tokens.issue(st.settings.jwt_sk, "kid_session", int(claims["sub"]), timedelta(hours=12))
    response.set_cookie(KID_COOKIE, session, httponly=True, secure=True, samesite="lax",
                        max_age=43200)


def current_kid(request: Request, db: DbSession = Depends(get_db)) -> int:
    raw = request.cookies.get(KID_COOKIE)
    try:
        child_id = int(tokens.verify(request.app.state.settings.jwt_sk, raw or "", "kid_session")["sub"])
    except tokens.TokenError as e:
        raise HTTPException(401, "Chưa có phiên của trẻ") from e
    if db.get(m.Child, child_id) is None:
        raise HTTPException(401, "Chưa có phiên của trẻ")
    return child_id


@router.get("/today")
def today(child_id: int = Depends(current_kid), db: DbSession = Depends(get_db)):
    return reports.summary(db, child_id, "day", vn_day(utcnow()))


@router.get("/week")
def week(child_id: int = Depends(current_kid), db: DbSession = Depends(get_db)):
    return reports.summary(db, child_id, "week", vn_day(utcnow()))


@router.get("/audit")
def kid_audit(page: int = Query(1, ge=1), child_id: int = Depends(current_kid),
              db: DbSession = Depends(get_db)):
    rows, more = audit.list_for_child(db, child_id, page)
    return reports.audit_out(rows, page, more)


# ---- the child's own actions (NT3): ask for time / report a wrong block, and record consent.
# Writes need the kid cookie (SameSite=Lax) AND a same-origin Origin header, like the parent API.
def current_kid_write(request: Request, child_id: int = Depends(current_kid)) -> int:
    if request.headers.get("origin") != request.app.state.settings.origin:
        raise HTTPException(403, "Origin không hợp lệ")
    return child_id


@router.get("/me")
def me(request: Request, child_id: int = Depends(current_kid), db: DbSession = Depends(get_db)):
    """Greeting, consent state and today's numbers as the server last heard them from the computer."""
    settings = request.app.state.settings
    c = db.get(m.Child, child_id)
    today = vn_day(utcnow())
    body = json.loads(policy.current(db, child_id).body_json)
    used = db.scalar(select(func.coalesce(func.sum(m.DailyUsage.used_sec), 0))
                     .where(m.DailyUsage.child_id == child_id, m.DailyUsage.day == today))
    out = children.to_out(c, settings)
    rep = reports.summary(db, child_id, "day", today)
    return {"id": child_id, "nickname": out["nickname"], "consent_at": out["consent_at"],
            "quota_groups": body["quota"].get("groups", {}), "windows": body["quota"].get("windows", {}),
            "groups_today": rep["groups_today"], "use_by_slot": rep["use_by_slot"],
            "used_sec": int(used), "limit_sec": reports.today_limit_sec(db, child_id, today),
            "schedule_today": body["schedule"][today.weekday()],
            "has_device": db.scalar(select(func.count()).select_from(m.Device).where(
                m.Device.child_id == child_id, m.Device.revoked_at.is_(None))) > 0}


@router.post("/consent")
def consent(child_id: int = Depends(current_kid_write), db: DbSession = Depends(get_db)):
    c = db.get(m.Child, child_id)
    if c.consent_at is None:  # the first "yes" is the one that counts
        c.consent_at = utcnow()
        audit.record(db, actor=f"child:{child_id}", action="child.consent", child_id=child_id,
                     target=f"child:{child_id}")
        db.commit()
    return {"consent_at": c.consent_at.strftime("%Y-%m-%dT%H:%M:%SZ")}


@router.get("/requests")
def my_requests(request: Request, child_id: int = Depends(current_kid), db: DbSession = Depends(get_db)):
    rows = db.scalars(select(m.KidRequest).where(m.KidRequest.child_id == child_id)
                      .order_by(m.KidRequest.id.desc()).limit(10))
    return [kid_requests.to_out(r, request.app.state.settings.data_key) for r in rows]


@router.post("/requests", status_code=201)
def new_request(body: KidRequestIn, request: Request, child_id: int = Depends(current_kid_write),
                db: DbSession = Depends(get_db)):
    # the request is tied to the computer the child last used: approving "more time" sends the
    # add_minutes command there
    dev = enrollment.latest_active(db, child_id)
    if dev is None:
        raise HTTPException(409, "Máy của em chưa được ghép đôi với Bố/Mẹ")
    try:
        r = kid_requests.create(db, dev, body.type, body.subject, body.minutes, utcnow())
    except kid_requests.TooMany as e:
        raise HTTPException(429, "Em đã gửi nhiều yêu cầu rồi, hãy chờ Bố/Mẹ trả lời nhé") from e
    return kid_requests.to_out(r, request.app.state.settings.data_key)


@router.get("/tasks")
def my_tasks(child_id: int = Depends(current_kid), db: DbSession = Depends(get_db)):
    return [tasks.to_out(t) for t in tasks.list_for_child(db, child_id)]


@router.post("/tasks/{task_id}/done")
def task_done(task_id: int, child_id: int = Depends(current_kid_write), db: DbSession = Depends(get_db)):
    return tasks.to_out(tasks.mark_done(db, child_id, task_id, utcnow()))
