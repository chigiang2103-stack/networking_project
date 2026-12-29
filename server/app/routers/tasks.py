from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session as DbSession

from ..clock import utcnow
from ..db import get_db
from ..schemas import TaskIn, TaskPatch
from ..security.sessions_csrf import current_parent, current_parent_csrf
from ..services import children
from ..services import tasks as svc

router = APIRouter()


def _ip(request: Request):
    return request.client.host if request.client else None


@router.get("/api/children/{child_id}/tasks")
def list_tasks(child_id: int, parent=Depends(current_parent), db: DbSession = Depends(get_db)):
    children.get_child(db, parent.id, child_id)
    return [svc.to_out(t) for t in svc.list_for_child(db, child_id)]


@router.post("/api/children/{child_id}/tasks", status_code=201)
def create_task(child_id: int, body: TaskIn, request: Request, parent=Depends(current_parent_csrf),
                db: DbSession = Depends(get_db)):
    return svc.to_out(svc.create(db, parent.id, child_id, body.title, body.kind, body.minutes, utcnow(),
                                 _ip(request)))


@router.patch("/api/tasks/{task_id}")
async def patch_task(task_id: int, body: TaskPatch, request: Request, parent=Depends(current_parent_csrf),
                     db: DbSession = Depends(get_db)):
    if body.status == "approved":
        t, delivered = await svc.approve(db, parent.id, task_id, request.app.state.hub, utcnow(), _ip(request))
    else:
        t, delivered = svc.send_back(db, parent.id, task_id, _ip(request)), False
    return {**svc.to_out(t), "delivered": delivered}


@router.delete("/api/tasks/{task_id}", status_code=204)
def delete_task(task_id: int, request: Request, parent=Depends(current_parent_csrf),
                db: DbSession = Depends(get_db)):
    svc.remove(db, parent.id, task_id, _ip(request))
