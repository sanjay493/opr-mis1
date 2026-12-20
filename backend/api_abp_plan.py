"""ABP planning (abp_plan.py, abp_plan_report.py) for /reports/abp.

  GET    /api/abp-plan/fys                        -> {"fys": [2027, ...], "default": 2027}
  GET    /api/abp-plan/versions?fy=2027           -> {"plants": [...], "versions": [...]} (no inputs)
  GET    /api/abp-plan/version/{id}               -> the version with inputs, result and checks
  POST   /api/abp-plan/calculate                  -> result and checks of unsaved inputs (reads only, public)
  POST   /api/abp-plan/version                    -> new version: a copy, or the workbook's figures (editor)
  POST   /api/abp-plan/version/{id}               -> save (editor); 409 when someone saved since it was loaded
  POST   /api/abp-plan/version/{id}/select        -> make it the plant's plan (editor)
  DELETE /api/abp-plan/version/{id}               -> delete, unless selected (editor)
  GET    /api/abp-plan/compare?a=1&b=2            -> two versions of one plant
  GET    /api/abp-plan/report/{bf|sms|balance}?fy=2027
  ... each report and version also with /xlsx and /pdf.

The writes are gated by EditorAdminGateMiddleware via constants.PAGE_MODULES["abp_plan"]."""
import json
from typing import Any, Literal, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel

import abp_plan as ap
import abp_plan_report as rep
from api_rmt_plan import _user_email
from app_actual_trend import fy_label
from colors_loader import load_colors_config
from repo import misc as rmisc
from repo.conn import IntegrityError

# Plain `def` handlers: FastAPI runs them in its threadpool, so the DB reads
# and the synchronous Playwright render don't block the event loop.
router = APIRouter(prefix="/api/abp-plan", tags=["abp-plan"])
_TYPES = {"xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "pdf": "application/pdf"}


class CalculateRequest(BaseModel):
    plant: str
    fy: int
    inputs: dict[str, Any]


class NewVersion(BaseModel):
    plant: str
    fy: int
    name: str
    copy_from: Optional[int] = None


class SaveVersion(BaseModel):
    name: str
    note: Optional[str] = None
    inputs: dict[str, Any]
    updated_at: str


def _check_fy(fy: int):
    if not 1990 <= fy <= 2100:
        raise HTTPException(400, "fy must be the FY start year, e.g. 2027")


def _name(name: str) -> str:
    name = name.strip()
    if not 1 <= len(name) <= 60:
        raise HTTPException(400, "Give the version a name of 1 to 60 characters")
    return name


def _load(version_id: int):
    row = rmisc.abp_plan_row(version_id)
    if row is None:
        raise HTTPException(404, "This version no longer exists")
    inputs = json.loads(row["inputs"])
    return {**row, "inputs": inputs}, inputs


def _file(report, ext):
    content = rep.build_xlsx(report, load_colors_config()) if ext == "xlsx" else rep.render_pdf(report, load_colors_config())
    return Response(content, media_type=_TYPES[ext],
                    headers={"Content-Disposition": f'attachment; filename="{report["file"]}.{ext}"',
                             "Access-Control-Expose-Headers": "Content-Disposition"})


def _calc(plant, fy, inputs):
    try:
        return rep.calculate(plant, fy, inputs)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.get("/fys")
def fys():
    years, default = rep.plan_fys()
    return {"fys": years, "default": default}


@router.get("/versions")
def versions(fy: int = Query(...)):
    _check_fy(fy)
    rows = rmisc.abp_plan_rows(fy_label(fy))
    return {"plants": ap.PLANTS, "versions": [{k: v for k, v in r.items() if k != "inputs"} for r in rows]}


@router.get("/version/{version_id}")
def version(version_id: int):
    row, inputs = _load(version_id)
    _, res, warnings = _calc(row["plant"], int(row["fy"][:4]), inputs)
    layout = ap.LAYOUT.get(row["plant"])
    return {**row, "result": res, "checks": warnings, "facilities": ap.facilities(row["plant"], int(row["fy"][:4])),
            "balance": layout["balance"] if layout else None}


@router.post("/calculate")
def calculate(body: CalculateRequest):
    _check_fy(body.fy)
    _, res, warnings = _calc(body.plant, body.fy, body.inputs)
    return {"result": res, "checks": warnings}


@router.post("/version")
def create(body: NewVersion, request: Request):
    _check_fy(body.fy)
    if body.plant not in ap.PLANTS:
        raise HTTPException(400, f"Unknown plant {body.plant}")
    name = _name(body.name)
    if body.copy_from is not None:
        src, inputs = _load(body.copy_from)
        if src["plant"] != body.plant:
            raise HTTPException(400, "Copy a version of the same plant")
        note, inputs = src["note"], ap.fit_to_fy(inputs, body.fy) if body.plant in ap.LAYOUT else inputs
    else:
        _, note, inputs = ap.starting_versions(body.plant, body.fy)[0]
    clean, _, _ = _calc(body.plant, body.fy, inputs)
    try:
        new_id = rmisc.create_abp_plan(body.plant, fy_label(body.fy), name, note or None, json.dumps(clean), _user_email(request))
    except IntegrityError:
        raise HTTPException(409, f"{body.plant} already has a version named '{name}' for this FY")
    return {"id": new_id}


@router.post("/version/{version_id}")
def save(version_id: int, body: SaveVersion, request: Request):
    row, _ = _load(version_id)
    name, note = _name(body.name), (body.note or "").strip()
    if len(note) > 500:
        raise HTTPException(400, "The note can have at most 500 characters")
    clean, _, _ = _calc(row["plant"], int(row["fy"][:4]), body.inputs)
    try:
        ok = rmisc.save_abp_plan(version_id, name, note or None, json.dumps(clean), body.updated_at, _user_email(request))
    except IntegrityError:
        raise HTTPException(409, f"{row['plant']} already has a version named '{name}' for this FY")
    if not ok:
        raise HTTPException(409, "Someone else saved this version after you opened it. Nothing was overwritten: "
                                 "reload it, or copy your changes to a new version")
    return {"status": "ok"}


@router.post("/version/{version_id}/select")
def select(version_id: int):
    if not rmisc.select_abp_plan(version_id):
        raise HTTPException(404, "This version no longer exists")
    return {"status": "ok"}


@router.delete("/version/{version_id}")
def delete(version_id: int):
    _load(version_id)
    if not rmisc.delete_abp_plan(version_id):
        raise HTTPException(409, "The selected version can't be deleted: select another one first")
    return {"status": "ok"}


@router.get("/version/{version_id}/{ext}")
def version_file(version_id: int, ext: Literal["xlsx", "pdf"]):
    row, inputs = _load(version_id)
    clean, res, warnings = _calc(row["plant"], int(row["fy"][:4]), inputs)
    return _file(rep.version_report(row, clean, res, warnings), ext)


@router.get("/compare")
def compare(a: int = Query(...), b: int = Query(...)):
    pair = []
    for version_id in (a, b):
        row, inputs = _load(version_id)
        clean, res, _ = _calc(row["plant"], int(row["fy"][:4]), inputs)
        pair.append((row, clean, res))
    if pair[0][0]["plant"] != pair[1][0]["plant"]:
        raise HTTPException(400, "Compare two versions of the same plant")
    return rep.compare_report(*pair)


@router.get("/report/{kind}")
def report(kind: Literal["bf", "sms", "balance"], fy: int = Query(...)):
    _check_fy(fy)
    return rep.REPORTS[kind](fy)


@router.get("/report/{kind}/{ext}")
def report_file(kind: Literal["bf", "sms", "balance"], ext: Literal["xlsx", "pdf"], fy: int = Query(...)):
    _check_fy(fy)
    return _file(rep.REPORTS[kind](fy), ext)
