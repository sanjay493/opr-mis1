"""HM / HM to PCM & Others / CS dashboard (hm_cs_dashboard.py).

  GET /api/hm-cs/fys          -> {"fys": [2026, 2025, ...]}
  GET /api/hm-cs?fy=2026      -> per-plant monthly series + FY totals
"""
from fastapi import APIRouter, HTTPException, Query

import hm_cs_dashboard as dash

# Plain `def` handlers run in FastAPI's threadpool, so the DB reads don't block the event loop.
router = APIRouter(prefix="/api/hm-cs", tags=["hm-cs"])


@router.get("/fys")
def fys():
    return {"fys": dash.available_fys()}


@router.get("")
def report(fy: int = Query(...)):
    if not 1990 <= fy <= 2100:
        raise HTTPException(status_code=400, detail="fy must be the FY start year, e.g. 2026")
    return dash.build(fy)
