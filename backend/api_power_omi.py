"""
API endpoints for the "Power-OIS" monthly workbook — see
excel_extractors/excel_extractor_power_omi.py for the parsing itself and
its module docstring for the source workbook's layout.

Flow (mirrors /api/coal-omi's preview/insert/conflict pattern):
  1. POST /preview — extract (no DB writes), flag any existing
     power_data_table overlap for the records found.
  2. POST /insert — upsert the (client-confirmed) records into
     power_data_table. 409s on conflicts unless confirm_replace=true.
"""

import os
import sys
import tempfile
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile, File

sys.path.insert(0, str(Path(__file__).parent / "excel_extractors"))
from excel_extractor_power_omi import extract_power_omi  # noqa: E402

from repo import ops as rop  # noqa: E402
import dbengine  # noqa: E402
from repo import misc as rmisc  # noqa: E402

router = APIRouter(prefix="/api/power-omi", tags=["power-omi"])


def _existing_conflicts(records: list) -> list:
    """Records whose (report_month, plant_name, item_name) already holds a
    non-null value in power_data_table."""
    conn = dbengine.connect()
    cur = conn.cursor()
    conflicts = []
    try:
        for rec in records:
            row = rmisc.power_value_row(cur, rec["report_month"], rec["plant_name"], rec["item_name"])
            if row and row[0] is not None:
                conflicts.append(rec)
    finally:
        conn.close()
    return conflicts


@router.post("/preview")
async def preview_power_omi(file: UploadFile = File(..., description="Power-OIS report (.xlsx)")):
    suffix = Path(file.filename or "upload.xlsx").suffix or ".xlsx"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        tmp.write(await file.read())
        tmp.close()

        try:
            result = extract_power_omi(tmp.name)
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))

        conflicts = _existing_conflicts(result["records"])
        return {
            "status": "preview",
            "source_file": file.filename or "",
            "records": result["records"],
            "months": result["months"],
            "plants_found": result["plants_found"],
            "warnings": result["warnings"],
            "record_count": len(result["records"]),
            "has_existing": bool(conflicts),
            "existing_conflicts_count": len(conflicts),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass


def _item_names() -> list:
    """Every editable DB item_name of one month, in the report's column order."""
    import page_power_data as pp
    names = [f"plan_{k}" for k, _ in pp._PLAN_ITEMS]
    names += [f"actual_{k}" for k, _ in pp._ACTUAL_ITEMS]
    names += [k for k, _ in pp._GRID_ITEMS]
    names += [f"last_year_{k}" for k, _ in pp._LAST_YEAR_ITEMS]
    return names


@router.get("/month")
async def get_power_month(month: str):
    """One month's stored power figures for every plant, with the layout the
    edit page draws: {plants, columns:[{item,label,group}], values:{plant:{item:v}}}.
    Cumulative snapshots are the same item names with a `_cum` suffix."""
    import page_power_data as pp
    conn = dbengine.connect()
    cur = conn.cursor()
    try:
        rows = rmisc.power_rows_for_months(cur, [month])
    finally:
        conn.close()
    values: dict = {p: {} for p in pp._PLANTS}
    for _rm, plant, item, value in rows:
        values.setdefault(plant, {})[item] = value
    columns = (
        [{"item": f"plan_{k}", "label": l, "group": "PLAN"} for k, l in pp._PLAN_ITEMS]
        + [{"item": f"actual_{k}", "label": l, "group": "ACTUAL"} for k, l in pp._ACTUAL_ITEMS]
        + [{"item": k, "label": l, "group": "GRID & CONSUMPTION"} for k, l in pp._GRID_ITEMS]
        + [{"item": f"last_year_{k}", "label": l, "group": "LAST YEAR"} for k, l in pp._LAST_YEAR_ITEMS]
    )
    return {"month": month, "plants": pp._PLANTS, "columns": columns, "values": values}


@router.put("/month")
async def put_power_month(payload: dict):
    """Body: { month, values: [{plant, item, value}] } — value null clears the
    figure. Only items of the page's own columns (month or `_cum`) are taken."""
    import page_power_data as pp
    month = payload.get("month") or ""
    values = payload.get("values") or []
    if not month or not values:
        raise HTTPException(status_code=400, detail="month and values are required")
    allowed = set(_item_names()) | {f"{n}_cum" for n in _item_names()}
    for v in values:
        if v.get("plant") not in pp._PLANTS or v.get("item") not in allowed:
            raise HTTPException(status_code=400, detail=f"Unknown plant/item: {v.get('plant')}/{v.get('item')}")
        if v.get("value") is not None:
            try:
                v["value"] = float(v["value"])
            except (TypeError, ValueError):
                raise HTTPException(status_code=400, detail=f"Not a number: {v['plant']}/{v['item']}")
    conn = dbengine.connect()
    cur = conn.cursor()
    try:
        for v in values:
            rmisc.upsert_power_value(cur, month, v["plant"], v["item"], v["value"])
        conn.commit()
    finally:
        conn.close()
    return {"status": "success", "saved": len(values)}


@router.post("/insert")
async def insert_power_omi(payload: dict):
    """Body: { records: [{report_month, plant_name, item_name, value}, ...],
               source_file, confirm_replace: bool }"""
    records = payload.get("records", [])
    source_file = payload.get("source_file", "")
    confirm_replace = bool(payload.get("confirm_replace"))

    if not records:
        raise HTTPException(status_code=400, detail="No records to insert")

    conflicts = _existing_conflicts(records)
    if conflicts and not confirm_replace:
        months = sorted({c["report_month"] for c in conflicts})
        plants = sorted({c["plant_name"] for c in conflicts})
        raise HTTPException(
            status_code=409,
            detail=(
                f"{len(conflicts)} value(s) already exist for "
                f"{', '.join(months)} ({', '.join(plants)}). "
                "Confirm to overwrite with the newly extracted figures."
            ),
        )

    conn = dbengine.connect()
    cur = conn.cursor()
    saved = 0
    try:
        for rec in records:
            rmisc.upsert_power_value(cur, rec["report_month"], rec["plant_name"], rec["item_name"], rec["value"])
            saved += 1
        conn.commit()
    finally:
        conn.close()

    # report_month column is CHAR(7) — log against the latest month actually
    # present among the saved records (a single upload spans many months).
    latest_month = max((r["report_month"] for r in records), default="0000-00")
    rop.log_extraction(
        plant="SAIL", report_month=latest_month,
        file_name=source_file, sheet_name="",
        source_type="Power-OIS Monthly Report",
        items_extracted=saved,
    )

    return {"status": "success", "saved": saved}
