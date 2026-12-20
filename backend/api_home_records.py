"""Record highlights for the home page (home_records.py).

  GET /api/home-records?month=2026-11 -> records set by that month, and by April to that month
"""
from fastapi import APIRouter, HTTPException, Query

import home_records

# Plain `def`: the first build runs page 27 once per FY, so it belongs in the threadpool.
router = APIRouter(tags=["home"])


@router.get("/api/home-records")
def get_home_records(month: str = Query(..., pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")):
    try:
        return home_records.generate_home_records(month)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
