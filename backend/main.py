import contextlib
import os
import json
import copy
import calendar
import re
import traceback
from repo.conn import Row, OperationalError
import time
import uuid
import datetime as _dt   # module-level so tools.parity_snapshot --today can pin it
import asyncio
from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Query, Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response
from typing import List, Optional
from fastapi.middleware.cors import CORSMiddleware
from pathlib import Path

import data_version
import report_context
from repo import cost_trend as rct
from repo import mines as rmn
from repo import ops as rop
from repo import pages as rpg
from repo import rake as rrk
import month_utils
import dbengine
from version_cache import VersionedCache
from repo import production as rp
from repo import techno as rt
from repo import special_steel as rss
from repo import stock as rst
from repo import ipt as ript
from repo import text as rtx
from repo import breakdown as rbd
from repo import misc as rmisc
from constants import ALL_PLANTS as _FS_SAIL_8
from constants import PAGE_MODULES
from models import PDFRequest, ProductionEntry, ProductionEntryRequest, ProductionRangeSaveRequest, SpecialSteelSaveRequest, SpecialSteelAbpSaveRequest, Page3NarrativeRequest, CostTrendAnnualSaveRequest, CostTrendMonthlySaveRequest, SailMinesSaveRequest, MinesProductionDespatchSaveRequest, OpPlanSaveRequest
from report_utils import compute_item_row, build_production_narrative, assign_dept_badges, blank_out_page_data
from page3_highlights import generate_page3_highlights
from page4 import generate_page4_rows
from page5_6 import generate_page5_rows, generate_page6_rows
from page7_13 import generate_trend_page_rows, generate_combined_trend_items, TREND_PAGES
from page17_concast import generate_concast_data
from page_prod_by_process import generate_prod_by_process
from page_catwise_saleable import generate_catwise_saleable
from page_segment_wise import generate_segment_wise
from page_special_steel import generate_special_steel_plant, generate_special_steel_sail, _ssps_special_steel
from page_special_steel_donut import generate_special_steel_donut
from page_special_steel_trend import generate_special_steel_trend
import page_special_steel_physical
from page_special_steel_physical import generate_special_steel_physical
from page_at_a_glance import generate_at_a_glance
from page_key_highlights import generate_key_highlights
from page_steel_sales_performance import generate_steel_sales_performance
from page_best_ever import generate_best_ever_highlights
from page_best_calendar_month import generate_best_calendar_month
from page_key_parameters import generate_key_parameters
from page_bf_large_annexure import generate_bf_large_annexure
from page_cost_trend import generate_cost_trend
from page_sail_mines import generate_sail_mines
from mines_performance import generate_page as generate_mines_performance_page
import page_rail_report
from page_rail_report import generate_rail_report
import page_market_prices
from page_market_prices import generate_market_prices
import page_macro_indicators
from page_macro_indicators import generate_macro_indicators
from page_cover import generate_cover
from page_coal_receipts_stock import generate_coal_receipts_sail
from page_power_data import generate_power_data
from page_steel_sector_performance import generate_steel_sector_performance
from page_coal_consumption import generate_coal_consumption
from page_epi import generate_epi
from page_opening_stock import generate_opening_stock
from page_ipt import generate_ipt, _ITEM_ORDER as _IPT_ITEM_ORDER, _ITEM_RANK as _IPT_ITEM_RANK
from page_capital_repair import CR_PAGES, generate_capital_repair, generate_capital_repair_calendar, fy_from_month, format_cr_actual
import page_capital_repair_calendar_export
import page_bd_cr_log_export
from page_rake_detention import (
    DETAIL_PAGES as RAKE_DETENTION_DETAIL_PAGES,
    SUMMARY_PAGE_ID as RAKE_DETENTION_SUMMARY_PAGE_ID,
    TREND_PAGE_ID as RAKE_DETENTION_TREND_PAGE_ID,
    generate_rake_detention_detail, generate_rake_detention_summary, generate_rake_detention_trend,
)
from page_rail_logistics import PAGE_IDS as RAIL_LOGISTICS_PAGES, generate_rail_logistics
import page_ready_reckoner
from page_ready_reckoner import (
    ISP_SEPARATOR_PAGE_ID as READY_RECKONER_ISP_SEPARATOR_PAGE_ID,
    ISP_PAGES as READY_RECKONER_ISP_PAGES,
    SSP_SEPARATOR_PAGE_ID as READY_RECKONER_SSP_SEPARATOR_PAGE_ID,
    SSP_PAGES as READY_RECKONER_SSP_PAGES,
    generate_ready_reckoner_page, generate_ready_reckoner_separator,
)
from page_mining_leases import MINING_SEPARATOR_PAGE_ID, MINING_PAGE_ID, generate_mining_leases
import page_major_unit_records
from page_major_unit_records import (
    MAJOR_UNIT_SEPARATOR_PAGE_ID, MAJOR_UNIT_PAGES, MAJOR_UNIT_ACTIVE_PAGES,
    generate_major_unit_page, generate_major_unit_separator,
)
from page_sail_mines_10yr import SAIL_MINES_10YR_PAGE_ID, generate_sail_mines_10yr
from page_sail8_trend_annexure import (
    SAIL8_TREND_SEPARATOR_PAGE_ID, SAIL8_TREND_PAGE_ID,
    generate_sail8_trend_separator, generate_sail8_trend_annexure,
)
from page_techno import (TECHNO_PAGES, generate_summary_te_table,
                          generate_summary_chart_data, compute_sail_targets,
                          generate_major_techno_from_db, generate_techno_from_db,
                          generate_major_techno_verification, generate_techno_target_columns,
                          calculate_sail_actuals_strict, techno_month_table_font_size,
                          _BF_PLANTS as _SAIL_DASHBOARD_PLANTS)
from page_records import generate_records, generate_best_period
from page_jpc_report import build_jpc_report_bytes
from page_finished_steel_report import (
    build_finished_steel_report_csv, list_finished_steel_fys, build_finished_steel_fy_data,
    resolve_item as resolve_finished_steel_item,
)
from page_do_letter import build_do_letter_docx_bytes, build_do_annexure_xlsx_bytes
from steel_bulletin_docx import build_steel_bulletin_docx_bytes
from page_cmd_monthly_report import generate_cmd_report_data, build_cmd_report_docx_bytes
from page_board_note import generate_board_note_docx_bytes
import board_note_manual_text
import board_note_annexures
import page_production_fy_export
import page_production_trend
import page_special_steel_fy_export
import page_production_query_export
from page_one_page_report import build_one_page_report_bytes
from page_pmix_fy_report import build_pmix_fy_report_bytes
import techno_period
import page_techno_custom_export
import page_techno_verification_export

# Page cache: /api/data fills it, _enrich_pdf_pages (the PDF export, which
# re-derives the same pages) reads it instead of recomputing. Key (month,
# page_number, data_version); each entry holds the page's generator results
# by (generator, args, colors_config.json mtime) -- some generators bake
# colours in, and a colour edit must apply on the next render. A repo write
# bumps data_version, so nothing stale is ever served. Values are deep-copied
# in and out (see version_cache). get_data / _enrich_pdf_pages read
# data_version once per request (data_version.pinned).
_page_cache = VersionedCache(maxsize=512)
_COLORS_CONFIG_PATH = os.path.join(os.path.dirname(__file__), "colors_config.json")


def _config_stamp():
    try:
        return os.stat(_COLORS_CONFIG_PATH).st_mtime_ns
    except OSError:
        return None


def _pc(month, page_number, fn, *args):
    """fn(*args), through the page cache under (month, page_number)."""
    part = (getattr(fn, "__name__", repr(fn)), repr(args), _config_stamp())
    return _page_cache.get_or_compute((month, page_number), part, lambda: fn(*args))


def _safe_te_table(month):
    try:
        result = _pc(month, 3, generate_summary_te_table, month)
        # Get SAIL plan metadata to check if user-supplied
        fy = int(month[:4])
        m = int(month[5:7])
        fy_year = fy if m >= 4 else fy - 1
        fy_str = f"{fy_year}-{fy_year + 1}"
        sail_plan_result = rt.get_sail_techno_plan(fy_str)
        is_user_supplied = sail_plan_result.get('is_user_supplied', False)

        # Return with metadata if it's user-supplied
        if is_user_supplied:
            return {'te_table': result, 'sail_is_user_supplied': True}
        return result
    except Exception:
        return []

def _safe_chart_data(month):
    try:
        return _pc(month, 3, generate_summary_chart_data, month)
    except Exception:
        return {}

def _page3_highlights_gap_px(highlights: list) -> int:
    """Page 3's fixed 5px gap before "TE parameters performance:" left a lot
    of dead space when a month has few Highlights lines and risked crowding
    the page when it has many — this scales the gap down as the highlights
    list grows instead, so the page keeps using its own full height well
    regardless of how many lines Highlights has that month. Linear, clamped
    to [5, 28]px; -1.5px per highlight line off a 28px base (per direct
    instruction, 2026-09-13) — no highlights at all keeps the old max gap,
    ~15+ lines bottoms out at the original fixed 5px."""
    return max(5, min(28, round(28 - len(highlights or []) * 1.5)))

_MAJOR_TECHNO_EXCLUDE = {"Sp. CO2 Emission", "Sp. Water Consumption", "Sp. PM Emission"}


# Chemical formulae whose digit runs render as Unicode subscripts (CO₂,
# Al₂O₃, O₂, …) wherever they appear in a page's display strings. Whitelist
# only — a formula not listed here is left untouched, so tokens like
# "12 Parameters", "BF-8", "M40" are never affected. Bare "H2" is
# deliberately excluded (it collides with the half-year "H2" label on the
# best-ever page); the hydrogen compounds (H2O/H2S/H2SO4/H2O2) are still
# covered. Longest first so "H2SO4" wins over "H2O", "Fe3O4" over "Fe3".
_CHEM_FORMULAE = sorted([
    "H2SO4", "H2O2", "H3PO4",
    "Al2O3", "Fe2O3", "Fe3O4", "Cr2O3", "V2O5", "P2O5", "SiO2", "TiO2",
    "MnO2", "Mn3O4", "Na2O", "K2O",
    "CaCO3", "MgCO3", "Na2CO3",
    "CO2", "SO2", "SO3", "NO2", "N2O", "NH3", "CH4", "C2H2", "C2H4", "C2H6",
    "H2O", "H2S", "N2", "O2",
], key=len, reverse=True)
_CHEM_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:" + "|".join(re.escape(f) for f in _CHEM_FORMULAE) + r")(?![A-Za-z0-9])"
)
_SUBSCRIPT_DIGITS = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def _subscript_co2(obj):
    """Recursively render known chemical formulae with Unicode-subscript
    digits (CO2 -> CO₂, Al2O3 -> Al₂O₃, O2 -> O₂, ...) in every string value
    of a page dict/list, right before it reaches the frontend preview or the
    PDF renderer. Applied here (display boundary only) rather than to the
    formula constants scattered across page_techno.py/page_epi.py/etc, since
    those strings double as matching keys (_MAJOR_TECHNO_EXCLUDE,
    _EPI_LABELS, DB param lookups) and must stay plain ASCII internally.
    Only whitelisted formulae (see _CHEM_FORMULAE) are touched, and only at
    a non-alphanumeric boundary, so a half-year "H2" / "12 Parameters" /
    "BF-8" is left alone."""
    if isinstance(obj, str):
        if "<svg" in obj or obj.startswith("data:"):
            return obj
        return _CHEM_RE.sub(lambda m: m.group(0).translate(_SUBSCRIPT_DIGITS), obj)
    if isinstance(obj, dict):
        return {k: _subscript_co2(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_subscript_co2(v) for v in obj]
    return obj


def _major_techno(month):
    return generate_major_techno_from_db(month, exclude_labels=_MAJOR_TECHNO_EXCLUDE)


def _safe_techno(month, pg):
    try:
        if pg == 27:
            return _pc(month, pg, _major_techno, month)
        elif 28 <= pg <= 35:
            return _pc(month, pg, generate_techno_from_db, month, pg)
        return {}
    except Exception:
        return {}

# Index (page 2) content inventory: (title, physical page count), in printed
# order, "Page 1" (the page right after the Index) through the end of the
# report. Previously this was a (title, page_range) baseline captured back
# when "Production performance summary" was the very first numbered page,
# with every page inserted since (MIS at a Glance, Key Parameters, Large
# BFs, Segment Wise Production, the Special Steel trend/performance page,
# EPI, Coal Receipts, Power Data...) individually patched in as a one-off
# "+N from here on" shift. That approach silently drifted every time a
# section's own page COUNT changed rather than pages being inserted before
# it — e.g. Category-wise Production of Saleable Steel used to be one page
# and is now three (one per plant group), Concast Production and
# Production by Process used to share one page and are now two — so the
# shift chain kept compounding wrong from that point on, and the old
# "Average detention..." row pointed at a page (page_records.py's content)
# that isn't even wired into the report anymore (it's its own standalone
# /api/production-records endpoint now, not a numbered report page).
#
# _index_rows() below turns this into page numbers by walking it with a
# running cursor, so every row's number is simply the sum of every prior
# row's page count — no more shift arithmetic to keep in sync by hand.
# Recomputed fresh on every request (not read from the static per-month
# page_configs blob main.py otherwise loads page 2 from — see
# _index_rows()'s docstring) so already-generated months stay correct too.
#
# Keep this in sync with frontend/src/app/report/page.js's PAGE_LABELS
# (the on-screen page selector's own inventory of the same pages) whenever
# a page is added, split, or removed.
# Section names/order below follow Report_format/index.txt (Index rewrite
# requested directly) rather than each page's own internal module name —
# two structural differences from the page-generator layout itself:
#   - "Plant Wise Special Steel Production & SAIL Trend" merges what used
#     to be two separate rows (Special Steel Production's 6 plant pages +
#     its Trend/Performance-Analysis sentinel page) into one Index line,
#     7 pages total — the underlying pages/dispatch are unchanged, only
#     the Index's own row count.
#   - "SAIL Mines Production & Despatch Performance" is a brand-new single
#     placeholder page (SAIL_MINES_PAGE_ID = 4.5) — index.txt marks its
#     content "(empty page contents awaited)", so it exists as a titled
#     slot with no data yet, not a real report section.
#   - "Details of Rakes Detention Plant Wise" (index.txt's last line, marked
#     "(to added seperatly)") now has real pages behind it — see
#     RAKE_DETENTION_DETAIL_PAGES/RAKE_DETENTION_SUMMARY_PAGE_ID/
#     RAKE_DETENTION_TREND_PAGE_ID above and page_rake_detention.py.
_INDEX_SECTIONS = [
    ("Indian Steel Sector Performance", 3),
    # "Movement of Key Prices - International" (MARKET_PRICES_PAGE_ID = 2.41)
    # + "India Macro Economic Indicators" (MACRO_INDICATORS_PAGE_ID = 2.42) —
    # see their own comment above the constant definitions.
    ("Movement of Key Prices - International", 1),
    ("India Macro Economic Indicators", 1),
    ("SAIL Performance - At a Glance", 1),
    ("SAIL Performance - 1 Page Summary", 1),
    # 1 physical page: report-month and YTD bullets both run full page
    # width, single column, bisected font/padding (steel_sales_performance.
    # html) to fit ~30 combined bullets on one page — per direct
    # instruction, 2026-09-18. Recheck if either bullet list grows enough
    # to need a 2nd page again.
    ("Steel Sales Performance", 1),
    ("Production Highlights - Best-Ever Records", 1),
    ("Production Highlights - Best Calendar Month", 1),
    ("Inter Plant Performance Comparison", 1),
    # Was declared 1 page; re-measured 2026-09-22 against a real full-report
    # render (see pdf.py's bf_large_annexure landscape splice) — the BF
    # table now actually spills onto a 2nd physical page. This and the 3
    # other counts marked "re-measured 2026-09-22" below were the root
    # cause of every section from here to the end of the report printing a
    # footer page number that didn't match its own Index-declared position
    # (reported against IPT specifically, but the drift starts here).
    ("SAIL Large BFs - Performance Snapshot", 2),
    # Physical order is page 4 (Plant Wise Perf of Main Items) then the
    # SAIL_MINES_PAGE_ID = 4.5 sentinel — listed in that order here.
    ("Plant Wise Performance of Main Items (w.r.t. ABP)", 1),
    ("SAIL Mines Production & Despatch Performance", 1),
    ("Plant Wise Item Wise Production & CS to HM Ratio", 2),
    # "Mines Production Performance" (MINES_PERF_PAGE_ID = 6.1 sentinel,
    # mine/group/SAIL blocks, see mines_performance.py): right after fixed
    # page 6, right before fixed page 7 (Trend) — per direct instruction,
    # 2026-10-17. Nominal 1 page; same auto-correction as the trend row
    # below if a month's data ever pushes it onto a 2nd physical page (see
    # pdf.py's _correct_dynamic_index_pagination) — never hand-maintained.
    ("Mines Production Performance", 1),
    # Trend pages (6 items: Oven Pushing/Sinter/Hot Metal/Crude Steel/
    # Pig Iron & Finished Steel/Saleable Steel) flow as one continuous
    # section rather than one physical page each (see pdf.py's trend_section
    # merge; pdf.py's _plan_trend_layout lets a plant group split across a
    # page only with >= 3 rows on each side, and may tighten margins when
    # that saves a page) — so the exact count varies with the month's data.
    # This number is only a NOMINAL fallback, not a live count: the live
    # web preview (which never runs a real Chromium print) has no other
    # number to show. The exported PDF's Index (page 2) and footer total
    # are corrected from a real post-render measurement every time (pdf.py's
    # _correct_dynamic_index_pagination), so this never needs hand-updating
    # for the PDF itself. Last measured 2026-09-23 against a full-report
    # render for month 2026-08, with bounded splits (min 3 rows per side).
    ("10 Years Month Wise Production (Main Item Plant Wise)", 12),
    ("Crude Steel Production Details - Concast & Process Type", 2),
    # Category-wise (3 plant-group pages: BSP / DSP&RSP / BSL&ISP) +
    # Segment Wise Production (1 page) - one Index entry covering all 4.
    ("Plant Wise Category Wise Production of Saleable Steel", 4),
    # BSP/DSP/RSP/BSL/ISP detail + SAIL consolidated (page_special_steel.py's
    # generate_special_steel_plant x5 + generate_special_steel_sail) + the
    # Trend/performance-analysis sentinel page right after SAIL's page
    # (TREND_PAGE_ID, sentinel id 1024, not part of the 1-40 numbering) —
    # merged into one Index row, see module-level comment above. The trend
    # sentinel used to render as 2 physical pages (a Saleable-Steel-
    # PRODUCTION-denominated page followed by a page-break into a 2nd,
    # despatch-denominated page); per direct instruction the production
    # page was dropped and despatch is now the sentinel's only page, so
    # this row's count dropped from 7 to 6 — then back up to 7 (re-measured
    # 2026-09-22 against a real full-report render): the 5 special-steel
    # plant pages + SAIL's own page already account for 6 on their own, and
    # the TREND_PAGE_ID sentinel (1024) prints as its own 7th physical page,
    # not folded into one of those 6 as this comment previously assumed.
    ("Plant Wise Special Steel Production & SAIL Trend", 7),
    # "Rail Production & Dispatch from BSP" — a single page (RAIL_REPORT_
    # PAGE_ID = 18.5, sentinel-float treatment as SAIL Mines above) — per
    # direct instruction, 2026-09-17, moved here (right after the Trend
    # sentinel, right before Special Steel Plants Physical Performance)
    # from its earlier slot right after fixed page 18 (Segment Wise
    # Production). Still numbered 18.5 — that sentinel value is purely an
    # internal bookkeeping key (matching/CSS-class purposes), not the
    # printed page number, which Chromium computes from physical document
    # order regardless — so no renumbering was needed to move it.
    ("Rail Production & Dispatch from BSP", 1),
    # ASP/SSP/VISP multi-year physical-performance grid + annual IPT
    # requirement list (SS_PHYSICAL_PAGE_ID = 1025, landscape sentinel page
    # inserted right after the trend page) — see page_special_steel_physical.py.
    ("Special Steel Plants Physical Performance", 1),
    ("Inventory Status (Pig Iron/Semis/Finished Steel)", 1),
    ("IPT", 1),
    ("Plant Wise Major TEPs (Major 12 Parameters)", 1),
    # Month-wise (Coke & Coal Chemicals/Sinter, Iron Making, Iron Making
    # contd., SMS Shop — 4 pages, one of which is IRON_MAKING_PAGE_2_ID's
    # own overflow page) + Mill-wise (BSP/DSP/RSP/BSL/ISP — 5 pages).
    # Re-measured 2026-09-22 against a real full-report render: Iron Making
    # (Contd.) (page 29.5, IRON_MAKING_PAGE_2_ID) is itself now spilling
    # onto a 2nd physical page, one beyond the "4 pages" above — 10 total,
    # not 9.
    ("Plant Wise Area Wise TEPs", 10),
    ("Major Environmental Performance Indicators (EPIs) - Plant Wise", 1),
    ("Details of Coking Coal Consumption, Blend and Stocks", 2),
    ("Plant Wise Power Data", 1),
    ("Status of Capital/Major Repairs Planned in ABP - Plant Wise", 5),
    # Rail Logistics — 5 portrait pages, RAIL_LOGISTICS_PAGES, right after
    # Capital Repair: monthly rail loading by commodity (40.05), iron ore
    # rake loading from mines (40.07), then Rake Despatch (SAIL Rail Movement
    # Cell's Despatch Summary Report, 40.1-40.3). See page_rail_logistics.py.
    ("Rail Logistics – Rail Loading, Mines Loading & Rake Despatch", 5),
    # SAIL Rail Movement Cell's "Average Plant Detention Report" — 7 pages:
    # 5 portrait commodity/wagon-type detail pages, one per plant
    # (RAKE_DETENTION_DETAIL_PAGES — split from the source PDF's own
    # 3-plant/2-plant landscape groupings, 2026-09-20), then the
    # "Improvement" summary and multi-year trend pages. See
    # page_rake_detention.py.
    ("Details of Rakes Detention Plant Wise", 7),
    # "Ready Reckoner" — a blank Annexure separator page, then 2 pages per
    # plant (process-flow diagram, then Unit-wise Capacity + Product Mix
    # consolidated onto one page — 2026-09-21; was 3 separate pages per
    # plant with no separator until then), right after Rake Detention, at
    # the very end. See READY_RECKONER_ISP_SEPARATOR_PAGE_ID/READY_
    # RECKONER_ISP_PAGES/READY_RECKONER_SSP_SEPARATOR_PAGE_ID/READY_
    # RECKONER_SSP_PAGES above and page_ready_reckoner.py.
    #
    # A plant whose combined Unit-wise Capacity + Product Mix table doesn't
    # fit one physical page at the configured 12pt font prints as 2 pages
    # instead of 1 (capacity alone, then product_mix alone — see pdf.py's
    # _split_ready_reckoner_overflow/PRODUCT_MIX_OVERFLOW_PAGE_ID), so these
    # two counts are hand-maintained here, not auto-derived — update them
    # whenever a Ready Reckoner data-entry edit changes which plants split.
    # Currently (2026-09-22): BSP, RSP, and BSL split (3 extra pages); DSP,
    # ISP, and all 3 SSPs (ASP/SSP/VISL) stay merged.
    ("Annexure-1 : SAIL Mining at a Glance", 2),
    ("Annexure-2 : 5 ISPs & 3 SSPs Ready Reckoner", 20),
    # "Annexure-3 : 5 ISPs Major Units Records" — a blank Annexure
    # separator page, then one page per plant with a filled-in registry
    # (all 5 ISPs, incl. DSP — see page_major_unit_records.py's module
    # docstring). Right after the Ready Reckoner Annexures, now the true
    # end of the report.
    # Count is 1 + len(MAJOR_UNIT_ACTIVE_PAGES), hand-maintained here like
    # every other section (re-measure if a plant's table ever overflows
    # onto a 2nd physical page).
    ("Annexure-3 : 5 ISPs Major Units Records", 1 + len(MAJOR_UNIT_ACTIVE_PAGES)),
    # "Annexure-4 : SAIL (8 Plants) Production Trend" -- a blank Annexure
    # separator page, then one content page with two stacked FY-wise tables
    # (Hot Metal / Crude Steel / Pig Iron / Saleable Steel, plus its Semi
    # Finished Steel / Finished Steel components, FY2007-08 onward).
    # Appended right after Annexure-3, now the true end of the report.
    # See page_sail8_trend_annexure.py.
    # Plus 1 page: Iron Ore Performance of SAIL Mines, last ten years
    # (page_sail_mines_10yr.py), appended after the Annexure-4 content page.
    ("Annexure-4 : SAIL (8 Plants) & I/Ore Mines Performance Trend", 3),
]


def _index_rows() -> list:
    """Page 2's (Index/Contents) row list, computed fresh on every request
    rather than read from the static per-month page_configs blob that
    main.py otherwise loads page 2 from. That blob is a full JSON snapshot
    saved PER MONTH (repo.pages.save_page_config), so editing mis_data.json's page-2
    rows would only affect months not yet saved — every already-generated
    month would keep showing stale page numbers forever. Recomputing here
    instead means the Index is always correct for any month, independent of
    when it was first saved.

    Walks _INDEX_SECTIONS with a running page-count cursor: each row's
    page_range is simply "cursor" or "cursor-(cursor+count-1)", and the
    cursor advances by that row's count for the next one. See
    _INDEX_SECTIONS' own comment for why this replaced the previous
    shift-a-historical-baseline approach."""
    rows = []
    cursor = 1
    for i, (title, count) in enumerate(_INDEX_SECTIONS, start=1):
        page_range = str(cursor) if count == 1 else f"{cursor}-{cursor + count - 1}"
        rows.append({"sno": str(i), "title": title, "page_range": page_range})
        cursor += count
    return rows
from pdf import build_pdf_response, generate_pdf_bytes
from layout_loader import load_layout_config
from api_rsp_techno import router as rsp_techno_router
from api_plant_performance import router as plant_performance_router
from api_parl_annexures import router as parl_annexures_router
from api_app_actual_trend import router as app_actual_trend_router
from api_hm_cs import router as hm_cs_router
from api_abp_projection import router as abp_projection_router
from api_abp_mills import router as abp_mills_router
from api_abp_plan import router as abp_plan_router
from api_home_records import router as home_records_router
from api_mills_performance import router as mills_performance_router
from api_bf_report import router as bf_report_router
from api_mines_performance import router as mines_performance_router
from api_rmt_plan import router as rmt_plan_router
from api_rmt_avail import router as rmt_avail_router
from api_cost_production import router as cost_production_router
from api_mines_group_wise import router as mines_group_wise_router
from api_mines_sales_booking import router as mines_sales_booking_router
from api_rsp_bf_glance import router as rsp_bf_glance_router
from api_bsp_techno import router as bsp_techno_router
from api_bsp_bf_techno import router as bsp_bf_techno_router
from api_isp_techno import router as isp_techno_router
from api_dsp_techno import router as dsp_techno_router
from api_unified_techno import router as unified_techno_router
from api_techno_manual import router as techno_manual_router
from api_special_steel_clubs import router as special_steel_clubs_router
from api_special_steel_fy import router as special_steel_fy_router
from api_plant_month_data import router as plant_month_data_router
from api_mcr_techno import router as mcr_techno_router
from api_coal_co2_techno import router as coal_co2_techno_router
from api_coal_omi_techno import router as coal_omi_techno_router
from api_power_omi import router as power_omi_router
from api_rake_despatch import router as rake_despatch_router
from api_rail_loading import router as rail_loading_router
from api_mining_leases import router as mining_leases_router
from api_iron_ore_rakes import router as iron_ore_rakes_router
from api_mou_plan import router as mou_plan_router
from api_todo import router as todo_router
from api_worklog import router as worklog_router
from api_missing_data import router as missing_data_router
from api_auth import router as auth_router
from api_admin import router as admin_router
from api_admin_backup import router as admin_backup_router
from api_visits import router as visits_router
from api_bf_benchmark import router as bf_benchmark_router
from api_techno_bf_furnace import router as techno_bf_furnace_router
from api_breakdown import router as breakdown_router
from api_production_loss import router as production_loss_router
from api_key_highlights import router as key_highlights_router
from api_steel_sales_highlights import router as steel_sales_highlights_router
from api_market_commentary_upload import router as market_commentary_upload_router
from api_capacity import router as capacity_router
from api_secretary_review import router as secretary_review_router
from api_cost_trend_extract import router as cost_trend_extract_router
from api_cover import router as cover_router
from api_unique_activity import router as unique_activity_router


# Special Steel trend/performance-analysis page (line + bar charts) has no
# slot of its own in the fixed 1-40 page numbering (see PAGE_LABELS in
# frontend/src/app/report/page.js) — it's inserted as an extra physical page
# right after page 24 (SAIL), using a sentinel id well outside 1-40 so it
# never collides with a real page number. Like page 24 used to be, it is
# never persisted — always stripped from any cached pages_config and
# resynthesized fresh on every render.
TREND_PAGE_ID = 1024

# "Special Steel Plants Physical Performance" (ASP/SSP/VISP multi-year
# crude/saleable/stainless/carbon history + the annual IPT-requirement list —
# Report_format/Special Steel Production history comprehensive.pdf). Same
# sentinel-float treatment as TREND_PAGE_ID: no slot in the 1-40 numbering,
# inserted right after the trend page, landscape, never persisted. See
# page_special_steel_physical.py.
SS_PHYSICAL_PAGE_ID = 1025

# "Indian Steel Sector Performance" — 3 pages reproducing the monthly PIB
# (Ministry of Steel) release (Report_format/"Indian Steel Sector
# Performance in <Mon>'<YY>.pdf"), sourced from steel_sector_performance_
# table via the dedicated extractor (excel_extractors/pdf_extractor_steel_
# sector_performance.py / page_steel_sector_performance.py). Placed right
# after the Index, ahead of "MIS at a Glance" — same sentinel-float
# treatment as AT_A_GLANCE_PAGE_ID below (numbered main flow, gets a corner
# dept-badge — see report_utils.py's _DEPT_BADGE_EXPLICIT_GROUP), so
# AT_A_GLANCE_PAGE_ID and everything after it now display one section later
# ("Page 4" instead of "Page 1", etc.) — that's computed automatically by
# _index_rows()'s running cursor, not hardcoded anywhere.
# Originally 4 pages (2.1-2.4) with "raw_materials_indices" as its own
# page — collapsed to 3 by folding table 5 (Key Indices) onto page 2.2
# alongside 2/3a/4a, which had empty space; 2.3 now carries what used to
# be 2.4's content (policy_green), and 2.4 no longer exists.
STEEL_SECTOR_PAGES = {
    2.1: "prod_prices",
    2.2: "demand_trade",
    2.3: "policy_green",
}

# "Movement of Key Prices - International" (2 line charts, Raw Materials vs
# Finished Steel USD/T, BigMint) and "India Macro Economic Indicators" (a
# 13-month matrix) — two genuine A4-landscape pages (pdf.py's
# _LANDSCAPE_TYPES), per direct instruction (2026-09-17), inserted right
# after "Indian Steel Sector Performance" (STEEL_SECTOR_PAGES above), right
# before "MIS at a Glance" (AT_A_GLANCE_PAGE_ID below) — i.e. still "before
# SAIL Performance - At a Glance" as asked, without reordering the existing
# Steel Sector Performance pages. Scraped once from Report_format/work/
# "DC-2 pages.pdf" (see scripts/backfill_market_intel.py), extended monthly
# via /data-entry/market-intel. See page_market_prices.py /
# page_macro_indicators.py. Sentinel ids chosen to avoid the retired 2.4
# literal (see the STEEL_SECTOR_PAGES cleanup comment below) while still
# sorting between 2.3 and 2.5.
MARKET_PRICES_PAGE_ID = 2.41
MACRO_INDICATORS_PAGE_ID = 2.42

# "MIS at a Glance" infographic snapshot — sits right after the Index (i.e.
# it's the first NUMBERED page, "Page 1"), so unlike its original position
# (between Cover and Index) it now DOES get pdf.py's normal header/footer
# and Chromium page-numbering: pdf.py's front/main page split is `page <=
# 2`, and 2.5 > 2 puts it in the numbered main flow. It also gets a corner
# dept-badge (group 1, same as "SAIL Performance Summary" — see
# report_utils.py's _DEPT_BADGE_EXPLICIT_GROUP), since it's the first
# badge-eligible page after the Index. Sentinel id kept as a float (not a
# big int like TREND_PAGE_ID) specifically so it keeps sorting between
# real pages 2 and 3 in PAGE_LABELS/the on-screen navigator. get_data()'s
# page_number query param is typed float (not int) specifically so this
# can be requested; every comparison against it is a plain numeric one, so
# real int page
# numbers 1-40 are unaffected.
AT_A_GLANCE_PAGE_ID = 2.5

# "Key Highlights & Variances" — narrative + snapshot summary page
# (Report_format/Key highlights and variance.png), sits right after "SAIL
# Performance Summary" (page 3). NOT currently wired into any page list
# below (no membership tuple, no insertion block, no dispatch case) — the
# page/generator/editor/API/DB table all still exist (page_key_highlights.py,
# api_key_highlights.py, key_highlights.html, KeyHighlightsTemplate.js,
# /data-entry/key-highlights) and work standalone (e.g. GET /api/data?
# page_number=3.1), pending a design rework before it's reinserted into the
# report. To re-enable: add KEY_HIGHLIGHTS_PAGE_ID back into the membership
# tuples / insertion blocks / dispatch cases that KEY_PARAMS_PAGE_ID appears
# in below (both get_data and generate_pdf), restore its row in
# _index_rows(), and add it back to report_utils.py's
# _DEPT_BADGE_EXPLICIT_GROUP and frontend PAGE_LABELS — see git history for
# the exact diff.
KEY_HIGHLIGHTS_PAGE_ID = 3.1

# "Steel Sales Performance" — two report-month/YTD Key Performance Parameter
# bullet lists (Cash Collection, Total/LP/FP+PET Sales, despatch figures,
# etc. — Report_format/RMT_0109_partial.pdf), sits right after "SAIL
# Performance - 1 Page Summary" (page 3), ahead of Best-Ever Highlights, per
# direct instruction. Numbered main flow, group-1 dept-badge (same simple
# mechanism as Key Highlights/EPI — see report_utils.py's
# _DEPT_BADGE_EXPLICIT_GROUP), never persisted, always synthesized fresh
# from steel_sales_highlights (db.get_steel_sales_highlights) — same
# sentinel-float treatment as BEST_EVER_PAGE_ID below. 3.05 (not 3.1) since
# 3.1 is already KEY_HIGHLIGHTS_PAGE_ID above.
STEEL_SALES_PAGE_ID = 3.05

# "Best-Ever Highlights" / "Best Calendar Month" — print versions of the
# /reports/highlights "Best-Ever Records" table and the /reports/records-
# matrix page (page_records.py's generate_group_records(), narrowed to the
# sail5/all8 group scopes and a fixed 6-item list — see page_best_ever.py /
# page_best_calendar_month.py). Sit right after "SAIL Performance Summary"
# (page 3), ahead of Key Parameters — the same conceptual slot
# KEY_HIGHLIGHTS_PAGE_ID above would occupy if it were wired back in, per
# direct instruction to place them "right after Key Highlights". Same
# sentinel-float treatment as KEY_PARAMS_PAGE_ID below (numbered main flow,
# group-1 dept-badge, landscape via the coal-landscape-page CSS class —
# same simple mechanism as EPI/Key Highlights, not BF_LARGE_ANNEXURE's
# genuine-landscape splice).
BEST_EVER_PAGE_ID = 3.2
BEST_CAL_MONTH_PAGE_ID = 3.3

# "Key Parameters" quarterly summary table (Report_format/key_parameters.jpeg)
# — sits right after "SAIL Performance Summary" (page 3 internally, "Page 2"
# displayed), becoming "Page 3". Same sentinel-float treatment as
# AT_A_GLANCE_PAGE_ID above (numbered main flow, DOES get a dept-badge —
# group 1, same as page 3 — see report_utils.py's
# _DEPT_BADGE_EXPLICIT_GROUP; browsable on-screen via PAGE_LABELS).
KEY_PARAMS_PAGE_ID = 3.5

# "Large BFs" — SAIL's largest BFs benchmark annexure (Report_format/Large
# BFs for OMI.xlsx), sits right after Key Parameters. Same sentinel-float
# treatment as KEY_PARAMS_PAGE_ID above (numbered main flow, group-1
# dept-badge).
BF_LARGE_ANNEXURE_PAGE_ID = 3.6

# "Cost Trend" — TREND IN COST OF PRODUCTION OF HOT METAL/CRUDE STEEL/
# SALEABLE STEEL (Report_format/COST TREND.xlsx, sheets HM/CS/SS), 3 pages
# inserted right after Large BFs, per direct instruction, each product on
# its own separate physical page. Same sentinel-float treatment as
# BF_LARGE_ANNEXURE_PAGE_ID above (numbered main flow, group-1 dept-badge);
# kept as three separate ids (not one page carrying a list) so each page
# gets its own @@PGSTART_N@@ marker/physical position, same as every other
# multi-page section in this app. Dropped from the report (no longer
# inserted, nor listed in the Index) per direct instruction, 2026-10-29;
# the ids stay in the strip-tuples so a stale cached pages_config entry is
# still cleaned out.
COST_TREND_HM_PAGE_ID = 3.61
COST_TREND_CS_PAGE_ID = 3.62
COST_TREND_SS_PAGE_ID = 3.63

# "SAIL Mines Production & Despatch Performance" page from Report_format/
# index.txt's Index rewrite (item 7): sits right after fixed page 4
# ("Production main Items"), before fixed page 5 ("Plant wise production").
# 7 tables (Iron Ore Production/Sales, Coal Mines Production, Washery,
# Coal Despatch, Flux Production/Despatch) — see page_sail_mines.py for the
# section registry and computation. Same sentinel-float treatment as
# BF_LARGE_ANNEXURE_PAGE_ID above (numbered main flow, group-1 dept-badge).
SAIL_MINES_PAGE_ID = 4.5

# "Mines Production Performance" page (mines_performance.py / the
# /reports/mines?tab=mines-performance standalone report): mine, group and
# SAIL block of Production/Despatch/Reported Production/Booked Quantity
# plan vs actual vs CPLY, pages 5-6 layout. Sits right after fixed page 6
# (end of "Plant Wise Item Wise Production"), right before fixed page 7
# (start of the 10 Years Month Wise Production trend section) — per direct
# instruction, 2026-10-17. Same sentinel-float treatment as SAIL_MINES_
# PAGE_ID above; group-1 dept-badge (report_utils.py's
# _DEPT_BADGE_EXPLICIT_GROUP) to match it. One page dict, same as the trend
# section — content can overflow onto more than one physical page (see
# pdf.py's _plan_mines_performance_layout), never a fixed/reserved range of
# sentinel ids.
MINES_PERF_PAGE_ID = 6.1

# "Rail Production & Dispatch from BSP" page (Report_format/"Rail Prod &
# Despatch Report for OMI.pdf"): sits right after TREND_PAGE_ID (1024),
# before SS_PHYSICAL_PAGE_ID (1025) — per direct instruction, 2026-09-17,
# moved here from its earlier slot right after fixed page 18 (Segment Wise
# Production)/before fixed page 19 (Special Steel - BSP). Still numbered
# 18.5 — that sentinel value is purely an internal bookkeeping key (page-
# matching/CSS-class purposes), not the printed page number, which
# Chromium computes from physical document order regardless, so no
# renumbering was needed. Genuine A4-landscape (see pdf.py's
# _LANDSCAPE_TYPES) since it carries one column per FY since 2015-16 —
# see page_rail_report.py for the metric registry. Same sentinel-float
# treatment as SAIL_MINES_PAGE_ID above; group-5 dept-badge (report_utils.
# py's _DEPT_BADGE_EXPLICIT_GROUP) to match its new Special Steel
# neighbors (1024/1025), changed from group 4 when it sat among the
# Category/Segment Wise pages.
RAIL_REPORT_PAGE_ID = 18.5

# "Iron Making (contd.)" — page 29's furnace-wise Slag Rate/Fuel Rate/BF
# Productivity/Pellet in Burden sections spill onto this second physical
# page, inserted right after page 29 (see _TECHNO_DB_SCHEMA[29.5] /
# TECHNO_PAGES[29.5] in page_techno.py). Same "Techno-Economic Parameters"
# dept-badge group (7) as page 29 — report_utils.py's
# _DEPT_BADGE_EXPLICIT_GROUP maps 29.5 there directly, since it (like every
# sentinel float id) fails the plain isinstance(int) range check every
# other real page uses. It's picked up automatically by the generic
# `if pg in TECHNO_PAGES` / `elif 28 <= pg <= 35` dispatch in _safe_techno()
# and generate_techno_from_db() - no dedicated generator needed.
IRON_MAKING_PAGE_2_ID = 29.5

# "Major Environmental Performance Indicators (EPIs)" — inserted right after
# page 35 (Mill ISP), right before the Coal Consumption/Receipts pages. The
# original 1-47 page plan always reserved a slot for an EPI section (see
# _INDEX_SECTIONS' "Major Environmental Performance Indicators (EPIs)" row,
# right before "Consumption, Receipts & Stock of Coking Coal") but the
# mill-wise techno cycle (27-35) ended up using all the way through int
# page 35 before this page existed, so it was never actually built until
# now. Sourced from page_techno.py's own page-27 computation (see
# page_epi.py) rather than a fresh DB read.
EPI_PAGE_ID = 35.4

# "Coking Coal Receipts & Stock" — two pages inserted right after the EPI
# page above, sourced from techno_data via the Coal OMI extractor
# (api_coal_omi_techno.py / page_coal_receipts_stock.py / page_coal_
# consumption.py). Same sentinel-float treatment as IRON_MAKING_PAGE_2_ID
# above, including a dept-badge (report_utils.py special-cases all three,
# group 8 - same as pages 31-35).
COAL_RECEIPTS_PAGE_ID = 35.5
COAL_RECEIPTS_PAGE_2_ID = 35.6

# "Monthly Summary of Power Data" — inserted right after the Coking Coal
# Receipts & Stock pages above, sourced from the dedicated power_data_table
# via the Power-OIS extractor (api_power_omi.py / page_power_data.py). Same
# sentinel-float treatment as COAL_RECEIPTS_PAGE_ID above, but portrait (no
# orientation override) rather than landscape, per direct instruction.
POWER_DATA_PAGE_ID = 35.7

# "Details of Rakes Detention Plant Wise" — SAIL Rail Movement Cell's
# "Average Plant Detention Report", inserted right after Capital Repair
# (pages 36-40), right before the Annexures (which are reference-only Index
# rows, not real pages — see _INDEX_SECTIONS). 4 sentinel pages, same plain-
# int-outside-1-40 treatment as CR_PAGES: 2 landscape commodity/wagon-type
# detail pages (RAKE_DETENTION_DETAIL_PAGES, plant subsets matching the
# source PDF's own page break), then the "Improvement" summary and
# multi-year trend pages, both portrait. See page_rake_detention.py.
# (RAKE_DETENTION_DETAIL_PAGES, RAKE_DETENTION_SUMMARY_PAGE_ID,
# RAKE_DETENTION_TREND_PAGE_ID are imported above, aliased from
# page_rake_detention's own DETAIL_PAGES/SUMMARY_PAGE_ID/TREND_PAGE_ID —
# that last name would otherwise collide with this file's own
# TREND_PAGE_ID = 1024 above.)

# "Ready Reckoner" — Annexure-1 (5 ISPs) / Annexure-2 (3 SSPs), inserted
# right after the Rake Detention pages, at the very end of the report
# (nothing follows it — the Annexures were reference-only Index rows until
# now). Each group opens with a blank separator/title sentinel page
# (READY_RECKONER_ISP_SEPARATOR_PAGE_ID/READY_RECKONER_SSP_SEPARATOR_PAGE_ID
# — "Annexure-1"/"Annexure-2" + group title, centered, per direct
# instruction 2026-09-21), then 2 sentinel pages per plant, portrait —
# process-flow diagram, then Unit-wise Capacity + Product Mix consolidated
# onto one page (was 3 separate pages per plant until 2026-09-21) — each
# edited inline in the /report live preview (not month-scoped — see
# ready_reckoner_pages' own comment in db.py). READY_RECKONER_ISP_PAGES/
# READY_RECKONER_SSP_PAGES are imported above, aliased from page_ready_
# reckoner's own ISP_PAGES/SSP_PAGES. See page_ready_reckoner.py.

# One entry per _INDEX_SECTIONS row, same order, same length: the `page` id
# of that row's FIRST page dict in main_pages (pdf.py) — i.e. the id whose
# own @@PGSTART_{{page.page}}@@ marker (main.html's .pg-badge-marker) marks
# where that row's content actually begins, however many page dicts or
# physical pages the row ends up spanning. pdf.py's
# _correct_dynamic_index_pagination uses this, post-render, to measure every
# row's TRUE physical-page count from where consecutive rows' anchors land
# in the printed PDF — the gap between one row's anchor and the next row's
# is that row's real page count, catching a drift in EITHER direction
# without needing this list's own placement kept behind
# _INDEX_SECTIONS (this sits down here, after every constant it references,
# purely so those constants are already defined at module-exec time).
# Un-named 1-40 page numbers are plain literals, matching how the rest of
# this file already refers to them (e.g. "if pg == 13:").
_INDEX_SECTION_ANCHORS = [
    min(STEEL_SECTOR_PAGES),           # Indian Steel Sector Performance
    MARKET_PRICES_PAGE_ID,             # Movement of Key Prices - International
    MACRO_INDICATORS_PAGE_ID,          # India Macro Economic Indicators
    AT_A_GLANCE_PAGE_ID,               # SAIL Performance - At a Glance
    3,                                 # SAIL Performance - 1 Page Summary
    STEEL_SALES_PAGE_ID,               # Steel Sales Performance
    BEST_EVER_PAGE_ID,                 # Production Highlights - Best-Ever Records
    BEST_CAL_MONTH_PAGE_ID,            # Production Highlights - Best Calendar Month
    KEY_PARAMS_PAGE_ID,                # Inter Plant Performance Comparison
    BF_LARGE_ANNEXURE_PAGE_ID,         # SAIL Large BFs - Performance Snapshot
    4,                                 # Plant Wise Performance of Main Items (w.r.t. ABP)
    SAIL_MINES_PAGE_ID,                # SAIL Mines Production & Despatch Performance
    5,                                 # Plant Wise Item Wise Production & CS to HM Ratio
    MINES_PERF_PAGE_ID,                # Mines Production Performance
    min(TREND_PAGES),                  # 10 Years Month Wise Production (Main Item Plant Wise)
    13,                                # Crude Steel Production Details - Concast & Process Type
    15,                                # Plant Wise Category Wise Production of Saleable Steel
    19,                                # Plant Wise Special Steel Production & SAIL Trend
    RAIL_REPORT_PAGE_ID,               # Rail Production & Dispatch from BSP
    SS_PHYSICAL_PAGE_ID,               # Special Steel Plants Physical Performance
    25,                                # Inventory Status (Pig Iron/Semis/Finished Steel)
    26,                                # IPT
    27,                                # Plant Wise Major TEPs (Major 12 Parameters)
    28,                                # Plant Wise Area Wise TEPs
    EPI_PAGE_ID,                       # Major Environmental Performance Indicators (EPIs) - Plant Wise
    COAL_RECEIPTS_PAGE_ID,             # Details of Coking Coal Consumption, Blend and Stocks
    POWER_DATA_PAGE_ID,                # Plant Wise Power Data
    36,                                # Status of Capital/Major Repairs Planned in ABP - Plant Wise
    min(RAIL_LOGISTICS_PAGES),         # Rail Logistics – Rail Loading, Mines Loading & Rake Despatch
    min(RAKE_DETENTION_DETAIL_PAGES),  # Details of Rakes Detention Plant Wise
    MINING_SEPARATOR_PAGE_ID,              # Annexure-1 : SAIL Mining at a Glance
    READY_RECKONER_ISP_SEPARATOR_PAGE_ID,  # Annexure-2 : 5 ISPs & 3 SSPs Ready Reckoner
    MAJOR_UNIT_SEPARATOR_PAGE_ID,          # Annexure-3 : 5 ISPs Major Units Records
    SAIL8_TREND_SEPARATOR_PAGE_ID,         # Annexure-4 : SAIL (8 Plants) & I/Ore Mines Performance Trend
]
assert len(_INDEX_SECTION_ANCHORS) == len(_INDEX_SECTIONS), \
    "_INDEX_SECTION_ANCHORS must have one entry per _INDEX_SECTIONS row, same order"


def _add_missing_rail_logistics_pages(pages_list: list) -> None:
    """Insert every Rail Logistics page a full-export page list lacks, each
    right after the page it follows in print order (40, then the previous
    Rail Logistics page) — one by one, so a list sent by a browser tab or
    build from before a page was added still gets that page, and the Index
    row's page count stays true."""
    follows = 40
    for pg in RAIL_LOGISTICS_PAGES:
        if not any(p.get("page") == pg for p in pages_list):
            at = next((i for i, p in enumerate(pages_list) if p.get("page") == follows), None)
            pages_list.insert(len(pages_list) if at is None else at + 1, {"page": pg})
        follows = pg

@contextlib.asynccontextmanager
async def _lifespan(_app):
    # v2 code on a v1 database fails in odd places later; stop here instead.
    from repo import schema as _schema
    _schema.require_v2_at_startup()
    yield


app = FastAPI(
    lifespan=_lifespan,
    title="SAIL OMI MIS Report Generator Backend",
    description="Python API backend to compile and export SAIL MIS reports using Playwright (headless Chromium).",
)

allowed_origins = [
    "http://localhost:3000", "http://127.0.0.1:3000",
    "http://localhost", "http://127.0.0.1",
    "http://localhost:3001", "http://127.0.0.1:3001",
    "http://localhost:8000", "http://127.0.0.1:8000",  # Dashboard
    "http://10.135.5.15", "http://10.135.5.15:80",  # LAN frontend on port 80
    "http://10.135.5.15:3000", "http://10.135.5.15:3001",  # LAN access to frontend
    "http://192.168.1.3:3000", "http://192.168.1.3:3001",  # LAN access to frontend
    "http://192.168.1.3:8000", "http://192.168.1.3:8082",  # LAN access to dashboard/API
    "http://10.135.5.15:8000", "http://10.135.5.15:8082",  # LAN access to dashboard/API
    "file://",  # File protocol for local HTML
]
frontend_origin = os.environ.get("FRONTEND_ORIGIN")
if frontend_origin:
    allowed_origins.append(frontend_origin)

frontend_port = os.environ.get("FRONTEND_PORT")
if frontend_port:
    allowed_origins.extend([
        f"http://localhost:{frontend_port}",
        f"http://127.0.0.1:{frontend_port}",
    ])

# NOTE: CORSMiddleware is registered AFTER EditorAdminGateMiddleware (below)
# so it wraps the gate. Starlette runs the last-added middleware outermost;
# if the gate were outermost, its 401/403 short-circuit responses would skip
# CORS entirely and reach the browser without Access-Control-Allow-Origin —
# surfacing as an opaque "Failed to fetch" instead of the intended message.

# ---------------------------------------------------------------------------
# Editor/Administrator gate for every insert-update-delete endpoint.
#
# Rather than adding a Depends(...) to ~45 individual route handlers spread
# across main.py and 9 api_*.py routers, every mutating route is listed once
# here and enforced (plus logged to activity_log) by a single middleware.
# /api/auth/* and /api/admin/* are excluded — they already gate themselves
# per-route via FastAPI Depends (registration must be reachable while logged
# out; admin routes need admin specifically, not just editor).
# ---------------------------------------------------------------------------
import re as _re
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
import auth as _auth
import activity_context as _activity_context

def _template_to_regex(template: str):
    pattern = _re.sub(r"\{[^/]+\}", r"[^/]+", template)
    return _re.compile(f"^{pattern}$")


_GATED_ROUTES = [
    (method, _template_to_regex(tmpl), module_key, is_delete)
    for module_key, module in PAGE_MODULES.items()
    for method, tmpl, is_delete in module["routes"]
]


# Deny by default: every other non-GET /api route also needs editor/admin
# (without a module restriction), except these. A POST listed here must only
# read — it is as public as the GET report pages. /api/auth/* must work while
# logged out; /api/admin/* gates itself (admin only) and logs its own actions.
_PUBLIC_WRITE_PREFIXES = ("/api/auth/", "/api/admin/")
_PUBLIC_WRITE_PATHS = frozenset({
    "/api/log-visit",
    "/api/abp-plan/calculate",
    "/api/generate-pdf", "/api/generate-pdf/start",
    "/api/bd-cr-log/excel", "/api/bd-cr-log/pdf",
    "/api/bf-benchmark/compare", "/api/bf-benchmark/excel", "/api/bf-benchmark/pdf",
    "/api/cmd-monthly-report/docx", "/api/steel-bulletin/docx", "/api/secretary-review/pptx",
    "/api/production-query", "/api/production-query/excel", "/api/production-query/pdf",
    "/api/techno-bf-furnace/report", "/api/techno-bf-furnace/excel", "/api/techno-bf-furnace/pdf",
    "/api/techno-custom-period", "/api/techno-custom-period/excel", "/api/techno-custom-period/pdf",
    "/api/techno-period-trace", "/api/techno-period-trace/excel",
    "/api/techno-custom-standard/excel", "/api/techno-custom-standard/pdf",
    "/api/techno-table-export/excel", "/api/techno-table-export/pdf",
})


def _is_default_gated(method: str, path: str) -> bool:
    return (method not in ("GET", "HEAD", "OPTIONS") and path.startswith("/api/")
            and path not in _PUBLIC_WRITE_PATHS and not path.startswith(_PUBLIC_WRITE_PREFIXES))


def _is_gated(method: str, path: str) -> bool:
    return (any(method == m and rx.match(path) for m, rx, _, _ in _GATED_ROUTES)
            or _is_default_gated(method, path))


def _match_gated(method: str, path: str):
    """Returns (module_key, is_delete) for the first matching gated route, or None."""
    for m, rx, module_key, is_delete in _GATED_ROUTES:
        if method == m and rx.match(path):
            return module_key, is_delete
    return None


_ACTIVITY_DETAILS_MAX = 65535


class EditorAdminGateMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        path = request.url.path
        method = request.method
        if not _is_gated(method, path):
            return await call_next(request)

        token = request.cookies.get(_auth.COOKIE_NAME)
        payload = _auth.decode_session_token(token) if token else None
        if not payload:
            return JSONResponse({"detail": "Not logged in."}, status_code=401)
        user = _auth.get_user_by_id(int(payload["sub"]))
        if not user or _auth._is_barred(user["email"]):
            return JSONResponse({"detail": "Your account has been barred by an administrator."}, status_code=403)
        if user.get("role") not in ("editor", "admin"):
            return JSONResponse(
                {"detail": "You don't have permission to do this — editor or administrator access required."},
                status_code=403,
            )

        if user["role"] == "editor":
            # Routes outside PAGE_MODULES (default-gated) have no module to restrict.
            module_key, is_delete = _match_gated(method, path) or (
                None, method == "DELETE" or path.endswith("/delete"))
            allowed_pages = user.get("allowed_pages")
            if allowed_pages and module_key:
                allowed = json.loads(allowed_pages)
                if module_key not in allowed:
                    return JSONResponse({"detail": "You don't have access to this page."}, status_code=403)
            if is_delete and not user.get("can_delete", 1):
                return JSONResponse(
                    {"detail": "You don't have permission to delete — enter/update only."},
                    status_code=403,
                )

        _activity_context.start()
        response = await call_next(request)
        if response.status_code < 400:
            # Old/new row snapshots collected by db.py's save/delete helpers
            # (and a few routers that write directly) while handling this
            # request — stored as a compact, unformatted JSON string so the
            # activity log shows exactly what changed, not just which route
            # was hit.
            changes = _activity_context.pop()
            details = json.dumps(changes, separators=(",", ":"), default=str) if changes else ""
            # activity_log.details is TEXT (65,535 bytes). A big multi-month
            # upload (e.g. the EPI report with every earlier month ticked)
            # overflows it; cut it to fit rather than lose the log row.
            raw = details.encode("utf-8")
            if len(raw) > _ACTIVITY_DETAILS_MAX:
                details = raw[:_ACTIVITY_DETAILS_MAX - 40].decode("utf-8", "ignore") + f"…[truncated, {len(raw)} bytes]"
            # The request's writes are already committed: a failed log write
            # must not turn a completed save into a bare 500.
            try:
                _auth.log_activity(user, "insert/update/delete", f"{method} {path}", details)
            except Exception:
                traceback.print_exc()
        return response


app.add_middleware(EditorAdminGateMiddleware)


class SessionRefreshMiddleware(BaseHTTPMiddleware):
    """Idle timeout: every /api request from a logged-in browser re-issues
    the session cookie with the idle window restarted (auth.renew_session_token
    caps it at SESSION_MAX_HOURS from sign-in). Skipped for the frontend's
    periodic session check (so polling doesn't keep an idle session alive)
    and for responses that set/clear the cookie themselves (login, logout)."""

    async def dispatch(self, request, call_next):
        response = await call_next(request)
        if not request.url.path.startswith("/api/") or request.headers.get(_auth.SESSION_CHECK_HEADER):
            return response
        cookie_prefix = f"{_auth.COOKIE_NAME}=".encode()
        if any(k == b"set-cookie" and v.startswith(cookie_prefix) for k, v in response.raw_headers):
            return response
        fresh = _auth.renew_session_token(request.cookies.get(_auth.COOKIE_NAME))
        if fresh:
            response.set_cookie(_auth.COOKIE_NAME, fresh, **_auth.SESSION_COOKIE_KW)
        return response


app.add_middleware(SessionRefreshMiddleware)

# Added last = outermost, so every response (including the gate's 401/403
# short-circuits) passes through CORS on the way out. See NOTE above.
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-Session-Check"],
)

# Include RSP, BSP, ISP, and DSP Technopara routers
app.include_router(rsp_techno_router)
app.include_router(plant_performance_router)
app.include_router(parl_annexures_router)
app.include_router(app_actual_trend_router)
app.include_router(hm_cs_router)
app.include_router(abp_projection_router)
app.include_router(abp_mills_router)
app.include_router(abp_plan_router)
app.include_router(home_records_router)
app.include_router(mills_performance_router)
app.include_router(bf_report_router)
app.include_router(mines_performance_router)
app.include_router(rmt_plan_router)
app.include_router(rmt_avail_router)
app.include_router(cost_production_router)
app.include_router(mines_group_wise_router)
app.include_router(mines_sales_booking_router)
app.include_router(rsp_bf_glance_router)
app.include_router(bsp_techno_router)
app.include_router(bsp_bf_techno_router)
app.include_router(isp_techno_router)
app.include_router(dsp_techno_router)
app.include_router(unified_techno_router)
app.include_router(techno_manual_router)
app.include_router(special_steel_clubs_router)
app.include_router(special_steel_fy_router)
app.include_router(plant_month_data_router)
app.include_router(mcr_techno_router)
app.include_router(coal_co2_techno_router)
app.include_router(coal_omi_techno_router)
app.include_router(power_omi_router)
app.include_router(rake_despatch_router)
app.include_router(rail_loading_router)
app.include_router(mining_leases_router)
app.include_router(iron_ore_rakes_router)
app.include_router(mou_plan_router)
app.include_router(todo_router)
app.include_router(worklog_router)
app.include_router(missing_data_router)
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(admin_backup_router)
app.include_router(visits_router)
app.include_router(bf_benchmark_router)
app.include_router(techno_bf_furnace_router)
app.include_router(breakdown_router)
app.include_router(production_loss_router)
app.include_router(key_highlights_router)
app.include_router(steel_sales_highlights_router)
app.include_router(market_commentary_upload_router)
app.include_router(capacity_router)
app.include_router(secretary_review_router)
app.include_router(cost_trend_extract_router)
app.include_router(cover_router)
app.include_router(unique_activity_router)

_STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(os.path.join(_STATIC_DIR, "profile_pics"), exist_ok=True)
app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")

# Serve dashboard
@app.get("/dashboard")
async def get_dashboard():
    """Serve the Techno JSON Dashboard"""
    dashboard_path = Path(__file__).parent / "dashboard.html"
    if dashboard_path.exists():
        return FileResponse(dashboard_path, media_type="text/html")
    raise HTTPException(status_code=404, detail="Dashboard not found")

# Serve upload page
@app.get("/upload")
async def get_upload_page():
    """Serve the File Upload page"""
    upload_path = Path(__file__).parent / "upload.html"
    if upload_path.exists():
        return FileResponse(upload_path, media_type="text/html")
    raise HTTPException(status_code=404, detail="Upload page not found")

FRONTEND_DATA_PATH = os.path.join(os.path.dirname(__file__), "mis_data.json")


# ---------------------------------------------------------------------------
# Layout config
# ---------------------------------------------------------------------------

@app.get("/api/layout-config")
def get_layout_config():
    return load_layout_config()


# ---------------------------------------------------------------------------
# Report data
# ---------------------------------------------------------------------------

@app.get("/api/data")
def get_data(month: str = "2025-11", page_number: Optional[float] = None):
    """page_number: when given, scopes the whole computation to that one
    page instead of all ~40 — each page's data only depends on its own DB
    calls, so the other pages' (often expensive) generators never run. Used
    by the frontend to show the active page quickly instead of waiting on
    every page to finish before rendering any of them.

    Typed float (not int) so AT_A_GLANCE_PAGE_ID (1.5, a sentinel outside
    the fixed 1-40 numbering — see its comment above) can be requested too;
    every comparison against page_number below (`==`, `in`) is a plain
    numeric comparison, which Python treats 24 and 24.0 as equal for, so
    real int page numbers 1-40 are unaffected.

    Pages come from the page cache when data_version is unchanged (_pc);
    data_version is read once for the whole request. Pages that are built
    read their per-month production / techno data from one bulk load
    (report_context), loaded on first use: a fully cached request loads
    nothing."""
    with data_version.pinned(), report_context.activate(month):
        return _get_data(month, page_number)


def _get_data(month: str, page_number: Optional[float]):
    if not os.path.exists(FRONTEND_DATA_PATH):
        raise HTTPException(status_code=404, detail="Template data source not found.")
    try:
        pages_config = rpg.get_all_page_configs(month)
        if not pages_config:
            with open(FRONTEND_DATA_PATH, "r", encoding="utf-8-sig") as f:
                pages_config = json.load(f)
            pages_config = blank_out_page_data(pages_config)

        if page_number is not None:
            if page_number in (24, TREND_PAGE_ID, SS_PHYSICAL_PAGE_ID, AT_A_GLANCE_PAGE_ID, KEY_HIGHLIGHTS_PAGE_ID,
                                STEEL_SALES_PAGE_ID,
                                BEST_EVER_PAGE_ID, BEST_CAL_MONTH_PAGE_ID, KEY_PARAMS_PAGE_ID,
                                BF_LARGE_ANNEXURE_PAGE_ID,
                                COST_TREND_HM_PAGE_ID, COST_TREND_CS_PAGE_ID, COST_TREND_SS_PAGE_ID,
                                SAIL_MINES_PAGE_ID, MINES_PERF_PAGE_ID, RAIL_REPORT_PAGE_ID,
                                MARKET_PRICES_PAGE_ID, MACRO_INDICATORS_PAGE_ID,
                                IRON_MAKING_PAGE_2_ID, EPI_PAGE_ID, COAL_RECEIPTS_PAGE_ID, COAL_RECEIPTS_PAGE_2_ID,
                                POWER_DATA_PAGE_ID, RAKE_DETENTION_SUMMARY_PAGE_ID, RAKE_DETENTION_TREND_PAGE_ID,
                                MINING_SEPARATOR_PAGE_ID, MINING_PAGE_ID,
                                READY_RECKONER_ISP_SEPARATOR_PAGE_ID, READY_RECKONER_SSP_SEPARATOR_PAGE_ID,
                                MAJOR_UNIT_SEPARATOR_PAGE_ID,
                                SAIL8_TREND_SEPARATOR_PAGE_ID, SAIL8_TREND_PAGE_ID, SAIL_MINES_10YR_PAGE_ID) \
                    or page_number in STEEL_SECTOR_PAGES or page_number in RAKE_DETENTION_DETAIL_PAGES                     or page_number in RAIL_LOGISTICS_PAGES \
                    or page_number in READY_RECKONER_ISP_PAGES or page_number in READY_RECKONER_SSP_PAGES \
                    or page_number in MAJOR_UNIT_ACTIVE_PAGES:
                # Page 24 (SAIL), the trend sentinel page, the "at a
                # glance" sentinel page, the "key parameters" sentinel
                # page, the "Iron Making (contd.)" sentinel page, and the
                # two "Coking Coal Receipts & Stock" sentinel pages don't
                # exist in the template (see the "Always regenerate
                # special steel pages" comment below) — always synthesized
                # fresh.
                pages_config = [{"page": page_number}]
            else:
                pages_config = [p for p in pages_config if p.get("page") == page_number]
                if not pages_config:
                    raise HTTPException(status_code=404,
                                         detail=f"Page {page_number} not found for {month}")

        conn = dbengine.connect()
        cursor = conn.cursor()
        has_actuals, has_plans = rp.month_has_actual_and_plan(cursor, month)
        conn.close()

        if has_actuals or has_plans:
            for page in pages_config:
                if page.get("page") == 3 or page.get("type") == "summary":
                    for row in page.get("production_table", []):
                        row["values"] = _pc(month, page.get("page"), compute_item_row, month, row.get("item"))
                    page["production_narrative"] = build_production_narrative(page.get("production_table", []))
                    page["highlights"] = _pc(month, page.get("page"), generate_page3_highlights, month)
                    page["highlights_gap_px"] = _page3_highlights_gap_px(page["highlights"])
                    te_result = _safe_te_table(month)
                    # Handle both dict and list returns (for backwards compatibility)
                    if isinstance(te_result, dict) and 'te_table' in te_result:
                        page["te_table"] = te_result['te_table']
                        page["sail_is_user_supplied"] = te_result.get('sail_is_user_supplied', False)
                    else:
                        page["te_table"] = te_result
                    page["chart_data"] = _safe_chart_data(month)
                if page.get("page") == 4 or page.get("type") == "page4_table":
                    page["rows"] = _pc(month, page.get("page"), generate_page4_rows, month)
                    page["type"] = "page4_table"
                    # "Tentative" until every plant's final monthly report is in
                    # (see db.production_month_status).
                    page["tentative"] = rop.production_month_status(month)["tentative"]
                if page.get("page") == 5:
                    page["rows"] = _pc(month, page.get("page"), generate_page5_rows, month)
                    page["type"] = "performance_summary_table"
                if page.get("page") == 6:
                    page["rows"] = _pc(month, page.get("page"), generate_page6_rows, month)
                    page["type"] = "performance_summary_table"
                pg = page.get("page")
                if isinstance(pg, int) and 7 <= pg <= 12:
                    cfg = TREND_PAGES.get(pg, {})
                    if cfg.get("combined_items"):
                        # Page 11: Pig Iron + Finished Steel combined
                        page["type"] = "trend_combined"
                        page["title"] = f"10 Years Month Wise Production : {cfg.get('display', '')}"
                        page["item_display"] = cfg.get("display", "")
                        page["unit"] = ""
                        page["rows"] = []
                        page["items"] = _pc(month, pg, generate_combined_trend_items, month, pg)
                    else:
                        page["type"] = "trend_yearly"
                        page["title"] = f"10 Years Month Wise Production : {cfg.get('display', '')}"
                        page["item_display"] = cfg.get("display", "")
                        page["unit"] = cfg.get("unit", "")
                        page["rows"] = _pc(month, pg, generate_trend_page_rows, month, pg)
                if pg == 13:
                    page["type"] = "concast_performance"
                    page["title"] = "Crude Steel Production Details - Concast"
                    page["subtitle"] = ""
                    page["rows"] = []
                    page["headers"] = []
                    concast = _pc(month, pg, generate_concast_data, month)
                    page["monthly"] = concast["monthly"]
                    page["ytd"]     = concast["ytd"]
                if pg == 14:
                    page["type"] = "prod_by_process"
                    page["title"] = "Crude Steel Production Details - Process Type"
                    pbp = _pc(month, pg, generate_prod_by_process, month)
                    page["monthly"]      = pbp["monthly"]
                    page["monthly_prev"] = pbp["monthly_prev"]
                    page["ytd"]          = pbp["ytd"]
                    page["ytd_prev"]     = pbp["ytd_prev"]
                    page["sankey_svg"]   = pbp["sankey_svg"]
                if pg in (15, 16, 17, 18):
                    import datetime as _dt
                    dt = _dt.datetime.strptime(month, "%Y-%m")
                    page["month_label"] = dt.strftime("%b'%y")
                    page["cply_label"]  = _dt.datetime(dt.year - 1, dt.month, 1).strftime("%b'%y")
                if pg == 15:
                    page["type"]     = "catwise_saleable"
                    page["title"]    = "Category Wise Production of Saleable Steel"
                    page["sections"] = _pc(month, pg, generate_catwise_saleable, month, ["BSP"])
                if pg == 16:
                    page["type"]     = "catwise_saleable"
                    page["title"]    = "Category Wise Production of Saleable Steel"
                    page["sections"] = _pc(month, pg, generate_catwise_saleable, month, ["DSP", "RSP"])
                if pg == 17:
                    page["type"]     = "catwise_saleable"
                    page["title"]    = "Category Wise Production of Saleable Steel"
                    page["sections"] = _pc(month, pg, generate_catwise_saleable, month, ["BSL", "ISP"])
                if pg == 18:
                    page["type"]        = "segment_wise"
                    page["title"]       = "Segment Wise Production"
                    sw = _pc(month, pg, generate_segment_wise, month)
                    page["rows"]        = sw["rows"]

        # Always regenerate special steel pages (data from special_steel_orders,
        # independent of production_table / production_plan_table)
        import datetime as _dt
        _dt_obj = _dt.datetime.strptime(month, "%Y-%m")
        _ml = _dt_obj.strftime("%b'%y")
        _cl = _dt.datetime(_dt_obj.year - 1, _dt_obj.month, 1).strftime("%b'%y")
        _SPECIAL_PLANTS = {19: "BSP", 20: "DSP", 21: "RSP", 22: "BSL", 23: "ISP"}
        if page_number is None:
            # None of page 24 (SAIL), the trend sentinel page, the "at a
            # glance" sentinel page, the "key parameters" sentinel page, the
            # "Iron Making (contd.)" sentinel page, or the two "Coking Coal
            # Receipts & Stock" sentinel pages exist in the template — all
            # seven are always synthesized fresh. Strip any stale copy, then
            # insert fresh placeholders right after page 23 (SAIL/trend),
            # right after page 2/Index (at a glance, so it becomes the first
            # NUMBERED page, "Page 1"), right after page 3/Summary (key
            # parameters, "Page 3"), right after page 29 (Iron Making
            # contd.), and right after page 35 (Coking Coal Receipts &
            # Stock). (In single-page mode, page_number in (24,
            # TREND_PAGE_ID, AT_A_GLANCE_PAGE_ID, KEY_HIGHLIGHTS_PAGE_ID,
            # KEY_PARAMS_PAGE_ID, IRON_MAKING_PAGE_2_ID, COAL_RECEIPTS_PAGE_ID,
            # COAL_RECEIPTS_PAGE_2_ID) already synthesized its own shell
            # above — skipped here since pages 2/3/23/29/35 aren't in the
            # filtered list to anchor off of.)
            pages_config = [p for p in pages_config
                            if p.get("page") not in (24, TREND_PAGE_ID, SS_PHYSICAL_PAGE_ID, AT_A_GLANCE_PAGE_ID, KEY_HIGHLIGHTS_PAGE_ID,
                                                      STEEL_SALES_PAGE_ID,
                                                      BEST_EVER_PAGE_ID, BEST_CAL_MONTH_PAGE_ID,
                                                      KEY_PARAMS_PAGE_ID, BF_LARGE_ANNEXURE_PAGE_ID,
                                                      COST_TREND_HM_PAGE_ID, COST_TREND_CS_PAGE_ID, COST_TREND_SS_PAGE_ID,
                                                      SAIL_MINES_PAGE_ID, MINES_PERF_PAGE_ID, RAIL_REPORT_PAGE_ID,
                                                      MARKET_PRICES_PAGE_ID, MACRO_INDICATORS_PAGE_ID,
                                                      IRON_MAKING_PAGE_2_ID, EPI_PAGE_ID, COAL_RECEIPTS_PAGE_ID, COAL_RECEIPTS_PAGE_2_ID,
                                                      POWER_DATA_PAGE_ID, RAKE_DETENTION_SUMMARY_PAGE_ID, RAKE_DETENTION_TREND_PAGE_ID,
                                                      MINING_SEPARATOR_PAGE_ID, MINING_PAGE_ID,
                                                      READY_RECKONER_ISP_SEPARATOR_PAGE_ID, READY_RECKONER_SSP_SEPARATOR_PAGE_ID,
                                                      MAJOR_UNIT_SEPARATOR_PAGE_ID,
                                                      SAIL8_TREND_SEPARATOR_PAGE_ID, SAIL8_TREND_PAGE_ID, SAIL_MINES_10YR_PAGE_ID)
                            and p.get("page") not in STEEL_SECTOR_PAGES
                            and p.get("page") not in RAKE_DETENTION_DETAIL_PAGES
                            and p.get("page") not in RAIL_LOGISTICS_PAGES
                            and p.get("page") not in READY_RECKONER_ISP_PAGES
                            and p.get("page") not in READY_RECKONER_SSP_PAGES
                            and p.get("page") not in MAJOR_UNIT_ACTIVE_PAGES
                            and p.get("page") != 2.4]  # retired 4th steel-sector page (folded into 2.2) —
                            # explicit literal so a pre-existing cached pages_config with this id
                            # still gets cleaned out even though 2.4 is no longer a STEEL_SECTOR_PAGES key
            _idx23 = next((i for i, p in enumerate(pages_config) if p.get("page") == 23), None)
            if _idx23 is not None:
                pages_config.insert(_idx23 + 1, {"page": 24})
                pages_config.insert(_idx23 + 2, {"page": TREND_PAGE_ID})
                # "Rail Production & Dispatch from BSP" — per direct
                # instruction, 2026-09-17, moved here (right after the Trend
                # sentinel, right before SS_PHYSICAL_PAGE_ID) from its
                # earlier slot right after fixed page 18 — see this
                # constant's own comment above its definition.
                pages_config.insert(_idx23 + 3, {"page": RAIL_REPORT_PAGE_ID})
                pages_config.insert(_idx23 + 4, {"page": SS_PHYSICAL_PAGE_ID})
            _idx2 = next((i for i, p in enumerate(pages_config) if p.get("page") == 2), None)
            if _idx2 is not None:
                pages_config.insert(_idx2 + 1, {"page": AT_A_GLANCE_PAGE_ID})
            # "Indian Steel Sector Performance" — 3 sentinel pages, inserted
            # right BEFORE "MIS at a Glance" (i.e. right after the Index),
            # anchored on AT_A_GLANCE_PAGE_ID's own just-inserted position
            # rather than page 2's, so they land ahead of it without having
            # to touch AT_A_GLANCE_PAGE_ID's own insert line above.
            _idx_aag = next((i for i, p in enumerate(pages_config) if p.get("page") == AT_A_GLANCE_PAGE_ID), None)
            if _idx_aag is not None:
                for _i, _pg in enumerate(sorted(STEEL_SECTOR_PAGES)):
                    pages_config.insert(_idx_aag + _i, {"page": _pg})
                # "Movement of Key Prices - International" / "India Macro
                # Economic Indicators" — right after the 3 Steel Sector
                # Performance pages just inserted, still ahead of
                # AT_A_GLANCE_PAGE_ID — see their own comment above the
                # constant definitions.
                _n_sect = len(STEEL_SECTOR_PAGES)
                pages_config.insert(_idx_aag + _n_sect, {"page": MARKET_PRICES_PAGE_ID})
                pages_config.insert(_idx_aag + _n_sect + 1, {"page": MACRO_INDICATORS_PAGE_ID})
            _idx3 = next((i for i, p in enumerate(pages_config) if p.get("page") == 3), None)
            if _idx3 is not None:
                # KEY_HIGHLIGHTS_PAGE_ID intentionally NOT inserted here — see
                # its comment above main.py's constant definition (built, not
                # currently wired into the report pending a design rework).
                # Still listed in the strip-tuple just above so any stale
                # cached page:3.1 entry from while this WAS wired in gets
                # cleaned out rather than lingering. STEEL_SALES_PAGE_ID sits
                # right after page 3, ahead of everything else in this
                # cluster — see its own comment above the constant
                # definition. BEST_EVER_PAGE_ID / BEST_CAL_MONTH_PAGE_ID sit
                # in that same conceptual slot (see their comment above
                # main.py's constant definitions).
                pages_config.insert(_idx3 + 1, {"page": STEEL_SALES_PAGE_ID})
                pages_config.insert(_idx3 + 2, {"page": BEST_EVER_PAGE_ID})
                pages_config.insert(_idx3 + 3, {"page": BEST_CAL_MONTH_PAGE_ID})
                pages_config.insert(_idx3 + 4, {"page": KEY_PARAMS_PAGE_ID})
                pages_config.insert(_idx3 + 5, {"page": BF_LARGE_ANNEXURE_PAGE_ID})
            # "SAIL Mines Production & Despatch Performance" sentinel page:
            # always inserted right after fixed page 4, ahead of fixed page 5.
            _idx4 = next((i for i, p in enumerate(pages_config) if p.get("page") == 4), None)
            if _idx4 is not None:
                pages_config.insert(_idx4 + 1, {"page": SAIL_MINES_PAGE_ID})
            # "Mines Production Performance" sentinel page: always inserted
            # right after fixed page 6, right before fixed page 7 (Trend).
            _idx6 = next((i for i, p in enumerate(pages_config) if p.get("page") == 6), None)
            if _idx6 is not None:
                pages_config.insert(_idx6 + 1, {"page": MINES_PERF_PAGE_ID})
            _idx29 = next((i for i, p in enumerate(pages_config) if p.get("page") == 29), None)
            if _idx29 is not None:
                pages_config.insert(_idx29 + 1, {"page": IRON_MAKING_PAGE_2_ID})
            _idx35 = next((i for i, p in enumerate(pages_config) if p.get("page") == 35), None)
            if _idx35 is not None:
                pages_config.insert(_idx35 + 1, {"page": EPI_PAGE_ID})
                pages_config.insert(_idx35 + 2, {"page": COAL_RECEIPTS_PAGE_ID})
                pages_config.insert(_idx35 + 3, {"page": COAL_RECEIPTS_PAGE_2_ID})
                pages_config.insert(_idx35 + 4, {"page": POWER_DATA_PAGE_ID})
            # "Details of Rakes Detention Plant Wise" — appended after
            # everything else (Capital Repair, pages 36-40, is always the
            # last real section by this point in a full-month fetch) since
            # it sits right before the Annexures, which aren't real pages.
            # Rail Logistics goes first, right after
            # Capital Repair, for the same reason.
            for _pg in RAIL_LOGISTICS_PAGES:
                pages_config.append({"page": _pg})
            for _pg in RAKE_DETENTION_DETAIL_PAGES:
                pages_config.append({"page": _pg})
            pages_config.append({"page": RAKE_DETENTION_SUMMARY_PAGE_ID})
            pages_config.append({"page": RAKE_DETENTION_TREND_PAGE_ID})
            # "Ready Reckoner" — appended right after Rake Detention, now
            # the true end of the report (nothing follows it). Each group
            # opens with its own blank separator/title page.
            # Annexure-1: SAIL Mining at a Glance (separator + the leases page),
            # then Annexure-2: one separator for the 5 ISPs and the 3 SSPs.
            pages_config.append({"page": MINING_SEPARATOR_PAGE_ID})
            pages_config.append({"page": MINING_PAGE_ID})
            pages_config.append({"page": READY_RECKONER_ISP_SEPARATOR_PAGE_ID})
            for _pg in READY_RECKONER_ISP_PAGES:
                pages_config.append({"page": _pg})
            for _pg in READY_RECKONER_SSP_PAGES:
                pages_config.append({"page": _pg})
            # "Annexure-3 : 5 ISPs Major Units Records" — appended right
            # after the Ready Reckoner Annexures, now the true end of the
            # report. Only plants with a filled-in registry get a physical
            # page (see MAJOR_UNIT_ACTIVE_PAGES's own comment — currently
            # all 5 ISPs).
            pages_config.append({"page": MAJOR_UNIT_SEPARATOR_PAGE_ID})
            for _pg in MAJOR_UNIT_ACTIVE_PAGES:
                pages_config.append({"page": _pg})
            # "Annexure-4 : SAIL (8 Plants) Production Trend" — appended
            # right after Annexure-3, now the true end of the report.
            pages_config.append({"page": SAIL8_TREND_SEPARATOR_PAGE_ID})
            pages_config.append({"page": SAIL8_TREND_PAGE_ID})
            pages_config.append({"page": SAIL_MINES_10YR_PAGE_ID})
        for page in pages_config:
            pg = page.get("page")
            if pg in _SPECIAL_PLANTS:
                page["month_label"] = _ml
                page["cply_label"]  = _cl
                ss = _pc(month, pg, generate_special_steel_plant, month, _SPECIAL_PLANTS[pg])
                page.update(ss)
                page["type"] = "special_steel"
                if pg == 23:
                    # SAIL consolidated table, appended below ISP's own table
                    # on this same physical page — see special_steel.html's
                    # page.sail_section block. Frees up page 24 (below) for
                    # the Special Steel donut-grid instead. month_label/
                    # cply_label aren't part of generate_special_steel_sail's
                    # own return dict (the old page==24 branch always set
                    # them at the page level instead, same _ml/_cl as above)
                    # — set directly on the nested dict so the template's
                    # `ss.month_label`/`ss.cply_label` resolve.
                    page["sail_section"] = _pc(month, pg, generate_special_steel_sail, month)
                    page["sail_section"]["month_label"] = _ml
                    page["sail_section"]["cply_label"] = _cl
            if pg == 24:
                page.update(_pc(month, pg, generate_special_steel_donut, month))
                page["type"] = "special_steel_donut"
            if pg == TREND_PAGE_ID:
                page.update(_pc(month, pg, generate_special_steel_trend, month))
            if pg == SS_PHYSICAL_PAGE_ID:
                page.update(_pc(month, pg, generate_special_steel_physical, month))
                page["type"] = "special_steel_physical"
                page["orientation"] = "landscape"
            if pg == AT_A_GLANCE_PAGE_ID:
                page.update(_pc(month, pg, generate_at_a_glance, month))
                page["type"] = "at_a_glance"
            if pg == KEY_HIGHLIGHTS_PAGE_ID:
                page.update(_pc(month, pg, generate_key_highlights, month))
                page["orientation"] = "landscape"
            if pg == STEEL_SALES_PAGE_ID:
                page.update(_pc(month, pg, generate_steel_sales_performance, month))
                page["type"] = "steel_sales_performance"
            if pg == BEST_EVER_PAGE_ID:
                page.update(_pc(month, pg, generate_best_ever_highlights, month))
                page["type"] = "best_ever_highlights"
            if pg == BEST_CAL_MONTH_PAGE_ID:
                page.update(_pc(month, pg, generate_best_calendar_month, month))
                page["type"] = "best_calendar_month"
            if pg == KEY_PARAMS_PAGE_ID:
                page.update(_pc(month, pg, generate_key_parameters, month))
                page["type"] = "key_parameters"
            if pg == BF_LARGE_ANNEXURE_PAGE_ID:
                page.update(_pc(month, pg, generate_bf_large_annexure, month))
                page["type"] = "bf_large_annexure"
            if pg == COST_TREND_HM_PAGE_ID:
                page.update(_pc(month, pg, generate_cost_trend, month, "HM"))
                page["type"] = "cost_trend"
                page["orientation"] = "landscape"
            if pg == COST_TREND_CS_PAGE_ID:
                page.update(_pc(month, pg, generate_cost_trend, month, "CS"))
                page["type"] = "cost_trend"
                page["orientation"] = "landscape"
            if pg == COST_TREND_SS_PAGE_ID:
                page.update(_pc(month, pg, generate_cost_trend, month, "SS"))
                page["type"] = "cost_trend"
                page["orientation"] = "landscape"
            if pg == SAIL_MINES_PAGE_ID:
                page.update(_pc(month, pg, generate_sail_mines, month))
                page["type"] = "sail_mines"
            if pg == MINES_PERF_PAGE_ID:
                page.update(_pc(month, pg, generate_mines_performance_page, month))
            if pg == RAIL_REPORT_PAGE_ID:
                page.update(_pc(month, pg, generate_rail_report, month))
                page["type"] = "rail_report"
                page["orientation"] = "landscape"
            if pg in RAIL_LOGISTICS_PAGES:
                page.update(_pc(month, pg, generate_rail_logistics, month, RAIL_LOGISTICS_PAGES[pg]))
                page["orientation"] = "portrait"
            if pg in RAKE_DETENTION_DETAIL_PAGES:
                page.update(_pc(month, pg, generate_rake_detention_detail, month, RAKE_DETENTION_DETAIL_PAGES[pg]))
                page["orientation"] = "landscape"
            if pg == RAKE_DETENTION_SUMMARY_PAGE_ID:
                page.update(_pc(month, pg, generate_rake_detention_summary, month))
            if pg == RAKE_DETENTION_TREND_PAGE_ID:
                page.update(_pc(month, pg, generate_rake_detention_trend, month))
            if pg == MINING_SEPARATOR_PAGE_ID:
                page.update(generate_ready_reckoner_separator("MINING"))
            if pg == MINING_PAGE_ID:
                page.update(_pc(month, pg, generate_mining_leases))
            if pg == READY_RECKONER_ISP_SEPARATOR_PAGE_ID:
                page.update(generate_ready_reckoner_separator("ISP"))
            if pg in READY_RECKONER_ISP_PAGES:
                page.update(generate_ready_reckoner_page(*READY_RECKONER_ISP_PAGES[pg]))
            if pg in READY_RECKONER_SSP_PAGES:
                page.update(generate_ready_reckoner_page(*READY_RECKONER_SSP_PAGES[pg]))
            if pg == MAJOR_UNIT_SEPARATOR_PAGE_ID:
                page.update(generate_major_unit_separator())
            if pg in MAJOR_UNIT_ACTIVE_PAGES:
                page.update(_pc(month, pg, generate_major_unit_page, MAJOR_UNIT_ACTIVE_PAGES[pg], month))
            if pg == SAIL8_TREND_SEPARATOR_PAGE_ID:
                page.update(generate_sail8_trend_separator())
            if pg == SAIL8_TREND_PAGE_ID:
                page.update(_pc(month, pg, generate_sail8_trend_annexure, month))
                page["orientation"] = "landscape"
            if pg == SAIL_MINES_10YR_PAGE_ID:
                page.update(_pc(month, pg, generate_sail_mines_10yr))
                page["orientation"] = "landscape"
            if pg == MARKET_PRICES_PAGE_ID:
                page.update(_pc(month, pg, generate_market_prices, month))
                page["orientation"] = "landscape"
            if pg == MACRO_INDICATORS_PAGE_ID:
                page.update(_pc(month, pg, generate_macro_indicators, month))
                page["orientation"] = "landscape"
            if pg == EPI_PAGE_ID:
                page.update(_pc(month, pg, generate_epi, month))
                page["orientation"] = "landscape"
            if pg == COAL_RECEIPTS_PAGE_ID:
                page.update(_pc(month, pg, generate_coal_consumption, month))
            if pg == COAL_RECEIPTS_PAGE_2_ID:
                page.update(_pc(month, pg, generate_coal_receipts_sail, month))
            if pg == POWER_DATA_PAGE_ID:
                page.update(_pc(month, pg, generate_power_data, month))
            if pg == 1:
                page.update(generate_cover(month))
            if pg == 2:
                page["rows"] = _index_rows()
            if pg == 25:
                page.update(_pc(month, pg, generate_opening_stock, month))
                page["type"] = "opening_stock"
            if pg == 26:
                page.update(_pc(month, pg, generate_ipt, month))
                page["type"] = "ipt_status"
            if pg in TECHNO_PAGES:
                page.update(_safe_techno(month, pg))
                page["type"] = "techno_params"
                page["orientation"] = "landscape" if 31 <= pg <= 35 else "portrait"
            if pg in STEEL_SECTOR_PAGES:
                page.update(_pc(month, pg, generate_steel_sector_performance, month, STEEL_SECTOR_PAGES[pg]))
            if pg in CR_PAGES:
                page.update(_pc(month, pg, generate_capital_repair, CR_PAGES[pg], fy_from_month(month), month))
                page["type"] = "capital_repair"
                page["orientation"] = "portrait"

        # Corner badge (group + side) is a pure function of pages_config's
        # own (already-final) physical order — no DB dependency — so it's
        # assigned unconditionally for every page, independent of the
        # has_actuals/has_plans branch above.
        assign_dept_badges(pages_config)

        return _subscript_co2(pages_config)
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to read data source: {str(e)}")


@app.post("/api/data")
def save_data(request: PDFRequest):
    try:
        for page in request.pages:
            rpg.save_page_config(request.month, page.page, page.dict())

            if page.page == 3 or page.type == "summary":
                for row in (page.production_table or []):
                    item_name = row.get("item")
                    vals = row.get("values", [])
                    if len(vals) < 2:
                        continue

                    def parse_val(val_str):
                        if not val_str or not val_str.strip():
                            return None
                        try:
                            return float(val_str.strip())
                        except ValueError:
                            return None

                    db_item = item_name
                    if item_name == "Crude Steel":
                        db_item = "Total Crude Steel"
                    elif item_name == "Finish Steel":
                        db_item = "Finished Steel"

                    rp.save_production_plan(request.month, "SAIL", db_item, parse_val(vals[0]))
                    rp.save_production_actual(request.month, "SAIL", db_item, parse_val(vals[1]))

        return {"status": "success", "message": f"Successfully saved data for {request.month}"}
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to save data: {str(e)}")


@app.post("/api/page3-narrative")
def save_page3_narrative(request: Page3NarrativeRequest):
    """Saves Page 3's Production Narrative + Highlights for a month. Stored
    independently of page_configs, so this never touches the other 34
    pages' saved data — safe to call on its own without a full page save."""
    try:
        rtx.save_page3_narrative(request.month, request.production_narrative, request.highlights)
        return {"status": "success"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save narrative: {str(e)}")


# ---------------------------------------------------------------------------
# PDF generation
# ---------------------------------------------------------------------------

def _enrich_pdf_pages(request: PDFRequest) -> tuple[list, dict]:
    """Page data for a PDF export: reads the pages /api/data built from the
    page cache (_pc) and computes only what is missing. data_version is read
    once for the whole request; what is computed reads from one bulk load
    (report_context, loaded on first use)."""
    with data_version.pinned(), report_context.activate(request.month):
        return _enrich_pdf_pages_impl(request)


def _enrich_pdf_pages_impl(request: PDFRequest) -> tuple[list, dict]:
    import datetime as _dt
    _enrich_t0 = time.perf_counter()
    _page_times = []  # (page_id, type_after_enrichment, seconds) — see this function's own timing print, below
    enriched = []
    dynamic_page_layouts = {}
    _static_pages_cfg = load_layout_config()["pages"]
    _pages_list = [page.dict() for page in request.pages]
    # Every "if missing, auto-insert this sentinel page" block below exists
    # for ONE reason: a page list saved/built before a given sentinel page
    # existed shouldn't silently lose it on a FULL report export. It was
    # never meant to fire for a deliberate partial export (e.g. selecting
    # just "MIS at a Glance" to preview one page) — but every check here
    # only asked "is the sentinel present", not "is this a full report",
    # so a partial selection missing an anchor page (Steel Sector
    # Performance, EPI, Cost Trend, ...) got it silently glued back in
    # regardless. Previously gated on page 2 (Index) being present, on the
    # theory that a genuine full/select-all export always includes the
    # Index — but so does almost any deliberate partial export that starts
    # from the front matter (e.g. "pages 1-9"), which was then misread as
    # "full report" and had this whole chain of sentinel pages glued back
    # in regardless, cascading through every anchor the (accidentally also
    # selected) earlier sentinels satisfied. full_export is now an explicit
    # signal from the caller (the report page sets it only when every page
    # is selected — see PDFRequest.full_export) instead of being inferred.
    _is_full_export = bool(request.full_export)
    if _is_full_export:     # Annexure-2 has one separator now; a page list from before it still names the SSP one
        _pages_list = [p for p in _pages_list if p.get("page") != READY_RECKONER_SSP_SEPARATOR_PAGE_ID]
    # Page 24 (SAIL) and the trend/performance-analysis sentinel page: ensure
    # both are present even for requests built from a page list saved before
    # either existed in its current form.
    if _is_full_export and not any(p.get("page") == 24 for p in _pages_list):
        _idx23 = next((i for i, p in enumerate(_pages_list) if p.get("page") == 23), None)
        if _idx23 is not None:
            _pages_list.insert(_idx23 + 1, {"page": 24})
    if _is_full_export and not any(p.get("page") == TREND_PAGE_ID for p in _pages_list):
        _idx24 = next((i for i, p in enumerate(_pages_list) if p.get("page") == 24), None)
        if _idx24 is not None:
            _pages_list.insert(_idx24 + 1, {"page": TREND_PAGE_ID})
    # "Rail Production & Dispatch from BSP" sentinel page: per direct
    # instruction, 2026-09-17, moved here (right after the Trend sentinel,
    # right before SS_PHYSICAL_PAGE_ID below) from its earlier slot right
    # after fixed page 18 — see this constant's own comment above its
    # definition.
    if _is_full_export and not any(p.get("page") == RAIL_REPORT_PAGE_ID for p in _pages_list):
        _idxtr = next((i for i, p in enumerate(_pages_list) if p.get("page") == TREND_PAGE_ID), None)
        if _idxtr is not None:
            _pages_list.insert(_idxtr + 1, {"page": RAIL_REPORT_PAGE_ID})
    if _is_full_export and not any(p.get("page") == SS_PHYSICAL_PAGE_ID for p in _pages_list):
        _idxrr = next((i for i, p in enumerate(_pages_list) if p.get("page") == RAIL_REPORT_PAGE_ID), None)
        if _idxrr is not None:
            _pages_list.insert(_idxrr + 1, {"page": SS_PHYSICAL_PAGE_ID})
    # "MIS at a Glance" sentinel page: always inserted right after the Index
    # (page 2), so it becomes the first NUMBERED page ("Page 1") — same
    # unconditional-insert pattern as above.
    if _is_full_export and not any(p.get("page") == AT_A_GLANCE_PAGE_ID for p in _pages_list):
        _idx2 = next((i for i, p in enumerate(_pages_list) if p.get("page") == 2), None)
        if _idx2 is not None:
            _pages_list.insert(_idx2 + 1, {"page": AT_A_GLANCE_PAGE_ID})
    # "Indian Steel Sector Performance" — 3 sentinel pages, always inserted
    # right BEFORE "MIS at a Glance" (i.e. right after the Index), anchored
    # on AT_A_GLANCE_PAGE_ID's own (now-guaranteed-present) position so they
    # land ahead of it without touching the AT_A_GLANCE_PAGE_ID insert above.
    if _is_full_export and not any(p.get("page") in STEEL_SECTOR_PAGES for p in _pages_list):
        _idx_aag = next((i for i, p in enumerate(_pages_list) if p.get("page") == AT_A_GLANCE_PAGE_ID), None)
        if _idx_aag is not None:
            for _i, _pg in enumerate(sorted(STEEL_SECTOR_PAGES)):
                _pages_list.insert(_idx_aag + _i, {"page": _pg})
    # "Movement of Key Prices - International" / "India Macro Economic
    # Indicators" — always inserted right before "MIS at a Glance",
    # anchored on its own CURRENT position (recomputed fresh here, since
    # the Steel Sector Performance block above may have just shifted it) —
    # see their own comment above the constant definitions.
    if _is_full_export and not any(p.get("page") == MARKET_PRICES_PAGE_ID for p in _pages_list):
        _idx_aag = next((i for i, p in enumerate(_pages_list) if p.get("page") == AT_A_GLANCE_PAGE_ID), None)
        if _idx_aag is not None:
            _pages_list.insert(_idx_aag, {"page": MARKET_PRICES_PAGE_ID})
    if _is_full_export and not any(p.get("page") == MACRO_INDICATORS_PAGE_ID for p in _pages_list):
        _idxmp = next((i for i, p in enumerate(_pages_list) if p.get("page") == MARKET_PRICES_PAGE_ID), None)
        if _idxmp is not None:
            _pages_list.insert(_idxmp + 1, {"page": MACRO_INDICATORS_PAGE_ID})
    # "Steel Sales Performance" sentinel page: always inserted right after
    # "SAIL Performance Summary" (page 3), ahead of Best-Ever Highlights —
    # see its own comment above the constant definition.
    if _is_full_export and not any(p.get("page") == STEEL_SALES_PAGE_ID for p in _pages_list):
        _idx3 = next((i for i, p in enumerate(_pages_list) if p.get("page") == 3), None)
        if _idx3 is not None:
            _pages_list.insert(_idx3 + 1, {"page": STEEL_SALES_PAGE_ID})
    # "Best-Ever Highlights" / "Best Calendar Month" sentinel pages: always
    # inserted right after Steel Sales Performance (chained off it, rather
    # than off page 3 directly, so it lands after Steel Sales Performance
    # regardless of insertion order), ahead of Key Parameters — see their
    # comment above main.py's constant definitions.
    if _is_full_export and not any(p.get("page") == BEST_EVER_PAGE_ID for p in _pages_list):
        _idx3 = next((i for i, p in enumerate(_pages_list) if p.get("page") == STEEL_SALES_PAGE_ID), None)
        if _idx3 is None:
            _idx3 = next((i for i, p in enumerate(_pages_list) if p.get("page") == 3), None)
        if _idx3 is not None:
            _pages_list.insert(_idx3 + 1, {"page": BEST_EVER_PAGE_ID})
    if _is_full_export and not any(p.get("page") == BEST_CAL_MONTH_PAGE_ID for p in _pages_list):
        _idxbe = next((i for i, p in enumerate(_pages_list) if p.get("page") == BEST_EVER_PAGE_ID), None)
        if _idxbe is not None:
            _pages_list.insert(_idxbe + 1, {"page": BEST_CAL_MONTH_PAGE_ID})
    # "Key Parameters" sentinel page: always inserted right after "Best
    # Calendar Month" (chained off it, rather than off page 3 directly, so
    # it lands after both new pages above regardless of insertion order).
    if _is_full_export and not any(p.get("page") == KEY_PARAMS_PAGE_ID for p in _pages_list):
        _idx3 = next((i for i, p in enumerate(_pages_list) if p.get("page") == BEST_CAL_MONTH_PAGE_ID), None)
        if _idx3 is not None:
            _pages_list.insert(_idx3 + 1, {"page": KEY_PARAMS_PAGE_ID})
    # "Large BFs" sentinel page: always inserted right after Key Parameters.
    if _is_full_export and not any(p.get("page") == BF_LARGE_ANNEXURE_PAGE_ID for p in _pages_list):
        _idxkp = next((i for i, p in enumerate(_pages_list) if p.get("page") == KEY_PARAMS_PAGE_ID), None)
        if _idxkp is not None:
            _pages_list.insert(_idxkp + 1, {"page": BF_LARGE_ANNEXURE_PAGE_ID})
    # "Cost Trend" pages (COST_TREND_*_PAGE_ID) are no longer part of the
    # report, per direct instruction, 2026-10-29.
    if _is_full_export:
        _pages_list = [p for p in _pages_list
                       if p.get("page") not in (COST_TREND_HM_PAGE_ID, COST_TREND_CS_PAGE_ID, COST_TREND_SS_PAGE_ID)]
    # "SAIL Mines Production & Despatch Performance" sentinel page: always
    # inserted right after fixed page 4.
    if _is_full_export and not any(p.get("page") == SAIL_MINES_PAGE_ID for p in _pages_list):
        _idx4 = next((i for i, p in enumerate(_pages_list) if p.get("page") == 4), None)
        if _idx4 is not None:
            _pages_list.insert(_idx4 + 1, {"page": SAIL_MINES_PAGE_ID})
    # "Mines Production Performance" sentinel page: always inserted right
    # after fixed page 6, right before fixed page 7 (Trend).
    if _is_full_export and not any(p.get("page") == MINES_PERF_PAGE_ID for p in _pages_list):
        _idx6 = next((i for i, p in enumerate(_pages_list) if p.get("page") == 6), None)
        if _idx6 is not None:
            _pages_list.insert(_idx6 + 1, {"page": MINES_PERF_PAGE_ID})
    # "Iron Making (contd.)" sentinel page: always inserted right after
    # page 29, same unconditional-insert pattern as above.
    if _is_full_export and not any(p.get("page") == IRON_MAKING_PAGE_2_ID for p in _pages_list):
        _idx29 = next((i for i, p in enumerate(_pages_list) if p.get("page") == 29), None)
        if _idx29 is not None:
            _pages_list.insert(_idx29 + 1, {"page": IRON_MAKING_PAGE_2_ID})
    # EPI sentinel page: always inserted right after page 35, same
    # unconditional-insert pattern as above.
    if _is_full_export and not any(p.get("page") == EPI_PAGE_ID for p in _pages_list):
        _idx35 = next((i for i, p in enumerate(_pages_list) if p.get("page") == 35), None)
        if _idx35 is not None:
            _pages_list.insert(_idx35 + 1, {"page": EPI_PAGE_ID})
    # "Coking Coal Receipts & Stock" sentinel pages: always inserted right
    # after the EPI page, same unconditional-insert pattern as above.
    if _is_full_export and not any(p.get("page") == COAL_RECEIPTS_PAGE_ID for p in _pages_list):
        _idxepi = next((i for i, p in enumerate(_pages_list) if p.get("page") == EPI_PAGE_ID), None)
        if _idxepi is not None:
            _pages_list.insert(_idxepi + 1, {"page": COAL_RECEIPTS_PAGE_ID})
            _pages_list.insert(_idxepi + 2, {"page": COAL_RECEIPTS_PAGE_2_ID})
    # "Monthly Summary of Power Data" sentinel page: always inserted right
    # after the "Receipt, Consumption & Stocks of Coking Coal" page, same
    # unconditional-insert pattern as above.
    if _is_full_export and not any(p.get("page") == POWER_DATA_PAGE_ID for p in _pages_list):
        _idxcoal2 = next((i for i, p in enumerate(_pages_list) if p.get("page") == COAL_RECEIPTS_PAGE_2_ID), None)
        if _idxcoal2 is not None:
            _pages_list.insert(_idxcoal2 + 1, {"page": POWER_DATA_PAGE_ID})
    # Rail Logistics sentinel pages: right after Capital Repair's last page
    # (40), ahead of Rake Detention — inserted, not appended, since a saved
    # page list may already end in Rake Detention.
    if _is_full_export:
        _add_missing_rail_logistics_pages(_pages_list)
    # "Details of Rakes Detention Plant Wise" sentinel pages: appended at
    # the very end (right before the Annexures, which aren't real pages) —
    # same unconditional-insert-if-missing pattern as above, brand new so
    # every currently-saved page list predates it.
    if _is_full_export and not any(p.get("page") in RAKE_DETENTION_DETAIL_PAGES for p in _pages_list):
        for _pg in RAKE_DETENTION_DETAIL_PAGES:
            _pages_list.append({"page": _pg})
    if _is_full_export and not any(p.get("page") == RAKE_DETENTION_SUMMARY_PAGE_ID for p in _pages_list):
        _pages_list.append({"page": RAKE_DETENTION_SUMMARY_PAGE_ID})
    if _is_full_export and not any(p.get("page") == RAKE_DETENTION_TREND_PAGE_ID for p in _pages_list):
        _pages_list.append({"page": RAKE_DETENTION_TREND_PAGE_ID})
    # "Ready Reckoner" sentinel pages: appended right after Rake Detention,
    # now the true end of the report — same unconditional-insert-if-missing
    # pattern as above. Each group opens with its own blank separator page.
    if _is_full_export and not any(p.get("page") == MINING_SEPARATOR_PAGE_ID for p in _pages_list):
        _pages_list.append({"page": MINING_SEPARATOR_PAGE_ID})
    if _is_full_export and not any(p.get("page") == MINING_PAGE_ID for p in _pages_list):
        _pages_list.append({"page": MINING_PAGE_ID})
    if _is_full_export and not any(p.get("page") == READY_RECKONER_ISP_SEPARATOR_PAGE_ID for p in _pages_list):
        _pages_list.append({"page": READY_RECKONER_ISP_SEPARATOR_PAGE_ID})
    if _is_full_export and not any(p.get("page") in READY_RECKONER_ISP_PAGES for p in _pages_list):
        for _pg in READY_RECKONER_ISP_PAGES:
            _pages_list.append({"page": _pg})
    if _is_full_export and not any(p.get("page") in READY_RECKONER_SSP_PAGES for p in _pages_list):
        for _pg in READY_RECKONER_SSP_PAGES:
            _pages_list.append({"page": _pg})
    # "Annexure-3 : 5 ISPs Major Units Records" sentinel pages: appended
    # right after the Ready Reckoner Annexures, now the true end of the
    # report — same pattern. Only plants with a filled-in registry (see
    # MAJOR_UNIT_ACTIVE_PAGES's own comment).
    if _is_full_export and not any(p.get("page") == MAJOR_UNIT_SEPARATOR_PAGE_ID for p in _pages_list):
        _pages_list.append({"page": MAJOR_UNIT_SEPARATOR_PAGE_ID})
    if _is_full_export and not any(p.get("page") in MAJOR_UNIT_ACTIVE_PAGES for p in _pages_list):
        for _pg in MAJOR_UNIT_ACTIVE_PAGES:
            _pages_list.append({"page": _pg})
    # "Annexure-4 : SAIL (8 Plants) Production Trend" sentinel pages:
    # appended right after Annexure-3, now the true end of the report —
    # same pattern.
    if _is_full_export and not any(p.get("page") == SAIL8_TREND_SEPARATOR_PAGE_ID for p in _pages_list):
        _pages_list.append({"page": SAIL8_TREND_SEPARATOR_PAGE_ID})
    if _is_full_export and not any(p.get("page") == SAIL8_TREND_PAGE_ID for p in _pages_list):
        _pages_list.append({"page": SAIL8_TREND_PAGE_ID})
    if _is_full_export and not any(p.get("page") == SAIL_MINES_10YR_PAGE_ID for p in _pages_list):
        _pages_list.append({"page": SAIL_MINES_10YR_PAGE_ID})
    # Corner badge (group + side) is a pure function of _pages_list's own
    # (already-final) physical order — recomputed fresh rather than trusted
    # from the submitted payload, since PageData doesn't declare this field
    # and Pydantic would silently drop it on the way in.
    assign_dept_badges(_pages_list)
    for p in _pages_list:
        _page_t0 = time.perf_counter()
        pg = p.get("page", 0)
        if pg == 3 or p.get("type") == "summary":
            p["te_table"] = _safe_te_table(request.month)
            p["highlights_gap_px"] = _page3_highlights_gap_px(p.get("highlights"))
        if pg == 1:
            p.update(generate_cover(request.month))
        if pg == 2:
            p["rows"] = _index_rows()
        if pg == 4 or p.get("type") == "page4_table":
            p["rows"] = _pc(request.month, pg, generate_page4_rows, request.month)
            p["type"] = "page4_table"
            p["tentative"] = rop.production_month_status(request.month)["tentative"]
        if pg == 13:
            concast = _pc(request.month, pg, generate_concast_data, request.month)
            p["monthly"] = concast["monthly"]
            p["ytd"]     = concast["ytd"]
        if pg == 14:
            pbp = _pc(request.month, pg, generate_prod_by_process, request.month)
            p["monthly"]      = pbp["monthly"]
            p["monthly_prev"] = pbp["monthly_prev"]
            p["ytd"]          = pbp["ytd"]
            p["ytd_prev"]     = pbp["ytd_prev"]
            p["sankey_svg"]   = pbp["sankey_svg"]
        if pg in (15, 16, 17, 18, 19, 20, 21, 22, 23, 24, TREND_PAGE_ID):
            dt = _dt.datetime.strptime(request.month, "%Y-%m")
            p["month_label"] = dt.strftime("%b'%y")
            p["cply_label"]  = _dt.datetime(dt.year - 1, dt.month, 1).strftime("%b'%y")
        if pg == 15:
            p["type"]     = "catwise_saleable"
            p["sections"] = _pc(request.month, pg, generate_catwise_saleable, request.month, ["BSP"])
        if pg == 16:
            p["type"]     = "catwise_saleable"
            p["sections"] = _pc(request.month, pg, generate_catwise_saleable, request.month, ["DSP", "RSP"])
        if pg == 17:
            p["type"]     = "catwise_saleable"
            p["sections"] = _pc(request.month, pg, generate_catwise_saleable, request.month, ["BSL", "ISP"])
        if pg == 18:
            p["type"]        = "segment_wise"
            p["rows"]        = _pc(request.month, pg, generate_segment_wise, request.month)["rows"]
        _SP = {19: "BSP", 20: "DSP", 21: "RSP", 22: "BSL", 23: "ISP"}
        if pg in _SP:
            ss = _pc(request.month, pg, generate_special_steel_plant, request.month, _SP[pg])
            p.update(ss); p["type"] = "special_steel"
            if pg == 23:
                p["sail_section"] = _pc(request.month, pg, generate_special_steel_sail, request.month)
                p["sail_section"]["month_label"] = p["month_label"]
                p["sail_section"]["cply_label"] = p["cply_label"]
        if pg == 24:
            p.update(_pc(request.month, pg, generate_special_steel_donut, request.month))
            p["type"] = "special_steel_donut"
        if pg == TREND_PAGE_ID:
            p.update(_pc(request.month, pg, generate_special_steel_trend, request.month))
            p["type"] = "special_steel_trend"
        if pg == SS_PHYSICAL_PAGE_ID:
            p.update(_pc(request.month, pg, generate_special_steel_physical, request.month))
            p["type"] = "special_steel_physical"
            p["orientation"] = "landscape"
        if pg == AT_A_GLANCE_PAGE_ID:
            p.update(_pc(request.month, pg, generate_at_a_glance, request.month))
            p["type"] = "at_a_glance"
        if pg == KEY_HIGHLIGHTS_PAGE_ID:
            p.update(_pc(request.month, pg, generate_key_highlights, request.month))
            p["orientation"] = "landscape"
        if pg == STEEL_SALES_PAGE_ID:
            p.update(_pc(request.month, pg, generate_steel_sales_performance, request.month))
            p["type"] = "steel_sales_performance"
        if pg == BEST_EVER_PAGE_ID:
            p.update(_pc(request.month, pg, generate_best_ever_highlights, request.month))
            p["type"] = "best_ever_highlights"
        if pg == BEST_CAL_MONTH_PAGE_ID:
            p.update(_pc(request.month, pg, generate_best_calendar_month, request.month))
            p["type"] = "best_calendar_month"
        if pg == KEY_PARAMS_PAGE_ID:
            p.update(_pc(request.month, pg, generate_key_parameters, request.month))
            p["type"] = "key_parameters"
        if pg == BF_LARGE_ANNEXURE_PAGE_ID:
            p.update(_pc(request.month, pg, generate_bf_large_annexure, request.month))
            p["type"] = "bf_large_annexure"
        if pg == COST_TREND_HM_PAGE_ID:
            p.update(_pc(request.month, pg, generate_cost_trend, request.month, "HM"))
            p["type"] = "cost_trend"
            p["orientation"] = "landscape"
        if pg == COST_TREND_CS_PAGE_ID:
            p.update(_pc(request.month, pg, generate_cost_trend, request.month, "CS"))
            p["type"] = "cost_trend"
            p["orientation"] = "landscape"
        if pg == COST_TREND_SS_PAGE_ID:
            p.update(_pc(request.month, pg, generate_cost_trend, request.month, "SS"))
            p["type"] = "cost_trend"
            p["orientation"] = "landscape"
        if pg == SAIL_MINES_PAGE_ID:
            p.update(_pc(request.month, pg, generate_sail_mines, request.month))
            p["type"] = "sail_mines"
        if pg == MINES_PERF_PAGE_ID:
            p.update(_pc(request.month, pg, generate_mines_performance_page, request.month))
        if pg == RAIL_REPORT_PAGE_ID:
            p.update(_pc(request.month, pg, generate_rail_report, request.month))
            p["type"] = "rail_report"
            p["orientation"] = "landscape"
        if pg in RAIL_LOGISTICS_PAGES:
            p.update(_pc(request.month, pg, generate_rail_logistics, request.month, RAIL_LOGISTICS_PAGES[pg]))
            p["orientation"] = "portrait"
        if pg in RAKE_DETENTION_DETAIL_PAGES:
            p.update(_pc(request.month, pg, generate_rake_detention_detail, request.month, RAKE_DETENTION_DETAIL_PAGES[pg]))
            p["orientation"] = "landscape"
        if pg == RAKE_DETENTION_SUMMARY_PAGE_ID:
            p.update(_pc(request.month, pg, generate_rake_detention_summary, request.month))
        if pg == RAKE_DETENTION_TREND_PAGE_ID:
            p.update(_pc(request.month, pg, generate_rake_detention_trend, request.month))
        if pg == MINING_SEPARATOR_PAGE_ID:
            p.update(generate_ready_reckoner_separator("MINING"))
        if pg == MINING_PAGE_ID:
            p.update(_pc(request.month, pg, generate_mining_leases))
        if pg == READY_RECKONER_ISP_SEPARATOR_PAGE_ID:
            p.update(generate_ready_reckoner_separator("ISP"))
        if pg in READY_RECKONER_ISP_PAGES:
            p.update(generate_ready_reckoner_page(*READY_RECKONER_ISP_PAGES[pg]))
        if pg in READY_RECKONER_SSP_PAGES:
            p.update(generate_ready_reckoner_page(*READY_RECKONER_SSP_PAGES[pg]))
        if pg == MAJOR_UNIT_SEPARATOR_PAGE_ID:
            p.update(generate_major_unit_separator())
        if pg in MAJOR_UNIT_ACTIVE_PAGES:
            p.update(_pc(request.month, pg, generate_major_unit_page, MAJOR_UNIT_ACTIVE_PAGES[pg], request.month))
        if pg == SAIL8_TREND_SEPARATOR_PAGE_ID:
            p.update(generate_sail8_trend_separator())
        if pg == SAIL8_TREND_PAGE_ID:
            p.update(_pc(request.month, pg, generate_sail8_trend_annexure, request.month))
            p["orientation"] = "landscape"
        if pg == SAIL_MINES_10YR_PAGE_ID:
            p.update(_pc(request.month, pg, generate_sail_mines_10yr))
            p["orientation"] = "landscape"
        if pg == MARKET_PRICES_PAGE_ID:
            p.update(_pc(request.month, pg, generate_market_prices, request.month))
            p["orientation"] = "landscape"
        if pg == MACRO_INDICATORS_PAGE_ID:
            p.update(_pc(request.month, pg, generate_macro_indicators, request.month))
            p["orientation"] = "landscape"
        if pg == EPI_PAGE_ID:
            p.update(_pc(request.month, pg, generate_epi, request.month))
            p["orientation"] = "landscape"
        if pg == COAL_RECEIPTS_PAGE_ID:
            p.update(_pc(request.month, pg, generate_coal_consumption, request.month))
        if pg == COAL_RECEIPTS_PAGE_2_ID:
            p.update(_pc(request.month, pg, generate_coal_receipts_sail, request.month))
        if pg == POWER_DATA_PAGE_ID:
            p.update(_pc(request.month, pg, generate_power_data, request.month))
        if pg == 25:
            p.update(_pc(request.month, pg, generate_opening_stock, request.month))
            p["type"] = "opening_stock"
        if pg == 26:
            p.update(_pc(request.month, pg, generate_ipt, request.month))
            p["type"] = "ipt_status"
        if pg in TECHNO_PAGES:
            p.update(_safe_techno(request.month, pg))
            p["type"] = "techno_params"
            p["orientation"] = "landscape" if 31 <= pg <= 35 else "portrait"
            # Pages 28-30 add one column per YTD month (3 in June, up to 12
            # in March) — wide enough late in the FY to overflow the
            # printable page at the static config size. Since Chromium's
            # print-to-PDF then shrinks the *whole document* to fit that
            # one page (Playwright's page.pdf() doesn't set
            # prefer_css_page_size), an overflow here was dragging pages
            # 4-6 (and everything else) down with it. Shrinking this
            # table's own font as month count grows keeps it self-contained.
            if 28 <= pg <= 30 or pg == IRON_MAKING_PAGE_2_ID:
                n_months = len(p.get("month_labels", []))
                # 29.5 has no entry of its own in layout_config.json (a new
                # sentinel page, not part of the static "28-30" group) — it
                # shares page 29's table styling, so borrow that entry's
                # base size directly.
                _base_lookup_pg = 29 if pg == IRON_MAKING_PAGE_2_ID else pg
                base_entry = _static_pages_cfg.get(str(_base_lookup_pg), {})
                base_size = base_entry.get("table", {}).get("td", 9.0)
                font_size = techno_month_table_font_size(n_months, base=base_size)
                # Iron Making (29) and its continuation (29.5) need tighter
                # top/bottom margins than the shared "28-30" group default
                # (4mm/3mm) to fit 8 furnace-wise parameter sections across
                # exactly 2 physical pages — applied unconditionally (not
                # just when the month-count font-shrink above triggers),
                # since 29.5 has no static layout_config.json entry of its
                # own at all (a new sentinel page, not part of that JSON
                # group) and would otherwise silently fall back to
                # main.html's generic 15mm default, overflowing far worse
                # than page 29 ever did.
                if font_size < base_size or pg in (29, IRON_MAKING_PAGE_2_ID):
                    entry = copy.deepcopy(base_entry)
                    if pg in (29, IRON_MAKING_PAGE_2_ID):
                        # Page 29 itself (not its "(contd.)" page 29.5) gets a
                        # touch less top margin still — per direct instruction,
                        # its last row was slightly spilling into the footer
                        # band at 1mm. 29.5 keeps 1mm (untouched, no reported
                        # issue there).
                        entry["marginTop"] = 0 if pg == 29 else 1
                        entry["marginBottom"] = 1.5
                        entry["marginLR"] = entry.get("marginLR", 4)
                        # 8 furnace-wise sections need a smaller base than the
                        # shared "28-30" group's 9pt to fit 2 pages — but
                        # never *larger* than what the month-count shrink
                        # below would already require late in the FY.
                        # Row COUNT (~70-75, one row per reporting furnace)
                        # barely changes with month count, but this font size
                        # otherwise would (9pt down to 6.75pt) — so an early-
                        # FY month (June: few YTD columns, no shrink pressure
                        # at all) was landing at a *larger* font than a
                        # late-FY month despite carrying just as many rows,
                        # leaving it the tightest-fitting case of the year
                        # instead of the roomiest. Capped at 8.0pt (bumped
                        # from 7.8pt) with the matching tdPaddingV/lineHeight
                        # bump below - verified empirically (real 72-row/page
                        # render) to still leave ~10mm of headroom under the
                        # printable content budget rather than sitting right
                        # at the boundary.
                        font_size = min(font_size, 8.0)
                        # Default fitToPage padding/line-height (0.5px/1.0,
                        # see main.html) is the floor every other fitToPage
                        # page falls back to - these two get a hair more
                        # since the font bump above freed up matching
                        # vertical room (same empirical check as font_size).
                        entry["tdPaddingV"] = 0.6
                        entry["lineHeight"] = 1.02
                    if font_size < base_size:
                        tbl = entry.setdefault("table", {})
                        tbl["th"] = tbl["thead"] = font_size
                        tbl["td"] = tbl["tbody"] = font_size
                    dynamic_page_layouts[str(pg)] = entry
            # Pages 27, 28, 30 (MAJOR / Coke & Sinter / SMS Shop — NOT 29/29.5,
            # already tuned above to fit their tighter 2-page budget right at
            # the smallest padding) currently get their cell padding/line-
            # height slammed to a flat 0.5px/1.0 by main.html's fitToPage CSS
            # (see "fitToPage" below) any time a page carries that flag —
            # regardless of how much the font above actually shrank for
            # width. Most months (few YTD columns; or page 27, whose 8pt is
            # fixed and never shrinks) have plenty of vertical headroom this
            # left unused, making rows look needlessly cramped even though
            # the page is far from full. Scale padding/line-height with the
            # actual rendered font size instead: still the tight 0.5px/1.0
            # right at the ~6.5pt shrink floor (March's 12 columns), but
            # visibly roomier at a full-size font (June's 3 columns, or
            # page 27's fixed 8pt, which never needed shrinking at all).
            if pg in (27, 28, 30):
                _pg_entry = dynamic_page_layouts.get(str(pg))
                _eff_font = (
                    (_pg_entry or {}).get("table", {}).get("td")
                    or _static_pages_cfg.get(str(pg), {}).get("table", {}).get("td", 9.0)
                )
                _shrink_frac = max(0.0, min(1.0, (_eff_font - 6.5) / 2.5))
                # Page 27's font is fixed at 8pt regardless of month count
                # (no dynamic shrink of its own — nothing above ever touches
                # pg==27), so at the worst-case 12-month March it's already
                # at its narrowest without any of the width relief 28/30 get
                # by shrinking further still - a smaller real vertical-slack
                # budget than 28/30 have at that same nominal font size.
                # Cap its padding/line-height boost accordingly (empirically
                # verified against a real March render - the larger 28/30
                # ceiling overflowed page 27 onto a 2nd physical page).
                # Page 30 (SMS Shop) gets its own smaller cap too - the 1.5
                # ceiling let its Caster Yield section spill 6 rows onto an
                # otherwise-blank 2nd page for July 2026 (verified against a
                # real render). Page 28's ceiling nudged 1.5->1.6 / 0.15->0.16
                # per direct instruction, 2026-09-24 (roomy months were
                # leaving visible unused space at the bottom) - bisected
                # against real renders of 2026-06 (n_months=3: highest font +
                # fullest ceiling multiplier, so the largest row height this
                # page ever produces, and in fact the binding constraint, not
                # March): 1.7 already spilled June onto a 2nd physical page,
                # 1.6 did not (07/08/03 all stayed 1 page too at 1.6). This
                # page turned out to have far less real headroom than 27/30's
                # own numbers might suggest - the gain is modest by design,
                # not an oversight.
                if pg == 27:
                    _pad_ceiling, _lh_ceiling = 0.15, 0.005
                elif pg == 30:
                    _pad_ceiling, _lh_ceiling = 0.5, 0.05
                elif pg == 28:
                    _pad_ceiling, _lh_ceiling = 1.6, 0.16
                else:
                    _pad_ceiling, _lh_ceiling = 1.5, 0.15
                entry = _pg_entry if _pg_entry is not None else copy.deepcopy(_static_pages_cfg.get(str(pg), {}))
                entry["tdPaddingV"] = round(0.5 + _shrink_frac * _pad_ceiling, 2)
                entry["lineHeight"] = round(1.0 + _shrink_frac * _lh_ceiling, 3)
                if pg == 27:
                    entry["marginTop"] = 0.5
                    entry["marginBottom"] = 0.25
                    # Page 27's static layout_config.json entry carries its
                    # own "fontFamily": "Arial Narrow" (predates this
                    # session) — main.html's fontFamily CSS rule is
                    # !important, so it would keep overriding
                    # techno_params.html's Roboto default for this page
                    # even though that default is now conditioned on
                    # _fixed_layout specifically to leave page 27 alone.
                    # Since this page's font is meant to stay exactly what
                    # it was ("same font and font size as earlier"), drop
                    # the override here so Roboto actually renders.
                    entry.pop("fontFamily", None)
                dynamic_page_layouts[str(pg)] = entry
        if pg in STEEL_SECTOR_PAGES:
            p.update(_pc(request.month, pg, generate_steel_sector_performance, request.month, STEEL_SECTOR_PAGES[pg]))
        if pg in CR_PAGES:
            p.update(_pc(request.month, pg, generate_capital_repair, CR_PAGES[pg], fy_from_month(request.month), request.month))
            p["type"] = "capital_repair"
            p["orientation"] = "portrait"
        _page_times.append((pg, p.get("type"), time.perf_counter() - _page_t0))
        enriched.append(p)
    # Layout/typography come from backend layout_config.json, plus the
    # dynamic techno month-table font sizes computed just above; frontend
    # overrides are otherwise ignored.
    _enrich_total = time.perf_counter() - _enrich_t0
    print(f"[pdf-timing] page data enrichment: {_enrich_total:.1f}s for {len(_page_times)} pages")
    for pg, ptype, secs in sorted(_page_times, key=lambda t: -t[2])[:10]:
        if secs < 0.05:
            break
        print(f"[pdf-timing]   {secs:6.2f}s  page {pg} ({ptype})")
    return _subscript_co2(enriched), dynamic_page_layouts


@app.post("/api/generate-pdf")
async def generate_pdf(request: PDFRequest):
    """Synchronous, single-request PDF export. Kept for any non-browser
    caller that wants one blocking round-trip; the report page itself uses
    the async job flow below instead — a full report now regularly takes
    20+ minutes, far past any HTTP client/proxy's reasonable timeout, and a
    synchronous request has no way to hand back a partial result if the
    caller gives up and disconnects first."""
    _t0 = time.perf_counter()
    enriched, dynamic_page_layouts = _enrich_pdf_pages(request)
    response = await build_pdf_response(request, pages_override=enriched, page_layouts=dynamic_page_layouts or None, font_config=None)
    print(f"[pdf-timing] /api/generate-pdf: TOTAL request time {time.perf_counter() - _t0:.1f}s")
    return response


# Job store for async PDF generation, persisted to disk under
# backend/temp/pdf_jobs/ as {job_id}.json (status/created/filename/error) plus
# {job_id}.pdf once done. A plain in-memory dict used to hold this, but the
# dev backend runs under `uvicorn --reload`, which kills and respawns the
# worker process on any .py save anywhere under backend/ — a full report
# takes 20+ minutes to render, so a reload landing mid-render or mid-poll was
# routinely wiping the in-memory store out from under an in-flight job,
# surfacing as a bare "HTTP 404" on the next status/result poll. Writing
# state to disk means a job that finished before a reload is still fetchable
# afterwards. _pdf_job_tasks below is a separate in-memory-only dict (task
# references can't survive a process restart anyway, so there's no reload
# hazard in keeping it in memory).
_PDF_JOBS_DIR = os.path.join(os.path.dirname(__file__), "temp", "pdf_jobs")
_pdf_job_tasks: dict = {}  # job_id -> asyncio.Task, keeps tasks started by *this* process from being GC'd mid-run
_PDF_JOB_TTL_SECONDS = 2 * 60 * 60  # purge finished jobs after 2 hours


def _pdf_job_meta_path(job_id: str) -> str:
    return os.path.join(_PDF_JOBS_DIR, f"{job_id}.json")


def _pdf_job_pdf_path(job_id: str) -> str:
    return os.path.join(_PDF_JOBS_DIR, f"{job_id}.pdf")


def _write_pdf_job_meta(job_id: str, meta: dict):
    os.makedirs(_PDF_JOBS_DIR, exist_ok=True)
    path = _pdf_job_meta_path(job_id)
    tmp_path = path + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(meta, f)
    os.replace(tmp_path, path)  # atomic, so a concurrent status poll never sees a half-written file


def _read_pdf_job_meta(job_id: str):
    try:
        with open(_pdf_job_meta_path(job_id), "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def _read_pdf_job_meta_checked(job_id: str):
    """Like _read_pdf_job_meta, but catches jobs orphaned by a mid-render
    process restart: a job still "pending" whose task isn't in this
    process's _pdf_job_tasks wasn't started by this process, so nothing is
    ever going to finish it. Flip it to a clear error instead of leaving the
    caller to poll a job that will never change."""
    meta = _read_pdf_job_meta(job_id)
    if meta and meta.get("status") == "pending" and job_id not in _pdf_job_tasks:
        meta["status"] = "error"
        meta["error"] = "Server restarted while generating this PDF - please try again."
        _write_pdf_job_meta(job_id, meta)
    return meta


def _purge_old_pdf_jobs():
    if not os.path.isdir(_PDF_JOBS_DIR):
        return
    cutoff = time.time() - _PDF_JOB_TTL_SECONDS
    job_ids = {fname[:-len(".json")] for fname in os.listdir(_PDF_JOBS_DIR) if fname.endswith(".json")}
    for job_id in job_ids:
        meta = _read_pdf_job_meta(job_id)
        if not meta or meta.get("created", 0) < cutoff:
            for path in (_pdf_job_meta_path(job_id), _pdf_job_pdf_path(job_id)):
                try:
                    os.remove(path)
                except OSError:
                    pass
    # Sweep orphans by file mtime instead: a .pdf whose .json was already
    # removed, or a leftover .tmp from a write interrupted mid os.replace.
    for fname in os.listdir(_PDF_JOBS_DIR):
        job_id = fname.rsplit(".", 1)[0]
        if job_id in job_ids:
            continue
        fpath = os.path.join(_PDF_JOBS_DIR, fname)
        try:
            if os.path.getmtime(fpath) < cutoff:
                os.remove(fpath)
        except OSError:
            pass


async def _run_pdf_job(job_id: str, request: PDFRequest, enriched: list, dynamic_page_layouts: dict):
    meta = _read_pdf_job_meta(job_id) or {"created": time.time()}
    _job_t0 = time.perf_counter()
    try:
        pdf_bytes, filename = await generate_pdf_bytes(
            request, pages_override=enriched, page_layouts=dynamic_page_layouts or None, font_config=None,
        )
        _render_secs = time.perf_counter() - _job_t0
        pdf_path = _pdf_job_pdf_path(job_id)
        tmp_pdf_path = pdf_path + ".tmp"
        with open(tmp_pdf_path, "wb") as f:
            f.write(pdf_bytes)
        os.replace(tmp_pdf_path, pdf_path)
        meta.update({"status": "done", "filename": filename})
        _write_pdf_job_meta(job_id, meta)
        # Grand total for this job: enrichment (timed/printed separately by
        # _enrich_pdf_pages, before this task even started) + the render
        # phase timed here (itself broken down by pdf.py's own
        # [pdf-timing] prints from inside generate_pdf_bytes). Printed last
        # so it's the summary line a terminal scrollback search lands on.
        print(f"[pdf-timing] job {job_id}: DONE — render phase {_render_secs:.1f}s "
              f"(see per-page/per-phase breakdown above for what dominated it)")
    except Exception as e:
        detail = e.detail if isinstance(e, HTTPException) else str(e)
        meta.update({"status": "error", "error": detail})
        _write_pdf_job_meta(job_id, meta)
        print(f"[pdf-timing] job {job_id}: FAILED after {time.perf_counter() - _job_t0:.1f}s — {detail[:200]}")
    finally:
        _pdf_job_tasks.pop(job_id, None)


@app.post("/api/generate-pdf/start")
async def generate_pdf_start(request: PDFRequest):
    """Kicks off PDF generation in the background and returns immediately
    with a job_id — see /api/generate-pdf/status/{job_id} and
    /api/generate-pdf/result/{job_id}. Decouples render time (20+ minutes
    for a full report) from any HTTP request timeout."""
    _purge_old_pdf_jobs()
    enriched, dynamic_page_layouts = _enrich_pdf_pages(request)  # prints its own [pdf-timing] breakdown
    job_id = uuid.uuid4().hex
    _write_pdf_job_meta(job_id, {"status": "pending", "created": time.time()})
    print(f"[pdf-timing] job {job_id}: queued, {len(enriched)} pages, render starting")
    task = asyncio.create_task(_run_pdf_job(job_id, request, enriched, dynamic_page_layouts))
    _pdf_job_tasks[job_id] = task
    return {"job_id": job_id}


@app.get("/api/generate-pdf/status/{job_id}")
async def generate_pdf_status(job_id: str):
    meta = _read_pdf_job_meta_checked(job_id)
    if not meta:
        raise HTTPException(status_code=404, detail="Unknown or expired job_id")
    if meta["status"] == "error":
        return {"status": "error", "error": meta.get("error", "PDF generation failed")}
    return {"status": meta["status"]}


@app.get("/api/generate-pdf/result/{job_id}")
async def generate_pdf_result(job_id: str):
    meta = _read_pdf_job_meta_checked(job_id)
    if not meta:
        raise HTTPException(status_code=404, detail="Unknown or expired job_id")
    if meta["status"] == "error":
        raise HTTPException(status_code=500, detail=meta.get("error", "PDF generation failed"))
    if meta["status"] != "done":
        raise HTTPException(status_code=409, detail="PDF is still being generated")
    try:
        with open(_pdf_job_pdf_path(job_id), "rb") as f:
            pdf_bytes = f.read()
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="PDF file missing or expired")
    # Plain Response, not StreamingResponse(io.BytesIO(...)) — see
    # build_pdf_response's matching comment in pdf.py for why that combo is
    # a serious perf trap for binary content (line-iterates on b'\n').
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename={meta['filename']}",
            "X-Content-Type-Options": "nosniff",
        },
    )


# ---------------------------------------------------------------------------
# Special Steel manual entry
# ---------------------------------------------------------------------------

@app.get("/api/special-steel-manual")
def get_special_steel_manual(plant: str = Query(...), month: str = Query(...)):
    """Return all special_steel_orders rows for a plant+month for manual editing."""
    conn = dbengine.connect()
    cur = conn.cursor()
    try:
        rows = [
            {"product": r[0], "quality_grade": r[1], "section": r[2],
             "sort_order": r[3], "order_qty": r[4], "actual_despatch": r[5]}
            for r in rss.manual_rows(cur, month, plant)
        ]
    finally:
        conn.close()
    return {"rows": rows, "plant": plant, "month": month}


@app.get("/api/special-steel-ssps-basis")
def get_special_steel_ssps_basis(month: str = Query(...)):
    """SSPs's actual despatch isn't manually entered — it's computed from
    Salem Steel Plant's own production_table despatch figures (see
    _ssps_special_steel). Returns the raw Saleable Steel Despatch / Carbon
    Steel Despatch inputs alongside the computed result so the manual-entry
    screen can show how the SSPs figure was derived, for a single month."""
    conn = dbengine.connect()
    cur = conn.cursor()
    try:
        saleable_000t, carbon_000t = rp.ssp_despatch_basis(cur, month)

        computed_actual = _ssps_special_steel(cur, [month])
    finally:
        conn.close()
    return {
        "month": month,
        "ssp_saleable_steel_000t": saleable_000t,
        "ssp_carbon_steel_000t": carbon_000t,
        "computed_actual_despatch_t": computed_actual,
    }


@app.post("/api/special-steel-manual/save")
def save_special_steel_manual(request: SpecialSteelSaveRequest):
    """Replace all special steel rows for a plant+month with the supplied data."""
    rss.clear_special_steel_orders(request.month, request.plant)
    for i, r in enumerate(request.rows):
        rss.save_special_steel_entry(
            request.month, request.plant,
            r.product, r.quality_grade,
            i,
            r.order_qty, r.actual_despatch,
            section=r.section,
        )
    return {"status": "success", "saved": len(request.rows)}


# Rows the Special Steel SAIL table (page 24) actually shows ABP columns for
# — the 5 integrated plants + the 'SSPs' aggregate row, matching
# special_steel_orders.plant_name values.
SPECIAL_STEEL_ABP_PLANTS = ["BSP", "DSP", "RSP", "BSL", "ISP", "SSPs"]


@app.get("/api/special-steel-abp")
def get_special_steel_abp(financial_year: str = Query(...)):
    """Return existing Special Steel ABP entries for all 12 months of a FY,
    for pre-filling the ABP Entry grid: {plant_name: {report_month: abp_qty}}."""
    fy_start_year = int(financial_year.split("-")[0])
    months = month_utils.get_fy_months(f"{fy_start_year}-04")
    conn = dbengine.connect()
    cur = conn.cursor()
    try:
        abp_rows = rss.abp_rows(cur, months)
        by_plant = {p: {} for p in SPECIAL_STEEL_ABP_PLANTS}
        for plant_name, report_month, abp_qty in abp_rows:
            by_plant.setdefault(plant_name, {})[report_month] = abp_qty
    finally:
        conn.close()
    return {"financial_year": financial_year, "months": months, "entries": by_plant}


@app.post("/api/special-steel-abp")
def save_special_steel_abp(request: SpecialSteelAbpSaveRequest):
    """Upsert a batch of Special Steel ABP entries (plant x month) for a FY."""
    conn = dbengine.connect()
    cur = conn.cursor()
    try:
        saved = 0
        for e in request.entries:
            rss.upsert_abp(cur, e.report_month, e.plant_name, e.abp_qty)
            saved += 1
        conn.commit()
    finally:
        conn.close()
    return {"status": "success", "saved": saved}


# Cost Trend (Report_format/COST TREND.xlsx, sheets HM/CS/SS) — see
# page_cost_trend.py's module docstring for the full data model. cost_type/
# plant come from db.COST_TREND_COST_TYPES/COST_TREND_PLANTS. HM/CS/SS get
# their own report pages (3.61-3.63); COKE/SINTER exist only to feed the
# Inter Plant Performance Comparison page's BF Coke / Sinter rows
# (page_key_parameters.py) and have no page_cost_trend.py output.
COST_TREND_PRODUCTS = ["HM", "CS", "SS", "COKE", "SINTER"]


@app.get("/api/cost-trend/annual")
def get_cost_trend_annual_api(product: str = Query(...), fy: str = Query(...)):
    """Existing annual Cost Trend entries for one product/FY, for pre-filling
    the Annual tab of the Cost Trend Entry form: {cost_type: {plant: value}}."""
    data = rct.get_cost_trend_annual(product, [fy])
    return {"product": product, "fy": fy, "entries": data.get(fy, {})}


@app.post("/api/cost-trend/annual")
def save_cost_trend_annual_api(request: CostTrendAnnualSaveRequest):
    """Upsert a batch of Cost Trend annual entries (cost_type x plant) for
    one product/FY."""
    entries = [{"cost_type": e.cost_type, "plant": e.plant, "value": e.value} for e in request.entries]
    saved = rct.save_cost_trend_annual(request.fy, request.product, entries)
    return {"status": "success", "saved": saved}


@app.get("/api/cost-trend/monthly")
def get_cost_trend_monthly_api(product: str = Query(...), report_month: str = Query(...)):
    """Existing monthly Cost Trend entries for one product/report_month, for
    pre-filling the Monthly tab of the Cost Trend Entry form:
    {cost_type: {plant: {"month": v, "till_month": v}}}."""
    data = rct.get_cost_trend_monthly(product, [report_month])
    return {"product": product, "report_month": report_month, "entries": data.get(report_month, {})}


@app.post("/api/cost-trend/monthly")
def save_cost_trend_monthly_api(request: CostTrendMonthlySaveRequest):
    """Upsert a batch of Cost Trend monthly entries (cost_type x plant,
    month + till_month) for one product/report_month."""
    entries = [{"cost_type": e.cost_type, "plant": e.plant,
                "month_value": e.month_value, "till_month_value": e.till_month_value} for e in request.entries]
    saved = rct.save_cost_trend_monthly(request.report_month, request.product, entries)
    return {"status": "success", "saved": saved}


# SAIL Mines Production & Despatch (page_sail_mines.py's module docstring
# has the full section registry / computation). section/item come from
# page_sail_mines.SAIL_MINES_SECTIONS; "plan" is only meaningful (and only
# shown by the entry form) for 'production'-kind sections.
@app.get("/api/sail-mines/monthly")
def get_sail_mines_monthly_api(report_month: str = Query(...)):
    """Existing SAIL Mines entries for one report_month, for pre-filling
    the SAIL Mines Entry form: {section: {item: {"actual": v, "plan": v}}}."""
    data = rmn.get_sail_mines_monthly([report_month])
    return {"report_month": report_month, "entries": data.get(report_month, {})}


@app.post("/api/sail-mines/monthly")
def save_sail_mines_monthly_api(request: SailMinesSaveRequest):
    """Upsert a batch of SAIL Mines entries (section x item, actual + plan)
    for one report_month."""
    entries = [{"section": e.section, "item": e.item, "actual": e.actual, "plan": e.plan} for e in request.entries]
    saved = rmn.save_sail_mines_monthly(request.report_month, entries)
    return {"status": "success", "saved": saved}


# Iron Ore Mines Production & Despatch — mine-level detail (11 mines under
# JGoM/OGoM/CGoM). See db.py's mines_production_monthly/mines_despatch_monthly
# and get_mines_masters for the schema/registry (DB-backed masters, not a
# Python registry, so mines/materials/end-uses can change without a deploy).
@app.get("/api/mines-master")
def get_mines_master_api():
    """Groups/mines/materials/end-uses/transport-modes for the Mines
    Production & Despatch entry form and reports."""
    return rmn.get_mines_masters()


@app.get("/api/mines-production-despatch/monthly")
def get_mines_production_despatch_monthly_api(report_month: str = Query(...), mine_code: str = Query(...)):
    """Existing production, despatch, and booked-quantity (Sales) entries
    for one mine/report_month, for pre-filling the entry form."""
    data = rmn.get_mines_production_despatch_monthly(report_month, mine_code)
    return {"report_month": report_month, "mine_code": mine_code, **data}


@app.post("/api/mines-production-despatch/monthly")
def save_mines_production_despatch_monthly_api(request: MinesProductionDespatchSaveRequest):
    """Upsert a batch of production, despatch Actual (material x mode x
    end-use), despatch Plan (material x end-use — no mode split), booked
    quantity Actual (material x mode, Sales-only), and booked quantity Plan
    (material only) entries for one mine/report_month."""
    production_entries = [{"material_code": e.material_code, "actual": e.actual, "plan": e.plan} for e in request.production]
    despatch_entries = [
        {
            "material_code": e.material_code, "transport_mode": e.transport_mode,
            "end_use_code": e.end_use_code, "actual": e.actual,
        }
        for e in request.despatch
    ]
    despatch_plan_entries = [
        {"material_code": e.material_code, "end_use_code": e.end_use_code, "plan": e.plan}
        for e in request.despatch_plan
    ]
    booked_qty_entries = [
        {"material_code": e.material_code, "transport_mode": e.transport_mode, "actual": e.actual}
        for e in request.booked_qty
    ]
    booked_qty_plan_entries = [
        {"material_code": e.material_code, "plan": e.plan} for e in request.booked_qty_plan
    ]
    saved = rmn.save_mines_production_despatch_monthly(
        request.report_month, request.mine_code, production_entries, despatch_entries, despatch_plan_entries,
        booked_qty_entries, booked_qty_plan_entries,
    )
    return {"status": "success", "saved": saved}


@app.get("/api/iron-ore-mines/series")
def get_iron_ore_mines_series_api(fy_start: int = Query(...)):
    """Month-wise mine-level Iron Ore production & despatch for one financial
    year (Apr..Mar) — feeds /reports/iron-ore-mines. Flat rows; the frontend
    aggregates by scope (SAIL / group / mine), material and mode."""
    months = [f"{fy_start}-{m:02d}" for m in range(4, 13)] + \
             [f"{fy_start + 1}-{m:02d}" for m in range(1, 4)]
    data = rmn.get_iron_ore_mines_series(months)
    return {
        "fy_start": fy_start,
        "fy_label": f"{fy_start}-{str(fy_start + 1)[2:]}",
        "months": months,
        "masters": rmn.get_mines_masters(),
        **data,
    }


# ---------------------------------------------------------------------------
# Excel ingestion
# ---------------------------------------------------------------------------

@app.post("/api/upload-excel")
async def upload_excel(
    file: UploadFile = File(...),
    plant_name: str = Form(...),
    month: str = Form(...),
):
    import shutil
    import tempfile
    import sys

    temp_dir = os.path.join(os.path.dirname(__file__), "temp")
    os.makedirs(temp_dir, exist_ok=True)
    suffix = os.path.splitext(file.filename)[1]
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=temp_dir) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name

        if plant_name not in ("RSP", "ISP", "BSP", "BSL", "DSP"):
            raise ValueError(
                f"Excel extraction is currently only supported for RSP, ISP, BSP, BSL, and DSP, not {plant_name}."
            )

        original_filename = file.filename or "unknown"
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "excel_extractors")))

        if plant_name == "RSP":
            import excel_extractor_rsp
            success = excel_extractor_rsp.extract_and_save_excel(tmp_path, month, source_file_name=original_filename)
            msg = "RSP data extracted successfully. File type auto-detected from sheet names."
        elif plant_name == "ISP":
            import excel_extractor_isp
            success = excel_extractor_isp.extract_and_save_excel(tmp_path, month, source_file_name=original_filename)
            msg = "ISP data extracted. Morning Report: month auto-detected from K5. Final Monthly: month from selector."
        elif plant_name == "BSP":
            import excel_extractor_bsp
            success = excel_extractor_bsp.extract_and_save_excel(tmp_path, month, source_file_name=original_filename)
            msg = "BSP production actuals extracted. Report month auto-detected from cell N1 in sheet S1."
        elif plant_name == "BSL":
            import excel_extractor_bsl
            success = excel_extractor_bsl.extract_and_save_excel(tmp_path, month, source_file_name=original_filename)
            msg = "BSL production actuals extracted. Report month auto-detected from cell O1 in sheet DPR."
        else:
            import excel_extractor_dsp
            success = excel_extractor_dsp.extract_and_save_excel(tmp_path, month, source_file_name=original_filename)
            msg = "DSP production actuals extracted. Report month auto-detected from date in MCR-I report header."

        if not success:
            raise Exception(f"{plant_name} Excel extractor returned failure state.")

        return {"status": "success", "message": msg}

    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to process file: {str(e)}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except Exception as unlink_err:
                print(f"Failed to delete temp file {tmp_path}: {unlink_err}")


@app.post("/api/upload-excel-plan")
async def upload_excel_plan(
    file: UploadFile = File(...),
    plant_name: str = Form(...),
    financial_year: str = Form(...),
):
    import shutil
    import tempfile
    import sys

    temp_dir = os.path.join(os.path.dirname(__file__), "temp")
    os.makedirs(temp_dir, exist_ok=True)
    suffix = os.path.splitext(file.filename)[1]
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=temp_dir) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name

        if plant_name not in ("RSP", "ISP", "BSP", "DSP", "BSL", "ASP_SSP_VISL"):
            raise ValueError(
                f"Plan Excel extraction is currently only supported for RSP, ISP, BSP, DSP, BSL and ASP_SSP_VISL, not {plant_name}."
            )

        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "excel_extractors")))

        if plant_name == "RSP":
            import excel_extractor_rsp_plan
            success = excel_extractor_rsp_plan.extract_and_save_excel_plan(tmp_path, financial_year)
        elif plant_name == "ISP":
            import excel_extractor_isp_plan
            success = excel_extractor_isp_plan.extract_and_save_excel_plan(tmp_path, financial_year)
        elif plant_name == "BSP":
            import excel_extractor_bsp_plan
            success = excel_extractor_bsp_plan.extract_and_save_excel_plan(tmp_path, financial_year)
        elif plant_name == "BSL":
            import excel_extractor_bsl_plan
            success = excel_extractor_bsl_plan.extract_and_save_excel_plan(tmp_path, financial_year)
        elif plant_name == "ASP_SSP_VISL":
            import excel_extractor_asp_ssp_visl_plan
            success = excel_extractor_asp_ssp_visl_plan.extract_and_save_excel_plan(tmp_path, financial_year)
        else:
            import excel_extractor_dsp_plan
            success = excel_extractor_dsp_plan.extract_and_save_excel_plan(tmp_path, financial_year)

        if not success:
            raise Exception(f"{plant_name} Plan Excel extractor returned failure state.")

        return {
            "status": "success",
            "message": f"Successfully extracted planned target metrics for {plant_name} for Financial Year {financial_year}.",
        }
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to process file: {str(e)}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except Exception as unlink_err:
                print(f"Failed to delete temp file {tmp_path}: {unlink_err}")


# ---------------------------------------------------------------------------
# ABP Plan: preview (no DB write) + confirm (insert into production_plan_table)
# ---------------------------------------------------------------------------

_PLAN_PREVIEW_PLANTS = ("RSP", "ISP", "BSP", "DSP", "BSL", "ASP_SSP_VISL", "ASP")
_PLAN_EXCEL_PLANTS   = ("RSP", "ISP", "BSP", "DSP", "BSL", "ASP_SSP_VISL")
_PLAN_UNIT_OVERRIDE  = {"Oven Pushing(nos/d)": "nos/d"}   # all other items → '000T

def _plan_preview_rows(plant_name: str, mod, file_path: str, financial_year: str):
    """Run a plan extractor as a dry run and return the rows it wrote
    (see repo.production.plan_preview_rows: nothing reaches the real table)."""
    def _run():
        if not mod.extract_and_save_excel_plan(file_path, financial_year):
            raise Exception(f"{plant_name} plan extractor returned failure.")
    return rp.plan_preview_rows(_run)


@app.post("/api/preview-plan")
async def preview_plan(
    file: UploadFile = File(...),
    plant_name: str = Form(...),
    financial_year: str = Form(...),
):
    """Extract ABP plan rows without writing to the real DB.
    Returns plan_rows ready for display; caller confirms via /api/confirm-plan."""
    import shutil, tempfile, sys, asyncio, concurrent.futures, contextvars

    if plant_name not in _PLAN_PREVIEW_PLANTS:
        raise HTTPException(status_code=400,
                            detail=f"Plan preview not supported for plant '{plant_name}'.")

    temp_dir = os.path.join(os.path.dirname(__file__), "temp")
    os.makedirs(temp_dir, exist_ok=True)
    suffix = os.path.splitext(file.filename or "")[1] or (".pdf" if plant_name == "ASP" else ".xlsx")
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=temp_dir) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name

        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "excel_extractors")))
        loop = asyncio.get_running_loop()

        if plant_name == "ASP":
            # ASP ABP Plan is a PDF — use existing PDF preview extractor
            import excel_extractor_asp_ssp_visl_plan as _asp_mod
            fy_start = int(financial_year.split("-")[0])
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                result = await loop.run_in_executor(
                    pool, lambda: _asp_mod.extract_preview_pdf(tmp_path, f"{fy_start}-04"))
            return result

        # Excel plants — dry-run the extractor and read back what it wrote
        if plant_name == "RSP":
            import excel_extractor_rsp_plan as _mod
        elif plant_name == "ISP":
            import excel_extractor_isp_plan as _mod
        elif plant_name == "BSP":
            import excel_extractor_bsp_plan as _mod
        elif plant_name == "BSL":
            import excel_extractor_bsl_plan as _mod
        elif plant_name == "ASP_SSP_VISL":
            import excel_extractor_asp_ssp_visl_plan as _mod
        else:
            import excel_extractor_dsp_plan as _mod

        # Run in a copied context so the rollback_tx routing stays confined
        # to this call, even on a reused worker thread.
        ctx = contextvars.copy_context()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            rows = await loop.run_in_executor(
                pool, lambda: ctx.run(_plan_preview_rows, plant_name, _mod,
                                      tmp_path, financial_year))

        plan_rows = [
            {
                "item_name": r[1],
                "month":     r[2],
                "value":     r[3],
                "unit":      _PLAN_UNIT_OVERRIDE.get(r[1], "'000T"),
                "plant":     r[0],
                "status":    "ok" if r[3] is not None else "skip",
            }
            for r in rows
        ]
        ok_count = sum(1 for r in plan_rows if r["status"] == "ok")
        if ok_count == 0:
            raise ValueError(f"No data extracted from {plant_name} plan file.")

        return {
            "plant":          plant_name,
            "financial_year": financial_year,
            "plan_rows":      plan_rows,
            "source_type":    f"{plant_name} ABP Plan Excel",
            "sheets":         "",
            "workbook_sheets": [],
        }

    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        import traceback; traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except Exception:
                pass


@app.post("/api/confirm-plan")
async def confirm_plan(payload: dict):
    """Insert confirmed ABP plan rows into production_plan_table."""
    plan_rows = payload.get("plan_rows", [])
    if not plan_rows:
        raise HTTPException(status_code=400, detail="No plan rows provided.")
    try:
        conn = dbengine.connect()
        cur = conn.cursor()
        saved = 0
        for r in plan_rows:
            if r.get("status") != "ok" or r.get("value") is None:
                continue
            rp.upsert_row(cur, "abp", r["month"], r.get("plant", ""),
                          normalize_item_name(r["item_name"], r.get("plant", "")), r["value"])
            saved += 1
        conn.commit()
        conn.close()
        return {
            "status":  "success",
            "saved":   saved,
            "message": f"Inserted {saved} plan rows into production_plan_table.",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# Unified RSP extraction (preview → confirm → insert into respective tables)
# ---------------------------------------------------------------------------

@app.post("/api/extract-preview")
async def extract_preview_endpoint(
    file: UploadFile = File(...),
    plant_name: str = Form(...),
    month: str = Form(...),
    extract_block: str = Form("all"),
    all_months: str = Form(default="false"),
):
    """Extract production + techno data from an RSP report for review.
    Returns previews only — nothing is written to the DB."""
    import shutil
    import tempfile
    import sys

    if plant_name not in ("RSP", "DSP", "ISP", "BSP", "ASP", "SSP", "VISL", "BSL", "ASP-Plan"):
        raise HTTPException(status_code=400,
                            detail=f"Preview extraction not supported for {plant_name}.")

    temp_dir = os.path.join(os.path.dirname(__file__), "temp")
    os.makedirs(temp_dir, exist_ok=True)
    suffix = os.path.splitext(file.filename)[1]
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=temp_dir) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name

        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "excel_extractors")))

        import asyncio, concurrent.futures
        loop = asyncio.get_running_loop()
        all_months_bool = all_months.lower() == "true"

        if plant_name == "DSP":
            import excel_extractor_dsp
            aliases = rmisc.get_pdf_item_aliases("DSP")
            pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
            try:
                # Try with all_months parameter first, fall back if not supported
                try:
                    result = await asyncio.wait_for(
                        loop.run_in_executor(
                            pool,
                            lambda: excel_extractor_dsp.extract_preview(
                                tmp_path, month, aliases=aliases, block=extract_block, all_months=all_months_bool)
                        ),
                        timeout=300.0,
                    )
                except TypeError as e:
                    if "all_months" in str(e):
                        # Fall back to calling without all_months parameter
                        result = await asyncio.wait_for(
                            loop.run_in_executor(
                                pool,
                                lambda: excel_extractor_dsp.extract_preview(
                                    tmp_path, month, aliases=aliases, block=extract_block)
                            ),
                            timeout=300.0,
                        )
                    else:
                        raise
            except asyncio.TimeoutError:
                raise HTTPException(status_code=504,
                    detail="PDF extraction timed out after 5 minutes. "
                           "The PDF may be too complex or very large. "
                           "Check backend/extraction_errors.log for details.")
            finally:
                pool.shutdown(wait=False)
        elif plant_name == "ISP":
            _ext = os.path.splitext(file.filename or "")[1].lower()
            if _ext in (".png", ".jpg", ".jpeg"):
                # ISP Special Steel arrives as a screenshot of a PPC ISP email,
                # not Excel — OCR it instead.
                import image_extractor_isp_special_steel as _isp_img_mod
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    result = await loop.run_in_executor(
                        pool,
                        lambda: _isp_img_mod.extract_preview(tmp_path, month)
                    )
            else:
                import excel_extractor_isp
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    result = await loop.run_in_executor(
                        pool,
                        lambda: excel_extractor_isp.extract_preview(tmp_path, month, all_months=all_months_bool)
                    )
        elif plant_name == "BSP":
            _ext = os.path.splitext(file.filename or "")[1].lower()
            if _ext == ".pdf":
                # BSP flash monthly PDF — production + techno + closing stock
                import pdf_extractor_bsp_flash as _bsp_mod
            else:
                # Unified BSP Excel extractor — auto-detects:
                # PPC MIS / MIS-2 / Special Steel / OISCO / 3-page-Tech
                import excel_extractor_bsp as _bsp_mod
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                result = await loop.run_in_executor(
                    pool,
                    lambda: _bsp_mod.extract_preview(tmp_path, month)
                )
        elif plant_name == "ASP":
            _ext = os.path.splitext(file.filename or "")[1].lower()
            if _ext in (".xlsx", ".xls"):
                import excel_extractor_asp as _asp_mod
            else:
                import pdf_extractor_asp as _asp_mod
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                result = await loop.run_in_executor(
                    pool,
                    lambda: _asp_mod.extract_preview(tmp_path, month)
                )
        elif plant_name == "SSP":
            import pdf_extractor_ssp as _ssp_mod
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                result = await loop.run_in_executor(
                    pool,
                    lambda: _ssp_mod.extract_preview(tmp_path, month)
                )
        elif plant_name == "VISL":
            import pdf_extractor_visl as _visl_mod
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                result = await loop.run_in_executor(
                    pool,
                    lambda: _visl_mod.extract_preview(tmp_path, month)
                )
        elif plant_name == "ASP-Plan":
            import excel_extractor_asp_ssp_visl_plan as _asp_plan_mod
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                result = await loop.run_in_executor(
                    pool,
                    lambda: _asp_plan_mod.extract_preview_pdf(tmp_path, month)
                )
        elif plant_name == "BSL":
            import excel_extractor_bsl as _bsl_mod
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                result = await loop.run_in_executor(
                    pool,
                    lambda: _bsl_mod.extract_preview(tmp_path, month, all_months=all_months_bool)
                )
        else:
            import excel_extractor_rsp
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                result = await loop.run_in_executor(
                    pool,
                    lambda: excel_extractor_rsp.extract_preview(tmp_path, month)
                )
        result["file_name"] = file.filename
        # Attach current DB values to each production row so the UI can show
        # DB-vs-extracted side by side before the user confirms the insert.
        _resolved_month = result.get("month") or month
        # Look up under the name confirm/insert will save (e.g. BSP "CC SLAB" -> "SEMIS SLABS").
        _rows = result.get("production_rows", [])
        _shadow = [{**r, "item_name": normalize_item_name(r.get("item_name") or r.get("pdf_label"), plant_name)} for r in _rows]
        rp.enrich_rows_with_db_production(_shadow, plant_name, _resolved_month)
        for r, s in zip(_rows, _shadow):
            r["db_value"] = s["db_value"]
        return result
    except HTTPException:
        raise
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except BaseException as e:
        import traceback, datetime
        tb_text = traceback.format_exc()
        traceback.print_exc()
        # Write full traceback to a file so it's visible even without a terminal
        try:
            log_path = os.path.join(os.path.dirname(__file__), "extraction_errors.log")
            with open(log_path, "a", encoding="utf-8") as _lf:
                _lf.write(f"\n{'='*60}\n{datetime.datetime.now()}\n")
                _lf.write(f"plant={plant_name}  month={month}\n")
                _lf.write(tb_text)
        except Exception:
            pass
        short_msg = str(e) or "(no message)"
        if len(short_msg) > 400:
            short_msg = short_msg[:400] + "..."
        raise HTTPException(
            status_code=500,
            detail=f"Preview extraction failed: {type(e).__name__}: {short_msg}"
        )
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except Exception:
                pass


@app.post("/api/confirm-extraction")
async def confirm_extraction(payload: dict):
    """Insert user-confirmed preview rows into their respective tables:
    production_rows → production_table, plan_rows → production_plan_table,
    techno_rows → techno_table, techno_param_rows → techno_param_master / techno_monthly."""
    try:
        month = payload.get("month")
        plant = payload.get("plant", "RSP")
        if not month:
            raise HTTPException(status_code=400, detail="month is required")

        saved_prod = saved_plan = saved_te = saved_mill = 0

        conn = dbengine.connect()
        cur = conn.cursor()
        try:
            for r in payload.get("production_rows", []):
                # Per-row report_month (used by all-months/bulk-FY extraction
                # previews, e.g. BSL's Table 2.1 yearly PDF) overrides the
                # top-level month; every single-month extractor's rows simply
                # don't carry this key, so they fall back to `month` as before.
                row_month = r.get("report_month") or month
                rp.upsert_row(cur, "actual", row_month, plant,
                              normalize_item_name(r.get("item_name"), plant), r.get("value"))
                if r.get("value") is not None:
                    saved_prod += 1

            for r in payload.get("plan_rows", []):
                if r.get("status") != "ok" or r.get("value") is None:
                    continue
                rp.upsert_row(cur, "abp", r["month"], r.get("plant", plant),
                              normalize_item_name(r["item_name"], r.get("plant", plant)), r["value"])
                saved_plan += 1

            # Legacy "techno_rows" are ignored: they targeted techno_param /
            # techno_actuals, which no longer exist, so they were always
            # skipped (saved_techno stays 0) while the rest still saved.
            conn.commit()
        finally:
            conn.close()

        # Persist inline item_name corrections made on the preview so future
        # extractions for this plant map those PDF labels automatically.
        saved_aliases = 0
        for o in payload.get("item_overrides", []):
            if o.get("pdf_label") and o.get("item_name"):
                rmisc.save_pdf_item_alias(plant, o["pdf_label"], o["item_name"],
                                       1 if o.get("convert_t", 1) else 0)
                saved_aliases += 1

        # Legacy "techno_param_rows" wrote to techno_param, which no longer
        # exists, so a row carrying a value has always failed here with the
        # missing-table error (500 "Insertion failed: ..."), after the
        # production/plan rows and aliases above were already committed.
        # Kept as-is (known-broken, pending a decision) without touching the DB.
        if any(r.get("actual") is not None or r.get("cum_actual") is not None
               for r in payload.get("techno_param_rows", [])):
            raise OperationalError(
                1146, f"Table '{dbengine._MYSQL_CFG['database']}.techno_param' doesn't exist")

        saved_ss = 0
        _ss_rows_to_save = [r for r in payload.get("special_steel_rows", []) if r.get("status") == "ok"]
        if _ss_rows_to_save:
            rss.clear_special_steel_orders(month, plant)
        for r in _ss_rows_to_save:
            rss.save_special_steel_entry(
                month, plant,
                r.get("product", ""), r.get("quality_grade", ""),
                r.get("sort_order", 0),
                r.get("order_qty"), r.get("actual_despatch"),
                section=r.get("section", ""),
            )
            saved_ss += 1

        saved_stock = 0
        for r in payload.get("stock_rows", []):
            if r.get("value") is None:
                continue
            rst.save_stock_entry(
                r["stock_month"], r.get("plant", plant),
                r["item_type"], r.get("stock_type", ""),
                r.get("value"),
            )
            saved_stock += 1

        total = saved_prod + saved_plan + saved_te + saved_mill + saved_ss + saved_stock
        if total:
            rop.log_extraction(plant, month, payload.get("file_name", ""),
                              payload.get("sheets", ""),
                              payload.get("source_type", "Preview Confirmed"), total)
        msg = (f"Inserted {saved_prod} production, {saved_plan} plan, {saved_te} techno, "
               f"{saved_mill} mill techno, {saved_ss} special steel, {saved_stock} opening stock values for {plant} {month}.")
        if saved_aliases:
            msg += f" Remembered {saved_aliases} item-name mapping(s) for future extractions."
        return {
            "status": "success",
            "saved_production": saved_prod,
            "saved_plan": saved_plan,
            "saved_techno": saved_te,
            "saved_mill_techno": saved_mill,
            "saved_special_steel": saved_ss,
            "saved_stock": saved_stock,
            "saved_aliases": saved_aliases,
            "message": msg,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500,
                            detail=f"Insertion failed: {type(e).__name__}: {e}")


# ---------------------------------------------------------------------------
# Techno parameter extraction (preview → confirm → insert)
# ---------------------------------------------------------------------------

@app.post("/api/extract-techno")
async def extract_techno_preview(
    file: UploadFile = File(...),
    plant_name: str = Form(...),
    month: str = Form(...),
):
    """Extract techno parameters from an uploaded plant report.
    Returns a preview only — nothing is written to the DB.
    Supports: BSL, BSP, DSP, RSP, ISP"""
    import shutil
    import tempfile
    import sys

    # Map plant names to extractor modules
    EXTRACTORS = {
        "BSL": "excel_extractor_bsl",
        "BSP": "excel_extractor_bsp",
        "DSP": "excel_extractor_dsp",
        "RSP": "excel_extractor_rsp_techno",
        "ISP": "excel_extractor_isp",
    }

    if plant_name not in EXTRACTORS:
        raise HTTPException(status_code=400,
                            detail=f"Techno extraction not supported for {plant_name}. "
                                  f"Supported plants: {', '.join(EXTRACTORS.keys())}")

    temp_dir = os.path.join(os.path.dirname(__file__), "temp")
    os.makedirs(temp_dir, exist_ok=True)
    suffix = os.path.splitext(file.filename)[1]
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=temp_dir) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name

        # Load the appropriate extractor for the plant
        sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "excel_extractors")))
        extractor_module = __import__(EXTRACTORS[plant_name])

        # Try extract_preview first (for BSL, other plants), then extract_techno (for RSP)
        if hasattr(extractor_module, 'extract_preview'):
            result = extractor_module.extract_preview(tmp_path, month)
        elif hasattr(extractor_module, 'extract_techno'):
            result = extractor_module.extract_techno(tmp_path, month)
        else:
            raise HTTPException(status_code=400,
                               detail=f"Extractor for {plant_name} has no extract_preview or extract_techno method")

        result["file_name"] = file.filename
        result["plant"] = plant_name
        return result
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Techno extraction failed for {plant_name}: {str(e)}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except Exception:
                pass


@app.post("/api/bsl-bf-techno/preview")
async def bsl_bf_techno_preview(
    file: UploadFile = File(...),
    month: str = Form(...),
):
    """Extract BSL BF Performance PDF and return editable data preview.

    Returns for-the-MONTH values for all parameters and furnaces, plus the
    financial-year cumulative production and coke rate (the only YTD figures
    the PDF contains).
    """
    import shutil
    import tempfile
    import sys

    temp_dir = os.path.join(os.path.dirname(__file__), "temp")
    os.makedirs(temp_dir, exist_ok=True)
    suffix = os.path.splitext(file.filename)[1]
    tmp_path = None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=temp_dir) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name

        # Read PDF as text - prefer pdfplumber for better table extraction
        pdf_text = None
        if suffix.lower() == ".pdf":
            try:
                # Try pdfplumber first (better for tables)
                import pdfplumber
                with pdfplumber.open(tmp_path) as pdf:
                    pdf_text = ""
                    for page in pdf.pages:
                        text = page.extract_text()
                        if text:
                            pdf_text += text + "\n"
            except:
                try:
                    # Fallback to PyPDF2
                    import PyPDF2
                    with open(tmp_path, 'rb') as f:
                        reader = PyPDF2.PdfReader(f)
                        pdf_text = ""
                        for page in reader.pages:
                            text = page.extract_text()
                            if text:
                                pdf_text += text + "\n"
                except:
                    raise HTTPException(status_code=400, detail="Could not read PDF. Please install pdfplumber: pip install pdfplumber")
        else:
            raise HTTPException(status_code=400, detail="Please upload a PDF file for BSL BF Performance Report")

        if not pdf_text or len(pdf_text.strip()) < 50:
            raise HTTPException(status_code=400, detail="PDF appears to be empty or unreadable. Check file format.")

        # Extract using BSL MER parser
        sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "techno_project")))
        from bsl_mer_parser import extract_bsl_mer

        # Extract data
        records = extract_bsl_mer(pdf_text, report_month=month, filename=file.filename)

        # Current DB values per unit, for DB-vs-extracted comparison
        # in the UI before the user confirms the save.
        _existing_bsl = rt.get_techno_data("BSL", month)

        # Convert to editable format. The PDF's value pairs are day/month, so
        # the editable grid carries MONTH values; the only genuine FY
        # cumulatives in the report (production, coke rate) ride along as
        # *_ytd fields and are saved into till_month.
        editable_data = []

        _param_keys = [
            "production", "bf_productivity", "coke_rate", "nut_coke_rate", "cdi",
            "fuel_rate", "hot_blast_temp", "o2_enrichment", "slag_rate",
            "sinter_in_burden", "pellet_in_burden",
        ]
        for record in records:
            unit = record['unit']
            techno_json = record['techno_json']
            month_vals = techno_json.get('month', {})
            till_vals  = techno_json.get('till_month', {})
            db_month = _existing_bsl.get(unit, {}).get('month', {})
            db_till  = _existing_bsl.get(unit, {}).get('till_month', {})

            # Map to parameter names for UI
            row = {
                "id": f"{unit}_{month}",
                "unit": unit,
                "db": {
                    **{k: db_month.get(k) for k in _param_keys},
                    "coke_rate_ytd": db_till.get("coke_rate"),
                },
            }
            # production/production_ytd are never stored in techno_data (see
            # save endpoint) - production_table is the only source of truth.
            # production_table stores '000 t; this UI's Production column is
            # in tonnes, so convert back for a like-for-like comparison.
            # BF_Shop has no production_table row of its own, so its "In DB"
            # figure is derived as the sum of the four furnaces.
            if unit.startswith("BF-"):
                _db_prod_kt = rp.get_production_actual_value("BSL", unit, month)
                row["db"]["production"] = _db_prod_kt * 1000.0 if _db_prod_kt is not None else None
            elif unit == "BF_Shop":
                _conn = dbengine.connect()
                _sum_kt = rp.bsl_bf_shop_production_sum(_conn.cursor(), month)
                _conn.close()
                row["db"]["production"] = _sum_kt * 1000.0 if _sum_kt is not None else None
            for k in _param_keys:
                row[k] = month_vals.get(k)
            row["production_ytd"] = till_vals.get("production")
            row["coke_rate_ytd"]  = till_vals.get("coke_rate")
            editable_data.append(row)

        return {
            "status": "success",
            "month": month,
            "file_name": file.filename,
            "data": editable_data,
            "total_records": len(editable_data),
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"BSL BF Performance extraction failed: {str(e)}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except Exception:
                pass


@app.post("/api/bsl-bf-techno/debug")
async def bsl_bf_techno_debug(
    file: UploadFile = File(...),
    month: str = Form(...),
):
    """Debug endpoint: shows raw PDF content and extraction details."""
    import shutil
    import tempfile
    import sys

    temp_dir = os.path.join(os.path.dirname(__file__), "temp")
    os.makedirs(temp_dir, exist_ok=True)
    suffix = os.path.splitext(file.filename)[1]
    tmp_path = None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=temp_dir) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name

        # Read PDF
        pdf_text = ""
        try:
            import pdfplumber
            with pdfplumber.open(tmp_path) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        pdf_text += text + "\n"
        except:
            try:
                import PyPDF2
                with open(tmp_path, 'rb') as f:
                    reader = PyPDF2.PdfReader(f)
                    for page in reader.pages:
                        text = page.extract_text()
                        if text:
                            pdf_text += text + "\n"
            except:
                raise HTTPException(status_code=400, detail="Could not read PDF")

        # Find production section
        prod_lines = []
        prod_idx = pdf_text.find("PRODUCTION PERFORMANCE")
        if prod_idx > 0:
            qual_idx = pdf_text.find("QUALITY PARAMETERS", prod_idx)
            if qual_idx < 0:
                qual_idx = len(pdf_text)
            prod_section = pdf_text[prod_idx:qual_idx]
            prod_lines = prod_section.split("\n")[0:30]  # First 30 lines

        return {
            "file_name": file.filename,
            "pdf_text_length": len(pdf_text),
            "pdf_preview": pdf_text[0:500],  # First 500 chars
            "production_section_preview": "\n".join(prod_lines),
            "has_production_section": "PRODUCTION PERFORMANCE" in pdf_text,
            "has_quality_section": "QUALITY PARAMETERS" in pdf_text,
            "has_consumption_section": "Consumption" in pdf_text,
        }

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Debug failed: {str(e)}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except:
                pass


@app.post("/api/bsl-bf-techno/save")
async def bsl_bf_techno_save(payload: dict):
    """Save edited BSL BF Performance techno data to database."""
    month = payload.get("month")
    data = payload.get("data", [])

    if not month:
        raise HTTPException(status_code=400, detail="Month is required")

    if not data:
        raise HTTPException(status_code=400, detail="No data to save")

    try:
        # Save each record to techno_data table
        _month_keys = [
            "production", "bf_productivity", "coke_rate", "nut_coke_rate", "cdi",
            "fuel_rate", "hot_blast_temp", "o2_enrichment", "slag_rate",
            "sinter_in_burden", "pellet_in_burden",
        ]
        for row in data:
            unit = row.get("unit")
            if not unit:
                continue

            # Furnace-wise month production is saved to production_table
            # below, never to techno_data - production and production_ytd
            # aren't techno-economic parameters, and duplicating them here
            # would just drift out of sync with production_table (the source
            # of truth for the cumulative-weighting code in techno_cumulative.py).
            # BF_Shop's total, when needed, is derived
            # by summing the four furnaces' production_table rows (see the
            # preview endpoint above) rather than stored separately.
            is_furnace = unit.startswith("BF-")
            month_keys = [k for k in _month_keys if k != "production"]

            # The PDF grid holds for-the-MONTH values; the only genuine
            # techno cumulative here is coke rate (production's FY cumulative
            # isn't persisted - see above).
            techno_json = {
                "month": {k: row.get(k) for k in month_keys},
                "till_month": {
                    "coke_rate": row.get("coke_rate_ytd"),
                },
            }

            # Merge-save: non-null values win, params from other sources
            # (Excel techno upload, manual entry) are preserved.
            rt.merge_upsert_techno_data(
                plant="BSL",
                report_month=month,
                unit=unit,
                new_techno_json=techno_json,
                source_file="bsl_bf_pdf",
            )

            # Furnace-wise month production goes to production_table ('000 t,
            # item = unit name) instead of techno_data — the cumulative rules
            # use it as the weight source for furnace-level parameters, same
            # as RSP/DSP/BSP.
            prod = row.get("production")
            if is_furnace and isinstance(prod, (int, float)) and prod > 0:
                conn = dbengine.connect()
                rp.upsert_bsl_furnace_production(conn.cursor(), month, unit, round(prod / 1000.0, 3))
                conn.commit()
                conn.close()

        return {
            "status": "success",
            "message": f"Saved {len(data)} records for {month}",
            "records_saved": len(data)
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to save data: {str(e)}")


@app.post("/api/techno-entries")
async def save_techno_entries(payload: dict):
    """Insert previously previewed techno rows into the DB (user-confirmed)."""
    month = payload.get("month")
    rows = payload.get("rows", [])
    plant = payload.get("plant", "")
    file_name = payload.get("file_name", "")

    if not month or not rows:
        raise HTTPException(status_code=400, detail="month and rows are required")

    # Filter out rows with no data
    valid_rows = [r for r in rows if r.get("actual") is not None or r.get("cum_actual") is not None]
    saved = len(valid_rows)

    if saved > 0 and plant:
        # Save all rows to techno_data table in one call
        rt.save_techno_data_from_extraction(
            plant=plant,
            report_month=month,
            extracted_rows=valid_rows,
            unit="BF_Shop",
            source_file=file_name
        )
        rop.log_extraction(plant, month, file_name, "techno", "techno_params", saved)

    return {"status": "success", "saved": saved,
            "message": f"Inserted {saved} techno parameter values for {plant} {month}."}


# ---------------------------------------------------------------------------
# Production data entry
# ---------------------------------------------------------------------------

@app.get("/api/extraction-log")
async def get_extraction_log(limit: int = 60, plant: str = None, source_type: str = None):
    return {"logs": rop.get_extraction_logs(limit=limit, plant=plant, source_type=source_type)}


@app.post("/api/debug-column-detection")
async def debug_column_detection(
    file: UploadFile = File(...),
    month: str = Form(...),
):
    """Debug endpoint: Show which columns are detected for production extraction."""
    import shutil
    import tempfile
    import sys

    temp_dir = os.path.join(os.path.dirname(__file__), "temp")
    os.makedirs(temp_dir, exist_ok=True)
    suffix = os.path.splitext(file.filename)[1]
    tmp_path = None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=temp_dir) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name

        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "excel_extractors")))

        import asyncio, concurrent.futures
        loop = asyncio.get_running_loop()

        import excel_extractor_dsp

        pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        try:
            # Try extracting with all_months, fall back if not supported
            try:
                result = await asyncio.wait_for(
                    loop.run_in_executor(
                        pool,
                        lambda: excel_extractor_dsp.extract_preview(
                            tmp_path, month, block="production", all_months=True)
                    ),
                    timeout=300.0,
                )
            except TypeError as e:
                if "all_months" in str(e):
                    # Fall back to single month extraction
                    result = await asyncio.wait_for(
                        loop.run_in_executor(
                            pool,
                            lambda: excel_extractor_dsp.extract_preview(
                                tmp_path, month, block="production")
                        ),
                        timeout=300.0,
                    )
                else:
                    raise
        finally:
            pool.shutdown(wait=False)

        # Return production rows grouped by item
        prod_data = result.get("production_rows", [])

        return {
            "month": month,
            "pdf_report_month": result.get("pdf_report_month"),
            "total_rows": len(prod_data),
            "rows": prod_data,
            "note": "All-months extraction - check if multiple months per item, and which month value appears"
        }

    except Exception as e:
        return {
            "error": str(e),
            "type": type(e).__name__,
        }

    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except:
                pass


@app.post("/api/debug-techno-extraction")
async def debug_techno_extraction(
    file: UploadFile = File(...),
    month: str = Form(...),
):
    """Debug endpoint: Extract and return techno data with detailed column info."""
    import shutil
    import tempfile
    import sys

    temp_dir = os.path.join(os.path.dirname(__file__), "temp")
    os.makedirs(temp_dir, exist_ok=True)
    suffix = os.path.splitext(file.filename)[1]
    tmp_path = None

    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=temp_dir) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name

        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "excel_extractors")))

        import asyncio, concurrent.futures
        loop = asyncio.get_running_loop()

        import excel_extractor_dsp
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        try:
            result = await asyncio.wait_for(
                loop.run_in_executor(
                    pool,
                    lambda: excel_extractor_dsp.extract_preview(
                        tmp_path, month, block="techno")
                ),
                timeout=300.0,
            )
        finally:
            pool.shutdown(wait=False)

        # Return only techno data
        techno_data = result.get("techno_param_rows", [])

        # Group by section for easier debugging
        by_section = {}
        for row in techno_data:
            section = row.get("section", "Unknown")
            if section not in by_section:
                by_section[section] = []
            by_section[section].append(row)

        return {
            "month": month,
            "total_rows": len(techno_data),
            "by_section": {
                section: {
                    "count": len(rows),
                    "rows": rows
                }
                for section, rows in by_section.items()
            },
            "raw_rows": techno_data,
        }

    except Exception as e:
        return {
            "error": str(e),
            "type": type(e).__name__,
        }

    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except:
                pass


@app.get("/api/item-mapping-suggestions")
async def get_item_mapping_suggestions(plant: str):
    """Get all previously extracted item names and their PDF label mappings.

    Returns:
      {
        "items": ["Total Sinter", "Hot Metal", ...],  # All item names extracted for this plant
        "aliases": {pdf_label: (item_name, convert_t), ...}  # Saved PDF label → item mappings
      }
    """
    conn = dbengine.connect()
    cursor = conn.cursor()

    # Get all unique item names for this plant
    # Process-order the dropdown; sort on the normalized form but keep the
    # raw DB name, since aliases must map to what's actually stored.
    # Plus the plant's always-offered despatch items, so one with nothing
    # saved yet (e.g. Pig Iron Despatch) can still be picked on the
    # Production — Month Range tab.
    stored = {row[0] for row in rp.distinct_items(cursor, "actual", plant)}
    forced = {"BSP": BSP_DESPATCH_ITEMS, "BSL": BSL_DESPATCH_ITEMS, "RSP": RSP_DESPATCH_ITEMS,
              "ISP": ISP_DESPATCH_ITEMS, "DSP": DSP_DESPATCH_ITEMS, "ASP": ASP_DESPATCH_ITEMS}
    items = sorted(
        stored | set(forced.get(plant, ())),
        key=lambda n: production_item_sort_key(normalize_item_name(n, plant)),
    )

    conn.close()

    # Get aliases
    aliases = rmisc.get_pdf_item_aliases(plant)

    return {
        "items": items,
        "aliases": {k: list(v) for k, v in aliases.items()}  # Convert tuples to lists for JSON
    }


@app.post("/api/save-item-alias")
async def save_item_alias(payload: dict):
    """Save a PDF label → item name mapping for future extractions.

    Payload:
      {
        "plant": "DSP",
        "pdf_label": "1 nos total",
        "item_name": "Oven Pushing(nos/d)",
        "convert_t": 0
      }
    """
    try:
        plant = payload.get("plant", "")
        pdf_label = payload.get("pdf_label", "")
        item_name = payload.get("item_name", "")
        convert_t = int(payload.get("convert_t", 1))

        if not all([plant, pdf_label, item_name]):
            raise ValueError("Missing required fields: plant, pdf_label, item_name")

        rmisc.save_pdf_item_alias(plant, pdf_label, item_name, convert_t)
        return {"message": f"Saved alias: {pdf_label} → {item_name}"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


def normalize_item_name(name, plant=None):
    """Normalize item names to consistent format"""
    if not name:
        return name
    # Convert BF-X to BF#X (remove hyphen before hash)
    name = name.replace('BF-', 'BF#')
    # Standardize spacing and capitalization for common items
    name = name.replace('Oven Pushing(nos/d)', 'Oven Pushing (nos/day)')
    name = name.replace('BILLET', 'Billet')
    name = name.replace('BILLET for Sale', 'Billet for Sale')
    name = name.replace('BOTTOM_POURING_INGOT', 'Bottom Pouring Ingot')
    # Standardize Semis Steel to Saleable Semis
    name = name.replace('Semis Steel', 'Saleable Semis')
    # ASP/SSP/VISL plan tables call this "Saleable Despatch"; VISL's actual
    # table calls the same quantity "Saleable Steel Despatch" — unify so a
    # plant's plan and actual land on one query row instead of two.
    if name == 'Saleable Despatch':
        name = 'Saleable Steel Despatch'
    # DSP: fold legacy item names into the ones the extractors now emit
    # (pdf_extractor_dsp.py LABEL_MAP maps "brc bloom"/"brc round" -> these)
    if name == 'BRC Bloom':
        name = 'BRC'
    elif name == 'BRC Round':
        name = 'Round Production'
    # ASP: multiple extractors/uploads (excel_extractor_asp.py's "md
    # cell"/"DAILY FLASH" sheets, pdf_extractor_asp.py's REP/FL report
    # formats, and the ASPSSPVISL.xlsx ABP plan sheet — see those modules'
    # docstrings) disagree on label/casing for the same physical metric.
    # Fold onto the canonical actuals-side name so plan and actual (and
    # every report reading production_table/production_plan_table) land on
    # one row instead of two. Scoped to ASP only — "Plate Mill" in
    # particular is a real, distinct RSP techno-param section name
    # (different table) that must not be touched.
    if plant == 'ASP':
        if name in ('BARS Mill', 'Bars'):
            name = 'BARS'
        elif name in ('Plate Mill', 'Plates'):
            name = 'PLATES'
        elif name in ('FS PRD', 'Forgings'):
            name = 'FORGINGS'
        elif name in ('Concast', 'Concast Steel'):
            name = 'Total Caster'
        elif name == 'Billets/Bloom Semis':
            name = 'Billets'
        elif name == 'Finished':
            name = 'Finished Steel'
    # BSP: the month-end/daily PPC MIS extractor (excel_extractor_bsp.py's
    # _ppc_mis_config/_PPC_STABLE_LABELS) emits the Semis breakdown as "CC
    # SLAB"/"CC BILLET"/"CC BLOOM", but excel_extractor_bsp_plan.py's ABP
    # plan sheet (and PRODUCTION_ITEM_ORDER) call the same 3 physical
    # quantities "SEMIS SLABS"/"SEMIS BILLETS"/"SEMIS BLOOM" — with no fold,
    # plan and actual land on 2 different item rows instead of 1 on both
    # the Production Data Entry page and /api/production-fy (confirmed:
    # actual under "CC SLAB" etc., plan under "SEMIS SLABS" etc., for the
    # same months, never merging). Folded onto the plan's naming (not the
    # other way around) since that's PRODUCTION_ITEM_ORDER's own spelling.
    # NOTE: page_jpc_report.py's Pmix report queries "CC BILLET"/"CC
    # BLOOM"/"CC SLAB" directly via raw SQL, bypassing this function
    # entirely — unaffected by this fold either way.
    elif plant == 'BSP':
        if name == 'CC SLAB':
            name = 'SEMIS SLABS'
        elif name == 'CC Billet':   # already 'BILLET'->'Billet' by this point
            name = 'SEMIS BilletS'
        elif name == 'CC BLOOM':
            name = 'SEMIS BLOOM'
    # DSP: a stray "Total Caster" appears in production_table for ~27
    # scattered months (2017-2026) — not written by any current DSP
    # extractor (pdf_extractor_dsp.py / excel_extractor_dsp.py's MCR-I
    # route / excel_extractor_dsp_plan.py all use "SMS Total Caster", which
    # has complete, continuously-extracted data for the same quantity —
    # looks like a leftover from an older extractor version or a manual
    # entry typed against a stale row label. Folded so it doesn't show as
    # its own separate, mostly-empty row alongside the real data.
    elif plant == 'DSP':
        if name == 'Total Caster':
            name = 'SMS Total Caster'
    return name.strip()

# BSP's two rolling mills each split into product groups where only one
# figure is ever entered by hand — the other is the mill total minus it.
# MM's actual comes pre-split from the extractor (both cells at once, so
# this auto-derive path only matters for MM's plan, which has no source
# breakdown); WRM has no source breakdown for either actual or plan.
# value: (paired_item, mill_total_item).
BSP_SPLIT_PAIRS = {
    "TMT COILS(WRM)": ("OTHERS(WRM)",   "WIRERODS"),
    "OTHERS(WRM)":    ("TMT COILS(WRM)", "WIRERODS"),
    "TMT BARS(MM)":   ("LT STRS(MM)",   "MM"),
    "LT STRS(MM)":    ("TMT BARS(MM)",  "MM"),
}

# BSL despatch items (excel_extractor_bsl.py's DPR/Main Products PDF
# extractors, plus the FY25-26 one-time backfill — see
# scripts/backfill_bsl_despatch_fy2526.py) — no ABP plan is ever uploaded
# for these, so without this they'd never appear as a row on the
# Production Data Entry page at all (get_production_items below only
# offers items already in production_plan_table/production_table for that
# month) until an extractor happens to have written one already. Always
# offered instead, same pattern as BSP_SPLIT_PAIRS above.
BSL_DESPATCH_ITEMS = [
    "Saleable Steel Despatch", "Road Despatch", "Direct Despatch",
    "Semis Export", "Finished Export", "Semis Despatch", "Pig Iron Despatch",
]

# RSP despatch items (excel_extractors/excel_extractor_rsp.py's
# DESPATCH_ITEMS/_build_despatch_cells) — same rationale as
# BSL_DESPATCH_ITEMS above. "Finished Export" (not "Total Export") since
# RSP's own despatch sheet carries only one combined EXPORT row, but per
# direct instruction it's named to match BSL's/ISP's "Finished Export" —
# RSP's saleable steel has no semis component at all (its own "Semis
# Despatch" row, "Slabs & Billet", has never carried a value on any file
# checked — see below), so RSP's one EXPORT figure genuinely is all-
# finished, and naming it this way lets a SAIL-wide rollup sum "Finished
# Export"/"Semis Export"/Total Export across plants uniformly. "Semis
# Despatch" is kept in the list so a real figure gets picked up the day
# RSP starts reporting it, not because there's backfillable history for it.
RSP_DESPATCH_ITEMS = [
    "Saleable Steel Despatch", "Direct Despatch", "Road Despatch", "Finished Export",
    "Semis Despatch", "Pig Iron Despatch",
]

# ISP despatch items (excel_extractors/excel_extractor_isp.py's
# _extract_despatch) — same rationale as BSL_DESPATCH_ITEMS above. Same 6
# item names as BSL (Semis/Finished Export split, unlike RSP's single
# Finished Export) — Direct Despatch is unavailable on ISP report vintages
# from ~Mar'26 onward though (the "MKTG DIR" row this figure depends on
# was replaced by a different breakdown — see _extract_despatch's
# docstring), so expect that one to be blank for recent months.
ISP_DESPATCH_ITEMS = [
    "Saleable Steel Despatch", "Road Despatch", "Direct Despatch",
    "Semis Export", "Finished Export", "Semis Despatch", "Pig Iron Despatch",
]

# DSP despatch items (excel_extractors/pdf_extractor_dsp.py's
# _block_despatch) — same rationale as BSL_DESPATCH_ITEMS above. No "Road
# Despatch" — DSP's own despatch pages (both the newer per-product pivot
# table and the older nested table) have no road-vs-rail total of their
# own the way BSL's page does; despatch is broken down by IPT/Export/CMO
# Sales(Direct+Stockyard)/Plant Sales instead, of which only Direct and
# Export are requested items here.
DSP_DESPATCH_ITEMS = [
    "Saleable Steel Despatch", "Direct Despatch",
    "Semis Export", "Finished Export", "Semis Despatch", "Pig Iron Despatch",
]

# BSP despatch items (excel_extractors/excel_extractor_bsp.py's
# _resolve_bsp_despatch_cells, PPC MIS monthly report S1 sheet) — same
# rationale as BSL_DESPATCH_ITEMS above. No "Direct Despatch"/"Semis
# Export"/"Finished Export" — this sheet's own despatch table only breaks
# loading down by Total vs Road (not Direct/CMO/Export), so those 3 items
# aren't available here the way they are for BSL/ISP.
BSP_DESPATCH_ITEMS = [
    "Saleable Steel Despatch", "Semis Despatch", "Road Despatch", "Pig Iron Despatch",
]

# ASP despatch items (excel_extractors/pdf_extractor_asp.py's FL*.pdf
# DESPATCH section — _fl_finished_despatch) — same rationale as
# BSL_DESPATCH_ITEMS above. "Finished Despatch" (BAR+FORG.+PLT, mirroring
# the Saleable Production section's BARS+FS PRD+PL MILL = Finished Steel
# one section over) and "Semis Despatch" (Saleable Steel Despatch minus
# Finished Despatch) — no Direct/Road/Export split, this report's DESPATCH
# section doesn't break dispatch down that way.
ASP_DESPATCH_ITEMS = [
    "Finished Despatch", "Semis Despatch",
]

# Custom sort order for production items — process sequence:
# coke oven pushing → sinter → hot metal → crude steel → pig iron → mills
# → secondary mills → finished steel → saleable semis → saleable steel.
# Names must be the post-normalize_item_name() form (BF#x, Billet, etc.).
PRODUCTION_ITEM_ORDER = [
    # 1. Coke oven pushing
    'Oven Pushing (nos/day)',
    'COB#1-5',
    'COB#1-8',
    'COB#6',
    'COB#9-10',
    'COB#9-11',
    'COB#10',
    'COB#11',
    # 2. Sinter
    'SP-1',
    'SP-2',
    'SP-3',
    'SP-3 M/C-1',
    'SP-3 M/C-2',
    'SP M/c-1',
    'SP M/c-2',
    'Total Sinter',
    # 3. Hot metal
    'BF#1',
    'BF#2',
    'BF#3',
    'BF#4',
    'BF#5',
    'BF#6',
    'BF#7',
    'BF#8',
    'BF#1-7',
    'Hot Metal',
    'Hot Metal to ASP',
    'Hot Metal to PCM',
    'HM Sent to PCM/Sand Pit/Dry Pit',
    'HM Sent to SMS',
    # 4. Crude steel (SMS / casters / ingot)
    'SMS-1',
    'SMS-1 CCM-1',
    'SMS-2',
    'SMS-2 CCM-1&2',
    'SMS-2 CCM-3',
    'SMS-2 CCM-4',
    'SMS-2 BLOOM',
    'SMS-2 SLAB',
    'SMS-3',
    'SMS-3 Billet105',
    'SMS-3 Billet150',
    'SMS-3 BLOOM(CV1&2)',
    'SMS CCM-1&2',
    'SMS CCM-3',
    'SMS Total Caster',
    'Billet Caster',
    'Bloom Caster',
    'Round Production',
    'BRC',
    '200 Blooms',
    'Concast',
    'Total Caster',
    'Bottom Pouring Ingot',
    'Ingot Steel',
    'Total Crude Steel',
    # 5. Pig iron
    'Pig Iron',
    # 6. Mills (primary / rolling)
    'MM',
    'TMT BARS(MM)',
    'LT STRS(MM)',
    'MSM',
    'SM',
    'USMILL',
    'BARMILL',
    'Billets',
    'Ingot Semis',
    'BARS',
    'BARS&RODMILL',
    'WRMILL',
    'WIRERODS',
    'TMT COILS(WRM)',
    'OTHERS(WRM)',
    'PLATEMILL',
    'PLATES',
    'NPM Plate',
    'OPM Plate',
    'HRM',
    'HSM Total HR Coil',
    'HSM HR Coil (Sale)',
    'Checkered Coil',
    'HSM HR Plate',
    'Checkered plate',
    'Thick Plate',
    'HSM-2 Total HR Coil',
    'HSM-2 HR Coil (Sale)',
    'HSM-2 HR Plate',
    'HR Sheet',
    'URM_RAIL',
    'URMPRIME',
    'RSM_RAIL',
    'RSM Rails (Fin)',
    'RSM Strls (Fin)',
    'RSMPRIME',
    # 7. Secondary mills
    'CR(1&2) Total Saleable',
    'CR I/II CR(Coil) Sale',
    'CR Sheets',
    'CR III Total Saleable',
    'CR III CR(Coil) Sale',
    'New CR Sheet',
    'CRSALE',
    'CR Saleable',
    'CRNO Coils',
    'GP/GC',
    'GPC3',
    'ERW Pipes',
    'SW Pipes',
    'WAP',
    'wheel plant',
    'Axle plant',
    'FORGINGS',
    # 8. Finished steel
    'Finished Steel',
    # 9. Semis saleable
    'Billet for Sale',
    'Blooms for Sale',
    'Saleable 150 Billets',
    'SEMIS BilletS',
    'SEMIS BLOOM',
    'SEMIS SLABS',
    'Saleable Semis',
    # 10. Saleable steel
    'Saleable Steel',
    # VISL's per-mill Saleable Steel breakdown
    'Primary Mill',
    'Bar Mill',
    'Forging Press',
    'Long Forging Machine',
    'Saleable Steel Despatch',
    # 11. BSL/RSP/ISP despatch (see BSL_DESPATCH_ITEMS/RSP_DESPATCH_ITEMS/
    # ISP_DESPATCH_ITEMS above)
    'Direct Despatch',
    'Road Despatch',
    'Semis Export',
    'Finished Export',
    'Finished Despatch',
    'Semis Despatch',
    'Pig Iron Despatch',
]

def production_item_sort_key(item):
    """Process-order sort key; items not in the list go last, alphabetically.
    Expects a normalized item name (see normalize_item_name)."""
    try:
        return (PRODUCTION_ITEM_ORDER.index(item), item)
    except ValueError:
        return (len(PRODUCTION_ITEM_ORDER), item)

@app.get("/api/production-items")
async def get_production_items(plant: str, month: str):
    conn = dbengine.connect()
    cursor = conn.cursor()
    plan_rows = {}
    for row in rp.plant_month_plan_items(cursor, plant, month):
        normalized = normalize_item_name(row[0], plant)
        plan_rows[normalized] = row[1]

    actual_rows = {}
    for row in rp.plant_month_actual_items(cursor, plant, month):
        normalized = normalize_item_name(row[0], plant)
        actual_rows[normalized] = row[1]

    conn.close()

    all_items = set(plan_rows.keys()) | set(actual_rows.keys())

    # BSP's MM/WRM group-split items always get a row on the data-entry page,
    # even for a month with no data yet — TMT Coils(WRM) needs somewhere to
    # be typed into before anything else about that month exists.
    if plant == "BSP":
        all_items |= set(BSP_SPLIT_PAIRS.keys())
        all_items |= set(BSP_DESPATCH_ITEMS)
    if plant == "BSL":
        all_items |= set(BSL_DESPATCH_ITEMS)
    if plant == "RSP":
        all_items |= set(RSP_DESPATCH_ITEMS)
    if plant == "ISP":
        all_items |= set(ISP_DESPATCH_ITEMS)
    if plant == "DSP":
        all_items |= set(DSP_DESPATCH_ITEMS)
    if plant == "ASP":
        all_items |= set(ASP_DESPATCH_ITEMS)

    # Sort items in process order, with remaining items at the end
    sorted_items = sorted(all_items, key=production_item_sort_key)

    return {
        "items": [
            {
                "item_name": name,
                "plan_value": plan_rows.get(name),
                "actual_value": actual_rows.get(name),
            }
            for name in sorted_items
        ],
        "plant": plant,
        "month": month,
    }


@app.post("/api/production-entry")
async def save_production_entry(request: ProductionEntryRequest):
    saved = []
    for entry in request.entries:
        if entry.actual_value is not None:
            rp.save_production_actual(request.month, request.plant, entry.item_name, entry.actual_value)
            saved.append(f"actual:{entry.item_name}")
        if entry.plan_value is not None:
            rp.save_production_plan(request.month, request.plant, entry.item_name, entry.plan_value)
            saved.append(f"plan:{entry.item_name}")

    # BSP MM/WRM group split: if only one side of a pair was entered (e.g.
    # TMT Coils(WRM)), derive the other as mill-total minus the entered value
    # and save it too — unless the caller also supplied an explicit value for
    # the paired item in this same request, which wins over the derivation.
    if request.plant == "BSP":
        entry_map = {e.item_name: e for e in request.entries}
        conn = dbengine.connect()
        cur = conn.cursor()
        for entry in request.entries:
            pair = BSP_SPLIT_PAIRS.get(entry.item_name)
            if not pair:
                continue
            paired_item, total_item = pair
            paired_entry = entry_map.get(paired_item)
            for value_type, table, save_fn in (
                ("actual_value", "actual", rp.save_production_actual),
                ("plan_value", "abp", rp.save_production_plan),
            ):
                entered_val = getattr(entry, value_type)
                if entered_val is None:
                    continue
                if paired_entry is not None and getattr(paired_entry, value_type) is not None:
                    continue  # explicit value for both sides — respect it, don't derive
                row = rp.value_row(cur, table, request.month, "BSP", total_item)
                if row is None or row[0] is None:
                    continue
                derived = round(row[0] - entered_val, 3)
                save_fn(request.month, "BSP", paired_item, derived)
                saved.append(f"{value_type.replace('_value','')}:{paired_item} (derived)")
        conn.close()

    # SAIL techno actuals are no longer auto-recalculated/stored here on every
    # production update — calculate_sail_actuals() is used as a read-time
    # fallback wherever SAIL data is displayed instead (see page_techno.py).

    return {"status": "success", "saved": saved, "count": len(saved)}


# ---------------------------------------------------------------------------
# Operating Plan (OP): the month's production plan finalised before the month
# starts, per plant and production item (production_op_monthly; repo.production
# op_plan_* / save_op_plan). Same items, names and units as the APP above,
# which is shown alongside for reference. Entry form:
# frontend/src/components/entry/op-plan/Form.js. Writes gated by
# constants.PAGE_MODULES["op_plan"].
# ---------------------------------------------------------------------------

def _check_op_plant_month(plant: str, month: str):
    if plant not in _FS_SAIL_8:
        raise HTTPException(400, f"Unknown plant '{plant}'")
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month or ""):
        raise HTTPException(400, "month must be YYYY-MM, e.g. '2026-11'")


@app.get("/api/op-plan")
async def get_op_plan(plant: str, month: str):
    """One plant's items for the month: the APP plan items plus any item that
    already has an OP, in process order, with app_plan and op_plan; and how
    many items each plant has an OP for that month."""
    _check_op_plant_month(plant, month)
    conn = dbengine.connect()
    try:
        app_rows = {normalize_item_name(n, plant): v for n, v in rp.plant_month_plan_items(conn.cursor(), plant, month)}
    finally:
        conn.close()
    op_rows = {n: (v, by, at) for n, v, by, at in rp.op_plan_items(plant, month)}
    names = sorted(set(app_rows) | set(op_rows), key=production_item_sort_key)
    last = max((op_rows[n][2] or "" for n in op_rows), default="")
    return {
        "plant": plant,
        "month": month,
        "items": [{"item_name": n, "app_plan": app_rows.get(n),
                   "op_plan": op_rows[n][0] if n in op_rows else None} for n in names],
        "last_updated": next(({"at": at, "by": by} for _, by, at in op_rows.values() if at == last and last), None),
        "plant_counts": {p: c for p, c in rp.op_plan_plant_counts(month)},
        "plants": _FS_SAIL_8,
    }


@app.post("/api/op-plan")
async def save_op_plan_entry(body: OpPlanSaveRequest, request: Request):
    _check_op_plant_month(body.plant, body.month)
    for e in body.entries:
        if e.op_plan is not None and (e.op_plan != e.op_plan or e.op_plan < 0):
            raise HTTPException(400, f"OP for '{e.item_name}' must be a number ≥ 0")
    user = None
    token = request.cookies.get(_auth.COOKIE_NAME)
    payload = _auth.decode_session_token(token) if token else None
    if payload:
        u = _auth.get_user_by_id(int(payload["sub"]))
        user = u["email"] if u else None
    saved, cleared = rp.save_op_plan(body.month, body.plant,
                                     [(e.item_name, e.op_plan) for e in body.entries], user)
    return {"status": "ok", "saved": saved, "cleared": cleared}


# OP vs APP vs Actual (frontend/src/components/reports/op-comparison/View.js).
# One plant: every production item it has an APP, OP or actual for. "SAIL":
# the key items below for each plant plus their SAIL total. period "ytd" sums
# April .. month; since the OP may be entered for only some of those months,
# actual_on_op sums the actual over exactly the months that have an OP, and
# Actual vs OP compares those two.
OP_COMPARISON_SAIL_ITEMS = ["Total Sinter", "Hot Metal", "Total Crude Steel", "Finished Steel", "Saleable Steel"]


def _op_cmp_is_rate(item):
    """A per-day rate item (Oven Pushing (nos/day)): cumulated as a
    day-weighted average, as page_key_parameters does, not summed."""
    return "/day" in item


def _op_cmp_total(item, by_month):
    """Cumulate {month: value} over its months: sum, or day-weighted average
    for a rate item. None when there are no values."""
    if not by_month:
        return None
    if not _op_cmp_is_rate(item):
        return sum(by_month.values())
    days = {m: calendar.monthrange(int(m[:4]), int(m[5:7]))[1] for m in by_month}
    return sum(v * days[m] for m, v in by_month.items()) / sum(days.values())


def _op_cmp_cells(plants, months):
    """{(plant, item): {app, op, actual, actual_on_op, op_months}} cumulated
    over months (_op_cmp_total)."""
    raw = {}

    def put(plant, item, key, m, v):
        if v is not None:
            d = raw.setdefault((plant, item), {"app": {}, "op": {}, "actual": {}})[key]
            d[m] = d.get(m, 0) + v

    conn = dbengine.connect()
    try:
        cur = conn.cursor()
        for plant in plants:
            for m in months:
                for name, v in rp.plant_month_plan_items(cur, plant, m):
                    put(plant, normalize_item_name(name, plant), "app", m, v)
            for m, name, v in rp.plant_rows_for_months(cur, plant, months):
                put(plant, normalize_item_name(name, plant), "actual", m, v)
    finally:
        conn.close()
    for m, plant, item, v in rp.op_plan_month_rows(months, plants):
        put(plant, item, "op", m, v)

    cells = {}
    for (plant, item), d in raw.items():
        op_months = set(d["op"])
        cells[(plant, item)] = {
            "app": _op_cmp_total(item, d["app"]),
            "op": _op_cmp_total(item, d["op"]),
            "actual": _op_cmp_total(item, d["actual"]),
            "actual_on_op": _op_cmp_total(item, {m: v for m, v in d["actual"].items() if m in op_months}),
            "op_months": op_months,
        }
    return cells


def _op_cmp_row(label, c, n_months, plant=None):
    pct = lambda a, b: round(a / b * 100, 1) if a is not None and b else None
    op_n = len(c["op_months"])
    return {
        "item": label, "plant": plant,
        "app": c["app"], "op": c["op"], "actual": c["actual"],
        "op_months": op_n, "months": n_months,
        "act_vs_app": pct(c["actual"], c["app"]),
        "act_vs_op": pct(c["actual_on_op"], c["op"]),
        "op_vs_app": pct(c["op"], c["app"]) if op_n == n_months else None,
    }


@app.post("/api/op-plan/extract")
async def extract_op_plan_file(file: UploadFile = File(...), plant: Optional[str] = Form(None),
                               month: Optional[str] = Form(None)):
    """Read a plant's monthly plan file (Excel / text PDF) and propose OP
    values per production item (op_plan_extract). Saves nothing: the upload
    page shows the proposal and saves the confirmed rows via POST /api/op-plan.
    plant / month default to what the file names."""
    import op_plan_extract as _opx

    data = await file.read()
    try:
        lines, text = await run_in_threadpool(_opx.read_lines, data, file.filename or "")
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(400, f"Could not read '{file.filename}': {e}")
    detected = _opx.detect(text, file.filename or "")
    plant = plant or detected["plant"]
    month = month or detected["month"]
    if not plant or not month:
        raise HTTPException(400, "Could not tell the plant or month from the file; choose them and extract again.")
    _check_op_plant_month(plant, month)

    conn = dbengine.connect()
    try:
        app_rows = {normalize_item_name(n, plant): v for n, v in rp.plant_month_plan_items(conn.cursor(), plant, month)}
    finally:
        conn.close()
    current = {n: v for n, v, _, _ in rp.op_plan_items(plant, month)}
    items = sorted(set(app_rows) | set(current), key=production_item_sort_key)
    rows = _opx.map_lines(plant, lines, {i: app_rows.get(i) for i in items})
    for r in rows:
        r.pop("key", None)
        r["current_op"] = current.get(r["item"]) if r["item"] else None
    return {
        "file": file.filename, "plant": plant, "month": month, "detected": detected,
        "rows": rows,
        "items": [{"item_name": i, "app_plan": app_rows.get(i), "op_plan": current.get(i)} for i in items],
    }


@app.get("/api/op-comparison")
async def get_op_comparison(month: str, plant: str = "SAIL", period: str = "month"):
    return _op_comparison(month, plant, period)


def _op_comparison(month: str, plant: str, period: str) -> dict:
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", month or ""):
        raise HTTPException(400, "month must be YYYY-MM, e.g. '2026-11'")
    if period not in ("month", "ytd"):
        raise HTTPException(400, "period must be 'month' or 'ytd'")
    if plant != "SAIL" and plant not in _FS_SAIL_8:
        raise HTTPException(400, f"Unknown plant '{plant}'")
    months = month_utils.get_ytd_months(month) if period == "ytd" else [month]
    n = len(months)

    if plant != "SAIL":
        cells = _op_cmp_cells([plant], months)
        rows = [_op_cmp_row(item, c, n) for (_, item), c in sorted(cells.items(), key=lambda kv: production_item_sort_key(kv[0][1]))]
        return {"plant": plant, "month": month, "period": period, "months": months, "rows": rows}

    cells = _op_cmp_cells(_FS_SAIL_8, months)
    groups = []
    for item in OP_COMPARISON_SAIL_ITEMS:
        plant_rows, total = [], {"app": None, "op": None, "actual": None, "actual_on_op": None, "op_months": set()}
        op_complete = True
        for p in _FS_SAIL_8:
            c = cells.get((p, item))
            if c is None:
                continue
            plant_rows.append(_op_cmp_row(item, c, n, plant=p))
            for k in ("app", "op", "actual", "actual_on_op"):
                if c[k] is not None:
                    total[k] = (total[k] or 0) + c[k]
            # the SAIL OP is complete only when every plant with an APP has an OP for every month
            if c["app"] is not None and len(c["op_months"]) < n:
                op_complete = False
            total["op_months"] |= c["op_months"]
        if not plant_rows:
            continue
        sail = _op_cmp_row(item, total, n, plant="SAIL")
        sail["op_complete"] = op_complete
        if not op_complete:
            sail["op_vs_app"] = None
        groups.append({"item": item, "rows": plant_rows, "total": sail})
    return {"plant": "SAIL", "month": month, "period": period, "months": months, "groups": groups}


_OP_XLSX_HEAD = ["APP", "OP", "Actual", "Actual ÷ APP %", "Actual ÷ OP %", "OP ÷ APP %"]
_OP_XLSX_ITEM_LABEL = {"Total Sinter": "Sinter", "Total Crude Steel": "Crude Steel"}


def _op_xlsx_sheet(ws, title, first_head, lines, note):
    """lines = [(label, row dict or None, style)], style in {'', 'group', 'total'}."""
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    thin = Side(style="thin", color="D0D7DE")
    head_fill = PatternFill("solid", fgColor="E8F0FE")
    group_fill = PatternFill("solid", fgColor="F1F3F4")
    ws["A1"] = title
    ws["A1"].font = Font(bold=True, size=13)
    ws["A2"] = note
    ws["A2"].font = Font(italic=True, size=9, color="5F6368")
    for c, h in enumerate([first_head] + _OP_XLSX_HEAD, start=1):
        cell = ws.cell(4, c, h)
        cell.font = Font(bold=True)
        cell.fill = head_fill
        cell.alignment = Alignment(horizontal="left" if c == 1 else "right", wrap_text=True)
        cell.border = Border(bottom=thin)
    r = 5
    for label, row, style in lines:
        ws.cell(r, 1, label)
        if style == "group":
            for c in range(1, 8):
                ws.cell(r, c).fill = group_fill
            ws.cell(r, 1).font = Font(bold=True)
        else:
            bold = style == "total"
            ws.cell(r, 1).font = Font(bold=bold)
            vals = [row["app"], row["op"], row["actual"], row["act_vs_app"], row["act_vs_op"], row["op_vs_app"]]
            for c, v in enumerate(vals, start=2):
                cell = ws.cell(r, c, v)
                if c <= 4:
                    cell.number_format = "#,##0.0"
                    cell.font = Font(bold=bold)
                else:
                    cell.number_format = '0.0"%"'
                    color = None if v is None else "188038" if v >= 100 else "C5221F"
                    cell.font = Font(bold=bold, color=color)
            if bold:
                for c in range(1, 8):
                    ws.cell(r, c).border = Border(top=thin)
            if row["op"] is not None and row["op_months"] < row["months"]:
                note_cell = ws.cell(r, 9, f"OP for {row['op_months']} of {row['months']} months")
                note_cell.font = Font(italic=True, size=9, color="5F6368")
        r += 1
    ws.column_dimensions["A"].width = 30
    for col in "BCDEFG":
        ws.column_dimensions[col].width = 14
    ws.column_dimensions["I"].width = 24
    ws.freeze_panes = "B5"


@app.get("/api/op-comparison/xlsx")
def op_comparison_xlsx(month: str, period: str = "month"):
    """The OP vs APP vs Actual report as .xlsx: a SAIL sheet (key items by
    plant with the SAIL total) and one sheet per plant (every unit)."""
    import io
    from openpyxl import Workbook

    sail = _op_comparison(month, "SAIL", period)
    months = sail["months"]
    mon = lambda m: _dt.date(int(m[:4]), int(m[5:7]), 1).strftime("%b %Y")
    period_label = f"{mon(months[0])} to {mon(months[-1])} (till month)" if period == "ytd" else mon(month)
    note = ("Values in '000 T (Oven Pushing in nos/day). Actual ÷ OP uses only the months with an OP; "
            "OP ÷ APP is shown only when the OP covers every month.")

    wb = Workbook()
    lines = []
    for g in sail["groups"]:
        lines.append((_OP_XLSX_ITEM_LABEL.get(g["item"], g["item"]), None, "group"))
        lines += [(f"   {r['plant']}", r, "") for r in g["rows"]]
        lines.append(("   SAIL" + ("" if g["total"].get("op_complete", True) or g["total"]["op"] is None
                                    else " (OP incomplete)"), g["total"], "total"))
    _op_xlsx_sheet(wb.active, f"SAIL: OP vs APP vs Actual, {period_label}", "Item / plant", lines, note)
    wb.active.title = "SAIL"
    for p in _FS_SAIL_8:
        data = _op_comparison(month, p, period)
        _op_xlsx_sheet(wb.create_sheet(p), f"{p}: OP vs APP vs Actual, {period_label}", "Production unit / item",
                       [(r["item"], r, "") for r in data["rows"]], note)

    buf = io.BytesIO()
    wb.save(buf)
    fname = f"OP_vs_APP_vs_Actual_{month}{'_till_month' if period == 'ytd' else ''}.xlsx"
    return Response(
        content=buf.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{fname}"', "X-Content-Type-Options": "nosniff"},
    )


# ---------------------------------------------------------------------------
# Manual production_table entry for one plant/item across a whole range of
# months in one grid (vs. /api/production-items above, which is one month's
# worth of every item for a plant) — for bulk-filling/correcting a single
# unit's history, e.g. backfilling several years of one item at once. Same
# table, same db.save_production_actual as production-entry; this is just a
# different slice/shape of the same data. See
# frontend/src/components/entry/production-range/Form.js.
# ---------------------------------------------------------------------------

@app.get("/api/production-item-range")
async def get_production_item_range(plant: str, item: str, months: str = Query(...)):
    """months: comma-separated report_months (e.g. '2024-04,2024-05,...'),
    in the order the caller wants them back. Returns the existing
    production_table value for each, null where nothing is saved yet."""
    month_list = [m.strip() for m in months.split(",") if m.strip()]
    saved = rp.get_production_actual_for_months(plant, item, month_list)
    return {
        "plant": plant,
        "item": item,
        "rows": [{"report_month": m, "value": saved.get(m)} for m in month_list],
    }


@app.post("/api/production-item-range")
async def save_production_item_range(request: ProductionRangeSaveRequest):
    saved = 0
    for entry in request.entries:
        rp.save_production_actual(entry.report_month, request.plant, request.item, entry.value)
        saved += 1
    return {"status": "success", "count": saved}


@app.get("/api/conversion-data")
async def get_conversion_data(fy_start: str = Query(...)):
    """Return Conversion (SAIL) actuals for all 12 months of a financial year."""
    try:
        y = int(fy_start)
    except ValueError:
        return {"data": {}}
    months = [
        f"{y}-04", f"{y}-05", f"{y}-06", f"{y}-07", f"{y}-08", f"{y}-09",
        f"{y}-10", f"{y}-11", f"{y}-12",
        f"{y+1}-01", f"{y+1}-02", f"{y+1}-03",
    ]
    conn = dbengine.connect()
    cur = conn.cursor()
    data = {r[0]: r[1] for r in rp.sail_conversion_by_month(cur, months)}
    conn.close()
    return {"data": {m: data.get(m) for m in months}}


@app.post("/api/conversion-entry")
async def save_conversion_entry(payload: dict):
    """Save Conversion (SAIL) monthly actuals."""
    entries = payload.get("entries", [])
    saved = 0
    for e in entries:
        month = str(e.get("month", "")).strip()
        value = e.get("value")
        if not month or value is None:
            continue
        rp.save_production_actual(month, "SAIL", "Conversion", float(value))
        saved += 1
    return {"status": "success", "saved": saved}


PRODUCTION_FY_PLANT_ORDER = ['BSP', 'DSP', 'RSP', 'BSL', 'ISP', 'ASP', 'SSP', 'VISL', 'SAIL']


@app.get("/api/techno-major-monthly")
async def techno_major_monthly(month: str = Query(...)):
    """Plant-wise MAJOR techno parameters for one month — the same values and
    definitions as page 27 of the PDF report, reshaped to
    (parameter → plant rows with for-the-month / till-the-month values).

    `months`/`fy1`/`fy2`/`fy3` (full YTD-month array + the last-3-FY totals)
    are additive fields alongside the pre-existing `month`/`till_month`/etc.
    — kept so an older consumer reading only the original fields is
    unaffected, while the new Techno Custom Report's Standard mode can show
    every column page 27 itself does."""
    data = generate_major_techno_from_db(month)
    month_labels = data.get("month_labels") or []
    sections = []
    for sec in data.get("sections", []):
        rows = []
        for r in sec.get("rows", []):
            months = r.get("months") or []
            rows.append({
                "plant":      r.get("label"),
                "unit":       r.get("unit"),
                "target":     r.get("target"),
                "month":      months[-1] if months else "",
                "till_month": r.get("cum"),
                "cply":       r.get("cply"),
                "cum_cply":   r.get("cum_cply"),
                "months":     months,
                "fy1":        r.get("fy1"),
                "fy2":        r.get("fy2"),
                "fy3":        r.get("fy3"),
            })
        sections.append({"parameter": sec.get("label"), "rows": rows})
    return {
        "month": month,
        "month_label":    month_labels[-1] if month_labels else month,
        "month_labels":   month_labels,
        "cum_label":      data.get("cum_label", ""),
        "cply_label":     data.get("cply_label", ""),
        "cum_cply_label": data.get("cum_cply_label", ""),
        "target_label":   data.get("target_label", ""),
        "fy1_label":      data.get("fy1_label", ""),
        "fy2_label":      data.get("fy2_label", ""),
        "fy3_label":      data.get("fy3_label", ""),
        "sections": sections,
    }


@app.get("/api/techno-major-verification")
async def techno_major_verification(month: str = Query(...)):
    """MAJOR page (27) parameters, Reported (stored till-month) vs Calculated
    (recomputed from this FY's monthly actuals via the same production-
    weighted rules the "Calculate Cumulative" feature uses), for every plant
    plus the SAIL rollup — flags a deviation whenever the two differ after
    rounding to that parameter's normal display precision."""
    return generate_major_techno_verification(month)


@app.get("/api/techno-major-verification/excel")
async def techno_major_verification_excel(month: str = Query(...)):
    try:
        data = generate_major_techno_verification(month)
        content = page_techno_verification_export.build_excel_bytes(data, month)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Techno verification Excel export failed: {type(e).__name__}: {e}")
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="Techno_Verification_{month}.xlsx"'},
    )


@app.get("/api/techno-major-verification/pdf")
async def techno_major_verification_pdf(month: str = Query(...)):
    import asyncio, concurrent.futures
    try:
        data = generate_major_techno_verification(month)
        html = page_techno_verification_export.build_pdf_html(data, month)
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            content = await loop.run_in_executor(pool, page_techno_verification_export.render_pdf_bytes, html)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Techno verification PDF export failed: {type(e).__name__}: {e}")
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="Techno_Verification_{month}.pdf"'},
    )


def _techno_period_payload(payload: dict):
    """Shared validation for the Custom Period endpoints below.
    Payload: {"plants": ["BSP", ..., "SAIL"], "params": ["Coke Rate", ...],
              "periods": [{"label": "Q2 FY26-27", "months": ["2026-07", ...]}]}
    `params` empty/omitted = all 12 major parameters."""
    plants = [str(p).strip().upper() for p in payload.get("plants", []) if str(p).strip()]
    if not plants:
        raise HTTPException(status_code=400, detail="At least one plant (or SAIL) is required")
    valid_plants = set(techno_period.PLANTS) | {"SAIL"}
    bad_plants = [p for p in plants if p not in valid_plants]
    if bad_plants:
        raise HTTPException(status_code=400, detail=f"Unknown plant(s): {', '.join(bad_plants)}")

    params = [str(p).strip() for p in payload.get("params", []) if str(p).strip()] or None
    if params:
        bad_params = [p for p in params if p not in techno_period.MAJOR_TECHNO_PARAM_NAMES]
        if bad_params:
            raise HTTPException(status_code=400, detail=f"Unknown parameter(s): {', '.join(bad_params)}")

    periods = payload.get("periods", [])
    if not periods:
        raise HTTPException(status_code=400, detail="At least one period is required")
    for p in periods:
        label = str(p.get("label", "")).strip()
        months = [str(m).strip() for m in p.get("months", []) if str(m).strip()]
        if not label or not months:
            raise HTTPException(status_code=400, detail="Each period needs a label and at least one month")
        p["label"], p["months"] = label, months

    return plants, params, periods


@app.post("/api/techno-custom-period")
async def techno_custom_period(payload: dict):
    """Custom Period mode of the Techno Custom Report: on-the-fly quarter /
    half-year / arbitrary-month-range figures for the same 12 major techno
    parameters page 27 shows, computed fresh (weighted average / harmonic
    mean / plain average, whichever the parameter's rule says) using Hot
    Metal or Crude Steel production during THAT period as the weight — see
    techno_period.py. The frontend resolves quarter/half/custom month lists
    client-side and posts the raw month lists here.

    build_period_report does one DB round-trip per (plant, month, unit)
    candidate — a wide selection (e.g. all plants x all 12 params x Q1-Q4 +
    H1-H2 of one FY) has been measured at ~40s. run_in_threadpool so that
    doesn't block the event loop for the whole duration (matches
    preview-months/insert-months below), and wrap in try/except like the
    export endpoints so a failure returns a real error instead of an
    unhandled 500."""
    plants, params, periods = _techno_period_payload(payload)
    try:
        return await run_in_threadpool(techno_period.build_period_report, plants, params, periods)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Techno custom-period report failed: {type(e).__name__}: {e}")


@app.post("/api/techno-custom-period/excel")
async def techno_custom_period_excel(payload: dict):
    plants, params, periods = _techno_period_payload(payload)
    try:
        data = await run_in_threadpool(techno_period.build_period_report, plants, params, periods)
        content = page_techno_custom_export.build_period_excel_bytes(data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Techno custom-period Excel export failed: {type(e).__name__}: {e}")
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="Techno_Custom_Period.xlsx"'},
    )


@app.post("/api/techno-custom-period/pdf")
async def techno_custom_period_pdf(payload: dict):
    import asyncio, concurrent.futures
    plants, params, periods = _techno_period_payload(payload)
    try:
        data = await run_in_threadpool(techno_period.build_period_report, plants, params, periods)
        html = page_techno_custom_export.build_period_pdf_html(data)
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            content = await loop.run_in_executor(pool, page_techno_custom_export.render_pdf_bytes, html)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Techno custom-period PDF export failed: {type(e).__name__}: {e}")
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="Techno_Custom_Period.pdf"'},
    )


_TRACE_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _techno_trace_payload(payload: dict):
    """Payload for the Techno Period Analysis routes:
    {"plants": [...], "params": [...], "months": ["YYYY-MM", ...]} (1-36 months)."""
    plants, params, _periods = _techno_period_payload({**payload, "periods": [{"label": "x", "months": ["x"]}]})
    months = [str(m).strip() for m in payload.get("months", []) if str(m).strip()]
    if not months or len(set(months)) > 36 or not all(_TRACE_MONTH_RE.match(m) for m in months):
        raise HTTPException(status_code=400, detail="Pick 1 to 36 months, each as YYYY-MM")
    return plants, params, sorted(set(months))


@app.post("/api/techno-period-trace")
async def techno_period_trace(payload: dict):
    """Techno Period Analysis: the 12 major parameters for any set of months,
    computed fresh, with the monthly values and HM/CS weights behind each figure."""
    plants, params, months = _techno_trace_payload(payload)
    try:
        return await run_in_threadpool(techno_period.build_period_trace, plants, params, months)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Techno period analysis failed: {type(e).__name__}: {e}")


@app.post("/api/techno-period-trace/excel")
async def techno_period_trace_excel(payload: dict):
    plants, params, months = _techno_trace_payload(payload)
    try:
        data = await run_in_threadpool(techno_period.build_period_trace, plants, params, months)
        content = page_techno_custom_export.build_trace_excel_bytes(data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Techno period analysis Excel export failed: {type(e).__name__}: {e}")
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="Techno_Period_Analysis.xlsx"'},
    )


def _techno_table_payload(payload: dict) -> dict:
    """Validate/normalize the on-screen table the Plant-wise Monthly tab
    posts for export (see page_techno_custom_export.build_table_*)."""
    columns = payload.get("columns")
    sections = payload.get("sections")
    if not isinstance(columns, list) or not columns or not isinstance(sections, list):
        raise HTTPException(status_code=400, detail="columns and sections are required")
    sections = [s for s in sections if isinstance(s, dict)]
    if len(columns) > 60 or sum(len(s.get("rows") or []) for s in sections) > 5000:
        raise HTTPException(status_code=400, detail="Table too large to export")
    return {
        "title": str(payload.get("title", "Techno Report"))[:200],
        "subtitle": str(payload.get("subtitle", ""))[:500],
        "sheet": str(payload.get("sheet", "Techno"))[:31],
        "columns": [str(c)[:100] for c in columns],
        "text_cols": max(1, min(int(payload.get("text_cols") or 1), len(columns))),
        "sections": [
            {"title": str(s.get("title", ""))[:200],
             "rows": [{"cells": ["" if c is None else str(c)[:200] for c in (r.get("cells") or [])],
                       "highlight": bool(r.get("highlight"))}
                      for r in (s.get("rows") or []) if isinstance(r, dict)]}
            for s in sections
        ],
    }


@app.post("/api/techno-table-export/excel")
async def techno_table_export_excel(payload: dict):
    table = _techno_table_payload(payload)
    try:
        content = page_techno_custom_export.build_table_excel_bytes(table)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Techno table Excel export failed: {type(e).__name__}: {e}")
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="Techno_Plant_wise.xlsx"'},
    )


@app.post("/api/techno-table-export/pdf")
async def techno_table_export_pdf(payload: dict):
    import asyncio, concurrent.futures
    table = _techno_table_payload(payload)
    try:
        html = page_techno_custom_export.build_table_pdf_html(table)
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            content = await loop.run_in_executor(pool, page_techno_custom_export.render_pdf_bytes, html)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Techno table PDF export failed: {type(e).__name__}: {e}")
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="Techno_Plant_wise.pdf"'},
    )


def _techno_custom_standard_payload(payload: dict):
    month = str(payload.get("month", "")).strip()
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        raise HTTPException(status_code=400, detail="month must be YYYY-MM")
    plants = [str(p).strip().upper() for p in payload.get("plants", []) if str(p).strip()] or None
    params = [str(p).strip() for p in payload.get("params", []) if str(p).strip()] or None
    return month, plants, params


@app.post("/api/techno-custom-standard/excel")
async def techno_custom_standard_excel(payload: dict):
    month, plants, params = _techno_custom_standard_payload(payload)
    try:
        data = generate_major_techno_from_db(month)
        data = page_techno_custom_export.filter_major_techno(data, plants, params)
        content = page_techno_custom_export.build_standard_excel_bytes(data, month)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Techno custom-standard Excel export failed: {type(e).__name__}: {e}")
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="Techno_Custom_Standard_{month}.xlsx"'},
    )


@app.post("/api/techno-custom-standard/pdf")
async def techno_custom_standard_pdf(payload: dict):
    import asyncio, concurrent.futures
    month, plants, params = _techno_custom_standard_payload(payload)
    try:
        data = generate_major_techno_from_db(month)
        data = page_techno_custom_export.filter_major_techno(data, plants, params)
        html = page_techno_custom_export.build_standard_pdf_html(data, month)
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            content = await loop.run_in_executor(pool, page_techno_custom_export.render_pdf_bytes, html)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Techno custom-standard PDF export failed: {type(e).__name__}: {e}")
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="Techno_Custom_Standard_{month}.pdf"'},
    )


@app.get("/api/production-fys")
async def list_production_fys():
    """List financial years that have actual or plan production data.
    Response: { fys: [{"fy_start": 2026, "label": "2026-27"}, ...] } (newest first)"""
    conn = dbengine.connect()
    cur = conn.cursor()
    fy_starts = set()
    for (m,) in rp.production_report_months(cur):
        year, month = int(m[:4]), int(m[5:7])
        fy_starts.add(year if month >= 4 else year - 1)
    conn.close()
    return {
        "fys": [
            {"fy_start": y, "label": f"{y}-{str(y + 1)[2:]}"}
            for y in sorted(fy_starts, reverse=True)
        ]
    }


# Items whose SAIL row on the Month-wise Production report is the sum of the
# 8 plants, matching the PDF trend pages (page7_13 TREND_PAGES 9/10/12 sum
# _SAIL_8 via _agg_months; plants that never report an item, e.g. ASP/SSP/
# VISL for Hot Metal, just contribute nothing).
_SAIL_SUM_ITEMS = ("Hot Metal", "Total Crude Steel", "Saleable Steel")


def _fill_sail_sum_rows(data: dict, months: list) -> None:
    """Set data['SAIL'][item] (actual and plan) for _SAIL_SUM_ITEMS to the
    live sum of the 8 plants for every month any of them reported. The
    separately stored 'SAIL' production rows only exist for a few months and
    go stale once a plant's figure is revised, so they are used only for
    months where no plant reported at all. Mutates `data` in place."""
    for item in _SAIL_SUM_ITEMS:
        stored = data.get("SAIL", {}).get(item, {"actual": {}, "plan": {}})
        merged = {"actual": {}, "plan": {}}
        for kind in ("actual", "plan"):
            for m in months:
                vals = [data.get(p, {}).get(item, {}).get(kind, {}).get(m) for p in _FS_SAIL_8]
                if any(v is not None for v in vals):
                    merged[kind][m] = sum(v for v in vals if v is not None)
                elif stored[kind].get(m) is not None:
                    merged[kind][m] = stored[kind][m]
        if merged["actual"] or merged["plan"]:
            data.setdefault("SAIL", {})[item] = merged


def _fill_sail_fs_plan(data: dict, months: list) -> None:
    """Finished Steel's SAIL plan: live sum of the 8 plants for months where
    all of them have a plan figure, else the stored SAIL plan — the same rule
    the Finished Steel actual already follows (see _production_fy_data)."""
    live = {}
    for m in months:
        vals = [data.get(p, {}).get("Finished Steel", {}).get("plan", {}).get(m) for p in _FS_SAIL_8]
        if all(v is not None for v in vals):
            live[m] = sum(vals)
    if live:
        fs = data.setdefault("SAIL", {}).setdefault("Finished Steel", {"actual": {}, "plan": {}})
        fs["plan"].update(live)


def _fill_hm_to_pcm(data: dict, pcm_rows) -> None:
    """Add the Key Parameters manual entry 'HM Sent to PCM/Sand Pit/Dry Pit'
    ('000 T) as an item row of each plant, plus 'HM Sent to SMS' = Hot Metal
    minus that entry. The entry already includes HM sent to ASP (DSP), so ASP
    is not subtracted again; a month with no entry stays blank. pcm_rows:
    (plant, month, techno_json) of the "General" unit. Mutates `data` in place."""
    for plant, month, techno_json in pcm_rows:
        try:
            value = float(json.loads(techno_json).get("month", {}).get("hm_to_pcm_sandpit_drypit"))
        except (TypeError, ValueError):   # not entered / not a number
            continue
        entry = data.setdefault(plant, {}).setdefault(
            "HM Sent to PCM/Sand Pit/Dry Pit", {"actual": {}, "plan": {}})
        entry["actual"][month] = value
        hm = data[plant].get("Hot Metal", {}).get("actual", {}).get(month)
        if hm is not None:
            sms = data[plant].setdefault("HM Sent to SMS", {"actual": {}, "plan": {}})
            sms["actual"][month] = round(hm - value, 3)


def _production_fy_data(fy_start: int) -> dict:
    """Month-wise production for a financial year: all plants, all items,
    actual and plan side by side. Shared by the JSON endpoint and the
    Excel/PDF export endpoints below."""
    months = [f"{fy_start}-{m:02d}" for m in range(4, 13)] + \
             [f"{fy_start + 1}-{m:02d}" for m in range(1, 4)]

    conn = dbengine.connect()
    cur = conn.cursor()
    # data[plant][item] = {"actual": {month: val}, "plan": {month: val}}
    data = {}
    for measure, key in (("actual", "actual"), ("abp", "plan")):
        for plant, item, month, value in rp.fy_rows_excluding_header(cur, measure, months):
            item = normalize_item_name(item, plant)
            entry = data.setdefault(plant, {}).setdefault(item, {"actual": {}, "plan": {}})
            entry[key][month] = value
    _fill_hm_to_pcm(data, rt.unit_plants_months_rows(
        cur, "General", ["BSP", "DSP", "RSP", "BSL", "ISP"], months))
    conn.close()

    # Finished Steel's SAIL row is a separately-stored snapshot that goes
    # stale whenever a constituent plant's own figure is corrected or added
    # after the fact — mirrors page7_13.py's _live_sum_or_sail_fallback.
    # Prefer a live sum of the 8 plants for months where all of them have
    # data; otherwise leave the stored SAIL value (or blank) untouched, since
    # a silently-partial sum would be less complete than the historical
    # snapshot for older/incomplete months. Only touches an FY that already
    # has a SAIL row (or a fully-computable live sum for at least one month)
    # — doesn't spawn a SAIL section out of nothing for an FY that has none.
    _fs_live = {}
    for m in months:
        plant_vals = [data.get(p, {}).get("Finished Steel", {}).get("actual", {}).get(m) for p in _FS_SAIL_8]
        if all(v is not None for v in plant_vals):
            _fs_live[m] = sum(plant_vals)
    if "SAIL" in data or _fs_live:
        sail_fs = data.setdefault("SAIL", {}).setdefault("Finished Steel", {"actual": {}, "plan": {}})
        sail_fs["actual"].update(_fs_live)

    _fill_sail_fs_plan(data, months)

    # Hot Metal / Crude Steel / Saleable Steel: SAIL = sum of the 8 plants.
    _fill_sail_sum_rows(data, months)

    def plant_key(p):
        try:
            return (PRODUCTION_FY_PLANT_ORDER.index(p), p)
        except ValueError:
            return (len(PRODUCTION_FY_PLANT_ORDER), p)

    plants = []
    for plant in sorted(data.keys(), key=plant_key):
        items = []
        for item in sorted(data[plant].keys(), key=production_item_sort_key):
            entry = data[plant][item]
            items.append({
                "item_name": item,
                "actual": {m: entry["actual"].get(m) for m in months},
                "plan": {m: entry["plan"].get(m) for m in months},
            })
        plants.append({"plant": plant, "items": items})

    return {
        "fy_start": fy_start,
        "fy_label": f"{fy_start}-{str(fy_start + 1)[2:]}",
        "months": months,
        "plants": plants,
    }


def _annual_value(item_name: str, values: dict, months: list):
    """One FY's figure from its months: the sum, or for a daily-rate item
    (page_production_fy_export.is_rate_item) the average weighted by the
    days in each month. None when no month has a value."""
    pts = [(m, values[m]) for m in months if values.get(m) is not None]
    if not pts:
        return None
    if not page_production_fy_export.is_rate_item(item_name):
        return sum(v for _, v in pts)
    days = [calendar.monthrange(int(m[:4]), int(m[5:7]))[1] for m, _ in pts]
    return sum(v * d for (_, v), d in zip(pts, days)) / sum(days)


def _production_annual_data(end_fy: int, years: int = 12) -> dict:
    """Year-wise production: the Month-wise Production data (all plants, all
    items) of the `years` FYs ending at end_fy, each FY aggregated by
    _annual_value. Same shape as _production_fy_data with FYs in place of
    months ("months" holds the FY keys, "labels" their headings), plus
    "plan_cmp": the plan over only the months that have an actual, for
    % of plan. FYs with no data at all are left out; a part year is
    labelled with its month range."""
    periods, labels, rows = [], {}, {}
    for fy in range(end_fy - years + 1, end_fy + 1):
        d = _production_fy_data(fy)
        if not d["plants"]:
            continue
        key = d["fy_label"]
        reported = [m for m in d["months"]
                    if any(it["actual"].get(m) is not None for p in d["plants"] for it in p["items"])]
        label = key
        if reported and len(reported) < 12:
            ml = page_production_fy_export.month_label
            label = f"{key} ({ml(reported[0])[:3]}–{ml(reported[-1])[:3]})"
        periods.append(key)
        labels[key] = label
        for p in d["plants"]:
            for it in p["items"]:
                name, act, plan = it["item_name"], it["actual"], it["plan"]
                e = rows.setdefault(p["plant"], {}).setdefault(name, {"actual": {}, "plan": {}, "plan_cmp": {}})
                e["actual"][key] = _annual_value(name, act, d["months"])
                e["plan"][key] = _annual_value(name, plan, d["months"])
                e["plan_cmp"][key] = _annual_value(name, plan, [m for m in d["months"] if act.get(m) is not None])

    def plant_key(p):
        try:
            return (PRODUCTION_FY_PLANT_ORDER.index(p), p)
        except ValueError:
            return (len(PRODUCTION_FY_PLANT_ORDER), p)

    plants = [{"plant": plant, "items": [
        {"item_name": item, **{k: {fy: e[k].get(fy) for fy in periods} for k in ("actual", "plan", "plan_cmp")}}
        for item, e in sorted(rows[plant].items(), key=lambda kv: production_item_sort_key(kv[0]))
    ]} for plant in sorted(rows, key=plant_key)]
    first, last = (periods[0], periods[-1]) if periods else ("", "")
    return {
        "end_fy": end_fy,
        "fy_label": f"{first} to {last}" if periods else "",
        "months": periods,
        "labels": labels,
        "plants": plants,
        "view": "annual",
    }


@app.get("/api/production-fy")
async def get_production_fy(fy_start: int = Query(...)):
    return _production_fy_data(fy_start)


@app.get("/api/production-annual")
async def get_production_annual(end_fy: int = Query(...)):
    return _production_annual_data(end_fy)


@app.get("/api/production-annual/{kind}")
async def production_annual_export(kind: str, end_fy: int = Query(...), mode: str = Query("actual")):
    if kind not in ("excel", "pdf"):
        raise HTTPException(status_code=404, detail="Not found")
    if mode not in ("actual", "plan"):
        raise HTTPException(status_code=400, detail="mode must be 'actual' or 'plan'")
    data = _production_annual_data(end_fy)
    fname = f"Production_Annual_{data['months'][-1] if data['months'] else end_fy}_{mode}"
    if kind == "excel":
        return Response(
            content=page_production_fy_export.build_excel_bytes(data, mode),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{fname}.xlsx"'},
        )
    import concurrent.futures
    html = page_production_fy_export.build_pdf_html(data, mode)
    loop = asyncio.get_event_loop()
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        content = await loop.run_in_executor(pool, page_production_fy_export.render_pdf_bytes, html)
    return Response(content=content, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{fname}.pdf"'})


@app.get("/api/production-fy/excel")
async def production_fy_excel(fy_start: int = Query(...), mode: str = Query("actual")):
    if mode not in ("actual", "plan"):
        raise HTTPException(status_code=400, detail="mode must be 'actual' or 'plan'")
    data = _production_fy_data(fy_start)
    content = page_production_fy_export.build_excel_bytes(data, mode)
    fname = f"Production_{data['fy_label']}_{mode}.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@app.get("/api/production-fy/pdf")
async def production_fy_pdf(fy_start: int = Query(...), mode: str = Query("actual")):
    if mode not in ("actual", "plan"):
        raise HTTPException(status_code=400, detail="mode must be 'actual' or 'plan'")
    import asyncio, concurrent.futures
    data = _production_fy_data(fy_start)
    html = page_production_fy_export.build_pdf_html(data, mode)
    loop = asyncio.get_event_loop()
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        content = await loop.run_in_executor(pool, page_production_fy_export.render_pdf_bytes, html)
    fname = f"Production_{data['fy_label']}_{mode}.pdf"
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


# ---------------------------------------------------------------------------
# Hot Metal / Crude Steel / Finished Steel / Saleable Steel -- FY-wise or
# calendar-year-wise trend, selectable by plant group (frontend:
# /reports/production-trend)
# ---------------------------------------------------------------------------

@app.get("/api/production-trend/groups")
async def get_production_trend_groups():
    return {"groups": page_production_trend.list_groups()}


@app.get("/api/production-trend")
async def get_production_trend(basis: str = Query("fy"), group: str = Query("sail5")):
    if basis not in ("fy", "cy"):
        raise HTTPException(status_code=400, detail="basis must be 'fy' or 'cy'")
    try:
        return page_production_trend.get_trend_data(basis, group)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ---------------------------------------------------------------------------
# Special Steel — month-wise, plant-wise Order vs Actual Despatch (FY report)
# ---------------------------------------------------------------------------

SPECIAL_STEEL_FY_PLANTS = ["BSP", "DSP", "RSP", "BSL", "ISP", "SSPs"]


def _special_steel_fy_data(fy_start: int) -> dict:
    """Month-wise, plant-wise Special Steel Order Qty vs Actual Despatch for
    a financial year, plus a computed SAIL total row. Mirrors
    _production_fy_data's shape/conventions above."""
    months = [f"{fy_start}-{m:02d}" for m in range(4, 13)] + \
             [f"{fy_start + 1}-{m:02d}" for m in range(1, 4)]
    conn = dbengine.connect()
    cur = conn.cursor()
    try:
        # data[plant][month] = {"order": val, "actual": val}
        data = {p: {m: {"order": None, "actual": None} for m in months} for p in SPECIAL_STEEL_FY_PLANTS}
        for plant, month, order_qty, actual_despatch in rss.fy_plant_month_sums(
                cur, months, SPECIAL_STEEL_FY_PLANTS):
            data[plant][month] = {"order": order_qty, "actual": actual_despatch}

        # SSPs carries no real order-book rows in special_steel_orders — its
        # actual despatch is derived from production_table instead, same as
        # page 24 (see _ssps_special_steel's docstring).
        for month in months:
            data["SSPs"][month]["actual"] = _ssps_special_steel(cur, [month])
    finally:
        conn.close()

    plants = [
        {
            "plant": plant,
            "order": {m: data[plant][m]["order"] for m in months},
            "actual": {m: data[plant][m]["actual"] for m in months},
        }
        for plant in SPECIAL_STEEL_FY_PLANTS
    ]

    # SAIL = sum of all plants above, treating missing values as 0; a month
    # stays blank only if none of the plants have any data for it at all.
    sail_order, sail_actual = {}, {}
    for m in months:
        order_vals = [data[p][m]["order"] for p in SPECIAL_STEEL_FY_PLANTS]
        actual_vals = [data[p][m]["actual"] for p in SPECIAL_STEEL_FY_PLANTS]
        sail_order[m] = sum(v for v in order_vals if v is not None) if any(v is not None for v in order_vals) else None
        sail_actual[m] = sum(v for v in actual_vals if v is not None) if any(v is not None for v in actual_vals) else None
    plants.append({"plant": "SAIL", "order": sail_order, "actual": sail_actual})

    return {
        "fy_start": fy_start,
        "fy_label": f"{fy_start}-{str(fy_start + 1)[2:]}",
        "months": months,
        "plants": plants,
    }


@app.get("/api/special-steel-fys")
async def list_special_steel_fys():
    """List financial years that have Special Steel order-book data.
    Response: { fys: [{"fy_start": 2026, "label": "2026-27"}, ...] } (newest first)"""
    conn = dbengine.connect()
    cur = conn.cursor()
    fy_starts = set()
    for (m,) in rss.order_months(cur):
        year, month = int(m[:4]), int(m[5:7])
        fy_starts.add(year if month >= 4 else year - 1)
    conn.close()
    return {
        "fys": [
            {"fy_start": y, "label": f"{y}-{str(y + 1)[2:]}"}
            for y in sorted(fy_starts, reverse=True)
        ]
    }


@app.get("/api/special-steel-fy")
async def get_special_steel_fy(fy_start: int = Query(...)):
    return _special_steel_fy_data(fy_start)


@app.get("/api/special-steel-fy/excel")
async def special_steel_fy_excel(fy_start: int = Query(...)):
    data = _special_steel_fy_data(fy_start)
    content = page_special_steel_fy_export.build_excel_bytes(data)
    fname = f"SpecialSteel_{data['fy_label']}.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@app.get("/api/special-steel-fy/pdf")
async def special_steel_fy_pdf(fy_start: int = Query(...)):
    import asyncio, concurrent.futures
    data = _special_steel_fy_data(fy_start)
    html = page_special_steel_fy_export.build_pdf_html(data)
    loop = asyncio.get_event_loop()
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        content = await loop.run_in_executor(pool, page_special_steel_fy_export.render_pdf_bytes, html)
    fname = f"SpecialSteel_{data['fy_label']}.pdf"
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


# ---------------------------------------------------------------------------
# SAIL "1 page report" — Table A (Sales) / Table D (Stock) extraction
# ---------------------------------------------------------------------------

@app.post("/api/sail-1page/preview")
async def sail_1page_preview(file: UploadFile = File(...), month: str = Form(...)):
    """Extract Sales + Stock tables from a SAIL 1-page-report workbook for
    review. Returns previews only — nothing is written to the DB."""
    import shutil, tempfile, sys
    sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "excel_extractors")))

    temp_dir = os.path.join(os.path.dirname(__file__), "temp")
    os.makedirs(temp_dir, exist_ok=True)
    suffix = os.path.splitext(file.filename)[1]
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=temp_dir) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name
        import sail_sales_stock_extractor as _sss_mod
        return _sss_mod.extract_preview(tmp_path, month)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Extraction failed: {type(e).__name__}: {e}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except Exception:
                pass


@app.post("/api/sail-1page/confirm")
async def sail_1page_confirm(payload: dict):
    """Save user-confirmed Sales/Stock rows: sales_rows -> sail_sales_table
    (data_json, verbatim — see sail_sales_stock_extractor.py for why nothing
    is computed), stock_rows -> sail_stock_snapshot_table."""
    month = payload.get("report_month")
    if not month:
        raise HTTPException(status_code=400, detail="report_month is required")

    conn = dbengine.connect()
    cur = conn.cursor()
    try:
        saved_sales = saved_stock = 0
        for r in payload.get("sales_rows", []):
            item = r.get("item_name")
            data = r.get("data")
            if not item or not data or all(v is None for v in data.values()):
                continue
            rst.upsert_sales(cur, month, item, json.dumps(data))
            saved_sales += 1

        for r in payload.get("stock_rows", []):
            item = r.get("item_name")
            snap = r.get("snapshot_date")
            val = r.get("value")
            if not item or not snap or val is None:
                continue
            rst.upsert_stock_snapshot(cur, snap, item, val)
            saved_stock += 1

        note = payload.get("sales_note")
        if note:
            rtx.upsert_sail_sales_note(cur, month, note)

        conn.commit()
    finally:
        conn.close()
    return {"saved_sales": saved_sales, "saved_stock": saved_stock}


@app.get("/api/sail-1page-report")
async def sail_1page_report(month: str = Query(...)):
    """Download the combined SAIL '1 page report' (.xlsx) — Sales (Table A)
    and Stock (Table D) from sail_sales_table/sail_stock_snapshot_table
    (see /api/sail-1page/confirm), Production (Table B) and Techno-Economic
    Parameters (Table C) computed fresh from production_table/techno data."""
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        raise HTTPException(status_code=400, detail="month must be YYYY-MM")
    try:
        content = build_one_page_report_bytes(month)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"1-page report generation failed: {e}")
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="1_page_report_{month}.xlsx"'},
    )


@app.post("/api/steel-sector-performance/preview")
async def steel_sector_performance_preview(file: UploadFile = File(...), month: str = Form(...)):
    """Extract every table + text section from the monthly PIB 'Indian Steel
    Sector Performance' release for review. Returns a preview only —
    nothing is written to the DB."""
    import shutil, tempfile, sys
    sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "excel_extractors")))

    temp_dir = os.path.join(os.path.dirname(__file__), "temp")
    os.makedirs(temp_dir, exist_ok=True)
    suffix = os.path.splitext(file.filename)[1]
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=temp_dir) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name
        import pdf_extractor_steel_sector_performance as _ssp_mod
        result = _ssp_mod.extract_preview(tmp_path, month)
        result["source_file"] = file.filename
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Extraction failed: {type(e).__name__}: {e}")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except Exception:
                pass


@app.post("/api/steel-sector-performance/preview-url")
async def steel_sector_performance_preview_url(payload: dict):
    """Extract every table + text section from the monthly PIB 'Indian
    Steel Sector Performance' release given its PressReleasePage.aspx URL
    (no file upload) — same preview shape as the PDF-upload endpoint above,
    so the frontend's review/edit/save flow is identical either way."""
    url = (payload.get("url") or "").strip()
    html = payload.get("html") or ""
    month = (payload.get("month") or "").strip()
    if not url and not html.strip():
        raise HTTPException(status_code=400, detail="url or html is required")
    if not month:
        raise HTTPException(status_code=400, detail="month is required")

    import sys
    sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "excel_extractors")))
    try:
        import html_extractor_steel_sector_performance as _ssp_html_mod
        if html.strip():
            # The page's HTML pasted in (PIB unreachable from the server) —
            # parsed as-is, nothing fetched.
            result = _ssp_html_mod.extract_preview_from_html(html, month, source_url=url or None)
            result["source_file"] = url or "PIB release (pasted HTML)"
        else:
            result = _ssp_html_mod.extract_preview_from_url(url, month)
            result["source_file"] = url
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        import requests
        if isinstance(e, requests.exceptions.RequestException):
            raise HTTPException(
                status_code=400,
                detail=(f"Could not fetch that URL after 3 tries ({e}). PIB may be slow or "
                        "unreachable — try again, or paste the page's HTML instead."))
        raise HTTPException(status_code=500, detail=f"Extraction failed: {type(e).__name__}: {e}")


@app.post("/api/steel-sector-performance/confirm")
async def steel_sector_performance_confirm(payload: dict):
    """Save the user-confirmed extraction: the whole preview dict (tables +
    text_sections + production_overview_1a_items etc.) archived verbatim as
    one JSON blob per report_month in steel_sector_performance_table — see
    that table's comment in db.py for why nothing is reshaped here."""
    month = payload.get("report_month")
    if not month:
        raise HTTPException(status_code=400, detail="report_month is required")

    source_file = payload.pop("source_file", "") or ""
    import datetime as _dt
    now = _dt.datetime.now().isoformat()

    conn = dbengine.connect()
    cur = conn.cursor()
    try:
        rmisc.upsert_steel_sector_performance(cur, month, json.dumps(payload), source_file, now)
        conn.commit()
    finally:
        conn.close()
    return {"status": "ok", "report_month": month}


@app.get("/api/pmix-fy-report")
async def pmix_fy_report(fy_start: int = Query(...)):
    """Download the year-wise, month-wise Pmix report (.xlsx) for a
    financial year — Report_format/pmix.xlsx format. Rows come from
    page_pmix_fy_report.compute_pmix_fy_rows() per FY month — this report's
    own mapping, independent of the JPC report's Pmix sheet."""
    try:
        content = build_pmix_fy_report_bytes(fy_start)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Pmix FY report generation failed: {e}")
    fy_label = f"{fy_start}-{str(fy_start + 1)[2:]}"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="Pmix_{fy_label}.xlsx"'},
    )


@app.get("/api/production-query-meta")
async def production_query_meta():
    """Plants and available months for the ad-hoc production query page
    (union of production_table and production_plan_table).
    Response: { plants: [...], months: ["2026-06", ...] } (months newest first)"""
    conn = dbengine.connect()
    cur = conn.cursor()
    plants, months = set(), set()
    for plant, month in rp.production_plants_and_months(cur):
        plants.add(plant)
        months.add(month)
    conn.close()

    def plant_key(p):
        try:
            return (PRODUCTION_FY_PLANT_ORDER.index(p), p)
        except ValueError:
            return (len(PRODUCTION_FY_PLANT_ORDER), p)

    return {
        "plants": sorted(plants, key=plant_key),
        "months": sorted(months, reverse=True),
    }


@app.get("/api/production-query-items")
async def production_query_items(plants: str = Query(...)):
    """Distinct (normalized) item names per plant, e.g. ?plants=BSP,RSP.
    Union of actual and plan tables so plan-only units are selectable too.
    Response: { items: {plant: [item, ...]} } in process order."""
    plant_list = [p.strip() for p in plants.split(",") if p.strip()]
    conn = dbengine.connect()
    cur = conn.cursor()
    items = {}
    for plant in plant_list:
        names = set()
        for measure in ("actual", "abp"):
            names.update(normalize_item_name(r[0], plant)
                         for r in rp.distinct_items(cur, measure, plant))
        items[plant] = sorted(names, key=production_item_sort_key)
    conn.close()
    return {"items": items}


def _production_query_data(start: str, end: str, units: list) -> dict:
    """Month-wise plan (APP) and actual for user-selected plant/unit pairs.
    units: [{"plant": "BSP", "item": "BF#8"}, ...]
    Response: {months, series: [{plant, item, plan: {m: v}, actual: {m: v}}]}
    Values are rounded to 3 decimals. Shared by the JSON endpoint and the
    Excel/PDF export endpoints below."""
    if start > end:
        start, end = end, start

    months = []
    y, m = int(start[:4]), int(start[5:7])
    # Generous backstop only (production_table alone spans 2000-present, and
    # plan data reaches a year ahead) — not a realistic range limit. At 120
    # this silently truncated any query over ~10 years, dropping the tail of
    # the range (e.g. the current FY's plan months) with no error shown.
    while f"{y}-{m:02d}" <= end and len(months) < 600:
        months.append(f"{y}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)

    wanted = []
    seen = set()
    for u in units:
        plant = str(u.get("plant", "")).strip()
        item = normalize_item_name(str(u.get("item", "")).strip(), plant)
        if plant and item and (plant, item) not in seen:
            seen.add((plant, item))
            wanted.append((plant, item))

    series = [{"plant": p, "item": i, "plan": {}, "actual": {}} for p, i in wanted]
    index = {key: s for key, s in zip(wanted, series)}
    plant_set = sorted({p for p, _ in wanted})

    # Units whose ABP plan has no direct row and is instead split into
    # sub-items (normalized names). E.g. BSP SMS-3's plan is stored per
    # caster grade — sum them wherever the unit has no direct plan row.
    PLAN_SOURCE_ALIASES = {
        ("BSP", "SMS-3"): {"SMS-3 Billet105", "SMS-3 Billet150", "SMS-3 BLOOM(CV1&2)"},
    }

    # Stored 'SAIL' rows are 5-integrated-plant totals written by the report
    # pipeline; months it hasn't written yet (e.g. the latest month) are
    # computed on the fly by summing the member plants. Stored rows win.
    SAIL_MEMBER_PLANTS = ["BSP", "DSP", "RSP", "BSL", "ISP"]
    sail_items = {i for p, i in wanted if p == "SAIL"}

    if wanted and months:
        query_plants = sorted(set(plant_set) | (set(SAIL_MEMBER_PLANTS) if sail_items else set()))
        alias_plan = {k: {} for k in index if k in PLAN_SOURCE_ALIASES}
        member_sums = {"actual": {}, "plan": {}}  # {(item, month): sum over 5 plants}
        conn = dbengine.connect()
        cur = conn.cursor()
        for measure, key in (("actual", "actual"), ("abp", "plan")):
            for plant, item, month, value in rp.rows_for_months_plants(cur, measure, months, query_plants):
                norm = normalize_item_name(item, plant)
                s = index.get((plant, norm))
                if s is not None and value is not None:
                    s[key][month] = round(float(value), 3)
                if key == "plan" and value is not None:
                    for (t_plant, t_item), srcs in PLAN_SOURCE_ALIASES.items():
                        if plant == t_plant and norm in srcs and (t_plant, t_item) in alias_plan:
                            ap = alias_plan[(t_plant, t_item)]
                            ap[month] = ap.get(month, 0.0) + float(value)
                if value is not None and norm in sail_items and plant in SAIL_MEMBER_PLANTS:
                    ms = member_sums[key]
                    ms[(norm, month)] = ms.get((norm, month), 0.0) + float(value)
        conn.close()
        # Fill summed sub-item plans only where no direct plan row exists
        for target, ap in alias_plan.items():
            s = index[target]
            for month, v in ap.items():
                if month not in s["plan"]:
                    s["plan"][month] = round(v, 3)
        # Fill SAIL gaps from member-plant sums (stored SAIL rows take precedence)
        for item in sail_items:
            s = index[("SAIL", item)]
            for key in ("actual", "plan"):
                for month in months:
                    if month not in s[key] and (item, month) in member_sums[key]:
                        s[key][month] = round(member_sums[key][(item, month)], 3)

    return {"months": months, "series": series}


def _validate_query_range(payload: dict):
    start = str(payload.get("start", ""))
    end = str(payload.get("end", ""))
    if not re.fullmatch(r"\d{4}-\d{2}", start) or not re.fullmatch(r"\d{4}-\d{2}", end):
        raise HTTPException(status_code=400, detail="start/end must be YYYY-MM")
    return start, end


@app.post("/api/production-query")
async def production_query(payload: dict):
    """Month-wise plan (APP) and actual for user-selected plant/unit pairs.
    Payload: {"start": "2026-04", "end": "2026-06",
              "units": [{"plant": "BSP", "item": "BF#8"}, ...]}"""
    start, end = _validate_query_range(payload)
    return _production_query_data(start, end, payload.get("units", []))


@app.post("/api/production-query/excel")
async def production_query_excel(payload: dict):
    """Excel download of the ad-hoc production query result, aggregated per
    payload['view'] ('month' | 'quarter' | 'year', default 'month')."""
    import traceback as tb
    start, end = _validate_query_range(payload)
    view = str(payload.get("view", "month"))
    if view not in ("month", "quarter", "year"):
        raise HTTPException(status_code=400, detail="view must be 'month', 'quarter' or 'year'")
    try:
        data = _production_query_data(start, end, payload.get("units", []))
        content = page_production_query_export.build_excel_bytes(data, view)
    except Exception as e:
        detail = f"Production query Excel export failed: {type(e).__name__}: {e}\n{tb.format_exc()}"
        print(detail)
        raise HTTPException(status_code=500, detail=detail)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="Production_Query_{start}_to_{end}.xlsx"'},
    )


@app.post("/api/production-query/pdf")
async def production_query_pdf(payload: dict):
    """PDF download of the ad-hoc production query result, aggregated per
    payload['view'] ('month' | 'quarter' | 'year', default 'month')."""
    import asyncio, concurrent.futures
    import traceback as tb
    start, end = _validate_query_range(payload)
    view = str(payload.get("view", "month"))
    if view not in ("month", "quarter", "year"):
        raise HTTPException(status_code=400, detail="view must be 'month', 'quarter' or 'year'")
    try:
        data = _production_query_data(start, end, payload.get("units", []))
        html = page_production_query_export.build_pdf_html(data, view)
        loop = asyncio.get_event_loop()
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            content = await loop.run_in_executor(pool, page_production_query_export.render_pdf_bytes, html)
    except Exception as e:
        detail = f"Production query PDF export failed: {type(e).__name__}: {e}\n{tb.format_exc()}"
        print(detail)
        raise HTTPException(status_code=500, detail=detail)
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="Production_Query_{start}_to_{end}.pdf"'},
    )


@app.get("/api/finished-steel-report")
async def finished_steel_report(fy_start: Optional[int] = Query(None),
                                item: Optional[str] = Query(None)):
    """Download a production item, month-wise and unit(plant)-wise (.csv) —
    every report_month's production_table figure per plant, plus the SAIL
    total column. `item` is one of the keys in page_finished_steel_report.ITEMS
    (default 'Finished Steel'). Full history by default; pass fy_start to
    scope the download to one financial year instead."""
    resolved = resolve_finished_steel_item(item)
    try:
        content = build_finished_steel_report_csv(fy_start, resolved)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"{resolved} report generation failed: {e}")
    slug = resolved.lower().replace(" ", "_")
    filename = (
        f"{slug}_FY{fy_start}-{str(fy_start + 1)[2:]}.csv" if fy_start is not None
        else f"{slug}_month_plant_wise.csv"
    )
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/finished-steel-fys")
async def list_finished_steel_fys_endpoint(item: Optional[str] = Query(None)):
    """List financial years that have at least one figure for `item`
    (default 'Finished Steel').
    Response: { fys: [{"fy_start": 2026, "label": "2026-27"}, ...] } (newest first)"""
    return {"fys": list_finished_steel_fys(resolve_finished_steel_item(item))}


@app.get("/api/finished-steel-report/fy")
async def finished_steel_report_fy(fy_start: int = Query(...),
                                   item: Optional[str] = Query(None)):
    """One financial year's figures for `item` (default 'Finished Steel'),
    month-wise/plant-wise, for the on-screen table (see
    page_finished_steel_report.build_finished_steel_fy_data)."""
    return build_finished_steel_fy_data(fy_start, resolve_finished_steel_item(item))


# ---------------------------------------------------------------------------
# Monthly D.O. Letter — "Monthly performance of SAIL" + Annexure A/B (Crude
# Steel / Finished Steel, plant-wise) + the companion Ministry "Monthly DO
# Annexure" workbook. See page_do_letter.py.
# ---------------------------------------------------------------------------

@app.get("/api/do-letter/docx")
async def do_letter_docx(month: str = Query(...)):
    """Download the Monthly D.O. Letter (.docx) for `month` (reports that
    month's performance — the letter itself is due the 1st of the
    following month). Format-matched against the reference template."""
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        raise HTTPException(status_code=400, detail="month must be YYYY-MM")
    try:
        content = build_do_letter_docx_bytes(month)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"D.O. Letter generation failed: {e}")
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="DO_{month}_Monthly_Performance.docx"'},
    )


@app.get("/api/do-letter/annexure-xlsx")
async def do_letter_annexure_xlsx(month: str = Query(...)):
    """Download the Monthly DO Annexure workbook (.xlsx) for `month` — Part
    A rows 1-2 (Crude/Finished Steel) populated from the DB; everything else
    (no data source here) stays exactly as the template shows."""
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        raise HTTPException(status_code=400, detail="month must be YYYY-MM")
    try:
        content = build_do_annexure_xlsx_bytes(month)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"DO Annexure generation failed: {e}")
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="Monthly_DO_Annexure_{month}.xlsx"'},
    )


@app.get("/api/do-letter/remarks")
async def get_do_letter_remarks(month: str = Query(...)):
    """Remarks already entered for `month`'s Annexure-A/B tables, grouped by
    item — {"Crude Steel": {plant: remark}, "Finished Steel": {plant: remark}}."""
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        raise HTTPException(status_code=400, detail="month must be YYYY-MM")
    conn = dbengine.connect()
    cur = conn.cursor()
    try:
        rows = rtx.do_letter_remark_rows(cur, month)
        out = {"Crude Steel": {}, "Finished Steel": {}}
        for item_name, plant_name, remark in rows:
            out.setdefault(item_name, {})[plant_name] = remark or ""
        return out
    finally:
        conn.close()


@app.post("/api/steel-bulletin/docx")
async def steel_bulletin_docx(payload: dict):
    """Inputs for Steel Bulletin (3.1 Performance) as .docx. The page posts
    the table it shows: {month, title, heading, intro, unit, header, rows}."""
    month = payload.get("month", "")
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        raise HTTPException(status_code=400, detail="month must be YYYY-MM")
    if not payload.get("header") or not isinstance(payload.get("rows"), list):
        raise HTTPException(status_code=400, detail="header and rows are required")
    try:
        content = build_steel_bulletin_docx_bytes(payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Steel Bulletin generation failed: {e}")
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="Steel_Bulletin_SAIL_{month}.docx"'},
    )


@app.get("/api/cmd-monthly-report/data")
async def cmd_monthly_report_data(month: str = Query(...)):
    """CMD Office "SAIL: Monthly Activity Report" — production paragraphs and
    the DB-backed best-ever-<month> suggestions. See page_cmd_monthly_report.py."""
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        raise HTTPException(status_code=400, detail="month must be YYYY-MM")
    return await run_in_threadpool(generate_cmd_report_data, month)


@app.post("/api/cmd-monthly-report/docx")
async def cmd_monthly_report_docx(payload: dict):
    """Body: {month, best_ever: [str] | null, events: [str], concerns: str}.
    best_ever null = the DB suggestions."""
    month = payload.get("month", "")
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        raise HTTPException(status_code=400, detail="month must be YYYY-MM")
    try:
        content = await run_in_threadpool(
            build_cmd_report_docx_bytes, month,
            payload.get("best_ever"), payload.get("events"), payload.get("concerns"))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Monthly Activity Report generation failed: {e}")
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="SAIL_Monthly_Activity_Report_{month}.docx"'},
    )


@app.post("/api/do-letter/remarks")
async def save_do_letter_remarks(payload: dict):
    """Upsert one or more remarks ahead of the 1st-of-month letter run.
    Body: {"report_month": "2026-07", "remarks": [{"item_name": "Crude Steel",
    "plant_name": "RSP", "remark": "..."}]}. An empty remark string deletes
    the row (so a cleared textbox doesn't leave a stale empty row behind)."""
    report_month = payload.get("report_month", "")
    if not re.fullmatch(r"\d{4}-\d{2}", report_month):
        raise HTTPException(status_code=400, detail="report_month must be YYYY-MM")
    entries = payload.get("remarks", [])
    conn = dbengine.connect()
    cur = conn.cursor()
    try:
        saved = 0
        for e in entries:
            item_name = str(e.get("item_name", "")).strip()
            plant_name = str(e.get("plant_name", "")).strip()
            remark = str(e.get("remark", "")).strip()
            if not item_name or not plant_name:
                continue
            if remark:
                rtx.upsert_do_letter_remark(cur, report_month, item_name, plant_name, remark)
            else:
                rtx.delete_do_letter_remark(cur, report_month, item_name, plant_name)
            saved += 1
        conn.commit()
    finally:
        conn.close()
    return {"saved": saved}


# ---------------------------------------------------------------------------
# Quarterly Board Note — .docx for any FY and quarter, plus the per-plant
# manual narrative it merges in. See page_board_note.py.
# ---------------------------------------------------------------------------

def _parse_board_note_period(fy: str, quarter) -> int:
    """Validate an (fy, quarter) pair from a query string or JSON body;
    returns the quarter as an int or raises a 400."""
    if not re.fullmatch(r"\d{4}-\d{2}", str(fy)):
        raise HTTPException(status_code=400, detail="fy must be YYYY-YY")
    try:
        q = int(quarter)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="quarter must be 1-4")
    if q not in (1, 2, 3, 4):
        raise HTTPException(status_code=400, detail="quarter must be 1-4")
    return q


@app.get("/api/board-note/docx")
async def board_note_docx(fy: str = Query(...), quarter: str = Query(...)):
    """Download the quarterly Board Note (.docx) for `fy` and `quarter` (1-4)."""
    q = _parse_board_note_period(fy, quarter)
    try:
        content = generate_board_note_docx_bytes(fy, q)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Board Note generation failed: {e}")
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="BoardNote_{fy}_Q{q}.docx"'},
    )


@app.get("/api/board-note/annexures")
def board_note_annexures_download(fy: str = Query(...), quarter: str = Query(...),
                                  annex: str = Query("all"), fmt: str = Query("pdf")):
    """The Board Note's annexures for `fy`/`quarter`, from the DB:
    annex = all | I | II | III | IV, fmt = pdf | xlsx. See
    board_note_annexures.py. A plain def, so FastAPI runs the DB work and
    the Playwright render in its threadpool."""
    q = _parse_board_note_period(fy, quarter)
    which = board_note_annexures.ANNEXURES if annex == "all" else (annex,)
    if any(a not in board_note_annexures.ANNEXURES for a in which):
        raise HTTPException(status_code=400, detail="annex must be all, I, II, III or IV")
    if fmt not in ("pdf", "xlsx"):
        raise HTTPException(status_code=400, detail="fmt must be pdf or xlsx")
    try:
        if fmt == "xlsx":
            content = board_note_annexures.build_xlsx(fy, q, which)
            media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        else:
            content = board_note_annexures.render(board_note_annexures.build(fy, q, which))
            media = "application/pdf"
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Annexure generation failed: {e}")
    name = "Annexures" if annex == "all" else f"Annexure-{annex}"
    return Response(content=content, media_type=media,
                    headers={"Content-Disposition": f'attachment; filename="BoardNote_{name}_{fy}_Q{q}.{fmt}"'})


@app.get("/api/board-note/manual-text")
async def get_board_note_manual_text(fy: str = Query(...), quarter: str = Query(...)):
    """Manual narrative already entered for `fy`/`quarter` —
    {plant: {field: text}} with fields additional_highlights and why_narrative."""
    q = _parse_board_note_period(fy, quarter)
    out = {}
    for (plant, field), text in board_note_manual_text.get_manual_text(fy, q).items():
        out.setdefault(plant, {})[field] = text
    return out


@app.post("/api/board-note/manual-text")
async def save_board_note_manual_text(payload: dict):
    """Upsert or delete manual narrative. Body: {"report_fy": "2026-27",
    "quarter": 2, "entries": [{"plant": "BSP", "field": "why_narrative",
    "text": "..."}]}. An empty text deletes that row."""
    q = _parse_board_note_period(payload.get("report_fy", ""), payload.get("quarter", ""))
    saved = board_note_manual_text.save_manual_text(payload["report_fy"], q, payload.get("entries", []))
    return {"saved": saved}


@app.get("/api/jpc-report")
async def jpc_report(month: str = Query(...)):
    """Download the monthly JPC report (.xlsx) — Pmix report, spl stl Report,
    Sinter and MoU report sheets, month Actual vs CPLY Actual, built from
    production_table. See page_jpc_report.py for exactly which items are
    populated vs left blank (no DB source yet)."""
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        raise HTTPException(status_code=400, detail="month must be YYYY-MM")
    try:
        content = build_jpc_report_bytes(month)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"JPC report generation failed: {e}")
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="JPC_report_{month}.xlsx"'},
    )


@app.get("/api/stock-data")
async def get_stock_data(plant: str = Query(...), stock_month: str = Query(...)):
    """Return all stock entries for a plant + stock_month."""
    conn = dbengine.connect()
    cur = conn.cursor()
    rows = [{"item_type": r[0], "stock_type": r[1] or "", "stock": r[2]}
            for r in rst.plant_month_rows(cur, plant, stock_month)]
    conn.close()
    return {"plant": plant, "stock_month": stock_month, "data": rows}


@app.post("/api/stock-entry")
async def save_stock_entry_manual(payload: dict):
    """Upsert one or more stock entries manually. Values must be in '000T."""
    entries = payload.get("entries", [])
    saved = 0
    for e in entries:
        plant      = str(e.get("plant", "")).strip()
        stock_month = str(e.get("stock_month", "")).strip()
        item_type  = str(e.get("item_type", "")).strip()
        stock_type = str(e.get("stock_type", "")).strip()
        stock      = e.get("stock")
        if not plant or not stock_month or not item_type:
            continue
        rst.save_stock_entry(stock_month, plant, item_type, stock_type,
                            float(stock) if stock is not None else None)
        saved += 1
    return {"status": "success", "saved": saved,
            "message": f"Saved {saved} opening stock entry/entries."}


@app.get("/api/techno-targets")
async def get_techno_targets(fy: str = Query("2026-27")):
    """
    Return SAIL consolidated techno plan/targets for the given FY.
    Migration endpoint: Uses new techno_sail_plan structure.
    Response: { fy, data: {param: value} }
    """
    try:
        plan_data = rt.get_sail_techno_plan(fy)
        return {"fy": fy, "data": plan_data}
    except Exception as e:
        return {"fy": fy, "data": {}, "error": str(e)}


@app.post("/api/techno-targets")
async def save_techno_targets(payload: dict):
    """
    Save SAIL consolidated techno plan/targets.
    Migration endpoint: Uses new techno_sail_plan structure.
    Payload: { fy: str, data: {param: value} }
    """
    try:
        fy = payload.get("fy", "")
        data = payload.get("data", {})

        if not fy:
            raise ValueError("fy is required")

        rt.save_sail_techno_plan(fy, data)

        return {"status": "success", "fy": fy, "saved": len(data)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# Plant registry and unit-type catalogue
# ---------------------------------------------------------------------------

@app.get("/api/plant-units")
async def api_plant_units(plant_code: str = Query(None), unit_type: str = Query(None)):
    """
    Return plant_units rows.  Filter by plant_code and/or unit_type.
    Response: { units: [{unit_id, plant_code, unit_type, unit_name, display_label, is_shop}] }
    """
    from plant_registry import get_plant_units
    units = get_plant_units(plant_code=plant_code, unit_type=unit_type)
    return {"units": units}


@app.get("/api/param-types")
async def api_param_types(unit_type: str = Query(None)):
    """
    Return techno_param_types rows (standard parameter catalogue per unit type).
    Response: { param_types: [{type_id, unit_type, param_name, unit_of_meas, agg_method, sort_order}] }
    """
    from plant_registry import get_param_types
    pts = get_param_types(unit_type=unit_type)
    return {"param_types": pts}


# ---------------------------------------------------------------------------
# Techno manual data entry
# ---------------------------------------------------------------------------

@app.get("/api/production-records")
async def get_production_records():
    """Return best/2nd-best production stats by month, quarter, half, and top-5 years."""
    try:
        return generate_records()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/techno-records")
def get_techno_records():
    """Best / 2nd-best techno-economic parameter per calendar month, plant-wise
    + SAIL: the Major 12 Parameters and BF-wise Iron Making parameters
    (page_techno_records.py). Plain `def` - the first build runs page 27's
    generator once per FY, so it belongs in the threadpool."""
    import page_techno_records
    try:
        return page_techno_records.generate_techno_records()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/techno-best-periods")
def get_techno_best_periods():
    """Top 3 months ever and top 3 financial years (March cumulative) per
    techno parameter, plant-wise + SAIL - same rows as /api/techno-records."""
    import page_techno_records
    try:
        return page_techno_records.generate_techno_best_periods()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/techno-best-plants")
def get_techno_best_plants():
    """Per techno parameter, the 3 best plants / shops / furnaces by their own
    best month and best year (March cumulative)."""
    import page_techno_records
    try:
        return page_techno_records.generate_techno_best_plants()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/best-period-records")
async def get_best_period_records(
    start_mon: int = Query(..., ge=1, le=12),
    end_mon: int = Query(..., ge=1, le=12),
    scope: str = Query("sail5"),
    items: str = Query("major"),
):
    """Best 5 financial years for a caller-defined month window (Apr→Mar FY
    order), per item, for a SAIL group aggregate or per plant. See
    page_records.generate_best_period."""
    try:
        return generate_best_period(start_mon, end_mon, scope, items)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/techno-groups")
async def get_techno_groups():
    """Known-broken legacy endpoint, pending a decision.

    It listed groups from techno_param_group, which no longer exists, so it
    has always failed with an unhandled error (500 "Internal Server Error").
    That response is kept without touching the DB."""
    raise RuntimeError("/api/techno-groups: techno_param_group no longer exists")


@app.get("/api/techno-monthly-data")
async def get_techno_monthly_data(group_code: str = Query(...), month: str = Query(...)):
    """Legacy endpoint: params came from techno_param / techno_actuals, which
    no longer exist, so the result has always been empty. Kept as such."""
    return {
        "group_code": group_code,
        "month": month,
        "sections": [],
    }


@app.post("/api/techno-manual-save")
async def save_techno_manual(payload: dict):
    """
    Legacy manual techno save.
    Payload: { group_code, month, rows: [{param_id, actual, till_month_actual, clear}] }

    Values went to techno_actuals, which no longer exists; the write errors
    were swallowed, so a row with a value was reported as saved and a clear
    as not cleared, while nothing was stored. That response is kept without
    touching the DB.
    """
    month = payload.get("month", "")
    rows = payload.get("rows", [])
    if not month or not rows:
        raise HTTPException(status_code=400, detail="month and rows are required")

    def _flt(x):
        try:
            return float(x) if x not in (None, "", "–", "-") else None
        except (ValueError, TypeError):
            return None

    saved = 0
    cleared = 0
    for r in rows:
        if r.get("param_id") is None:
            continue
        if r.get("clear", False):
            continue
        if _flt(r.get("actual")) is None and _flt(r.get("till_month_actual")) is None:
            continue
        saved += 1

    return {
        "status": "success",
        "saved": saved,
        "cleared": cleared,
        "message": f"Saved {saved} value(s), cleared {cleared} value(s) for {month}.",
    }


@app.get("/api/sail-sms-params")
def get_sail_sms_params(month: str = Query(..., description="YYYY-MM")):
    """
    Legacy SAIL consolidated SMS parameters (Hot Metal / Scrap Consumption).

    The values came from techno_actuals / techno_param, which no longer
    exist, so sail_params has always been empty: {"month": month,
    "sail_params": {}}. A month that is not "YYYY-MM" still fails (500), as
    before. Kept as such without touching the DB.
    """
    year, month_num = month.split('-')
    int(year), int(month_num)
    return {"month": month, "sail_params": {}}


# ---------------------------------------------------------------------------
# IPT (Inter-Plant Transfer) data entry
# ---------------------------------------------------------------------------

@app.get("/api/ipt-items")
def get_ipt_items():
    conn = dbengine.connect()
    cur  = conn.cursor()
    items = [r[0] for r in ript.items(cur)]
    conn.close()
    return {"items": items}


@app.get("/api/ipt-entries")
def get_ipt_entries(month: str = Query(..., description="YYYY-MM")):
    conn = dbengine.connect()
    cur  = conn.cursor()
    rows = [
        {"item": r[0], "from_plant": r[1], "to_plant": r[2],
         "unit": r[3], "sort_order": r[4] if r[4] is not None else 0,
         "plan": r[5], "actual": r[6],
         "plan_tonnage": r[7], "actual_tonnage": r[8]}
        for r in ript.entry_rows(cur, month)
    ]
    conn.close()
    return {"month": month, "rows": rows}


# The IPT data-entry page (frontend/src/app/data-entry/ipt/page.js) only
# ever offers these plants in its from/to dropdowns — enforced here too so
# a direct API call can't smuggle an arbitrary string into from_plant/
# to_plant, which ends up rendered as an SVG node label on the IPT Status
# report (see page_ipt.py's _item_sankey_svg / page_prod_by_process.py's
# _sankey_svg).
_IPT_PLANTS = {'BSP', 'DSP', 'ISP', 'RSP', 'BSL', 'ASP', 'SSP', 'VISL', 'CFP'}


def _check_ipt_plants(*plants):
    bad = [p for p in plants if p not in _IPT_PLANTS]
    if bad:
        raise HTTPException(status_code=400, detail=f"Unknown plant(s): {', '.join(bad)}")


@app.post("/api/ipt-entry")
async def save_ipt_entry_api(payload: dict):
    month = payload.get("month", "")
    if not month:
        raise HTTPException(status_code=400, detail="month is required")

    def _flt(v):
        try:
            return float(v) if v not in (None, "", "-", "--") else None
        except (ValueError, TypeError):
            return None

    try:
        _check_ipt_plants(payload["from_plant"], payload["to_plant"])
        ript.save_ipt_entry(
            month=month,
            item=payload["item"],
            from_plant=payload["from_plant"],
            to_plant=payload["to_plant"],
            unit=payload.get("unit", "T"),
            sort_order=int(payload.get("sort_order") or 0),
            plan=_flt(payload.get("plan")),
            actual=_flt(payload.get("actual")),
            plan_tonnage=_flt(payload.get("plan_tonnage")),
            actual_tonnage=_flt(payload.get("actual_tonnage")),
        )
        return {"status": "ok", "message": "Saved."}
    except KeyError as e:
        raise HTTPException(status_code=400, detail=f"Missing field: {e}")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/ipt-entries/bulk")
async def save_ipt_entries_bulk(payload: dict):
    """Save many IPT routes for a month in one call. Each entry may carry
    orig_item/orig_from_plant/orig_to_plant (the key it was loaded under) —
    if the key changed, the old row is deleted before the new key is upserted,
    so editing item/from/to in place doesn't leave an orphan record behind."""
    month = payload.get("month", "")
    if not month:
        raise HTTPException(status_code=400, detail="month is required")
    entries = payload.get("entries", [])

    def _flt(v):
        try:
            return float(v) if v not in (None, "", "-", "--") else None
        except (ValueError, TypeError):
            return None

    saved = 0
    try:
        for e in entries:
            item = (e.get("item") or "").strip()
            from_plant = e.get("from_plant") or ""
            to_plant = e.get("to_plant") or ""
            if not item or not from_plant or not to_plant or from_plant == to_plant:
                continue
            _check_ipt_plants(from_plant, to_plant)

            orig_item = e.get("orig_item")
            orig_from = e.get("orig_from_plant")
            orig_to = e.get("orig_to_plant")
            if orig_item and (orig_item != item or orig_from != from_plant or orig_to != to_plant):
                ript.delete_ipt_entry(month, orig_item, orig_from, orig_to)

            ript.save_ipt_entry(
                month=month, item=item, from_plant=from_plant, to_plant=to_plant,
                unit=e.get("unit", "T"), sort_order=int(e.get("sort_order") or 0),
                plan=_flt(e.get("plan")), actual=_flt(e.get("actual")),
                plan_tonnage=_flt(e.get("plan_tonnage")), actual_tonnage=_flt(e.get("actual_tonnage")),
            )
            saved += 1
        return {"status": "ok", "saved": saved, "skipped": len(entries) - saved}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/ipt-delete")
async def delete_ipt_entry_api(payload: dict):
    month      = payload.get("month", "")
    item       = payload.get("item", "")
    from_plant = payload.get("from_plant", "")
    to_plant   = payload.get("to_plant", "")
    if not all([month, item, from_plant, to_plant]):
        raise HTTPException(status_code=400, detail="month, item, from_plant, to_plant required")
    ript.delete_ipt_entry(month, item, from_plant, to_plant)
    return {"status": "ok", "message": "Deleted."}


# ---------------------------------------------------------------------------
# IPT — month-wise, item/route-wise Plan vs Actual (FY report)
# ---------------------------------------------------------------------------

def _ipt_fy_data(fy_start: int) -> dict:
    """Month-wise Plan vs Actual for every item + From->To route, for a
    financial year. Mirrors _special_steel_fy_data's shape/conventions."""
    months = [f"{fy_start}-{m:02d}" for m in range(4, 13)] + \
             [f"{fy_start + 1}-{m:02d}" for m in range(1, 4)]
    conn = dbengine.connect()
    cur = conn.cursor()
    try:
        # union of routes seen across the FY, keeping first-appearance order
        routes = ript.routes(cur, months)

        val_map = {(item, frm, to, rm): (plan, actual)
                   for item, frm, to, rm, plan, actual in ript.plan_actual_rows(cur, months)}
    finally:
        conn.close()

    sections, by_item = [], {}
    for item, frm, to, unit, _ in routes:
        plan_by_month, actual_by_month = {}, {}
        for m in months:
            p, a = val_map.get((item, frm, to, m), (None, None))
            plan_by_month[m] = p
            actual_by_month[m] = a
        row = {
            "from": frm, "to": to, "unit": unit,
            "plan": plan_by_month, "actual": actual_by_month,
        }
        if item not in by_item:
            by_item[item] = {"item": item, "routes": []}
            sections.append(by_item[item])
        by_item[item]["routes"].append(row)

    # Same process-order convention as page_ipt.py's IPT Status report page.
    sections.sort(key=lambda sec: (_IPT_ITEM_RANK.get(sec["item"], len(_IPT_ITEM_ORDER)), sec["item"]))

    return {
        "fy_start": fy_start,
        "fy_label": f"{fy_start}-{str(fy_start + 1)[2:]}",
        "months": months,
        "sections": sections,
    }


@app.get("/api/ipt-fys")
async def list_ipt_fys():
    """List financial years that have IPT data.
    Response: { fys: [{"fy_start": 2026, "label": "2026-27"}, ...] } (newest first)"""
    conn = dbengine.connect()
    cur = conn.cursor()
    fy_starts = set()
    for (m,) in ript.report_months(cur):
        year, month = int(m[:4]), int(m[5:7])
        fy_starts.add(year if month >= 4 else year - 1)
    conn.close()
    return {
        "fys": [
            {"fy_start": y, "label": f"{y}-{str(y + 1)[2:]}"}
            for y in sorted(fy_starts, reverse=True)
        ]
    }


@app.get("/api/ipt-fy")
async def get_ipt_fy(fy_start: int = Query(...)):
    return _ipt_fy_data(fy_start)


# ---------------------------------------------------------------------------
# "Special Steel Plants Physical Performance" — the report data + its two
# editor surfaces. See page_special_steel_physical.py and
# scripts/migrate_add_special_steel_physical.sql.
# ---------------------------------------------------------------------------

def _latest_report_month() -> str:
    conn = dbengine.connect()
    cur = conn.cursor()
    row = rp.latest_actual_month(cur)
    conn.close()
    return (row[0] if row and row[0] else _dt.date.today().strftime("%Y-%m"))


@app.get("/api/special-steel-physical")
def api_special_steel_physical(report_month: str = Query(default="")):
    return generate_special_steel_physical(report_month or _latest_report_month())


@app.get("/api/special-steel-physical/grid")
def api_ss_physical_grid(financial_year: str = Query(...)):
    """Editable grid for one FY as prev-FY / cur-FY:
    { plant, series, series_label, capacity_kt, best_actual_kt, best_year,
      remark, history: {fy: actual_kt}, prev_app_kt, prev_actual_kt, abp_kt }."""
    cur_start = int(financial_year[:4])
    prev_fy = f"{cur_start - 1}-{cur_start % 100:02d}"
    history_fys = [f"{y}-{(y + 1) % 100:02d}"
                   for y in range(page_special_steel_physical.HISTORY_START_FY_YEAR, cur_start - 1)]
    meta, perf = rss.get_ss_phys_perf()
    rows = []
    for (plant, series), m in sorted(meta.items(), key=lambda kv: kv[1]["sort_order"]):
        rows.append({
            "plant": plant, "series": series,
            "series_label": page_special_steel_physical._SERIES_LABEL.get(series, series),
            "capacity_kt": m["capacity_kt"], "best_actual_kt": m["best_actual_kt"],
            "best_year": m["best_year"], "remark": m["remark"],
            "history": {fy: perf.get((fy, plant, series, "actual")) for fy in history_fys},
            "prev_app_kt": perf.get((prev_fy, plant, series, "plan")),
            "prev_actual_kt": perf.get((prev_fy, plant, series, "actual")),
            "abp_kt": perf.get((financial_year, plant, series, "plan")),
        })
    return {
        "financial_year": financial_year, "prev_fy": prev_fy,
        "history_fys": history_fys, "rows": rows,
        "notes": [{"sort_order": so, "note_text": t} for so, t in rtx.get_ss_phys_notes(financial_year)],
    }


@app.post("/api/special-steel-physical/grid")
async def api_ss_physical_grid_save(payload: dict):
    """Save the grid editor. payload:
      { financial_year, prev_fy,
        meta:  [{plant, series, capacity_kt, best_actual_kt, best_year, remark}],
        perf:  [{financial_year, plant, series, metric, value_kt}],
        notes: [{sort_order, note_text}] }"""
    fy = payload.get("financial_year")
    if not fy:
        raise HTTPException(status_code=400, detail="financial_year is required")

    def _f(v):
        try:
            return float(v) if v not in (None, "", "-") else None
        except (ValueError, TypeError):
            return None

    if payload.get("meta"):
        # sort_order is owned by the seed, not the editor — preserve it.
        cur_meta, _ = rss.get_ss_phys_perf()
        rss.save_ss_phys_meta([{
            "plant": r["plant"], "series": r["series"],
            "capacity_kt": _f(r.get("capacity_kt")), "best_actual_kt": _f(r.get("best_actual_kt")),
            "best_year": (r.get("best_year") or "").strip() or None,
            "remark": (r.get("remark") or "").strip() or None,
            "sort_order": cur_meta.get((r["plant"], r["series"]), {}).get("sort_order", 0),
        } for r in payload["meta"]])
    if payload.get("perf"):
        rss.save_ss_phys_perf([{
            "financial_year": r["financial_year"], "plant": r["plant"], "series": r["series"],
            "metric": r["metric"], "value_kt": _f(r.get("value_kt")),
        } for r in payload["perf"]])
    if payload.get("notes") is not None:
        rtx.save_ss_phys_notes(fy, payload["notes"])
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# "Rail Production & Dispatch from BSP" (page 18.5) — the report data + its
# data-entry editor. See page_rail_report.py and
# scripts/migrate_add_rail_report.sql.
# ---------------------------------------------------------------------------

@app.get("/api/rail-report")
def api_rail_report(report_month: str = Query(default="")):
    return generate_rail_report(report_month or _latest_report_month())


@app.get("/api/rail-report/grid")
def api_rail_report_grid(month: str = Query(..., description="YYYY-MM")):
    """Editable single-month grid: {metric, label, value, note} for the 9
    entered metrics of one month, plus the standing footer remarks (shared
    across every month). The report sums an FY's months."""
    saved = {r["metric"]: r for r in rmisc.rail_report_monthly_rows(month, month)}
    rows = [
        {"metric": code, "label": page_rail_report.RAW_METRIC_LABEL[code],
         "value": saved.get(code, {}).get("value"), "note": saved.get(code, {}).get("note")}
        for code in page_rail_report.RAW_METRIC_CODES
    ]
    return {
        "month": month,
        "rows": rows,
        "notes": [{"sort_order": so, "note_text": t} for so, t in rtx.get_rail_report_notes()],
    }


@app.post("/api/rail-report/grid")
async def api_rail_report_grid_save(payload: dict):
    """Save the grid editor. payload:
      { month, rows: [{metric, value, note}], notes: [{sort_order, note_text}] }"""
    month = payload.get("month")
    if not month:
        raise HTTPException(status_code=400, detail="month is required")

    def _f(v):
        try:
            return float(v) if v not in (None, "", "-") else None
        except (ValueError, TypeError):
            return None

    if payload.get("rows") is not None:
        try:
            rmisc.save_rail_report_month(month, [{
                "metric": r["metric"], "value": _f(r.get("value")),
                "note": (r.get("note") or "").strip() or None,
            } for r in payload["rows"]], None)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
    if payload.get("notes") is not None:
        rtx.save_rail_report_notes(payload["notes"])
    return {"status": "ok"}


def _rail_item_months(first: str, last: str) -> list:
    for m in (first, last):
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", m or ""):
            raise HTTPException(status_code=400, detail="from and to must be YYYY-MM")
    if first > last:
        raise HTTPException(status_code=400, detail="from must not be after to")
    months, m = [], first
    while m <= last:
        months.append(m)
        m = month_utils.shift_month(m, 1)
    if len(months) > 120:
        raise HTTPException(status_code=400, detail="at most 120 months at a time")
    return months


@app.get("/api/rail-report/item")
def api_rail_report_item(metric: str = Query(...), first: str = Query(..., alias="from"),
                         last: str = Query(..., alias="to")):
    """One entered metric over a month range: {metric, label, metrics, months:
    [{month, value, note}]} (months with nothing saved have null value/note)."""
    if metric not in page_rail_report.RAW_METRIC_LABEL:
        raise HTTPException(status_code=400, detail=f"unknown metric {metric}")
    months = _rail_item_months(first, last)
    saved = {r["report_month"]: r for r in rmisc.rail_report_monthly_rows(first, last) if r["metric"] == metric}
    return {
        "metric": metric, "label": page_rail_report.RAW_METRIC_LABEL[metric],
        "metrics": [{"code": c, "label": page_rail_report.RAW_METRIC_LABEL[c]} for c in page_rail_report.RAW_METRIC_CODES],
        "months": [{"month": m, "value": saved.get(m, {}).get("value"), "note": saved.get(m, {}).get("note")}
                   for m in months],
    }


@app.post("/api/rail-report/item")
async def api_rail_report_item_save(payload: dict):
    """payload: {metric, months: [{month, value, note}]}. Only this metric's
    entries for the listed months change; a blank month is removed."""
    metric = payload.get("metric")
    if metric not in page_rail_report.RAW_METRIC_LABEL:
        raise HTTPException(status_code=400, detail=f"unknown metric {metric}")

    def _f(v):
        try:
            return float(v) if v not in (None, "", "-") else None
        except (ValueError, TypeError):
            raise HTTPException(status_code=400, detail=f"not a number: {v}")

    rows = payload.get("months") or []
    months = _rail_item_months(min(r["month"] for r in rows), max(r["month"] for r in rows)) if rows else []
    try:
        rmisc.save_rail_report_metric(metric, [{
            "report_month": r["month"], "value": _f(r.get("value")),
            "note": (r.get("note") or "").strip() or None} for r in rows], None)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"status": "ok", "months": len(months)}


# ---------------------------------------------------------------------------
# "Details of Rakes Detention Plant Wise" (RAKE_DETENTION_* pages) — the
# report data + its data-entry editor. See page_rake_detention.py and
# scripts/migrate_add_rake_detention.sql.
#
# Two independent editable pieces, each with its own GET/POST pair:
#   - master: the row registry (plant/section/commodity/wagon type/
#     freetime) — the "add a new wagon type for a plant later" provision.
#     Edited far less often than the monthly figures, so it's a separate
#     save action rather than bundled into the month grid below.
#   - grid: one report_month's monthly detail values (keyed against
#     whatever master rows currently exist) plus that month's
#     "Improvement" summary figures — the two things that actually change
#     every reporting cycle.
# ---------------------------------------------------------------------------

@app.get("/api/rake-detention/master")
def api_rake_detention_master():
    """Every master row (active and retired — the editor needs to see and
    reactivate a retired wagon type, unlike the report generator which only
    ever reads active_only=True)."""
    return {"rows": rrk.get_rake_detention_master(active_only=False)}


@app.post("/api/rake-detention/master")
def api_rake_detention_master_save(payload: dict):
    """Insert (no id) or update (id given) one master row. payload is the
    row itself: {id?, plant, section, commodity, wagon_type, row_label,
    is_total, direction, freetime_hours, freetime_effective_from,
    sort_order, is_active}."""
    for field in ("plant", "section", "row_label"):
        if not payload.get(field):
            raise HTTPException(status_code=400, detail=f"{field} is required")
    row_id = rrk.save_rake_detention_master_row(payload)
    return {"status": "ok", "id": row_id}


@app.post("/api/rake-detention/master/deactivate")
def api_rake_detention_master_deactivate(payload: dict):
    """payload: {id} — retires a wagon type without deleting its history."""
    master_id = payload.get("id")
    if not master_id:
        raise HTTPException(status_code=400, detail="id is required")
    rrk.deactivate_rake_detention_master_row(master_id)
    return {"status": "ok"}


@app.get("/api/rake-detention/grid")
def api_rake_detention_grid(report_month: str = Query(...)):
    """Editable single-month grid: every active master row alongside that
    row's report_month value (blank if not yet entered), plus the same
    month's 9-period x 6-plant "Improvement" summary figures."""
    master_rows = rrk.get_rake_detention_master(active_only=True)
    monthly = rrk.get_rake_detention_monthly(report_month, master_ids=[r["id"] for r in master_rows])
    summary_data = rrk.get_rake_detention_summary(report_month)
    from page_rake_detention import PERIOD_ROWS, SUMMARY_PLANTS, _period_row_labels
    labels = _period_row_labels(report_month)
    return {
        "report_month": report_month,
        "rows": [
            {**r, "value_hours": monthly.get(r["id"])}
            for r in master_rows
        ],
        "summary_period_rows": [
            {"code": code, "row_kind": row_kind, "label": labels[code]}
            for code, row_kind in PERIOD_ROWS
        ],
        "summary_plants": SUMMARY_PLANTS,
        "summary": [
            {"period_row": code, "plant": p, "value": summary_data.get(code, {}).get(p)}
            for code, _ in PERIOD_ROWS for p in SUMMARY_PLANTS
        ],
    }


@app.post("/api/rake-detention/extract-pdf")
async def api_rake_detention_extract_pdf(
    file: UploadFile = File(...),
    report_month: str = Form(...),
):
    """Alternate, faster way to fill the month grid above: upload the same
    monthly "Average Plant Detention Report" PDF the Rail Movement Cell
    already emails out, get back a preview (matched against the current
    Wagon Types registry by wagon type + commodity — see page_rake_detention_
    pdf_extractor.py's module docstring), and let the frontend prefill
    the grid/summary editors from it for review before Save. Never writes
    to the DB itself — the existing grid/summary Save actions above still
    own that."""
    import shutil
    import tempfile

    temp_dir = os.path.join(os.path.dirname(__file__), "temp")
    os.makedirs(temp_dir, exist_ok=True)
    suffix = os.path.splitext(file.filename or "")[1] or ".pdf"
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix, dir=temp_dir) as tmp:
            shutil.copyfileobj(file.file, tmp)
            tmp_path = tmp.name

        import page_rake_detention_pdf_extractor as _rd_pdf
        try:
            result = _rd_pdf.extract_rake_detention_pdf(tmp_path, report_month)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        return result
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)


@app.post("/api/rake-detention/grid")
async def api_rake_detention_grid_save(payload: dict):
    """Save the month grid editor. payload:
      { report_month, monthly: [{master_id, value_hours}],
        summary: [{period_row, plant, value}] }"""
    report_month = payload.get("report_month")
    if not report_month:
        raise HTTPException(status_code=400, detail="report_month is required")

    def _f(v):
        try:
            return float(v) if v not in (None, "", "-") else None
        except (ValueError, TypeError):
            return None

    if payload.get("monthly"):
        rrk.save_rake_detention_monthly(report_month, [{
            "master_id": r["master_id"], "value_hours": _f(r.get("value_hours")),
        } for r in payload["monthly"]])
    if payload.get("summary"):
        rrk.save_rake_detention_summary(report_month, [{
            "period_row": r["period_row"], "plant": r["plant"], "value": _f(r.get("value")),
        } for r in payload["summary"]])
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# "Ready Reckoner" (Annexure-1: 5 ISPs / Annexure-2: 3 SSPs) — the report
# data. Capacity/product-mix are structured plain data (no HTML/markup —
# see db.py's own comment above _READY_RECKONER_COLS, 2026-09-21), edited
# exclusively via the dedicated /data-entry/ready-reckoner form; the
# /report live preview (ReadyReckonerTemplate.js) only displays them
# read-only now. The process-flow diagram upload is still preview-only
# (that page has no plant image to show it against). See page_ready_
# reckoner.py and scripts/migrate_ready_reckoner_structured.sql.
#
# Deliberately NOT month-scoped: reads/writes go straight to
# ready_reckoner_pages regardless of request.month, unlike every other
# save endpoint in this file. Both write routes are role-checked
# server-side (Depends(_auth.require_editor_or_admin)) — the frontend also
# hides the edit affordance for a non-editor session, but that's a UX
# nicety, not the actual access control.
# ---------------------------------------------------------------------------

@app.get("/api/ready-reckoner")
def api_ready_reckoner_list():
    """All 8 plants' current content, for the live preview."""
    return {"rows": rmisc.get_ready_reckoner_pages()}


@app.post("/api/ready-reckoner/{plant_code}")
def api_ready_reckoner_save(plant_code: str, payload: dict, user: dict = Depends(_auth.require_editor_or_admin)):
    """payload: {capacity_rows?, product_mix_headers?, product_mix_rows?,
    product_mix_caption?} — plain data only (see db.py's own comment above
    _READY_RECKONER_COLS), any subset; a field simply absent from the
    payload (not just empty) is left untouched (see db.
    save_ready_reckoner_content)."""
    rmisc.save_ready_reckoner_content(
        plant_code,
        capacity_rows=payload.get("capacity_rows"),
        product_mix_headers=payload.get("product_mix_headers"),
        product_mix_rows=payload.get("product_mix_rows"),
        product_mix_caption=payload.get("product_mix_caption"),
        updated_by=user.get("email") or "",
    )
    return {"status": "ok"}


@app.post("/api/ready-reckoner/{plant_code}/image")
async def api_ready_reckoner_image(
    plant_code: str, file: UploadFile = File(...), user: dict = Depends(_auth.require_editor_or_admin),
):
    """Replaces the process-flow diagram for one plant."""
    dest = page_ready_reckoner.image_path_for(plant_code, file.filename or "diagram.png")
    contents = await file.read()
    with open(dest, "wb") as f:
        f.write(contents)
    rmisc.save_ready_reckoner_image(plant_code, dest, user.get("email") or "")
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# "Annexure-3 : 5 ISPs Major Units Records" — Daily best-ever production
# record, editable going forward via /data-entry/major-unit-daily. Same
# "deliberately NOT month-scoped" shape as Ready Reckoner just above:
# reads/writes go straight to major_unit_daily_record regardless of
# request.month. Annual/Monthly are never editable here — they're always
# computed live from production_table (see page_major_unit_records.py).
# See db.py's own comment above major_unit_daily_record and
# scripts/migrate_add_major_unit_daily_record.sql.
# ---------------------------------------------------------------------------

@app.get("/api/major-unit-daily/{plant_code}")
def api_major_unit_daily_get(plant_code: str):
    """This plant's registry (label/unit_of_measure, in display order) each
    merged with its current Daily record, if any — the /data-entry form's
    row list. A registry unit with no saved row yet comes back with
    value/record_date/remarks all null. `history`: the records it replaced,
    newest first (read-only on the form)."""
    saved = {r["unit_label"]: r for r in rmisc.get_major_unit_daily_records(plant_code)}
    # shortcut: reads every plant's history to use one; fine at a few hundred rows
    history = rmisc.get_major_unit_daily_history_all().get(plant_code.upper(), {})
    rows = []
    for i, unit in enumerate(page_major_unit_records.registry_for(plant_code)):
        row = saved.get(unit["label"])
        rows.append({
            "unit_label": unit["label"],
            "unit_of_measure": unit["unit"],
            "value": row["value"] if row else None,
            "record_date": row["record_date"] if row else None,
            "remarks": row["remarks"] if row else None,
            "sort_order": i,
            "history": [{k: h[k] for k in ("value", "record_date", "remarks", "updated_by")}
                        for h in history.get(unit["label"], [])],
        })
    return {"plant_code": plant_code, "rows": rows}


@app.post("/api/major-unit-daily/{plant_code}")
def api_major_unit_daily_save(plant_code: str, payload: dict, user: dict = Depends(_auth.require_editor_or_admin)):
    """payload: {rows: [{unit_label, value, record_date, remarks}, ...]} —
    one row per registry unit (unit_label must match page_major_unit_
    records.registry_for(plant_code) exactly); sort_order is taken from
    each row's position in the registry, same as the backfill script."""
    registry_order = {u["label"]: i for i, u in enumerate(page_major_unit_records.registry_for(plant_code))}
    for row in payload.get("rows", []):
        label = row.get("unit_label")
        if label not in registry_order:
            continue
        unit = next(u for u in page_major_unit_records.registry_for(plant_code) if u["label"] == label)
        rmisc.save_major_unit_daily_record(
            plant_code=plant_code, unit_label=label, value=row.get("value"),
            unit_of_measure=unit["unit"], record_date=row.get("record_date"),
            remarks=row.get("remarks"), sort_order=registry_order[label],
            updated_by=user.get("email") or "",
        )
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# "Movement of Key Prices - International" (page 2.41) + "India Macro
# Economic Indicators" (page 2.42) — the report data + a combined
# data-entry editor for next month's figures. See page_market_prices.py,
# page_macro_indicators.py and scripts/migrate_add_market_intel.sql.
# ---------------------------------------------------------------------------

@app.get("/api/market-prices")
def api_market_prices(report_month: str = Query(default="")):
    return generate_market_prices(report_month or _latest_report_month())


@app.get("/api/macro-indicators")
def api_macro_indicators(report_month: str = Query(default="")):
    return generate_macro_indicators(report_month or _latest_report_month())


@app.get("/api/market-intel/grid")
def api_market_intel_grid(report_month: str = Query(...)):
    """Editable single-month grid for both tables: {series_code/metric_code,
    label, unit/category, value} — used by /data-entry/market-intel to fill
    in one more month's BigMint figures without needing another file
    upload."""
    prices = rmisc.get_market_price_trend([report_month]).get(report_month, {})
    macro = rmisc.get_macro_indicators([report_month]).get(report_month, {})
    return {
        "report_month": report_month,
        "market_price_rows": [
            {"series_code": code, "label": page_market_prices.SERIES_LABEL[code],
             "category": page_market_prices.SERIES_CATEGORY[code], "value": prices.get(code)}
            for code in page_market_prices.SERIES_CODES
        ],
        "macro_rows": [
            {"metric_code": code, "label": page_macro_indicators.METRIC_LABEL[code],
             "unit": page_macro_indicators.METRIC_UNIT[code], "value": macro.get(code)}
            for code in page_macro_indicators.METRIC_CODES
        ],
    }


@app.post("/api/market-intel/grid")
async def api_market_intel_grid_save(payload: dict):
    """Save the combined grid editor. payload:
      { report_month, market_price_rows: [{series_code, value}],
        macro_rows: [{metric_code, value}] }"""
    report_month = payload.get("report_month")
    if not report_month:
        raise HTTPException(status_code=400, detail="report_month is required")

    def _f(v):
        try:
            return float(v) if v not in (None, "", "-") else None
        except (ValueError, TypeError):
            return None

    if payload.get("market_price_rows"):
        rmisc.save_market_price_trend([
            {"report_month": report_month, "series_code": r["series_code"], "value": _f(r.get("value"))}
            for r in payload["market_price_rows"]
        ])
    if payload.get("macro_rows"):
        rmisc.save_macro_indicators([
            {"report_month": report_month, "metric_code": r["metric_code"], "value": _f(r.get("value"))}
            for r in payload["macro_rows"]
        ])
    return {"status": "ok"}


@app.get("/api/special-steel-ipt-requirement/fys")
def api_ss_ipt_req_fys():
    fys = rss.list_ss_ipt_requirement_fys()
    cur_fy = month_utils.get_fy_for_month(_latest_report_month())
    nxt = int(cur_fy[:4]) + 1
    for extra in (cur_fy, f"{nxt}-{(nxt + 1) % 100:02d}"):
        if extra not in fys:
            fys.append(extra)
    return {"fys": sorted(set(fys), reverse=True)}


@app.get("/api/special-steel-ipt-requirement")
def api_ss_ipt_req_get(fy: str = Query(...)):
    return {"fy": fy, "rows": rss.get_ss_ipt_requirement(fy)}


@app.post("/api/special-steel-ipt-requirement/bulk")
async def api_ss_ipt_req_bulk(payload: dict):
    fy = payload.get("fy", "")
    if not fy:
        raise HTTPException(status_code=400, detail="fy is required")

    def _f(v):
        try:
            return float(v) if v not in (None, "", "-") else None
        except (ValueError, TypeError):
            return None

    entries = payload.get("entries", [])
    for e in entries:
        _check_ipt_plants(e.get("from_plant", ""), e.get("to_plant", ""))
    saved = rss.save_ss_ipt_requirement(fy, [{
        "item": e.get("item"), "from_plant": e.get("from_plant"), "to_plant": e.get("to_plant"),
        "plan_kt": _f(e.get("plan_kt")), "sort_order": int(e.get("sort_order") or 0),
        "orig_item": e.get("orig_item"), "orig_from_plant": e.get("orig_from_plant"),
        "orig_to_plant": e.get("orig_to_plant"),
    } for e in entries])
    return {"status": "ok", "saved": saved, "skipped": len(entries) - saved}


@app.get("/api/special-steel-ipt-actual")
def api_ss_ipt_actual_get(fy: str = Query(...)):
    """IPT requirement rows with monthly actuals: auto (ipt_monthly),
    manual (special_steel_ipt_actual) and the value the report prints."""
    return page_special_steel_physical.ipt_actual_grid(fy)


@app.post("/api/special-steel-ipt-actual/bulk")
async def api_ss_ipt_actual_bulk(payload: dict):
    """entries: [{item, from_plant, to_plant, report_month, actual_kt}];
    actual_kt null clears the manual entry (back to the ipt_monthly figure)."""
    out = []
    for e in payload.get("entries", []):
        _check_ipt_plants(e.get("from_plant", ""), e.get("to_plant", ""))
        v = e.get("actual_kt")
        try:
            v = None if v in (None, "") else float(v)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail=f"Bad number: {v!r}")
        out.append({**e, "actual_kt": v})
    return {"status": "ok", "saved": rss.save_ss_ipt_actuals(out)}


@app.post("/api/special-steel-ipt-requirement/delete")
async def api_ss_ipt_req_delete(payload: dict):
    fy = payload.get("fy", "")
    item, frm, to = payload.get("item", ""), payload.get("from_plant", ""), payload.get("to_plant", "")
    if not all([fy, item, frm, to]):
        raise HTTPException(status_code=400, detail="fy, item, from_plant, to_plant required")
    rss.delete_ss_ipt_requirement(fy, item, frm, to)
    return {"status": "ok"}


# ---------------------------------------------------------------------------
# Capital Repair data entry (pages 36-40) — only the "Actual" column is ever
# edited; everything else is the fixed yearly repair schedule seeded from
# Report_format/CR.pdf.
# ---------------------------------------------------------------------------

@app.get("/api/capital-repair")
def get_capital_repair_entries(plant: str = Query(...), fy: str = Query(...)):
    conn = dbengine.connect()
    cur  = conn.cursor()
    rows = [
        {"id": r[0], "shop": r[1], "equipment": r[2], "activity": r[3],
         "schedule_days": r[4], "period": r[5], "actual": r[6] or "",
         "unit_type": r[7], "unit_name": r[8], "sms_subtag": r[9],
         "actual_start": r[10], "actual_end": r[11],
         "actual_ongoing": bool(r[12]), "planned_days": r[13]}
        for r in rbd.cr_entry_rows(cur, plant, fy)
    ]
    conn.close()
    return {"plant": plant, "fy": fy, "rows": rows}


@app.get("/api/capital-repair-calendar")
def get_capital_repair_calendar(plant: str = Query(...), fy: str = Query(...)):
    if plant not in CR_PAGES.values():
        raise HTTPException(status_code=400, detail="Unknown plant")
    return generate_capital_repair_calendar(plant, fy)


@app.get("/api/capital-repair-calendar/excel")
def capital_repair_calendar_excel(plant: str = Query(...), fy: str = Query(...)):
    if plant not in CR_PAGES.values():
        raise HTTPException(status_code=400, detail="Unknown plant")
    data = generate_capital_repair_calendar(plant, fy)
    content = page_capital_repair_calendar_export.build_excel_bytes(data)
    fname = f"Capital_Repair_Calendar_{plant}_{fy}.xlsx"
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@app.get("/api/capital-repair-calendar/pdf")
async def capital_repair_calendar_pdf(plant: str = Query(...), fy: str = Query(...)):
    if plant not in CR_PAGES.values():
        raise HTTPException(status_code=400, detail="Unknown plant")
    import asyncio, concurrent.futures
    data = generate_capital_repair_calendar(plant, fy)
    html = page_capital_repair_calendar_export.build_pdf_html(data)
    loop = asyncio.get_event_loop()
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        content = await loop.run_in_executor(pool, page_capital_repair_calendar_export.render_pdf_bytes, html)
    fname = f"Capital_Repair_Calendar_{plant}_{fy}.pdf"
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


@app.post("/api/bd-cr-log/excel")
def bd_cr_log_excel(payload: dict):
    # The frontend posts the log as built on screen (see page_bd_cr_log_export).
    content = page_bd_cr_log_export.build_excel_bytes(payload)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{page_bd_cr_log_export._filename(payload, "xlsx")}"'},
    )


@app.post("/api/bd-cr-log/pdf")
async def bd_cr_log_pdf(payload: dict):
    import asyncio, concurrent.futures
    html = page_bd_cr_log_export.build_pdf_html(payload)
    loop = asyncio.get_event_loop()
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        content = await loop.run_in_executor(pool, page_bd_cr_log_export.render_pdf_bytes, html)
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{page_bd_cr_log_export._filename(payload, "pdf")}"'},
    )


@app.post("/api/capital-repair-entry")
async def save_capital_repair_entry(payload: dict):
    from plant_registry import UNIT_TYPES, is_valid_unit

    row_id = payload.get("id")
    if row_id is None:
        raise HTTPException(status_code=400, detail="id is required")

    unit_type = (payload.get("unit_type") or "").strip() or None
    unit_name = (payload.get("unit_name") or "").strip() or None
    sms_subtag = (payload.get("sms_subtag") or "").strip() or None
    actual_start = (payload.get("actual_start") or "").strip() or None
    actual_end = (payload.get("actual_end") or "").strip() or None
    actual_ongoing = bool(payload.get("actual_ongoing"))
    planned_days = payload.get("planned_days")
    if planned_days in ("", None):
        planned_days = None
    else:
        try:
            planned_days = float(planned_days)
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="planned_days must be a number")

    conn = dbengine.connect()
    cur  = conn.cursor()
    row = rbd.cr_plant_row(cur, row_id)
    if not row:
        conn.close()
        raise HTTPException(status_code=404, detail="Capital repair row not found")
    plant = row[0]

    if unit_type is not None:
        if unit_type not in UNIT_TYPES:
            conn.close()
            raise HTTPException(status_code=400, detail=f"Unknown unit_type '{unit_type}'")
        if unit_type == "SMS" and sms_subtag not in ("CONVERTER", "CASTER"):
            conn.close()
            raise HTTPException(status_code=400,
                                 detail="sms_subtag ('CONVERTER' or 'CASTER') is required when unit_type is SMS")
        if unit_type != "SMS":
            sms_subtag = None
        if unit_name and not is_valid_unit(plant, unit_type, unit_name):
            conn.close()
            raise HTTPException(status_code=400,
                                 detail=f"'{unit_name}' is not a known {unit_type} unit for {plant}")

    if actual_start and actual_end and actual_end < actual_start:
        conn.close()
        raise HTTPException(status_code=400, detail="actual_end must not be before actual_start")

    actual = format_cr_actual(actual_start, actual_end, actual_ongoing)
    if not actual_start:
        # A row whose Actual exists only as older free text (no structured
        # dates behind it) must not be wiped just because the row was saved
        # for another field - that lost 5 BSP actuals on 2026-09-26.
        prev_actual, prev_start = rbd.cr_actual_and_start_row(cur, row_id)
        if not prev_start and (prev_actual or "").strip():
            actual = prev_actual

    # Plan columns are editable too (rows can now be added, e.g. a unit's
    # second CR in the FY) - only the ones actually sent are updated.
    plan_updates = {f: (payload.get(f) or "").strip() for f in _CR_PLAN_FIELDS if f in payload}

    old = rbd.cr_entry_old(conn, _CR_PLAN_FIELDS, row_id)
    plan_sql = "".join(f", {f}=%s" for f in plan_updates)
    rbd.update_cr_entry(cur, plan_sql, (unit_type, unit_name, sms_subtag, actual_start, actual_end,
          int(actual_ongoing), planned_days, actual, *plan_updates.values(), row_id))
    conn.commit()
    conn.close()
    _activity_context.record(f"capital_repair_table/{plant}/{row_id}", old, {
        "unit_type": unit_type, "unit_name": unit_name, "sms_subtag": sms_subtag,
        "actual_start": actual_start, "actual_end": actual_end,
        "actual_ongoing": actual_ongoing, "planned_days": planned_days, "actual": actual,
        **plan_updates,
    })
    return {"status": "ok", "message": "Saved.", "actual": actual}


_CR_PLAN_FIELDS = ("shop", "equipment", "activity", "schedule_days", "period")


_cr_renumber = rbd.cr_renumber
_cr_ordered_ids = rbd.cr_ordered_ids


@app.post("/api/capital-repair-row")
async def add_capital_repair_row(payload: dict):
    """Add a Capital Repair row. payload: {plant, fy, copy_from_id?}. With
    copy_from_id the new row copies that row's shop/equipment/activity and
    unit classification (a second CR of the same unit in the FY) and is
    placed right below it; otherwise it's blank and goes last."""
    plant = (payload.get("plant") or "").strip()
    fy = (payload.get("fy") or "").strip()
    if not plant or not re.fullmatch(r"\d{4}-\d{2}", fy):
        raise HTTPException(status_code=400, detail="plant and fy ('2026-27') are required")
    copy_from = payload.get("copy_from_id")

    conn = dbengine.connect()
    cur = conn.cursor()
    src = {}
    if copy_from is not None:
        src = rbd.cr_copy_source(conn, copy_from, plant, fy)
        if not src:
            conn.close()
            raise HTTPException(status_code=404, detail="Row to copy not found")
    new = {"plant": plant, "fy": fy,
           "shop": src.get("shop") or "", "equipment": src.get("equipment") or "",
           "activity": src.get("activity") or "", "schedule_days": "", "period": "", "actual": "",
           "unit_type": src.get("unit_type"), "unit_name": src.get("unit_name"),
           "sms_subtag": src.get("sms_subtag")}
    rbd.insert_cr_row(cur, tuple(new.values()))
    new_id = cur.lastrowid
    ids = [i for i in _cr_ordered_ids(cur, plant, fy) if i != new_id]
    pos = ids.index(copy_from) + 1 if copy_from in ids else len(ids)
    ids.insert(pos, new_id)
    _cr_renumber(cur, plant, fy, ids)
    conn.commit()
    conn.close()
    _activity_context.record(f"capital_repair_table/{plant}/{new_id}", None, new)
    return {"status": "ok", "row": {**new, "id": new_id, "actual_start": None, "actual_end": None,
                                    "actual_ongoing": False, "planned_days": None}}


@app.delete("/api/capital-repair-row/{row_id}")
async def delete_capital_repair_row(row_id: int):
    conn = dbengine.connect()
    cur = conn.cursor()
    old = rbd.cr_row_dict(conn, row_id)
    if not old:
        conn.close()
        raise HTTPException(status_code=404, detail="Capital repair row not found")
    rbd.delete_cr_row(cur, row_id)
    _cr_renumber(cur, old["plant"], old["fy"], _cr_ordered_ids(cur, old["plant"], old["fy"]))
    conn.commit()
    conn.close()
    _activity_context.record(f"capital_repair_table/{old['plant']}/{row_id}", old, None)
    return {"status": "ok"}


@app.post("/api/capital-repair-reorder")
async def reorder_capital_repair_rows(payload: dict):
    """payload: {plant, fy, ids: [row ids in the desired order]} - must be
    exactly that plant/FY's rows."""
    plant = (payload.get("plant") or "").strip()
    fy = (payload.get("fy") or "").strip()
    ids = payload.get("ids") or []
    conn = dbengine.connect()
    cur = conn.cursor()
    current = _cr_ordered_ids(cur, plant, fy)
    if sorted(current) != sorted(ids):
        conn.close()
        raise HTTPException(status_code=409, detail="Row list is out of date - reload and try again")
    _cr_renumber(cur, plant, fy, ids)
    conn.commit()
    conn.close()
    _activity_context.record(f"capital_repair_table/{plant}/{fy}/order", {"ids": current}, {"ids": ids})
    return {"status": "ok"}


# Acronym casing for parameter display names derived from techno_json keys.
_PARAM_ACRONYMS = {
    "bf", "cdi", "o2", "co2", "ld", "hm", "sms", "lpg", "cog", "bof",
    "cri", "csr", "cv", "vm", "tmi", "ds", "dsp", "hr", "cbm", "feo",
}

# Different plant extractors settled on different snake_case spellings for
# the same parameter over time (e.g. BSP/RSP write "cdi", an older path wrote
# "cdi_rate") — /api/techno-data's normalized-key lookup below tries every
# alias in order so a plant/month using the "other" spelling isn't silently
# reported as missing.
_PARAM_KEY_ALIASES = {
    "cdi": ["cdi", "cdi_rate", "CDI Rate"],
    # The dashboard's "CDI Rate" display name normalizes to cdi_rate, but
    # plants store it as cdi.
    "cdi_rate": ["cdi_rate", "cdi", "CDI Rate"],
    "coke_rate": ["coke_rate", "Coke Rate"],
    "fuel_rate": ["fuel_rate", "Fuel Rate"],
    "bf_productivity": ["bf_productivity", "BF Productivity"],
    "specific_energy_consumption": ["specific_energy_consumption", "Specific Energy Consumption"],
    # Same ISP/RSP/BSL key-spelling drift already worked around in
    # page_techno.py's _KEY_ALIASES (generate_major_techno_from_db) — mirrored
    # here so the techno-dashboard's parameter picker doesn't show gaps for
    # months that happen to use the "other" historical spelling.
    "silicon_in_hm": ["silicon_in_hm", "si_in_hm", "si%_in_hm"],
    "sulphur_in_hm": ["sulphur_in_hm", "s_in_hm", "s%_in_hm"],
    "sinter_in_burden": ["sinter_in_burden", "sinter% in burden"],
    "pellet_in_burden": ["pellet_in_burden", "pellet% in burden"],
    "coke_oven_gas_yield": ["coke_oven_gas_yield", "cog_yield"],
    "dry_coal_charge_oven": ["dry_coal_charge_oven", "dry_coal_charge"],
    "ash_in_coke": ["ash_in_coke", "average_ash_in_coke", "ash_in_bf_coke"],
}


def _extract_param_value(month_data: dict, param_key: str):
    """Look up param_key (plus any known aliases) in a techno_json
    month/till_month dict. Also unwraps the legacy SAIL {"value": x, "unit":
    y} shape (from calculate_and_store_sail_actuals) down to a plain number,
    since most callers store a bare number instead."""
    for key in _PARAM_KEY_ALIASES.get(param_key, [param_key]):
        if key in month_data:
            v = month_data[key]
            if isinstance(v, dict):
                v = v.get("value")
            return v
    return None


@app.get("/api/techno-parameters")
async def get_techno_parameters():
    """Get list of all available techno parameters.

    Parameter names live as keys of techno_data.techno_json['month'];
    display names must round-trip through /api/techno-data's
    lower().replace(' ', '_') normalization back to the same key.
    """
    import json
    try:
        conn = dbengine.connect()
        cursor = conn.cursor()
        keys = set()
        for (techno_json,) in rt.all_json(cursor):
            try:
                keys.update(json.loads(techno_json).get('month', {}).keys())
            except (json.JSONDecodeError, TypeError):
                pass
        conn.close()

        parameters = set()
        for key in keys:
            words = [
                w.upper() if w in _PARAM_ACRONYMS else w.title()
                for w in key.split('_')
            ]
            display = ' '.join(w for w in words if w)
            # Skip keys (e.g. containing spaces) that would not resolve
            # back to themselves when the frontend requests them.
            if display.lower().replace(' ', '_') == key:
                parameters.add(display)
        return {"parameters": sorted(parameters)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/techno-data")
async def get_techno_data(plants: str = Query(""), parameters: str = Query("")):
    """Get techno data for selected plants and parameters
    Query params:
      - plants: comma-separated plant codes (e.g., "BSP,RSP,DSP")
      - parameters: comma-separated parameter names
    """
    import json
    try:
        if not plants or not parameters:
            raise HTTPException(status_code=400, detail="plants and parameters parameters required")

        plant_list = [p.strip() for p in plants.split(',') if p.strip()]
        param_list = [p.strip() for p in parameters.split(',') if p.strip()]

        if not plant_list or not param_list:
            raise HTTPException(status_code=400, detail="At least one plant and parameter required")

        # Normalize parameter names to match database keys (lowercase, with underscores)
        param_keys = [p.lower().replace(' ', '_') for p in param_list]

        conn = dbengine.connect()
        conn.row_factory = Row
        cursor = conn.cursor()

        # Get techno data for selected plants from new techno_data table
        rows = rt.rows_for_plants(cursor, plant_list)

        # A plant has one techno_data row per unit (BF_Shop, BF-4, SMS-2, ...)
        # and the same key (e.g. coke_rate) can sit in both the shop row and
        # each furnace row. The plant figure must come from the shop-level
        # unit, so rank units and never let a lower-ranked unit's value
        # overwrite a higher-ranked one (ISP has no BF_Shop: its single
        # furnace BF-5 is its shop figure).
        def _unit_rank(plant, unit):
            if unit in ("BF_Shop", "Shop", "General"):
                return 0
            if plant == "ISP" and unit == "BF-5":
                return 1
            return 2

        # Format data by plant and parameter
        data = {}
        chosen_rank = {}  # (plant, param_name, month) -> rank of unit used
        for row in rows:
            plant = row['plant']
            month = row['report_month']
            rank = _unit_rank(plant, row['unit'])
            try:
                techno_json = json.loads(row['techno_json'])
                month_data = techno_json.get('month', {})

                if plant not in data:
                    data[plant] = {}

                # Extract requested parameters
                for param_name, param_key in zip(param_list, param_keys):
                    value = _extract_param_value(month_data, param_key)
                    if value is not None:
                        ck = (plant, param_name, month)
                        if ck in chosen_rank and chosen_rank[ck] <= rank:
                            continue
                        chosen_rank[ck] = rank
                        data[plant].setdefault(param_name, {})[month] = value
            except (json.JSONDecodeError, TypeError):
                pass

        # SAIL consolidated row is only meaningful once all 5 plants are in
        # play — a single-plant filter has no "SAIL" figure to show.
        sail_missing = {}
        if set(_SAIL_DASHBOARD_PLANTS) <= set(plant_list) or 'SAIL' in plant_list:
            cursor = conn.cursor()
            sail_rows = rt.sail_rows(cursor)

            if 'SAIL' not in data:
                data['SAIL'] = {}

            # Priority 1: an explicitly published SAIL row (vetted figure).
            months_with_published_sail = set()
            for row in sail_rows:
                month = row['report_month']
                try:
                    techno_json = json.loads(row['techno_json'])
                    month_data = techno_json.get('month', {})
                    for param_name, param_key in zip(param_list, param_keys):
                        value = _extract_param_value(month_data, param_key)
                        if value is not None:
                            data['SAIL'].setdefault(param_name, {})[month] = value
                            months_with_published_sail.add((param_name, month))
                except (json.JSONDecodeError, TypeError):
                    pass

            # Priority 2: no published row — compute a weighted SAIL figure,
            # but ONLY for months/parameters where all 5 plants have both a
            # techno value and its production weight (Hot Metal/Crude Steel).
            # Otherwise leave it blank and record which plant(s) are missing,
            # instead of silently averaging whichever plants happen to report.
            # Union of every report_month seen for any requested plant/param.
            all_months = sorted({month for p in plant_list for param_name in param_list
                                  for month in data.get(p, {}).get(param_name, {})})
            for month in all_months:
                strict = calculate_sail_actuals_strict(month)
                for param_name in param_list:
                    if (param_name, month) in months_with_published_sail:
                        continue
                    if param_name in strict["values"]:
                        data['SAIL'].setdefault(param_name, {})[month] = strict["values"][param_name]
                    elif param_name in strict["missing"]:
                        sail_missing.setdefault(param_name, {})[month] = strict["missing"][param_name]

        conn.close()
        return {
            "data": data, "plants": plant_list, "parameters": param_list,
            "has_sail": 'SAIL' in data, "sail_missing": sail_missing,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# Techno Plan (Targets) API Endpoints
# ---------------------------------------------------------------------------

@app.get("/api/techno-plan")
async def get_techno_plan(plant: str = Query(...), report_month: str = Query(...)):
    """
    Get techno plan data for a plant/month.
    Response: { plant, report_month, data: {unit: {param: value}} }
    """
    try:
        plan_data = rt.get_techno_plan(plant, report_month)
        return {"plant": plant, "report_month": report_month, "data": plan_data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/techno-plan")
async def save_techno_plan(payload: dict):
    """
    Save techno plan data.
    Payload: { plant, report_month, unit, techno_json, source_file? }
    """
    try:
        plant = payload.get("plant")
        report_month = payload.get("report_month")
        unit = payload.get("unit", "")
        techno_json = payload.get("techno_json", "{}")
        source_file = payload.get("source_file", "")

        if not all([plant, report_month]):
            raise ValueError("plant and report_month required")

        if isinstance(techno_json, dict):
            techno_json = json.dumps(techno_json)

        rt.save_techno_plan(plant, report_month, unit, techno_json, source_file)
        return {"status": "success", "plant": plant, "report_month": report_month}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/techno-plant-plan")
async def get_techno_plant_plan(plant: str = Query(...), fy: str = Query(...)):
    """
    Get plant-level techno plan data (unit='Shop') for a FY.
    Response: { plant, fy, data: {}, is_user_supplied: bool, calculated: {} }
    """
    try:
        result = rt.get_techno_plant_plan(plant, fy)
        return {"plant": plant, "fy": fy, **result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/techno-plant-plan")
async def save_techno_plant_plan(payload: dict):
    """
    Save plant-level techno plan data for a FY.
    Payload: { plant, fy, data: {param: {value, unit}, ...}, is_user_supplied?: bool, calculated?: {}, calculation_method?: {} }
    """
    try:
        plant = payload.get("plant")
        fy = payload.get("fy")
        data = payload.get("data", {})
        is_user_supplied = payload.get("is_user_supplied", False)
        calculated = payload.get("calculated")
        calculation_method = payload.get("calculation_method")

        if not all([plant, fy]):
            raise ValueError("plant and fy required")

        rt.save_techno_plant_plan(plant, fy, data, is_user_supplied, calculated, calculation_method)
        return {"status": "success", "plant": plant, "fy": fy}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/sail-techno-plan")
async def get_sail_techno_plan(fy: str = Query(...)):
    """
    Get SAIL consolidated techno plan data for a FY.
    Response: { fy, data: {}, is_user_supplied: bool, calculated: {} (if differs from data) }
    """
    try:
        result = rt.get_sail_techno_plan(fy)
        return {"fy": fy, **result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/sail-techno-plan")
async def save_sail_techno_plan(payload: dict):
    """
    Save SAIL consolidated techno plan data for a FY.
    Payload: { fy, data: {param: {value, unit}, ...}, is_user_supplied?: bool, calculated?: {}, calculation_method?: {} }
    """
    try:
        fy = payload.get("fy")
        data = payload.get("data", {})
        is_user_supplied = payload.get("is_user_supplied", False)
        calculated = payload.get("calculated")
        calculation_method = payload.get("calculation_method")

        if not fy:
            raise ValueError("fy required")

        rt.save_sail_techno_plan(fy, data, is_user_supplied, calculated, calculation_method)
        return {"status": "success", "fy": fy, "is_user_supplied": is_user_supplied}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/techno-calculate-sail-actuals")
async def calculate_sail_actuals(payload: dict):
    """
    Calculate and store SAIL techno actuals from plant-level data.
    Called after techno extraction or when plant data changes.

    Payload: { report_month: str }
    Response: { success: bool, message: str, sail_data: {...}, calc_details: {...} }
    """
    try:
        report_month = payload.get("report_month")
        if not report_month:
            raise ValueError("report_month required")

        from page_techno import calculate_and_store_sail_actuals
        result = calculate_and_store_sail_actuals(report_month)

        return result
    except Exception as e:
        return {"success": False, "message": f"Error: {str(e)}", "sail_data": {}, "calc_details": {}}


@app.get("/api/techno-plan-fys")
async def list_techno_plan_fys(plant: str = Query(None)):
    """
    List available FYs in techno_plan table, optionally filtered by plant.
    Response: { fys: ["2026-27", "2027-28", ...] }
    """
    try:
        fys = rt.list_techno_plan_fys(plant)
        return {"fys": fys}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Every plant's "Shop"-level annual target (entered on /data-entry/targets,
# page 27) and its BF-shop-level furnace target (entered on /data-entry/
# annual-target, pages 29/29.5) are conceptually the exact same figures for
# the params they share, but were being stored as independent techno_plan_fy
# rows with nothing keeping them in sync: confirmed live, ISP's Fuel Rate
# target had already drifted to two different values (525 under Shop, 514
# under BF-5) from being entered once on each page, and the same drift was
# then found for BSP/DSP/RSP/BSL's Fuel Rate norm (Shop vs BF_Shop) — same
# root cause, just missing the Nut Coke Rate side of the sync since only
# ISP had one at all. Originally ISP-only (its single furnace, BF-5, IS its
# own shop); generalized via _PLANT_SHOP_UNIT below so every plant's
# BF-shop-level unit reconciles with its Shop-level store the same way. Only
# these params (the ones both pages' schemas actually share) need
# reconciling — Shop-only concepts like Specific Energy Consumption or the
# Sp. CO2/Water/PM Emission rows have no BF-shop equivalent at all and are
# left alone. {Title Case label used by the Shop-level store: snake_case key
# used by the BF-shop-level store}.
_ISP_SHOP_BF5_OVERLAP = {
    "Coke Rate": "coke_rate",
    "Nut Coke Rate": "nut_coke_rate",
    "CDI Rate": "cdi",
    "Fuel Rate": "fuel_rate",
    "Sinter in Burden": "sinter_in_burden",
    "Pellet in Burden": "pellet_in_burden",
    "BF Productivity": "bf_productivity",
}

# Every plant's BF-shop-level unit name in techno_plan_fy — ISP's single
# furnace (BF-5) doubles as its own shop; every other plant reports a
# separate combined "BF_Shop" unit alongside its individual furnaces (see
# page_techno.py's BF_UNITS = ["BF_Shop", "BF-5"], the same search order
# used everywhere else a plant's shop-equivalent unit is looked up).
_PLANT_SHOP_UNIT = {"BSP": "BF_Shop", "DSP": "BF_Shop", "RSP": "BF_Shop", "BSL": "BF_Shop", "ISP": "BF-5"}


@app.get("/api/techno-major-parameters")
async def get_techno_major_parameters():
    """
    Get list of MAJOR techno-economic parameters grouped by type.
    BF params: weighted by plant HM production
    SMS params: weighted by plant Crude Steel production
    Response: { bf_params: [...], sms_params: [...] }
    """
    bf_params = [
        {"name": "Coal to Hot Metal", "unit": ""},
        {"name": "Coke Rate", "unit": "kg/thm"},
        {"name": "Nut Coke Rate", "unit": "kg/thm"},
        {"name": "CDI Rate", "unit": "kg/thm"},
        {"name": "Fuel Rate", "unit": "kg/thm"},
        {"name": "Sinter in Burden", "unit": "%"},
        {"name": "Pellet in Burden", "unit": "%"},
        {"name": "BF Productivity", "unit": "t/m³/day"},
        {"name": "Specific Energy Consumption", "unit": "Gcal/tcs"},
        # Same "General"-unit, CS-weighted category as Specific Energy
        # Consumption above (not BF-shop physics either) — these 3 are the
        # EPI page's (page_epi.py) own parameters, reusing the exact same
        # unit_section rows/target lookup page_techno.py's Major Techno-
        # Economic table already has for them (see page_techno.py:1677-79)
        # — this list was simply never extended to cover them, so there was
        # no way to enter/revise their Norm anywhere despite the report
        # side already being fully wired to show one.
        {"name": "Sp. CO2 Emission", "unit": "T/tcs"},
        {"name": "Sp. Water Consumption", "unit": "m³/tcs"},
        {"name": "Sp. PM Emission", "unit": "kg/tcs"},
    ]
    sms_params = [
        {"name": "Hot Metal Consumption", "unit": "kg/tcs"},
        {"name": "Scrap Consumption", "unit": "kg/tcs"},
        {"name": "TMI", "unit": "kg/tcs"},
    ]
    sms_shops = [
        "BSP SMS-2", "BSP SMS-3",
        "DSP SMS",
        "RSP SMS-1", "RSP SMS-2",
        "BSL SMS-1", "BSL SMS-2",
        "ISP SMS-1",
    ]
    return {
        "bf_params": bf_params,
        "sms_params": sms_params,
        "sms_shops": sms_shops,
    }


@app.get("/api/techno-sail-targets")
async def get_techno_sail_targets(fy: str = Query("2026-27")):
    """
    Get SAIL techno targets for a given FY.
    Response: { fy, targets: {param: value} }
    """
    try:
        targets = rt.get_sail_techno_plan(fy)
        return {"fy": fy, "targets": targets}
    except Exception as e:
        return {"fy": fy, "targets": {}, "error": str(e)}


@app.post("/api/techno-sail-targets")
async def save_techno_sail_targets(payload: dict):
    """
    Save SAIL techno targets for a FY.
    Payload: {
      fy: str,
      targets: {param: value},
      is_user_supplied: bool (optional, default false),
      created_by: str (optional, for audit trail)
    }
    """
    try:
        fy = payload.get("fy", "")
        targets = payload.get("targets", {})
        is_user_supplied = payload.get("is_user_supplied", False)
        created_by = payload.get("created_by", "")

        if not fy:
            raise ValueError("fy is required")

        rt.save_sail_techno_plan(fy, targets, is_user_supplied=is_user_supplied, created_by=created_by)

        if is_user_supplied and created_by:
            print(f"[AUDIT] User '{created_by}' supplied SAIL targets for FY {fy}")

        return {
            "status": "success",
            "fy": fy,
            "is_user_supplied": is_user_supplied,
            "created_by": created_by
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/techno-recalculate-sail")
async def recalculate_sail_targets(payload: dict):
    """
    Recalculate SAIL targets from plant-level targets.
    Payload: { fy: str } or { report_month: str }
    Accepts both FY and report_month for backward compatibility.
    """
    try:
        fy = payload.get("fy", "")
        report_month = payload.get("report_month", "")

        # Convert report_month to FY if fy not provided
        if not fy and report_month:
            from month_utils import get_fy_for_month
            fy = get_fy_for_month(report_month)

        if not fy:
            raise ValueError("fy or report_month is required")

        from page_techno import compute_sail_targets
        computed = compute_sail_targets(fy)

        return {"status": "success", "fy": fy, "computed": computed}
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/techno-plant-targets")
async def get_techno_plant_targets(fy: str = Query("2026-27"), plant: str = Query(None)):
    """
    Get plant-level techno targets for a given FY.
    If plant specified, return targets for that plant only.
    Otherwise return for all 5 plants.
    Response: { fy, plants: {plant: {param: value}} }
    """
    try:
        plants_to_fetch = [plant] if plant else ["BSP", "DSP", "RSP", "BSL", "ISP"]
        result = {}

        for p in plants_to_fetch:
            plan_result = rt.get_techno_plant_plan(p, fy)
            plan_data = plan_result.get('data', {})
            result[p] = {}
            for param_name, param_obj in plan_data.items():
                # Extract value from {value, unit} structure
                if isinstance(param_obj, dict):
                    value = param_obj.get('value')
                else:
                    value = param_obj
                if value is not None:
                    result[p][param_name] = value

            # This plant's BF-shop-level row (see _PLANT_SHOP_UNIT) is the
            # canonical value for the params it shares with the Shop-level
            # store (see _ISP_SHOP_BF5_OVERLAP) — override with it here
            # whenever present, so this page always shows whatever Iron
            # Making's own target-entry page last saved instead of a
            # possibly-stale Shop-level figure.
            shop_unit = _PLANT_SHOP_UNIT.get(p)
            if shop_unit:
                bf5_data = rt.get_techno_plan(p, fy, unit=shop_unit).get("data", {})
                for label, key in _ISP_SHOP_BF5_OVERLAP.items():
                    v = bf5_data.get(key)
                    if v is not None:
                        result[p][label] = v.get("value") if isinstance(v, dict) else v

        return {"fy": fy, "plants": result}
    except Exception as e:
        return {"fy": fy, "plants": {}, "error": str(e)}


@app.post("/api/techno-plant-targets")
async def save_techno_plant_targets(payload: dict):
    """
    Save plant-level techno targets for a FY.
    Payload: { fy: str, plants: {plant: {param: {value, unit}}} }
    """
    try:
        fy = payload.get("fy", "")
        plants_data = payload.get("plants", {})

        if not fy:
            raise ValueError("fy is required")

        saved_count = 0
        for plant, params in plants_data.items():
            if params:
                # Ensure params are in {param: {value, unit}} format
                formatted_params = {}
                for param_name, param_value in params.items():
                    if isinstance(param_value, dict) and 'value' in param_value:
                        formatted_params[param_name] = param_value
                    else:
                        # If just a value, try to infer unit or leave as is
                        formatted_params[param_name] = {"value": param_value, "unit": ""}

                rt.save_techno_plant_plan(plant, fy, formatted_params, is_user_supplied=True)
                saved_count += 1

                # Keep this plant's BF-shop-level row (Iron Making's own
                # target-entry page — see _PLANT_SHOP_UNIT) in sync for
                # whichever params the two stores share — see
                # _ISP_SHOP_BF5_OVERLAP. Merge into the existing blob
                # (save_techno_plan replaces the whole thing) so BF-shop-only
                # keys like slag_rate/hot_blast_temp aren't wiped out.
                shop_unit = _PLANT_SHOP_UNIT.get(plant)
                if shop_unit:
                    bf_data = dict(rt.get_techno_plan(plant, fy, unit=shop_unit).get("data", {}))
                    bf_changed = False
                    for label, key in _ISP_SHOP_BF5_OVERLAP.items():
                        if label not in formatted_params:
                            continue
                        val = formatted_params[label].get("value")
                        if val is None:
                            continue
                        existing = bf_data.get(key)
                        unit_str = existing.get("unit", "") if isinstance(existing, dict) else ""
                        bf_data[key] = {"value": val, "unit": unit_str}
                        bf_changed = True
                    if bf_changed:
                        rt.save_techno_plan(plant, fy, shop_unit, bf_data, is_user_supplied=True)

        return {"status": "success", "fy": fy, "plants_saved": saved_count}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/techno-page-targets")
async def get_techno_page_targets(page: float = Query(...), fy: str = Query(...)):
    """Target-entry columns for a pages 28-30 (or 29.5, Iron Making contd.)
    param (plant/unit/param_key,
    discovered from data ever reported at any month) plus each column's
    currently-saved target for this FY, from techno_plan_fy. No SAIL column
    — page 27's own targets page (/data-entry/targets) already covers SAIL."""
    cfg = generate_techno_target_columns(page)
    if not cfg:
        raise HTTPException(status_code=400, detail=f"Page {page} has no target-entry schema.")

    conn = dbengine.connect()
    cur = conn.cursor()
    cache = {}
    try:
        for sec in cfg["sections"]:
            for col in sec["columns"]:
                key = (col["plant"], col["unit"])
                if key not in cache:
                    row = rt.plan_json_row(cur, *key, fy)
                    cache[key] = json.loads(row[0]) if row and row[0] else {}
                obj = cache[key].get(col["param_key"])
                col["target"] = obj.get("value") if isinstance(obj, dict) else obj
    finally:
        conn.close()

    return {"fy": fy, **cfg}


@app.post("/api/techno-page-targets")
async def save_techno_page_targets(payload: dict):
    """Save pages 28-30 target-entry values.
    Payload: { fy, entries: [{plant, unit, param_key, unit_str, value}] }
    Merges into any existing techno_plan_fy row for (plant, unit, fy) so
    saving one section's targets never clobbers another section's already-
    saved values under the same (plant, unit)."""
    fy = payload.get("fy", "")
    entries = payload.get("entries", [])
    if not fy:
        raise HTTPException(status_code=400, detail="fy is required")

    grouped = {}
    for e in entries:
        grouped.setdefault((e["plant"], e["unit"]), []).append(e)

    _bf_shop_to_plant_shop = {key: label for label, key in _ISP_SHOP_BF5_OVERLAP.items()}

    saved = 0
    for (plant, unit), rows in grouped.items():
        existing = rt.get_techno_plan(plant, fy, unit)
        merged = dict(existing.get("data", {}))
        is_shop_unit = unit == _PLANT_SHOP_UNIT.get(plant)
        plant_shop_updates = {}
        for e in rows:
            v = e.get("value")
            if v == "":
                continue
            if v is None:
                # Explicit delete: field was cleared back to blank from a
                # previously-saved value (frontend distinguishes this from
                # "never touched", which isn't sent at all).
                if e["param_key"] in merged:
                    del merged[e["param_key"]]
                    saved += 1
                if is_shop_unit and e["param_key"] in _bf_shop_to_plant_shop:
                    plant_shop_updates[_bf_shop_to_plant_shop[e["param_key"]]] = None
                continue
            try:
                fv = float(v)
            except (TypeError, ValueError):
                continue
            merged[e["param_key"]] = {"value": fv, "unit": e.get("unit_str", "")}
            saved += 1
            # Vice versa of the sync in /api/techno-plant-targets' POST: this
            # plant's BF-shop-level unit (see _PLANT_SHOP_UNIT) IS its Shop
            # for the params they share, so a target entered here needs to
            # reach page 27's own store too, or the two would drift apart
            # again the moment either page is used on its own.
            if is_shop_unit and e["param_key"] in _bf_shop_to_plant_shop:
                plant_shop_updates[_bf_shop_to_plant_shop[e["param_key"]]] = fv
        rt.save_techno_plan(plant, fy, unit, merged, is_user_supplied=True)

        if plant_shop_updates:
            shop_existing = dict(rt.get_techno_plan(plant, fy, unit="Shop").get("data", {}))
            for label, fv in plant_shop_updates.items():
                if fv is None:
                    shop_existing.pop(label, None)
                    continue
                existing_obj = shop_existing.get(label)
                unit_str = existing_obj.get("unit", "") if isinstance(existing_obj, dict) else ""
                shop_existing[label] = {"value": fv, "unit": unit_str}
            rt.save_techno_plan(plant, fy, "Shop", shop_existing, is_user_supplied=True)

    return {"status": "success", "fy": fy, "saved": saved}


# Imported Coal / Imported Soft Coal in Blend targets — a separate small
# pair of endpoints rather than folding into /api/techno-page-targets'
# pages 28-30 schema (_TECHNO_DB_SCHEMA/TECHNO_PAGES), since those page
# numbers are the SAME ids main.py uses for actual report pages and this
# concept isn't one of them; and rather than folding into /api/techno-plant-
# targets (page 27's own targets), since that schema has no SAIL column by
# design while this one needs SAIL too. Same underlying storage as both
# (techno_plan_fy via db.get_techno_plan/save_techno_plan) — just a plant
# list that includes SAIL and a fixed 2-key schema instead of a discovered
# one. Read by page_key_parameters.py's _coal_blend_targets (5 plants
# only — that report page has no SAIL column for any row).
_COAL_BLEND_TARGET_UNIT = "Coal_Consumption"
_COAL_BLEND_TARGET_KEY = {"total": "imported_total_pct", "soft": "soft_pct"}
_COAL_BLEND_TARGET_PLANTS = ["BSP", "DSP", "RSP", "BSL", "ISP", "SAIL"]


@app.get("/api/coal-blend-targets")
async def get_coal_blend_targets(fy: str = Query(...)):
    targets = {}
    for plant in _COAL_BLEND_TARGET_PLANTS:
        data = rt.get_techno_plan(plant, fy, unit=_COAL_BLEND_TARGET_UNIT).get("data", {})
        row = {}
        for kind, key in _COAL_BLEND_TARGET_KEY.items():
            v = data.get(key)
            row[kind] = v.get("value") if isinstance(v, dict) else v
        targets[plant] = row
    return {"fy": fy, "plants": _COAL_BLEND_TARGET_PLANTS, "targets": targets}


@app.post("/api/coal-blend-targets")
async def save_coal_blend_targets(payload: dict):
    """Payload: { fy, entries: [{plant, kind, value}] } — kind: "total" or
    "soft". Merges into any existing techno_plan_fy row for (plant,
    Coal_Consumption, fy), same convention as /api/techno-page-targets."""
    fy = payload.get("fy", "")
    entries = payload.get("entries", [])
    if not fy:
        raise HTTPException(status_code=400, detail="fy is required")

    grouped = {}
    for e in entries:
        if e.get("plant") not in _COAL_BLEND_TARGET_PLANTS or e.get("kind") not in _COAL_BLEND_TARGET_KEY:
            continue
        grouped.setdefault(e["plant"], []).append(e)

    saved = 0
    for plant, rows in grouped.items():
        existing = rt.get_techno_plan(plant, fy, _COAL_BLEND_TARGET_UNIT)
        merged = dict(existing.get("data", {}))
        for e in rows:
            v = e.get("value")
            if v == "":
                continue
            if v is None:
                key = _COAL_BLEND_TARGET_KEY[e["kind"]]
                if key in merged:
                    del merged[key]
                    saved += 1
                continue
            try:
                merged[_COAL_BLEND_TARGET_KEY[e["kind"]]] = {"value": float(v), "unit": "%"}
                saved += 1
            except (TypeError, ValueError):
                continue
        rt.save_techno_plan(plant, fy, _COAL_BLEND_TARGET_UNIT, merged, is_user_supplied=True)

    return {"status": "success", "fy": fy, "saved": saved}


@app.get("/api/techno-sms-targets")
async def get_techno_sms_targets(fy: str = Query("2026-27")):
    """
    Get SMS-wise (shop-wise) techno targets for a given FY.
    Response: { fy, sms_shops: {shop: {param: {value, unit}}} }
    """
    try:
        sms_shops = [
            "BSP SMS-2", "BSP SMS-3",
            "DSP SMS",
            "RSP SMS-1", "RSP SMS-2",
            "BSL SMS-1", "BSL SMS-2",
            "ISP SMS-1",
        ]
        result = {}

        for shop in sms_shops:
            plant = shop.split()[0]
            shop_result = rt.get_techno_plan(plant, fy, shop)
            if shop_result and shop_result.get('data'):
                raw_data = shop_result['data']
                shop_params = {}
                for param_name, param_obj in raw_data.items():
                    if isinstance(param_obj, dict):
                        value = param_obj.get('value')
                    else:
                        value = param_obj
                    if value is not None:
                        shop_params[param_name] = value
                result[shop] = shop_params

        return {"fy": fy, "sms_shops": result}
    except Exception as e:
        return {"fy": fy, "sms_shops": {}, "error": str(e)}


@app.post("/api/techno-sms-targets")
async def save_techno_sms_targets(payload: dict):
    """
    Save SMS-wise (shop-wise) techno targets for a FY.
    Payload: { fy: str, sms_shops: {shop: {param: {value, unit}}} }
    """
    try:
        fy = payload.get("fy", "")
        sms_data = payload.get("sms_shops", {})

        if not fy:
            raise ValueError("fy is required")

        saved_count = 0
        for shop, params in sms_data.items():
            if params:
                plant = shop.split()[0]  # Extract plant from "BSP SMS-2"
                unit = shop
                # Ensure params are in {param: {value, unit}} format
                formatted_params = {}
                for param_name, param_value in params.items():
                    if isinstance(param_value, dict) and 'value' in param_value:
                        formatted_params[param_name] = param_value
                    else:
                        formatted_params[param_name] = {"value": param_value, "unit": ""}

                rt.save_techno_plan(plant, fy, unit, formatted_params, is_user_supplied=True)
                saved_count += 1

        return {"status": "success", "fy": fy, "shops_saved": saved_count}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/techno-recalculate-sail-weighted")
async def recalculate_sail_weighted(payload: dict):
    """
    Recalculate SAIL targets using weighted averages based on production targets.

    BF Parameters: Weighted by Plant Hot Metal production target
    SMS Parameters: Weighted by Plant Crude Steel production target

    Payload: { fy: str }
    Response: { status, fy, sail_bf: {param: value}, sail_sms: {param: value} }
    """
    try:
        fy = payload.get("fy", "")
        if not fy:
            raise ValueError("fy is required")

        fy_year = int(fy.split("-")[0])

        # Get all months of this FY for production targets
        months = (
            [f"{fy_year}-{m:02d}" for m in range(4, 13)] +
            [f"{fy_year + 1}-{m:02d}" for m in range(1, 4)]
        )

        conn = dbengine.connect()
        cur = conn.cursor()

        # Fetch HM production targets by plant (for BF params)
        hm_weights = {row[0]: row[1] for row in rp.plan_hm_by_plant(cur, months) if row[1]}

        # Fetch CS production targets by plant (for SMS params)
        cs_weights = {row[0]: row[1] for row in rp.plan_crude_steel_by_plant(cur, months) if row[1]}

        # Simple weighted average for all SMS shops
        # SAIL = Σ(Shop_Value × Shop_Production) / Σ(Shop_Production)
        shop_to_plant = {
            "BSP SMS-2": "BSP", "BSP SMS-3": "BSP",
            "DSP SMS": "DSP",
            "RSP SMS-1": "RSP", "RSP SMS-2": "RSP",
            "BSL SMS-1": "BSL", "BSL SMS-2": "BSL",
            "ISP SMS-1": "ISP",
        }

        # Fetch SMS-wise Crude Steel production for each shop
        # Query SMS items grouped by plant and SMS identifier
        # Items are named: "SMS-2 BLOOM", "SMS-2 SLAB", "SMS-3 BILLET105", etc.
        _sms_rows = rp.plan_sms_items_by_plant(cur, months)

        # Build SMS-wise production totals: {(plant, sms_id): total_cs_production}
        # Some plants (BSP) report BOTH a shop-total item ("SMS-2") AND its own
        # product breakdown ("SMS-2 BLOOM"/"SMS-2 SLAB", which sum to that same
        # total) - summing every item sharing the first token would double-count
        # those plants. Prefer the exact shop-total item when one exists; only
        # fall back to summing sub-items for plants with no separate total row
        # (RSP/BSL: per-caster items only; DSP/ISP: a single differently-named
        # item, which the sum reduces to trivially).
        _exact_items = {}
        _by_sms_id = {}
        for plant_name, item_name, cs_prod in _sms_rows:
            cs_prod = cs_prod or 0
            _exact_items[(plant_name, item_name)] = cs_prod
            # Extract SMS identifier from item_name (e.g., "SMS-2 BLOOM" → "SMS-2")
            sms_id = item_name.split()[0]  # Get first part
            key = (plant_name, sms_id)
            _by_sms_id[key] = _by_sms_id.get(key, 0) + cs_prod
        sms_production = {
            key: _exact_items.get(key, summed)
            for key, summed in _by_sms_id.items()
        }

        # Map shop names to CS production weights
        shop_cs_weights = {}
        for shop, plant in shop_to_plant.items():
            sms_id = shop.split()[-1]  # Get SMS identifier from "BSP SMS-2" → "SMS-2"
            weight = sms_production.get((plant, sms_id))
            if weight is None:
                # ISP's production items are named "SMS CCM-1&2"/"SMS CCM-3" —
                # the shop number isn't in the item name's first token, so the
                # exact (plant, sms_id) lookup above misses. When a plant has
                # only one SMS shop, fall back to its total SMS production.
                plant_shops = [s for s, p in shop_to_plant.items() if p == plant]
                if len(plant_shops) == 1:
                    weight = sum(v for (p, _sid), v in sms_production.items() if p == plant)
            shop_cs_weights[shop] = weight or 0

        # Store metadata about production targets used
        production_metadata = {
            "source": "production_plan_table",
            "fy": fy,
            "months_included": months,
            "hm_item": "Hot Metal",
            "cs_item": "Total Crude Steel",
            "hm_weights": hm_weights,
            "cs_weights": cs_weights,
            "shop_cs_weights": {shop: round(w, 2) for shop, w in shop_cs_weights.items()},
            "shop_to_plant": shop_to_plant
        }

        # Get plant-level BF targets
        plants = ['BSP', 'DSP', 'RSP', 'BSL', 'ISP']
        bf_targets = {}
        for plant in plants:
            plan_result = rt.get_techno_plant_plan(plant, fy)
            plant_data = plan_result.get('data', {}) if plan_result else {}
            if plant_data:
                for param, param_obj in plant_data.items():
                    value = param_obj.get('value') if isinstance(param_obj, dict) else param_obj
                    if value is not None:
                        if param not in bf_targets:
                            bf_targets[param] = []
                        weight = hm_weights.get(plant, 0)
                        if weight:
                            bf_targets[param].append((value, weight))

        # Calculate weighted averages for BF params with calculation details
        sail_bf = {}
        bf_calc_steps = {}
        for param, values in bf_targets.items():
            if param == "BF Productivity":
                # Harmonic mean for BF Productivity
                num = sum(w for v, w in values)
                denom = sum(w / v if v > 0 else 0 for v, w in values)
                sail_bf[param] = round(num / denom, 3) if denom > 0 else None
                # Store calculation details
                bf_calc_steps[param] = {
                    "formula": "Harmonic Mean: Total HM / Σ(HM/Productivity)",
                    "values": [{"plant": plants[i], "value": v, "hm_weight": w, "reciprocal": round(w/v, 6) if v > 0 else 0} for i, (v, w) in enumerate(values)],
                    "total_hm": num,
                    "sum_reciprocal": round(denom, 6),
                    "result": sail_bf[param]
                }
            elif param == "Fuel Rate":
                # Skip Fuel Rate here - will calculate as Coke + Nut Coke + CDI
                continue
            else:
                # Arithmetic mean for other BF params
                total_val = sum(v * w for v, w in values)
                total_weight = sum(w for v, w in values)
                sail_bf[param] = round(total_val / total_weight, 3) if total_weight else None
                # Store calculation details for Coke Rate
                if param == "Coke Rate":
                    bf_calc_steps[param] = {
                        "formula": "Weighted Average: Σ(Value × HM_Weight) / Σ(HM_Weight)",
                        "values": [{"plant": plants[i], "value": v, "hm_weight": w, "product": round(v*w, 2)} for i, (v, w) in enumerate(values)],
                        "sum_products": round(total_val, 2),
                        "sum_weights": total_weight,
                        "result": sail_bf[param]
                    }

        # Calculate Fuel Rate = Coke Rate + Nut Coke Rate + CDI Rate
        coke_sail = sail_bf.get("Coke Rate")
        nut_coke_sail = sail_bf.get("Nut Coke Rate")
        cdi_sail = sail_bf.get("CDI Rate")
        if coke_sail is not None and nut_coke_sail is not None and cdi_sail is not None:
            sail_bf["Fuel Rate"] = round(coke_sail + nut_coke_sail + cdi_sail, 3)

        # SMS shops and their mapping (shop_cs_weights already fetched above)
        sms_shops = [
            "BSP SMS-2", "BSP SMS-3",
            "DSP SMS",
            "RSP SMS-1", "RSP SMS-2",
            "BSL SMS-1", "BSL SMS-2",
            "ISP SMS-1",
        ]

        # Get SMS targets and calculate weighted avg by shop-wise CS production
        sms_targets = {}
        for param in ["Hot Metal Consumption", "Scrap Consumption"]:
            sms_targets[param] = []
            for shop in sms_shops:
                plant = shop.split()[0]
                # Get the shop-level (SMS-wise) data actually entered via
                # /api/techno-sms-targets — stored under unit=<shop name>,
                # not the plant-wide unit='Shop' record.
                plan_result = rt.get_techno_plan(plant, fy, shop)
                shop_data = plan_result.get('data', {}) if plan_result else {}
                weight = shop_cs_weights.get(shop, 0)

                if isinstance(shop_data, dict):
                    param_obj = shop_data.get(param)
                    param_val = param_obj.get('value') if isinstance(param_obj, dict) else param_obj
                    if param_val is not None:
                        sms_targets[param].append((shop, param_val, weight))

        # Calculate weighted averages for SMS params using shop CS weights
        sail_sms = {}
        sms_calc_steps = {}
        sms_shop_mapping = {
            "BSP SMS-2": "BSP", "BSP SMS-3": "BSP",
            "DSP SMS": "DSP",
            "RSP SMS-1": "RSP", "RSP SMS-2": "RSP",
            "BSL SMS-1": "BSL", "BSL SMS-2": "BSL",
            "ISP SMS-1": "ISP",
        }

        for param, values in sms_targets.items():
            if values:
                total_val = sum(v * w for _, v, w in values)
                total_weight = sum(w for _, v, w in values)
                sail_sms[param] = round(total_val / total_weight, 3) if total_weight else None

                # Store calculation details for HM Consumption and Scrap
                if param in ["Hot Metal Consumption", "Scrap Consumption"]:
                    shop_details = []
                    for shop, v, w in values:
                        shop_details.append({
                            "shop": shop,
                            "plant": sms_shop_mapping.get(shop),
                            "value": v,
                            "cs_weight": round(w, 2),
                            "product": round(v*w, 2)
                        })
                    sms_calc_steps[param] = {
                        "formula": "Weighted Average: Σ(Shop_Value × Shop_CS) / Σ(Shop_CS)",
                        "description": "Weighted average: each SMS shop value weighted by that shop's Crude Steel production plan (target), not actual production",
                        "shops": shop_details,
                        "sum_products": round(total_val, 2),
                        "sum_weights": round(total_weight, 2),
                        "result": sail_sms[param]
                    }

        # Calculate TMI as HM + Scrap
        if "Hot Metal Consumption" in sail_sms and "Scrap Consumption" in sail_sms:
            hm = sail_sms["Hot Metal Consumption"]
            sc = sail_sms["Scrap Consumption"]
            if hm is not None and sc is not None:
                sail_sms["TMI"] = round(hm + sc, 3)
                sms_calc_steps["TMI"] = {
                    "formula": "TMI = HM Consumption + Scrap Consumption",
                    "hm_consumption": hm,
                    "scrap_consumption": sc,
                    "result": sail_sms["TMI"]
                }

        conn.close()

        # Save computed SAIL values in {param: {value, unit}} format
        computed_sail = {}
        for param, value in {**sail_bf, **sail_sms}.items():
            computed_sail[param] = {"value": value, "unit": ""}

        rt.save_sail_techno_plan(fy, computed_sail, is_user_supplied=False,
                                calculated_json=computed_sail, calculation_method={})

        return {
            "status": "success",
            "fy": fy,
            "sail_bf": sail_bf,
            "sail_sms": sail_sms,
            "bf_calculations": bf_calc_steps,
            "sms_calculations": sms_calc_steps,
            "production_metadata": production_metadata,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


_MONTHS_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                 "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
_RADAR_PLANTS = ["BSP", "DSP", "RSP", "BSL", "ISP"]
# Display name -> (unit, candidate snake_case keys tried in order). Coal to Hot
# Metal / Specific Energy Consumption / Specific CO2 Emissions live under the
# plant's 'General' unit; Fuel Rate is a Blast Furnace param under 'BF_Shop'
# (ISP has no separate shop-level row — its one furnace unit 'BF-5' doubles as
# the shop figure, same fallback api_techno_manual.py's _get_bf_shop_data uses).
#
# CO2 uses "sp_co2_emission" (from the EMD monthly EPI report — see
# techno_project/coal_co2_epi_extractor.py). The older "specific_co2_emissions"
# key some plants' own self-reported extractors used to write has been
# retired — every plant's own techno extractor (ISP/RSP/BSP-OISCO) now
# writes this same "sp_co2_emission" key too (per direct instruction,
# 2026-09-15), so there's exactly one field to read here. Same "sole
# source, populated across all 5 plants" key page_techno.py's BF_SAIL_SPECS
# already uses for "Sp. CO2 Emission".
_RADAR_PARAMS = {
    "coal_to_hm":                   ("General", ["coal_to_hm"]),
    "specific_energy_consumption":  ("General", ["specific_energy_consumption", "sp_energy", "specific_energy"]),
    "specific_co2_emissions":       ("General", ["sp_co2_emission"]),
    "fuel_rate":                    ("BF_Shop", ["fuel_rate"]),
}


def _radar_default_month() -> str:
    """Last calendar month (same convention as every other page's
    getDefaultPeriod — the current month's data is typically still being
    entered, so the latest techno_data row is often sparse); falls back to
    the latest available month with any techno data at all if even that's
    empty."""
    available = rt.get_techno_months() or []
    _now = _dt.datetime.now()
    last_month = (_now.replace(day=1) - _dt.timedelta(days=1)).strftime("%Y-%m")
    return last_month if last_month in available else (available[0] if available else None)


def _radar_months_between(start: str, end: str) -> list:
    if start > end:
        start, end = end, start
    y, m = int(start[:4]), int(start[5:7])
    ey, em = int(end[:4]), int(end[5:7])
    months = []
    while (y, m) <= (ey, em) and len(months) < 120:
        months.append(f"{y}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return months


def _radar_plant_value(cur, plant: str, report_month: str, unit: str, keys: list, period: str):
    units_to_try = [unit]
    if unit == "BF_Shop" and plant == "ISP":
        units_to_try = ["BF_Shop", "BF-5"]
    for u in units_to_try:
        r = rt.json_row(cur, plant, report_month, u)
        if not r:
            continue
        try:
            period_data = json.loads(r[0]).get(period, {})
        except (ValueError, TypeError):
            continue
        for k in keys:
            v = period_data.get(k)
            if isinstance(v, (int, float)):
                return float(v)
    return None


@app.get("/api/techno/plant-radar-summary")
async def get_techno_plant_radar_summary(start: str = Query(None), end: str = Query(None)):
    """Coal to Hot Metal / Fuel Rate / Specific Energy Consumption / Specific
    CO2 Emissions for all 5 plants — feeds the Home page radar chart.

    start == end (including the single-month default): cumulative FY-to-date
    (till_month) figures for that month — same as before.
    start != end: average of each month's own (non-cumulative) figure across
    the range — a custom-period comparison, not tied to the FY-to-date window.
    Both default to last calendar month when omitted."""
    default_month = _radar_default_month()
    start = start or default_month
    end = end or start
    if not start:
        return {"start": None, "end": None, "period_label": "", "plants": []}
    if start > end:
        start, end = end, start

    if start == end:
        report_month = start
        y, m = int(report_month[:4]), int(report_month[5:7])
        fy_start = y if m >= 4 else y - 1
        period_label = f"Apr'{str(fy_start)[2:]} – {_MONTHS_SHORT[m - 1]}'{str(y)[2:]}"
    else:
        sy, sm = int(start[:4]), int(start[5:7])
        ey, em = int(end[:4]), int(end[5:7])
        period_label = f"{_MONTHS_SHORT[sm - 1]}'{str(sy)[2:]} – {_MONTHS_SHORT[em - 1]}'{str(ey)[2:]} (avg)"

    conn = dbengine.connect()
    cur = conn.cursor()
    plants_out = []
    try:
        for plant in _RADAR_PLANTS:
            row = {"plant": plant}
            for display_key, (unit, keys) in _RADAR_PARAMS.items():
                if start == end:
                    row[display_key] = _radar_plant_value(cur, plant, start, unit, keys, "till_month")
                else:
                    vals = [
                        v for v in (
                            _radar_plant_value(cur, plant, mo, unit, keys, "month")
                            for mo in _radar_months_between(start, end)
                        ) if v is not None
                    ]
                    row[display_key] = round(sum(vals) / len(vals), 4) if vals else None
            plants_out.append(row)
    finally:
        conn.close()

    return {"start": start, "end": end, "period_label": period_label, "plants": plants_out}


@app.get("/api/techno-summary")
async def get_techno_summary(fy: str = Query("2026-27")):
    """
    Get comprehensive techno targets summary for PDF and visualization
    Returns BF and SMS targets with graph data
    """
    try:
        fy_year = int(fy.split("-")[0])

        conn = dbengine.connect()
        cur = conn.cursor()

        # Get all plants and their BF targets
        plants = ['BSP', 'DSP', 'RSP', 'BSL', 'ISP']
        bf_data = {}
        for plant in plants:
            plan_result = rt.get_techno_plant_plan(plant, fy)
            plan_data = plan_result.get('data', {}) if plan_result else {}
            if plan_data:
                # Extract values from {param: {value, unit}} format
                formatted_data = {}
                for param, param_obj in plan_data.items():
                    if isinstance(param_obj, dict):
                        formatted_data[param] = param_obj
                    else:
                        formatted_data[param] = {"value": param_obj, "unit": ""}
                bf_data[plant] = formatted_data

        # Get all SMS shops and their targets
        sms_shops = [
            "BSP SMS-2", "BSP SMS-3",
            "DSP SMS",
            "RSP SMS-1", "RSP SMS-2",
            "BSL SMS-1", "BSL SMS-2",
            "ISP SMS-1",
        ]
        sms_data = {}
        for shop in sms_shops:
            plant = shop.split()[0]
            shop_result = rt.get_techno_plan(plant, fy, shop)
            shop_data = shop_result.get('data', {}) if shop_result else {}
            if shop_data:
                sms_data[shop] = shop_data

        # Get SAIL targets
        sail_result = rt.get_sail_techno_plan(fy)
        sail_data = sail_result.get('data', {}) if sail_result else {}

        # Get production data for context
        months = (
            [f"{fy_year}-{m:02d}" for m in range(4, 13)] +
            [f"{fy_year + 1}-{m:02d}" for m in range(1, 4)]
        )

        # HM production by plant
        hm_weights = {row[0]: row[1] for row in rp.plan_hm_by_plant(cur, months)}

        # CS production by plant and SMS shop
        shop_to_plant = {
            "BSP SMS-2": "BSP", "BSP SMS-3": "BSP",
            "DSP SMS": "DSP",
            "RSP SMS-1": "RSP", "RSP SMS-2": "RSP",
            "BSL SMS-1": "BSL", "BSL SMS-2": "BSL",
            "ISP SMS-1": "ISP",
        }
        shop_cs_weights = {}
        for shop, plant in shop_to_plant.items():
            shop_parts = shop.split()
            sms_identifier = " ".join(shop_parts[1:]) if len(shop_parts) > 1 else shop
            result = rp.plan_sms_shop_sum(cur, months, sms_identifier, plant)
            weight = result[0] if result and result[0] else None
            if weight is None:
                # ISP's production items are named "SMS CCM-1&2"/"SMS CCM-3" —
                # the shop number isn't in the item name, so the exact/prefix
                # match above misses. When a plant has only one SMS shop, fall
                # back to summing all of its "SMS%" production items.
                plant_shops = [s for s, p in shop_to_plant.items() if p == plant]
                if len(plant_shops) == 1:
                    fallback = rp.plan_all_sms_sum(cur, months, plant)
                    weight = fallback[0] if fallback and fallback[0] else 0
            shop_cs_weights[shop] = weight or 0

        conn.close()

        return {
            "status": "success",
            "fy": fy,
            "bf_targets": bf_data,
            "sms_targets": sms_data,
            "sail_targets": sail_data,
            "production_context": {
                "hm_weights": hm_weights,
                "sms_cs_weights": shop_cs_weights
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8082))
    # access_log off: the frontend's polling made up most of the log; errors still log.
    uvicorn.run(app, host="0.0.0.0", port=port, access_log=False)
