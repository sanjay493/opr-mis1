# RMT Availability Report Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An "Availability" entry form (APP / Operating Plan / IPT mapped from the DB, other cells typed) that downloads as Excel and PDF, matching `Book1.xlsx`.

**Architecture:** Mirror the RMT plan: `rmt_avail.py` (row layout, mapping, calculation), `api_rmt_avail.py` (JSON, form, save, xlsx, pdf), `rmt_avail_pdf.py`, one table `rmt_avail_row` with repo functions in `repo/misc.py`, and a `rmt-avail` entry Form.

**Tech Stack:** FastAPI, MySQL (`%s`), openpyxl, Playwright PDF, Next.js 16 / React.

**Spec:** `docs/superpowers/specs/2026-12-29-rmt-availability-design.md`

## Global Constraints

- All SQL only in `backend/repo/`; native MySQL `%s`; every repo write calls `_ver.bump(cur)` first.
- New table goes in `backend/scripts/v2/schema_v2.sql` AND `backend/scripts/v2/migrate_add_rmt_avail.sql`.
- Units '000 T; `ipt_monthly.plan` is tonnes (divide by 1000).
- PDF colours only via `colors_config.json` keys (reuse the RMT plan PDF's); never hard-code hex in templates.
- Python: `backend/venv/Scripts/python.exe -m pytest`; guard tests stay green.
- Read `frontend/AGENTS.md` before frontend work.

## Review Focus

- Month with no saved data and no IPT rows: form and downloads still work (blanks, totals 0).
- Month where a mapped DB item is missing: cell blank and editable, totals ignore it, no crash.
- OP missing in the DB: shows APP (flagged) as the sheet does; a typed OP wins.
- Blank typed cell vs 0: blank is None and stays blank; 0 is kept.
- Saving twice replaces rather than duplicates; unknown row key is rejected (400).

---

### Task 1: Storage

**Files:** Modify `backend/scripts/v2/schema_v2.sql`, `backend/repo/misc.py`; Create `backend/scripts/v2/migrate_add_rmt_avail.sql`, `backend/tests/test_rmt_avail.py`.

**Interfaces — Produces:**
- Table `rmt_avail_row(report_month CHAR(7), row_key VARCHAR(32), export_qty DOUBLE NULL, ps_ic DOUBLE NULL, stock DOUBLE NULL, app_typed DOUBLE NULL, op_typed DOUBLE NULL, remarks TEXT NULL, PK(report_month,row_key), FK cal_month)`.
- `repo.misc.rmt_avail_manual(month: str) -> dict[str, dict] | None`: `{row_key: {export_qty, ps_ic, stock, app_typed, op_typed, remarks}}`; `None` when the month has no rows.
- `repo.misc.save_rmt_avail_manual(month: str, rows: list[dict], user: str | None) -> None`: replaces the month's rows; each dict has `row_key` plus the six value keys.

- [ ] **Step 1:** Write `test_save_read_replace` in `tests/test_rmt_avail.py` (pattern: `tests/test_rmt_plan.py`, `mysql_db` fixture): `rmt_avail_manual("2026-11") is None`; save two rows, assert `data_version` grew and values read back (0 kept as 0, blank as None); save one row, assert only it remains.
- [ ] **Step 2:** Run it; expect FAIL (no function).
- [ ] **Step 3:** Add the table to `schema_v2.sql` (comment names the repo functions, like the neighbouring `rmt_*` tables) and the same DDL to `migrate_add_rmt_avail.sql`; implement both repo functions next to `rmt_plan_manual` (bump, `_keys.ensure_month`, DELETE then INSERT, `_keys.fits("row_key", ..., 32, nullable=False)`).
- [ ] **Step 4:** Run `venv/Scripts/python.exe -m pytest tests/test_rmt_avail.py tests/test_schema_v2.py tests/test_repo_boundary.py tests/test_repo_writes_bump.py tests/test_repo_oracle.py -q`; expect PASS (fix any guard that lists tables/functions).
- [ ] **Step 5:** Commit.

### Task 2: Row layout, mapping, calculation

**Files:** Create `backend/rmt_avail.py`; Modify `backend/tests/test_rmt_avail.py`.

**Interfaces — Consumes:** `repo.misc.rmt_avail_manual`; `main._op_cmp_cells(plants, [month]) -> {(plant, item): {"app", "op", ...}}` (lazy import as `rmt_plan._cells` does); `repo.ipt.month_value_rows(cur, month)` rows `(item, from, to, plan, actual, plan_tonnage, actual_tonnage)`.
**Produces:**
- `ROWS: list[dict]` each `{key, kind: "plant"|"item"|"subtotal"|"group", plant, label, items: list[str], avail: "net"|"net_stock"|"op", ipt: bool, in_total: bool}`; keys like `BSP.wire_rods`, `BSP.total`, `G.5isp`, `G.lp`, `G.fp`, `G.sail`.
- `compute(month_cells: dict, ipt: dict[str, float], manual: dict) -> list[dict]` (pure) → per row `{key, kind, label, app, op, op_is_app, ipt, avail, export_qty, ps_ic, stock, remarks, app_mapped, op_mapped}`.
- `generate(month: str) -> dict` → `{"month", "title": "SAIL : Saleable Steel production plan and availability -May'26", "rows": [...]}` (loads cells, IPT, manual and calls `compute`).
- `form_keys() -> set[str]` of editable row keys.

Mapping (sheet row → DB item names; unlisted rows are fully typed): BSP Wire Rods `WIRERODS`; MM `MM`; Rounds & Bars (BRM) `BARS&RODMILL`; Rail (RSM) `RSM_RAIL`; Rail (URM) `URM_RAIL`; Hy.Struls none; Plates `PLATEMILL`; Semis `Saleable Semis`. DSP: Med Structurals (SM) none; (MSM) `MSM`; Round & bars (MM) `MM`; Wheel & Axle `WAP`; SPU Kandrori / Jagdishpur none; Semis `Saleable Semis`. RSP: Old Plate Mill `OPM Plate`; New Plate Mill `NPM Plate`; HR Plates none; HR Plates (new) `HSM-2 HR Plate`; HRP existing/new SSL none and `in_total` False; HR Coils none; HR Coils (new) `HSM-2 HR Coil (Sale)`; CRNO `CRNO Coils`; ERW Pipes `ERW Pipes`; SW Pipes `SW Pipes`; Semis none. BSL: HR Plates `HSM HR Plate`; HR Coils `HSM HR Coil (Sale)`; HR Sheets `HR Sheet`; CR old `CR(1&2) Total Saleable`; CR new `CR III Total Saleable`; GP/GC old `GP/GC`; GP/GC new `GPC3`; Thick plate none; Semis `Saleable Semis`. ISP: Round & Bars `BARMILL`; USM `USMILL`; WRM `WRMILL`; Semis `Saleable Semis`. ASP `Saleable Steel`; SSP (Carbon Steel) `Carbon Steel Production`; SSP (Stainless Steel) none; VISL `Saleable Steel`. `ipt=True` on each integrated plant's Semis row (IPT = sum of `plan` for semis items `CC Slabs`, `CC Blooms`, `CC Billets`, `CC Billets (105 sq mm)`, `Spade/ 2Pi / Jackal Slabs` with unit `T`, by `from` plant, /1000). Availability: BSP, ISP, DSP Semis → `net` (`op-export-ps_ic-ipt`); RSP and BSL rows → `net_stock` (`op+stock-export-ps_ic-ipt`); DSP non-semis, ASP, SSP, VISL → `op` (`= op`). Row APP/OP: a typed value wins over the DB; OP with neither equals APP and `op_is_app` True (as the sheet's `=+C27`). Subtotals sum `app, op, avail, export_qty, ps_ic, ipt, stock` of the plant's `in_total` rows; `G.5isp` sums the five plant subtotals; `G.lp` = BSP total − BSP Plates + DSP total + ISP total; `G.fp` = BSP Plates + RSP total + BSL total; `G.sail` = `G.5isp` + ASP + SSP carbon + SSP stainless + VISL.

- [ ] **Step 1:** Tests in `tests/test_rmt_avail.py` against `compute` with hand-built inputs, using the sheet's May'26 numbers: BSP Wire Rods APP 44.4314 / OP 44 / PS+IC 3 → avail 41; BSL Semis OP 60 / IPT 60 → avail 0; RSP New Plate Mill (OP none, APP 107, PS+IC 1, export 0.3) → `op_is_app`, avail 105.7; RSP SSL rows excluded from the RSP total; `G.lp`/`G.fp` identities; missing mapped item → `app` None, total ignores it; typed OP beats DB OP; 0 typed stays 0.
- [ ] **Step 2:** Run; expect FAIL.
- [ ] **Step 3:** Implement `ROWS`, `compute`, `generate`, `form_keys` as specified.
- [ ] **Step 4:** Run `tests/test_rmt_avail.py`; expect PASS. Also run `generate("2026-11")` against the live DB and eyeball APP/OP/IPT against `Book1.xlsx` structure.
- [ ] **Step 5:** Commit.

### Task 3: API and Excel

**Files:** Create `backend/api_rmt_avail.py`; Modify `backend/main.py` (include router next to `rmt_plan`'s); Modify `backend/tests/test_rmt_avail.py`.

**Interfaces — Produces:** router prefix `/api/rmt-avail`: `GET ""?month` → `generate`; `GET "/form"?month` → `{"month", "rows": generate rows with mapped flags}`; `POST ""` body `{month, rows: [{row_key, export_qty, ps_ic, stock, app_typed, op_typed, remarks}]}` → `{"status":"ok"}` (400 on bad month or unknown `row_key`; numbers parsed, blank → None; user from cookie as in `api_rmt_plan`); `GET "/xlsx"?month` → `RMT_Availability_<month>.xlsx`; `GET "/pdf"?month` → `RMT_Availability_<month>.pdf` (Task 4).
`_workbook(data: dict) -> bytes`: one landscape A4 fit-to-page sheet laid out like `Book1.xlsx` (title row, `Unit:'000T`, header row `ITEM | APP | Operating Plan | Availability for Home sales | Export | PS+IC | IPT | Stock avail for Sales | Remarks`, plant header and subtotal rows bold, group rows after); values written as numbers, Availability and subtotals as plain values.

- [ ] **Step 1:** Tests using the FastAPI test client pattern in `tests/test_repo_text_pages_ops.py`: POST then GET `/form` returns the typed values; unknown `row_key` → 400; `/xlsx` returns 200 and `openpyxl.load_workbook` shows the title and the BSP Wire Rods row.
- [ ] **Step 2:** Run; expect FAIL.
- [ ] **Step 3:** Implement router and `_workbook` following `api_rmt_plan.py`; register in `main.py`.
- [ ] **Step 4:** Run tests; expect PASS.
- [ ] **Step 5:** Commit.

### Task 4: PDF

**Files:** Create `backend/rmt_avail_pdf.py`; Modify `backend/api_rmt_avail.py`, `backend/tests/test_rmt_avail.py`.

**Interfaces — Produces:** `render_pdf(data: dict, colors: dict) -> bytes`, A4 landscape, one page (zoom-to-fit as `rmt_plan_pdf.render_pdf` does), same table as the sheet; colours from the keys `rmt_plan_pdf.py` already uses.

- [ ] **Step 1:** Test: `render_pdf(generate-like data, colors)` starts with `b"%PDF"` and `pypdfium2` reports 1 page (skip if Chromium missing, as the existing PDF tests do).
- [ ] **Step 2:** Run; expect FAIL. **Step 3:** Implement reusing `rmt_plan_pdf`'s helpers (`num`, `_fonts`, render/fit code); wire `GET /pdf`. **Step 4:** Run; expect PASS. Render once and look at the page.
- [ ] **Step 5:** Commit.

### Task 5: Entry form

**Files:** Create `frontend/src/components/entry/rmt-avail/Form.js`; Modify `frontend/src/components/entry/entryGroups.js`, `frontend/src/components/entry/EntryTabs.js` (add to `FORMS`, and to `STANDALONE` if `rmt-plan` is there for the same reason), and `/data-entry/rmt-plan` page so the two RMT forms are reachable from each other.

**Interfaces — Consumes:** `GET /api/rmt-avail/form?month`, `POST /api/rmt-avail`, `/xlsx`, `/pdf`.

Form: month picker (as `rmt-plan/Form.js`), table in the sheet's columns; APP, OP and IPT cells are read-only text with a small "DB" marker (APP/OP editable and marked "typed" only when the row has no mapped DB value); Export, PS+IC, Stock (RSP/BSL rows), Remarks are inputs; Availability and every subtotal/group row recompute live in the browser with the same formulas as `compute`; Save, Download Excel, Download PDF buttons (downloads use the saved month, so Save first or the buttons warn on unsaved edits).

- [ ] **Step 1:** Read `frontend/AGENTS.md`, `rmt-plan/Form.js`, `EntryUI`; build the Form and register it.
- [ ] **Step 2:** `cd frontend && npm run lint`; expect no new errors.
- [ ] **Step 3:** Commit.

### Task 6: Live apply and verify

- [ ] **Step 1:** Apply `migrate_add_rmt_avail.sql` to `mis_reports_v2` (port 3308), then `UPDATE data_version SET n=n+1`.
- [ ] **Step 2:** `cd frontend && npm run build`; restart through the autostart task (`Start-ScheduledTask 'SAIL MIS Autostart'`).
- [ ] **Step 3:** In the browser open `/data-entry/production-techno?tab=rmt-avail`, check mapped values for a month, type values, Save, download Excel and PDF, compare with `Book1.xlsx`.
- [ ] **Step 4:** Full `pytest tests -q`; expect green. Commit anything left.
