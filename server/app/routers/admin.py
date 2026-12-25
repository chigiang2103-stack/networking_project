from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session as DbSession

from ..db import get_db
from ..schemas import AccountIn
from ..security.sessions_csrf import current_admin, current_admin_csrf
from ..services import accounts

router = APIRouter(prefix="/api/admin")


@router.get("/parents")
def list_(_=Depends(current_admin), db: DbSession = Depends(get_db)):
    return accounts.list_accounts(db)


@router.post("/parents", status_code=201)
def create(body: AccountIn, request: Request, admin=Depends(current_admin_csrf), db: DbSession = Depends(get_db)):
    try:
        p = accounts.admin_create_parent(db, admin, body.email, body.password,
                                         request.client.host if request.client else None)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return accounts.to_out(p, 0)
