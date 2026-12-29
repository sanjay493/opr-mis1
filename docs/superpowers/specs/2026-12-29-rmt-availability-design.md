# RMT Availability report (Saleable Steel production plan and availability)

## Intent
The RMT meeting uses an Excel sheet (`Book1.xlsx`, "SAIL: Saleable Steel production plan and
availability - May'26") that is re-keyed every month. Put it in the portal: APP, Operating Plan
and IPT come from the database, the rest is typed on an inline form, and the finished report
downloads as Excel and PDF.

## Goals
- A new "Availability" entry form beside the RMT Plan form (`/data-entry/production-techno?tab=rmt-avail`,
  reachable from `/data-entry/rmt-plan`), laid out like the sheet: plants, products, columns
  APP | Operating Plan | Availability for Home sales | Export | PS+IC | IPT | Stock avail for Sales | Remarks.
- Mapped (read-only, shown with their source): APP = `production_monthly.abp_plan`,
  Operating Plan = `production_op_monthly.op_plan`, IPT = outgoing planned tonnes in `ipt_monthly`.
- Typed per month: Export, PS+IC, Stock avail for Sales, Remarks; plus APP / OP for a row the
  database has no value for (shown as editable, flagged "typed").
- Calculated (never typed): Availability, plant "Saleable Steel" subtotals, 5 ISPs, LP, FP, SAIL total.
- Download Excel (.xlsx, sheet-like) and PDF (A4 landscape, one page) for the month.

## Non-goals
- No change to the existing RMT Production Plan report or its tables.
- No change to the monthly report PDF (not layout-guarded).
- Auto-generated plant remarks such as "APP (HM:577; CS:564; SS:506)": typed for now.
- No separate read-only report page; the form is the sheet layout and carries the download buttons.

## Constraints
- All SQL in `backend/repo/misc.py` (MySQL `%s`); new table in `schema_v2.sql` and
  `scripts/v2/migrate_add_rmt_avail.sql`; writes bump `data_version` (guard tests).
- PDF colours are named keys in `colors_config.json` (+ `colors_loader._DEFAULTS`); reuse the keys the RMT plan PDF uses.
- Units: '000 T. IPT is stored in T, so divide by 1000.

## Approaches considered
1. **New module and tab, mirroring the RMT plan** (chosen): `rmt_avail.py` (row layout, mapping,
   calculation), `api_rmt_avail.py` (JSON, form, save, xlsx, pdf), `rmt_avail_pdf.py`, one new table,
   and a `rmt-avail` Form. Same shape as `rmt_plan`, so familiar and isolated.
2. Add the sheet as a fourth page of the existing RMT report: couples two different documents,
   mixes their PDFs and tables.
3. Generic "upload the Excel and re-render it": no mapping from the database, which is the point of the request.

## Design
- **Row layout** is code (`rmt_avail.ROWS`), copied from the sheet: for each plant its product rows
  (BSP: Wire Rods, MM, Rounds & Bars (BRM), Rail (RSM), Rail (URM), Hy.Struls, Plates, Semis; DSP,
  RSP, BSL, ISP, ASP, SSP carbon/stainless, VISL likewise), each with the DB item names it sums
  (e.g. BSP Wire Rods = `WIRERODS`; BSP Rail (RSM) = `RSM_RAIL`; RSP Plates = `OPM Plate`/`NPM Plate`;
  Semis = `Saleable Semis`). A row with no mapped item is fully typed.
- **IPT** lands on each plant's Semis row (and wherever the sheet carries IPT): sum of
  `ipt_monthly.plan` where `from_plant_code` = the plant and unit is tonnes, / 1000.
- **Availability** per the sheet: `OP - Export - PS+IC - IPT`, plus `+ Stock` on the RSP / BSL rows
  where the sheet adds column I. Subtotals sum their product rows; 5 ISPs, LP (= 5 ISPs - BSP Plates +
  DSP + ISP), FP (= BSP Plates + RSP + BSL), SAIL = 5 ISPs + ASP + SSP + VISL, as in the sheet.
- **Storage**: `rmt_avail_row(report_month, row_key, export, ps_ic, stock, remarks, app_override, op_override)`
  keyed by `row_key` (a stable string from `ROWS`), FK to `cal_month`. A month's rows are replaced on save.
- **API** (`/api/rmt-avail`): `GET ?month` (computed sheet), `GET /form` (rows with mapped values + saved
  typed values), `POST` (save typed values), `GET /xlsx`, `GET /pdf`.
- **Frontend**: `components/entry/rmt-avail/Form.js`, registered in `entryGroups.js` and `EntryTabs.js`.
  Month picker, table with read-only mapped cells, number inputs for typed cells, live-calculated
  Availability and totals, Save, Download Excel, Download PDF.

## Left to the builder
Exact DB item names per sheet row (verify against `production_monthly` / `production_op_monthly` for a
recent month), column widths, and xlsx styling to match the sheet.

## Open call, mine
The sheet's IPT column is mapped from `ipt_monthly` plan tonnes only for semis items (CC Slabs, CC Blooms,
CC Billets, Spade/2Pi/Jackal Slabs); Sinter / Coke / HR Coil IPT rows are ignored because the sheet's IPT is semis.
