# Techno Period Analysis (Analyse menu) — design

## Intent
Let the user pick any set of months (calendar year, Jan–Nov of any year, an FY, or ticked months) and see, for the 12 major techno parameters, each plant's and SAIL's figure for that exact period, with the monthly values and HM/CS weights shown so the calculation can be checked. Excel download. Parameters and plants selectable.

## Goals
- Period figure always computed fresh (never the reported till-month), using the same helpers as Custom Period (`plant_period_value`, `sail_period_value`) so numbers match.
- Workings: per plant/parameter, one row per month (value, weight HM or CS, weight share); result row with method used and warnings. SAIL: one row per plant with its period weight.
- Excel: Summary sheet + Workings sheet.

## Non-goals
- No change to page 27 / PDF, Custom Period tab, or per-month till-month.
- Only the 12 major parameters.

## Approaches
1. (chosen) New `build_period_trace` in `techno_period.py` + endpoint + export + new page.
2. Extend Custom Period tab — rejected (crowded, user wants separate page).
3. Frontend only — impossible (weights not exposed).

## Design
- Backend: `techno_period.build_period_trace(plants, params, months)`; `POST /api/techno-period-trace` and `/excel` in `main.py` (long-running -> run_in_threadpool; add to the proxy-timeout list near main.py:923 if needed); Excel builder in `page_techno_custom_export.py`. No SQL outside `repo/`.
- Frontend: `/reports/techno-period` page, component in `components/techno/`, nav entry in Analyse > Dashboards (`navItems.js`).
- Note on page: April-to-X periods may differ slightly from page 27's reported till-month.

## Left to builder
Exact layout/styling (follow TechnoCustomView), month-picker details.
