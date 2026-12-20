# ABP planning implementation plan

> Executed natively in one session (superpowers:executing-plans). Spec: `docs/superpowers/specs/2026-12-19-abp-planning-design.md`.

**Goal:** editable, versioned plant plans for the coming FY under `/reports/abp`, with BF, SMS and balance summaries and plan columns on the two existing tabs.

**Architecture:** a version row holds only typed inputs (JSON). `abp_plan.py` validates and calculates. `abp_plan_report.py` turns results and DB history into generic tables, which one HTML/PDF writer, one Excel writer and one React component all render.

## Global constraints
- SQL only in `backend/repo/`, native MySQL, `_ver.bump(cur)` before the first write. New functions go in `repo/misc.py` (a new repo module would break the frozen-API test).
- Nothing written to `production_monthly`. Live migration only with the user's go-ahead, after a backup.
- D = calendar days of the FY (366 for 2027-28). No manual adjustments.
- Editors write, everyone reads. `POST /api/abp-plan/calculate` only reads, so it is listed as public.

## Review focus
1. FY with 365 days copied from a 366-day FY: a furnace down all year stays down, no validation error.
2. Two editors saving the same version: the second gets 409, nothing lost.
3. Zero / blank / text in an input: a clear 400 naming the field, never a 500 or a division by zero.
4. No selected version for some plants: blank plan cells, and blank SAIL totals rather than understated ones.
5. A furnace with missing months in the DB: its year is shown only when the furnaces add up to the plant's Hot Metal.

## Tasks
- [x] **1. Calculation** — `backend/abp_plan.py`, `tests/test_abp_plan.py`: `fy_days(fy)`, `starting(plant, fy)`, `starting_versions(plant)`, `validate(plant, fy, inputs) -> dict` (ValueError), `fit_to_fy(inputs, fy)`, `compute(plant, fy, inputs) -> dict`, `checks(plant, inputs, result, limits) -> [str]`, `plan_results(fy) -> {plant: result}`. Tests: workbook results at 365 days within 5; spec table at 366 days.
- [x] **2. Storage** — `schema_v2.sql`, `migrate_add_abp_plan.sql`, `repo/misc.py` (`abp_plan_rows`, `abp_plan_row`, `abp_plan_fys`, `create_abp_plan`, `save_abp_plan`, `select_abp_plan`, `delete_abp_plan`), `tools/repo_oracle.py`, `test_schema_v2.py`, table counts in docs. Tests on `mysql_db`.
- [x] **3. Reports and API** — `abp_plan_report.py`, `api_abp_plan.py`, `constants.PAGE_MODULES["abp_plan"]`, `main.py` router and public path. Tests: gate, 400/404/409, xlsx opens.
- [x] **4. Plan columns on the existing tabs** — `abp_projection.py`, `abp_mills.py`, both `View.js`, existing tests keep their values.
- [x] **5. Frontend** — `abp-plan/View.js`, `abp-plan/AbpSummary.js`, three thin views, `reportGroups.js`, `ReportTabs.js`; lint and build.
- [x] **6. Live** — ask, back up, migrate, seed, restart, check in the browser; docs.
