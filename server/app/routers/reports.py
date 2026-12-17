from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session as DbSession

from ..clock import utcnow, vn_day
from ..db import get_db
from ..security.sessions_csrf import current_parent
from ..services import audit, children, reports

router = APIRouter(prefix="/api/children")


@router.get("/{child_id}/reports")
def get_report(child_id: int, range: Literal["day", "week"] = "day",
               format: Literal["json", "csv"] = "json", today: Annotated[date | None, Query(ge=date(2000, 1, 1))] = None,
               parent=Depends(current_parent), db: DbSession = Depends(get_db)):
    children.get_child(db, parent.id, child_id)
    today = today or vn_day(utcnow())
    s = reports.summary(db, child_id, range, today)
    if format == "json":
        return s
    return Response(reports.to_csv(s), media_type="text/csv; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="ogk-{range}-{today.isoformat()}.csv"'})


@router.get("/{child_id}/audit")
def get_audit(child_id: int, page: int = Query(1, ge=1), parent=Depends(current_parent),
              db: DbSession = Depends(get_db)):
    children.get_child(db, parent.id, child_id)
    rows, more = audit.list_for_child(db, child_id, page)
    return reports.audit_out(rows, page, more)
