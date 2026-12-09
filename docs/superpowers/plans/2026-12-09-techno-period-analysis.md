# Techno Period Analysis Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An Analyse-menu page where any set of months (calendar year, Jan-Nov, FY, ticked months) gives the 12 major techno parameters per plant and SAIL, computed fresh, with monthly values and HM/CS weights shown, plus Excel.

**Architecture:** `plant_period_value` / `sail_period_value` in `techno_period.py` gain a `detail` key (month rows with value and weight). New `build_period_trace` calls them directly (never the reported-cum shortcut). Two new POST endpoints; new Next page + view reading them.

**Tech Stack:** FastAPI, openpyxl, pytest, Next 16 (read `frontend/node_modules/next/dist/docs/` before frontend work).

**Spec:** `docs/superpowers/specs/2026-12-09-techno-period-analysis-design.md`

## Global Constraints

- No SQL outside `backend/repo/` (guard test `tests/test_repo_boundary.py`).
- Python: `backend/venv/Scripts/python.exe -m pytest ...`.
- Do not change `build_period_report` output used by Custom Period (an extra `detail` key is allowed; existing keys unchanged).
- Do not touch PDF templates / layout files.
- Frontend styles follow `TechnoCustomView.js` (helpers in `techno/shared.js`).

## Review Focus

- One-month selection: returns that month's value, no crash.
- Plant with no data in the months: value None, row shows "-", warning "No data in this period."
- Missing weight for a month: falls back to average, warning shown, detail shows weight blank.
- Months unsorted/duplicated: trace sorts and dedups.
- Invalid month string, empty list, or >36 months: HTTP 400.

---

### Task 1: `detail` in period values + `build_period_trace`

**Files:**
- Modify: `backend/techno_period.py` (`plant_period_value`, `sail_period_value`, add `build_period_trace`)
- Test: `backend/tests/test_techno_period_trace.py`

**Interfaces:**
- Produces: result dicts of `plant_period_value` / `sail_period_value` gain `"detail": List[dict]`.
  - plant, unit kind, row: `{"month": str, "unit": str, "value": float, "weight": Optional[float]}`
  - plant, sms kind, row: `{"month": str, "shop": str, "value": float, "weight": Optional[float]}`
  - SAIL row: `{"plant": str, "value": float, "weight": Optional[float]}` (weight = plant's period production sum, None if <= 0)
  - Empty-result dicts get `"detail": []`.
- Produces: `build_period_trace(plants: List[str], params: Optional[List[str]], months: List[str]) -> Dict` returning `{"months": [sorted unique], "sections": [{"parameter": str, "unit": str, "method": str, "basis": Optional[str], "rows": [{"plant": str, "value": Optional[float], "display": str, "method_used": str, "warnings": [str], "detail": [...]}]}]}`. `method`/`basis` come from `_tc.get_rule(pdef["key"])` (`basis` is "hm", "crude_steel" or None).

- [ ] **Step 1: Write failing tests** in `tests/test_techno_period_trace.py`, monkeypatching `techno_period._plant_month_values` to `{"2026-01": (100.0, "BF_Shop"), "2026-02": (200.0, "BF_Shop")}` and `techno_period._tc._plant_production` to `{"2026-01": 10.0, "2026-02": 30.0}`:
  - `test_plant_detail_weights`: Coke Rate for BSP gives `value == 175.0` and `detail == [{"month":"2026-01","unit":"BF_Shop","value":100.0,"weight":10.0},{"month":"2026-02","unit":"BF_Shop","value":200.0,"weight":30.0}]`.
  - `test_missing_weight_falls_back`: `_plant_production` returns only 2026-01 -> `method_used == "average"`, value 150.0, detail weight for 2026-02 is None, warnings non-empty.
  - `test_trace_never_uses_reported_cum`: `build_period_trace(["BSP"], ["Coke Rate"], ["2026-04","2026-05"])` returns `method_used == "weighted"`; `techno_period._reported_cum_cell` monkeypatched to raise is never called.
  - `test_trace_dedups_and_sorts`: months `["2026-02","2026-01","2026-02"]` -> `months == ["2026-01","2026-02"]`.
  - `test_trace_section_meta`: params `["Coke Rate"]` -> one section with `method == "weighted"`, `basis == "hm"`.
- [ ] **Step 2:** Run `venv/Scripts/python.exe -m pytest tests/test_techno_period_trace.py -v` -> FAIL.
- [ ] **Step 3:** Add `detail` to every return dict of both functions (including empty results); implement `build_period_trace` looping `MAJOR_TECHNO_PARAMS` (filtered by `params` display names as `build_period_report` does) x plants, using `sail_period_value` for "SAIL" else `plant_period_value`, one shared `cache` and `dcache`.
- [ ] **Step 4:** New tests PASS; `venv/Scripts/python.exe -m pytest tests -q -x` all pass (Custom Period unaffected).
- [ ] **Step 5:** Commit `feat(techno): period trace with monthly values and weights`.

### Task 2: Endpoints and Excel

**Files:**
- Modify: `backend/main.py` (after `techno_custom_period_pdf`, ~line 4776; add both paths to `_PUBLIC_WRITE_PATHS`, ~line 923)
- Modify: `backend/page_techno_custom_export.py` (add `build_trace_excel_bytes(data: dict) -> bytes`)
- Test: `backend/tests/test_techno_period_trace.py`

**Interfaces:**
- Consumes: `techno_period.build_period_trace`.
- Produces: `POST /api/techno-period-trace` with body `{"plants": [...], "params": [...], "months": ["YYYY-MM", ...]}` returning the trace dict; `POST /api/techno-period-trace/excel` same body returning xlsx (`Techno_Period_Analysis.xlsx`). Helper `_techno_trace_payload(payload) -> (plants, params, months)` reuses the plant/param checks of `_techno_period_payload`; months must match `^\d{4}-(0[1-9]|1[0-2])$`, 1 to 36 of them, else HTTP 400. Handlers use `run_in_threadpool` and wrap errors in HTTP 500 like the neighbouring routes.
- Excel: sheet "Summary" (rows = plants incl. SAIL, columns = parameters, period value, month span in header) and sheet "Workings" (per parameter a header with method/basis; per plant a block of Month, Unit/Shop, Value, Weight, Weight share %, then a result row; SAIL blocks list plants).

- [ ] **Step 1: Write failing tests** with FastAPI `TestClient`, `techno_period.build_period_trace` monkeypatched to a fixed dict: 200 with that JSON; 400 for months `["2026-13"]`, `[]`, and 37 months; the excel route returns bytes that `openpyxl.load_workbook` opens with sheets `["Summary", "Workings"]`.
- [ ] **Step 2:** Run -> FAIL.
- [ ] **Step 3:** Implement routes, payload helper, Excel builder (follow `build_period_excel_bytes` styling), and the `_PUBLIC_WRITE_PATHS` entries.
- [ ] **Step 4:** Tests PASS; `tests/test_repo_boundary.py` PASS.
- [ ] **Step 5:** Commit `feat(techno): period trace endpoints and Excel export`.

### Task 3: Frontend page and nav entry

**Files:**
- Create: `frontend/src/app/reports/techno-period/page.js` (same shape as `reports/techno-custom/page.js`)
- Create: `frontend/src/components/techno/TechnoPeriodView.js`
- Modify: `frontend/src/components/navItems.js` (Analyse > Dashboards: label "Techno Period Analysis", link `/reports/techno-period`, subject `TECHNO`, icon, one-line desc)

**Interfaces:**
- Consumes: `/api/production-query-meta` (`months`), `POST /api/techno-period-trace` and `/excel`, and `downloadFile`, `ExportButtons`, `pillStyle`, `th`, `cell`, `fmtNum` from `techno/shared.js`.

- [ ] **Step 1:** Build `TechnoPeriodView`: plant pills (incl. SAIL), 12-parameter checkboxes (lists copied from `TechnoCustomView.js`), month picker = FY dropdown with "Whole FY", a year select with "Calendar year", a From-To month range that ticks months, and per-FY tick boxes; selected-month count shown. Generate posts to the trace endpoint; results hidden when inputs change (same inputs-key pattern as Custom Period).
- [ ] **Step 2:** Result: summary table (parameter sections, plant rows, period value, method badge, `*` + tooltip for warnings); each row expands to its month/weight rows (Month, Unit/Shop, Value, Weight, Weight %); SAIL rows list plants. Note line that April-to-X periods may differ slightly from page 27's reported till-month. Excel button posts the same body.
- [ ] **Step 3:** `cd frontend && npm run lint` -> no new errors.
- [ ] **Step 4:** Browser check at `http://localhost:3000/reports/techno-period`: Calendar year 2025, all plants/params, Generate; verify one BSP Coke Rate by hand (sum of value x HM / sum of HM from the expanded rows); download Excel and open both sheets; try Jan-Nov and a single month.
- [ ] **Step 5:** Commit `feat(techno): Techno Period Analysis page under Analyse`.
