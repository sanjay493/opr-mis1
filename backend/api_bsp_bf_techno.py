"""
API endpoints for BSP Blast Furnace "V.PARAMETERS" techno data
(Report_format/Monthly/BSP/<Mon>'YY V.PARAMETERS ( <FY>)NEW WITH CDI-1.xls,
sheet 'FOR GM').

Saved under plant="BSP", units BF-4..BF-8 / BF_Shop, with the same param keys
the other BSP techno sources (Flash PDF, 3-page Tech, OISCO) use, so the
values reach the report pages. Records are MERGED into techno_data (non-null
values win, keys from other sources are kept), never a blind overwrite — the
same contract as api_rsp_bf_glance.py. The preview is enriched with the
current DB values so the Techno data-entry page can show DB vs extracted and
let the user untick individual parameters before saving.
"""

import os
import sys
import tempfile
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile, File, Form

_TP_DIR = str(Path(__file__).parent / "techno_project")
if _TP_DIR not in sys.path:
    sys.path.insert(0, _TP_DIR)

from bsp_bf_technopara_extractor import BspBfTechnoExtractor  # noqa: E402
from repo.techno import merge_upsert_techno_data, enrich_techno_records_with_db  # noqa: E402
from api_unified_techno import validate_units_for_plant, _validate_month  # noqa: E402

router = APIRouter(prefix="/api/bsp-bf-techno", tags=["bsp-bf-techno"])

PLANT = "BSP"


@router.post("/preview")
async def preview_bsp_bf_techno(
    file: UploadFile = File(..., description="BSP BF V.PARAMETERS workbook (.xls, sheet 'FOR GM')"),
    report_month: str = Form(..., description="Report month in YYYY-MM format, e.g. 2026-10"),
):
    """Extract the selected month from the V.PARAMETERS workbook without
    saving — returns records enriched with the current DB values for review."""
    _validate_month(report_month)

    suffix = Path(file.filename or "upload.xls").suffix or ".xls"
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        tmp.write(await file.read())
        tmp.close()

        extractor = BspBfTechnoExtractor(tmp.name, report_month=report_month)
        try:
            records = extractor.extract()
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))
        if not records:
            raise HTTPException(
                status_code=422,
                detail="No data extracted — verify this is the V.PARAMETERS workbook "
                       "(sheet 'FOR GM') and that the selected month is reported in it.",
            )

        preview_records = [
            {"unit": rec["unit"], "techno_json": rec["techno_json"]}
            for rec in records
        ]
        total_params = sum(len(r["techno_json"]["month"]) for r in preview_records)

        enrich_techno_records_with_db(preview_records, PLANT, report_month)

        return {
            "status": "preview",
            "plant": PLANT,
            "report_month": report_month,
            "source_file": file.filename or "",
            "units_extracted": len(preview_records),
            "total_params": total_params,
            "records": preview_records,
            "warnings": extractor.warnings,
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


@router.post("/insert")
async def insert_bsp_bf_techno(payload: dict):
    """Merge previously-previewed V.PARAMETERS records into techno_data.

    Body: { report_month, source_file, records: [{unit, techno_json}] }
    """
    report_month = payload.get("report_month", "")
    source_file = payload.get("source_file", "")
    records = payload.get("records", [])

    _validate_month(report_month)
    if not records:
        raise HTTPException(status_code=400, detail="No records to insert")
    validate_units_for_plant(PLANT, (rec.get("unit", "") for rec in records))

    saved_count = 0
    for rec in records:
        try:
            merge_upsert_techno_data(
                plant=PLANT,
                report_month=report_month,
                unit=rec["unit"],
                new_techno_json=rec["techno_json"],
                source_file=source_file,
            )
            saved_count += 1
        except Exception as e:
            print(f"Warning: Could not save {rec.get('unit')}: {e}")

    return {
        "status": "ok",
        "plant": PLANT,
        "report_month": report_month,
        "source_file": source_file,
        "units_extracted": len(records),
        "units_saved": saved_count,
        "units": [rec["unit"] for rec in records],
    }
