import time
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.orm import Session as DbSession

from .. import models as m
from ..clock import utcnow, vn_day
from ..config import Settings
from ..db import get_db
from ..schemas import KidSessionIn
from ..security import tokens
from ..services import audit, reports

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
