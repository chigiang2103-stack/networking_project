from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session as DbSession

from ..clock import utcnow
from ..db import get_db
from ..schemas import LoginIn
from ..security.ratelimit import limit_auth
from ..security.sessions_csrf import (
    SESSION_COOKIE,
    create_session,
    current_parent,
    current_parent_csrf,
    current_session,
    destroy_session,
)
from ..services import accounts

router = APIRouter(prefix="/api/auth")


@router.post("/login", dependencies=[Depends(limit_auth)])
def login(body: LoginIn, request: Request, response: Response, db: DbSession = Depends(get_db)):
    now = utcnow()
    parent = accounts.authenticate(db, body.email, body.password, now)
    ip = request.client.host if request.client else ""
    raw, csrf = create_session(db, parent.id, ip, now)
    origin = request.app.state.settings.origin
    secure = origin.startswith("https://")
    response.set_cookie(SESSION_COOKIE, raw, httponly=True, secure=secure, samesite="lax",
                        max_age=43200)
    return {"csrf_token": csrf}


@router.post("/logout", status_code=204)
def logout(request: Request, db: DbSession = Depends(get_db),
           _=Depends(current_parent_csrf)):
    destroy_session(db, request.cookies[SESSION_COOKIE])
    resp = Response(status_code=204)
    resp.delete_cookie(SESSION_COOKIE)
    return resp


@router.get("/me")
def me(parent=Depends(current_parent), session=Depends(current_session)):
    return {"id": parent.id, "email": parent.email, "role": parent.role,
            "csrf_token": session.csrf_token}
