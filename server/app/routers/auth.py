from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session as DbSession

from ..clock import utcnow
from ..db import get_db
from ..errors import AuthError
from ..schemas import LoginIn, PasswordChange
from ..security.ratelimit import limit_auth
from ..security.sessions_csrf import (
    SESSION_COOKIE,
    create_session,
    current_account,
    current_account_csrf,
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
    response.set_cookie(SESSION_COOKIE, raw, httponly=True, secure=True, samesite="lax",
                        max_age=43200)
    return {"csrf_token": csrf}


@router.post("/logout", status_code=204)
def logout(request: Request, db: DbSession = Depends(get_db),
           _=Depends(current_account_csrf)):
    destroy_session(db, request.cookies[SESSION_COOKIE])
    resp = Response(status_code=204)
    resp.delete_cookie(SESSION_COOKIE)
    return resp


@router.get("/me")
def me(parent=Depends(current_account), session=Depends(current_session)):
    return {"id": parent.id, "email": parent.email, "role": parent.role,
            "csrf_token": session.csrf_token}


@router.post("/password", status_code=204, dependencies=[Depends(limit_auth)])
def change_password(body: PasswordChange, request: Request, account=Depends(current_account_csrf),
                    session=Depends(current_session), db: DbSession = Depends(get_db)):
    try:
        accounts.change_password(db, account, session.id_hash, body.old_password, body.new_password, utcnow(),
                                 request.client.host if request.client else None)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    except AuthError as e:
        if e.code == "locked":
            raise
        raise HTTPException(400, "Mật khẩu hiện tại không đúng") from e  # 401 would mean "logged out"
