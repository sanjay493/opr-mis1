# ABP planning pages (/reports/abp) — design

Status: approved 2026-12-19. Source: `ABP 27-28 R-1.xlsx` (BSP sheet is 27-28; DSP, RSP, BSL, ISP sheets are still 26-27).

## Intent
Prepare the coming year's Annual Business Plan in the MIS instead of the workbook. Each plant has an editable plan; a few basic inputs are typed and everything else is calculated. History, APP and Likely come from the database.

## Goals
- Plan for FY 2027-28 first, and for any later FY with no code change.
- Several **named versions** per plant and FY (Pre-ABP, Kolkata, Delhi, Plant proposed, RSP 2 BF / 3 BF). One is marked **selected**; the SAIL tables use the selected ones. (User's decision.)
- Same arithmetic as the workbook, without its manual adjustments (+1, −2, +4, −42).

## Non-goals
- No month-wise phasing, and nothing is written to `abp_plan` in `production_monthly`. The approved APP is still uploaded as today.
- No workbook upload, no change to the monthly MIS PDF, no iron ore / pellet / flux calculation.

## Anti-goals
- A typed figure silently overriding a calculated one. Differences are shown as checks.

## Approaches
1. **(chosen, builder's call)** One row per version holding only the typed inputs as JSON; one Python module calculates; the page sends unsaved inputs to it for live results. One set of formulas serves screen, SAIL tables, Excel and PDF.
2. One database row per input value: easier to query, but needs far more SQL, and nobody queries a single input.
3. Keep the workbook as master and upload it: no new screens, but nothing is editable in the MIS and a moved cell breaks it.

## Pages (tabs of /reports/abp)
| Tab | Content |
|---|---|
| Production Projection (existing) | adds for the next FY: Plan, % growth over Projection, % of APP |
| Saleable Steel & Mills (existing) | adds the next FY's Plan column |
| **Plant Plan** (new, the only place to edit) | plant, FY and version pickers; inputs and results; compare two versions' results side by side |
| **BF Plan** (new) | per furnace: working volume, capacity, past 7 FYs, best year and month (production, productivity), APP and actual to date, then plan: CR days, shutdown days, available days, productivity, production, tpd, remarks; shop and SAIL rows |
| **SMS Plan** (new) | per shop: capacity, past 7 FYs, best year, best month's heat weight, ABP and actual to date, then plan: heat weight, heats/day, total, converter-days text; plant and SAIL rows |
| **Semis & Coke Balance** (new) | five-plant semis surplus/deficit by billet, bloom, slab; five-plant coke balance |

The existing tabs keep their FY picker: FY 2026-27 shows the 2027-28 plan beside it. With no selected version, plan cells are blank.

Plant Plan, per plant (inputs shaded, results plain):
```
[BSP v] [2027-28 v] [Pre-ABP * v]  Copy  Rename  Select  Delete  Compare   Save  Excel  PDF
HM 6,648 | CS 6,516 (98.0% of HM) | Finished 5,610 | Semis 412 | Saleable 6,022
1 Blast furnaces   BF-4 | WV 1491 | CR [4] | S/d [11] | Avail 351 | Prdty [1.94] | Prod 1,015
2 Steel shops      SMS-2 | Ht wt [120] | [77] days @ [52], remaining 289 @ [61.4]
3 Mills            Plate Mill | Plan [1400] | Yield [91.5] | Slab needed 1,530
4 Semis balance    Billet / Bloom / Slab: needed, planned, surplus
5 Sinter   6 Coke  7 Checks
```

## Calculation
D = days in the FY (366 for 2027-28), quantities '000 T.
- **Furnace**: available = D − CR − shutdown. Production = WV × productivity × available / 1000. A furnace that is down all year has CR = D. Shop productivity = total / Σ(WV × available).
- **Steel shop**: any number of lines "n days @ h heats/day", nil-production days, and a rate for the remaining days. Heats = Σ(days × rate); Crude Steel = heats × heat weight / 1000; heats/day shown = heats / D. A shop without converter detail has just the one rate.
- **Mills**: cast steel needed = plan / rolling yield, added up by semis type, then divided by caster yield.
- **Semis planned**: typed per type except one balancing type, which takes the rest of Crude Steel (BSP slab, DSP billet, ISP billet; RSP and BSL are all slab). Surplus = planned − needed. DSP's ingot quantity is typed and counts in Crude Steel and in Semis.
- **Finished Steel**: sum of mills for BSP, DSP, ISP. BSL: CRM-1&2 + CRM-3 + (HSM − coil fed to both CRMs). RSP: PM + NPM + CRNO + ERW + SW + HSM-2 saleable (typed, as in the workbook).
- **Semis for sale** = surplus, not below 0. **Saleable** = Finished + Semis for sale. A deficit is shown as slabs needed from other plants.
- **CS/HM %** = Crude Steel / (Hot Metal − HM sent to ASP, DSP only).
- **Sinter**: skip = HM × burden kg/t × sinter %; gross = skip / (1 − return %).
- **Coke**: BF coke tpd = Σ over batteries (dry charge × pushings × yield); skip coke = that × (1 − screening loss); needed = HM tpd × coke rate; surplus = difference × D.
- **ASP, SSP, VISL**: Hot Metal (VISL), Crude and Saleable Steel are typed, with versions like the others, so SAIL totals are complete.

**Checks** (warnings, never block saving): CS/HM outside 90–99%; semis shortage; mill plan above installed capacity; RSP HSM-2 saleable above the coil left after CRNO, ERW and SW; coke deficit; productivity or heat weight above the best month on record.

## Starting values
Loaded once as the version "Workbook R-1" (RSP: "2 BF", selected, and "3 BF"), FY 2027-28. Calculated results on 366 days:

| | HM | CS | Finished | Semis surplus |
|---|---|---|---|---|
| BSP | 6,648 | 6,516 | 5,610 | 412 |
| DSP | 2,538 | 2,368 | 1,482 | 765 (includes 9 ingot) |
| RSP 2 BF | 4,743 | 4,547 | 4,621 | −435 |
| RSP 3 BF | 5,165 | 4,952 | 4,621 | −30 |
| BSL | 5,516 | 5,284 | 4,451 | 542 |
| ISP | 3,209 | 3,017 | 2,350 | 562 |

- ISP starts from the workbook's 52.5 heats/day for the whole year. Its converter-day table gives only 80% CS/HM, so that table is taken as out of date and not loaded.
- BSP SMS-3 uses its converter days, not the typed 62.74 heats/day, so BSP Crude Steel is about 50 above the workbook on the same 365 days.
- DSP, RSP, BSL and ISP repair days and remarks are those of 26-27 until the user revises them; the version's note says so.

## Technical
- New v2 table `abp_plan_version` (id, plant_code, fy, name, note, inputs JSON, is_selected, created/updated by/at; unique plant + fy + name), in `schema_v2.sql` and a `migrate_add_abp_plan.sql`, per `backend/docs/MYSQL_MODEL_CHANGES.md`. Live migration and starting values are applied only with the user's go-ahead, after a backup.
- SQL in `backend/repo/misc.py` (a new repo module would need a frozen v1 twin for `tests/test_repo_oracle.py`); every write bumps `data_version`. Selecting a version clears the plant's other selection in the same transaction. The selected version cannot be deleted.
- A save sends the `updated_at` it was loaded with; if someone saved in between, it is refused (409) and nothing is overwritten.
- `backend/abp_plan.py` (pure calculation and plant configuration), `backend/api_abp_plan.py` (versions, calculate, the three summary reports, Excel and PDF). Inputs are validated: numbers, ≥ 0, days within the FY, percentages above 0 up to 100.
- Writes are for editors, through the existing `constants.PAGE_MODULES` gate. Viewers can read and download.
- Existing helpers are reused for APP, Likely, history and capacity. New views follow `abp-mills/View.js`; tabs are added to `reportGroups.js` and `ReportTabs.js`.

## Verification
- With D = 365 the engine reproduces the workbook's Hot Metal, Crude Steel, Finished Steel, semis, sinter and coke results to within its removed adjustments (±5); BSP SMS-3 and ISP are tested against their stated inputs instead.
- Tests for the checks, save conflict, single selected version, the editor gate, and unchanged existing columns on the two existing tabs. Guard tests stay green. Excel and PDF are rendered and looked at; the pages are opened in the browser.

## Left to the builder
Layout details, colours (named keys in `colors_config.json`), wording of checks.
