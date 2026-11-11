import json

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session as DbSession

from ..clock import utcnow
from ..db import get_db
from ..schemas import ChildIn, ChildPatch, PolicyPut
from .kid import make_link
from ..security.sessions_csrf import current_parent, current_parent_csrf
from ..services import audit, children, data, enrollment, policy

router = APIRouter(prefix="/api/children")


def _st(request: Request):
    return request.app.state.settings


@router.get("")
def list_(request: Request, parent=Depends(current_parent), db: DbSession = Depends(get_db)):
    return [children.to_out(c, _st(request)) for c in children.list_children(db, parent.id)]


@router.post("", status_code=201)
def create(body: ChildIn, request: Request, parent=Depends(current_parent_csrf),
           db: DbSession = Depends(get_db)):
    try:
        c = children.create_child(db, parent.id, body.nickname, body.birth_year, _st(request),
                                  utcnow())
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return children.to_out(c, _st(request))


@router.get("/{child_id}")
def get(child_id: int, request: Request, parent=Depends(current_parent),
        db: DbSession = Depends(get_db)):
    return children.to_out(children.get_child(db, parent.id, child_id), _st(request))


@router.patch("/{child_id}")
def patch(child_id: int, body: ChildPatch, request: Request,
          parent=Depends(current_parent_csrf), db: DbSession = Depends(get_db)):
    try:
        c = children.update_child(db, parent.id, child_id, _st(request), utcnow(),
                                  body.nickname, body.birth_year)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return children.to_out(c, _st(request))


@router.delete("/{child_id}", status_code=204)
async def delete(child_id: int, request: Request, parent=Depends(current_parent_csrf),
                 db: DbSession = Depends(get_db)):
    child = children.get_child(db, parent.id, child_id)
    dev_ids = [d.id for d in enrollment.list_devices(db, child.id)]
    children.delete_child(db, parent.id, child_id, request.client.host if request.client else None)
    for i in dev_ids:
        await request.app.state.hub.close(i)


@router.get("/{child_id}/policy")
def get_policy(child_id: int, parent=Depends(current_parent), db: DbSession = Depends(get_db)):
    children.get_child(db, parent.id, child_id)
    return policy.as_out(policy.current(db, child_id))


@router.put("/{child_id}/policy")
async def put_policy(child_id: int, body: PolicyPut, request: Request,
               parent=Depends(current_parent_csrf), db: DbSession = Depends(get_db)):
    child = children.get_child(db, parent.id, child_id)
    old = policy.current(db, child_id)
    data = body.model_dump(exclude={"base_version"})
    new = policy.create_version(db, child, data, f"parent:{parent.id}",
                                _st(request).policy_sk, utcnow(), body.base_version)
    audit.record(db, actor=f"parent:{parent.id}", action="policy.update", child_id=child.id,
                 target=f"policy v{new.version}", ip=request.client.host if request.client else None,
                 old=json.loads(old.body_json), new=json.loads(new.body_json))
    db.commit()
    for d in enrollment.list_devices(db, child.id):
        if d.revoked_at is None:
            await request.app.state.hub.send(d.id, {"type": "policy_changed", "version": new.version})
    return policy.as_out(new)


@router.post("/{child_id}/kid-link")
def kid_link(child_id: int, request: Request, parent=Depends(current_parent_csrf),
             db: DbSession = Depends(get_db)):
    children.get_child(db, parent.id, child_id)
    return {"url": make_link(_st(request), child_id)}


@router.delete("/{child_id}/data")
async def wipe_data(child_id: int, request: Request, parent=Depends(current_parent_csrf),
                    db: DbSession = Depends(get_db)):
    counts = await data.wipe_child(db, parent.id, child_id, f"parent:{parent.id}",
                                   request.client.host if request.client else None,
                                   request.app.state.hub, utcnow())
    return {"deleted": counts}
