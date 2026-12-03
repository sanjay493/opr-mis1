"""
Daily Work Log API

Records work completed by the user each day — a free-text description per
entry, dated by the day the work was done. Complements the To-Do list
(api_todo.py): to-dos are upcoming jobs, this is the record of what actually
got done.

Endpoints:
  GET    /api/worklog/list             – list entries (optional month=YYYY-MM,
                                          or from/to YYYY-MM-DD range)
  POST   /api/worklog/add              – create an entry
  POST   /api/worklog/{id}/update      – edit an entry's fields
  GET    /api/worklog/skips?month=     – job labels marked "not required" that month
  POST   /api/worklog/skip / unskip    – mark / unmark one {month, job_label}
  POST   /api/worklog/{id}/delete      – hard delete (POST, not DELETE verb —
                                          this app's CORS middleware only allows
                                          GET/POST, matching every other router)
"""

import re
from repo.conn import Row
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

import dbengine
from repo import ops as rop
import activity_context as _activity_context

router = APIRouter(prefix="/api/worklog", tags=["worklog"])

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MONTH_RE = re.compile(r"^\d{4}-\d{2}$")


class EntryRequest(BaseModel):
    work_date: str         # YYYY-MM-DD
    description: str
    remarks: str = ""


class EntryUpdateRequest(BaseModel):
    work_date: Optional[str] = None
    description: Optional[str] = None
    remarks: Optional[str] = None


def _validate_work_date(work_date: str):
    if not work_date or not _DATE_RE.match(work_date):
        raise HTTPException(400, "work_date must be YYYY-MM-DD, e.g. '2026-07-10'")


def _fetch_entry(conn, entry_id: int) -> Optional[dict]:
    """Snapshot one work-log entry as a plain dict, for old/new activity-log capture."""
    prev_factory = conn.row_factory
    conn.row_factory = Row
    try:
        row = rop.worklog_entry_row(conn, entry_id)
        return _row_to_dict(row) if row else None
    finally:
        conn.row_factory = prev_factory


def _row_to_dict(row: Row) -> dict:
    return {
        "id":          row["id"],
        "work_date":   row["work_date"],
        "description": row["description"],
        "remarks":     row["remarks"],
        "created_at":  row["created_at"],
    }


@router.get("/list")
async def list_entries(
    month: Optional[str] = Query(None, description="YYYY-MM — list one month"),
    from_date: Optional[str] = Query(None, alias="from", description="YYYY-MM-DD range start"),
    to_date: Optional[str] = Query(None, alias="to", description="YYYY-MM-DD range end"),
):
    if month is not None and not _MONTH_RE.match(month):
        raise HTTPException(400, "month must be YYYY-MM, e.g. '2026-07'")
    for name, val in (("from", from_date), ("to", to_date)):
        if val is not None and not _DATE_RE.match(val):
            raise HTTPException(400, f"{name} must be YYYY-MM-DD")

    where, params = [], []
    if month:
        where.append("work_date LIKE %s")
        params.append(f"{month}-%")
    if from_date:
        where.append("work_date >= %s")
        params.append(from_date)
    if to_date:
        where.append("work_date <= %s")
        params.append(to_date)
    where_sql = f"WHERE {' AND '.join(where)}" if where else ""

    conn = dbengine.connect()
    conn.row_factory = Row
    try:
        cur = rop.worklog_rows(conn, where_sql, params)
        entries = [_row_to_dict(r) for r in cur.fetchall()]
    finally:
        conn.close()
    return {"entries": entries, "count": len(entries)}


@router.post("/add")
async def add_entry(body: EntryRequest):
    _validate_work_date(body.work_date)
    if not body.description.strip():
        raise HTTPException(400, "description is required")

    conn = dbengine.connect()
    try:
        cur = rop.insert_worklog_entry(conn, body.work_date, body.description.strip(), body.remarks,
                                       datetime.now().isoformat())
        conn.commit()
        new_id = cur.lastrowid
    finally:
        conn.close()
    _activity_context.record(f"daily_work_log/{new_id}", None, body.model_dump())
    return {"status": "ok", "id": new_id}


@router.post("/{entry_id}/update")
async def update_entry(entry_id: int, body: EntryUpdateRequest):
    if body.work_date is not None:
        _validate_work_date(body.work_date)
    if body.description is not None and not body.description.strip():
        raise HTTPException(400, "description cannot be empty")

    fields, values = [], []
    for col in ("work_date", "description", "remarks"):
        val = getattr(body, col)
        if val is not None:
            fields.append(f"{col} = %s")
            values.append(val)
    if not fields:
        raise HTTPException(400, "No fields provided to update.")

    conn = dbengine.connect()
    try:
        old = _fetch_entry(conn, entry_id)
        cur = rop.update_worklog_entry(conn, fields, values, entry_id)
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(404, f"No entry with id {entry_id}")
        new = _fetch_entry(conn, entry_id)
    finally:
        conn.close()
    _activity_context.record(f"daily_work_log/{entry_id}", old, new)
    return {"status": "ok", "id": entry_id}


# ── "Not required" jobs of a month (To-Do page, Likely This Month tab) ──────

class SkipRequest(BaseModel):
    month: str             # YYYY-MM
    job_label: str


def _validate_skip(body: SkipRequest):
    if not _MONTH_RE.match(body.month or ""):
        raise HTTPException(400, "month must be YYYY-MM, e.g. '2026-07'")
    if not body.job_label.strip():
        raise HTTPException(400, "job_label is required")


@router.get("/skips")
async def list_skips(month: str = Query(..., description="YYYY-MM")):
    if not _MONTH_RE.match(month):
        raise HTTPException(400, "month must be YYYY-MM, e.g. '2026-07'")
    conn = dbengine.connect()
    try:
        labels = rop.worklog_skip_rows(conn, month)
    finally:
        conn.close()
    return {"month": month, "job_labels": labels}


@router.post("/skip")
async def add_skip(body: SkipRequest):
    _validate_skip(body)
    conn = dbengine.connect()
    try:
        rop.insert_worklog_skip(conn, body.month, body.job_label, datetime.now().isoformat())
        conn.commit()
    finally:
        conn.close()
    _activity_context.record(f"worklog_job_skip/{body.month}", None, body.model_dump())
    return {"status": "ok"}


@router.post("/unskip")
async def remove_skip(body: SkipRequest):
    _validate_skip(body)
    conn = dbengine.connect()
    try:
        rop.delete_worklog_skip(conn, body.month, body.job_label)
        conn.commit()
    finally:
        conn.close()
    _activity_context.record(f"worklog_job_skip/{body.month}", body.model_dump(), None)
    return {"status": "ok"}


@router.post("/{entry_id}/delete")
async def delete_entry(entry_id: int):
    conn = dbengine.connect()
    try:
        old = _fetch_entry(conn, entry_id)
        cur = rop.delete_worklog_entry(conn, entry_id)
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(404, f"No entry with id {entry_id}")
    finally:
        conn.close()
    _activity_context.record(f"daily_work_log/{entry_id}", old, None)
    return {"status": "ok", "id": entry_id}
