from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as DbSession

from ..clock import utcnow
from ..db import get_db
from ..schemas import RequestResolveIn
from ..security.sessions_csrf import current_parent, current_parent_csrf
from ..services import requests as svc

router = APIRouter()


@router.get("/api/children/{child_id}/requests")
def list_requests(child_id: int, request: Request, status: str | None = None,
                  parent=Depends(current_parent), db: DbSession = Depends(get_db)):
    key = request.app.state.settings.data_key
    return [svc.to_out(r, key) for r in svc.list_for_child(db, parent.id, child_id, status)]


@router.patch("/api/requests/{req_id}")
async def resolve_request(req_id: int, body: RequestResolveIn, request: Request,
                          parent=Depends(current_parent_csrf), db: DbSession = Depends(get_db)):
    st = request.app.state
    r = await svc.resolve(db, parent.id, req_id, body.status, body.reply, body.minutes,
                          st.settings, st.hub, utcnow(),
                          request.client.host if request.client else None)
    return svc.to_out(r, st.settings.data_key)
