"""
API for the Rail Movement Cell's monthly Despatch Summary Report (rake
loading / despatch) — see excel_extractors/pdf_extractor_rake_despatch.py
for the parsing and rake_despatch_report.py for the report and insights
(Reports > Rail Logistics > Rake Despatch; web page only).

Flow (as /api/coal-co2):
  1. POST /preview — extract the PDF; returns the data, the PDF's own
     consistency `checks`, `changes`: the report month's stored figures this
     file replaces (a re-upload), and `differences`: earlier months where the
     file disagrees with what is saved. Only the report month is saved (plus
     earlier months with nothing saved yet), so differences are for checking.
  2. POST /insert  — save the previewed data. 409 when it changes stored
     figures unless confirm_replace=true.
  3. GET /report?month=YYYY-MM — the report page's data.
     GET /months — uploaded months, newest first.
  4. GET/POST /manual — manual entry of what pages 40.1-40.3 print for one
     month (plan avg/day, rakes by plant x wagon type), for months with no PDF.
"""
import os
import re
import sys
import tempfile
import traceback
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile

sys.path.insert(0, str(Path(__file__).parent / "excel_extractors"))
from pdf_extractor_rake_despatch import extract  # noqa: E402

from api_unified_techno import _validate_month  # noqa: E402
import auth as _auth  # noqa: E402
from auth import get_current_user_optional  # noqa: E402
from repo import rake as rrake  # noqa: E402
import rake_despatch_report  # noqa: E402

router = APIRouter(prefix="/api/rake-despatch", tags=["rake-despatch"])


def _user_email(request: Request) -> Optional[str]:
    try:
        from auth import COOKIE_NAME
        user = get_current_user_optional(request.cookies.get(COOKIE_NAME))
        return user["email"] if user else None
    except Exception:
        return None


def _changes(data: dict) -> tuple:
    """-> (changes, differences). `changes`: stored figures of the report
    month this upload replaces (saving asks to confirm). `differences`: earlier
    months where the file disagrees with what is saved; those are not saved
    (only the report month is, plus months with nothing saved yet), so the
    list is for checking either this file or the earlier upload."""
    changes, diffs = [], []
    month = data["report_month"]
    if rrake.rake_despatch_upload(month):
        changes.append(f"{month} has already been uploaded; its page-1 commodity rakes and plan, slab, export, "
                       "wagon-type and history figures are replaced.")
    types = data.get("types") or {}
    if types:
        stored = {}
        for r in rrake.rake_despatch_type_rows(min(types), max(types)):
            stored.setdefault(r["report_month"], {}).setdefault(r["plant_code"], {})[r["wagon_type"]] = r["rakes"]
        for m in sorted(types):
            for plant, by_type in types[m].items():
                old = stored.get(m, {}).get(plant)
                if m != month and old is not None and old != by_type:
                    diffs.append(f"{plant} {m} (page 2): saved {sum(old.values())} rakes "
                                 f"({_types_txt(old)}), this file {sum(by_type.values())} ({_types_txt(by_type)}).")
    history = data.get("history") or {}
    if history:
        stored = {(r["report_month"], r["plant_code"]): r["rakes"]
                  for r in rrake.rake_despatch_history_rows(min(history), max(history))}
        diff = [f"{p} {m}: saved {stored[(m, p)]}, this file {v}" for m in sorted(history) for p, v in history[m].items()
                if m != month and (m, p) in stored and stored[(m, p)] != v]
        if diff:
            diffs.append(f"Page 5 history differs for {len(diff)} plant-month(s): " + "; ".join(diff[:12])
                         + (" ..." if len(diff) > 12 else ""))
    return changes, diffs


def _types_txt(by_type: dict) -> str:
    return ", ".join(f"{w} {n}" for w, n in sorted(by_type.items()) if n)


@router.post("/preview")
async def preview_rake_despatch(file: UploadFile = File(..., description="Despatch Summary Report (.pdf)")):
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    try:
        tmp.write(await file.read())
        tmp.close()
        try:
            data = extract(tmp.name)
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))
        return {
            "status": "preview",
            "source_file": file.filename or "",
            "data": data,
            **dict(zip(("changes", "differences"), _changes(data))),
        }
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Could not read this file: {type(e).__name__}: {e}")
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass


@router.post("/insert")
async def insert_rake_despatch(payload: dict, request: Request):
    """Body: {data: <preview's data>, source_file, confirm_replace}."""
    data = payload.get("data") or {}
    try:
        _validate_month(data.get("report_month", ""))
        changes, _diffs = _changes(data)
        if changes and not payload.get("confirm_replace"):
            raise HTTPException(status_code=409, detail="This upload changes saved figures:\n- " + "\n- ".join(changes))
        saved = rrake.save_rake_despatch(data, payload.get("source_file"), _user_email(request))
        return {"status": "ok", **saved}
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Save failed: {type(e).__name__}: {e}")


@router.get("/months")
def rake_despatch_months():
    return [{"report_month": u["report_month"], "as_on": str(u["as_on"]), "source_file": u["source_file"]}
            for u in rrake.rake_despatch_months()]


@router.get("/report")
def rake_despatch_report_data(month: str = Query(..., description="YYYY-MM")):
    _validate_month(month)
    return rake_despatch_report.build_report(month)


# ── manual entry (Data Entry > Reference & Records > Rake Despatch from Plants) ─
# What MIS pages 40.1-40.3 print for a month the PDF did not bring: each
# plant's plan avg/day and its rakes by wagon type (repo.rake.save_rake_despatch_manual).

# The wagon types the Despatch Summary Report prints; types already stored are offered too.
WAGON_TYPES = ["BOXN", "BRN", "BFNS", "BOST", "BOSM", "LRN", "SHRN", "FMP", "CONCOR", "DMT", "FOULAD"]


def _manual(month: str) -> dict:
    start = rake_despatch_report.fy_start_year(month)
    first = rake_despatch_report.fy_months(start - 1)[0]
    types = {}
    for r in rrake.rake_despatch_type_rows(month, month):
        types.setdefault(r["plant_code"], {})[r["wagon_type"]] = r["rakes"]
    seen = {r["wagon_type"] for r in rrake.rake_despatch_type_rows(first, month)}
    upload = rrake.rake_despatch_upload(month)
    plan = {r["plant_code"]: r["plan_per_day"] for r in rrake.rake_despatch_month_rows(month, month)
            if r["commodity"] == "IRON_STEEL"}
    return {"report_month": month, "plants": rake_despatch_report.PLANTS,
            "wagon_types": WAGON_TYPES + sorted(seen - set(WAGON_TYPES)),
            "source_file": upload["source_file"] if upload else None,
            "plan_avg_day": {p: plan.get(p) for p in rake_despatch_report.PLANTS}, "types": types}


def _count(v, what, integer):
    if v is None or v == "":
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0 or (integer and v != int(v)):
        raise HTTPException(status_code=422, detail=f"{what}: enter {'a whole number' if integer else 'a number'}, 0 or more")
    return int(v) if integer else float(v)


@router.get("/manual")
def rake_despatch_manual(month: str = Query(..., description="YYYY-MM")):
    _validate_month(month)
    return _manual(month)


@router.post("/manual")
def rake_despatch_manual_save(payload: dict, user: dict = Depends(_auth.require_editor_or_admin)):
    """Body: {report_month, plan_avg_day: {plant: n|null}, types: {plant: {wagon type: rakes|null}}}."""
    month = payload.get("report_month") or ""
    _validate_month(month)
    plants = rake_despatch_report.PLANTS
    plan, types = {}, {}
    for p, v in (payload.get("plan_avg_day") or {}).items():
        if p not in plants:
            raise HTTPException(status_code=422, detail=f"Unknown plant: {p}")
        plan[p] = _count(v, f"{p} plan avg/day", integer=False)
    for p, by_type in (payload.get("types") or {}).items():
        if p not in plants:
            raise HTTPException(status_code=422, detail=f"Unknown plant: {p}")
        for wagon, v in (by_type or {}).items():
            wagon = str(wagon).strip().upper()
            if not re.fullmatch(r"[A-Z0-9]{1,16}", wagon):
                raise HTTPException(status_code=422, detail=f"Wagon type {wagon!r}: letters and digits, up to 16")
            n = _count(v, f"{p} {wagon}", integer=True)
            if n is not None:
                types.setdefault(p, {})[wagon] = n
    if not types and all(v is None for v in plan.values()):
        raise HTTPException(status_code=422, detail="There is nothing to save.")
    saved = rrake.save_rake_despatch_manual(month, plan, types, user.get("email"))
    return {"status": "ok", "saved": saved, **_manual(month)}
