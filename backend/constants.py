ALL_PLANTS = ['BSP', 'DSP', 'RSP', 'BSL', 'ISP', 'ASP', 'SSP', 'VISL']
FIVE_PLANTS = ['BSP', 'DSP', 'RSP', 'BSL', 'ISP']
FIVE_PLANTS_VISL = ['BSP', 'DSP', 'RSP', 'BSL', 'ISP', 'VISL']

# Each gated write route (see main.py's EditorAdminGateMiddleware) belongs to
# exactly one "module" — the unit an admin restricts an editor to via
# /admin/users. `is_delete` routes are additionally gated by the user's
# global can_delete flag, independent of module access. Entries are
# (method, path_template, is_delete). Lives here (not in main.py) so
# api_admin.py can import it without a circular import.
PAGE_MODULES = {
    "techno": {
        "label": "Techno Data Entry",
        "routes": [
            ("POST", "/api/bsp-techno/insert", False),
            ("POST", "/api/bsp-techno/extract/techno", False),
            ("POST", "/api/bsp-techno/extract/oisco", False),
            ("POST", "/api/dsp-techno/extract", False),
            ("POST", "/api/isp-techno/extract", False),
            ("POST", "/api/mcr-techno/cumulative-all", False),
            ("POST", "/api/mcr-techno/insert", False),
            ("POST", "/api/rsp-techno/insert", False),
            ("POST", "/api/rsp-techno/extract", False),
            ("POST", "/api/coal-co2/insert", False),
            ("POST", "/api/techno/manual/save", False),
            ("POST", "/api/techno/manual/sail/calculate", False),
            ("POST", "/api/techno/extract", False),
            ("POST", "/api/techno/insert", False),
            ("POST", "/api/techno/insert-months", False),
            ("POST", "/api/bsl-bf-techno/save", False),
            ("POST", "/api/techno-entries", False),
            ("POST", "/api/techno-targets", False),
            ("POST", "/api/techno-manual-save", False),
            ("POST", "/api/techno-plan", False),
            ("POST", "/api/techno-plant-plan", False),
            ("POST", "/api/sail-techno-plan", False),
            ("POST", "/api/techno-calculate-sail-actuals", False),
            ("POST", "/api/techno-sail-targets", False),
            ("POST", "/api/techno-recalculate-sail", False),
            ("POST", "/api/techno-plant-targets", False),
            ("POST", "/api/techno-page-targets", False),
            ("POST", "/api/techno-sms-targets", False),
            ("POST", "/api/techno-recalculate-sail-weighted", False),
            ("POST", "/api/bsp-bf-techno/insert", False),
            ("POST", "/api/rsp-bf-glance/insert", False),
        ],
    },
    "production": {
        "label": "Production Reports",
        "routes": [
            ("POST", "/api/data", False),
            ("POST", "/api/upload-excel", False),
            ("POST", "/api/upload-excel-plan", False),
            ("POST", "/api/confirm-plan", False),
            ("POST", "/api/confirm-extraction", False),
            ("POST", "/api/save-item-alias", False),
            ("POST", "/api/production-entry", False),
            ("POST", "/api/production-item-range", False),
            ("POST", "/api/mou-plan/insert", False),
        ],
    },
    "special_steel": {
        "label": "Special Steel",
        "routes": [
            ("POST", "/api/special-steel-manual/save", False),
            ("POST", "/api/special-steel-abp", False),
            ("POST", "/api/special-steel/grade-clubs", False),
            ("DELETE", "/api/special-steel/grade-clubs", True),
            ("POST", "/api/special-steel-ipt-actual/bulk", False),
            ("POST", "/api/special-steel-ipt-requirement/bulk", False),
            ("POST", "/api/special-steel-ipt-requirement/delete", True),
            ("POST", "/api/special-steel-physical/grid", False),
        ],
    },
    "ipt": {
        "label": "IPT",
        "routes": [
            ("POST", "/api/ipt-entry", False),
            ("POST", "/api/ipt-entries/bulk", False),
            ("POST", "/api/ipt-delete", True),
        ],
    },
    "capital_repair": {
        "label": "Capital Repair",
        "routes": [
            ("POST", "/api/capital-repair-entry", False),
            ("POST", "/api/capital-repair-row", False),
            ("POST", "/api/capital-repair-reorder", False),
            ("DELETE", "/api/capital-repair-row/{row_id}", True),
        ],
    },
    "breakdown": {
        "label": "Breakdown Entry",
        "routes": [
            ("POST", "/api/breakdown", False),
            ("PATCH", "/api/breakdown/{breakdown_id}", False),
            ("DELETE", "/api/breakdown/{breakdown_id}", True),
        ],
    },
    "conversion_stock": {
        "label": "Conversion & Stock",
        "routes": [
            ("POST", "/api/conversion-entry", False),
            ("POST", "/api/stock-entry", False),
        ],
    },
    "todo": {
        "label": "To-Do",
        "routes": [
            ("POST", "/api/todo/add", False),
            ("POST", "/api/todo/{job_id}/update", False),
            ("POST", "/api/todo/{job_id}/complete", False),
            ("POST", "/api/todo/{job_id}/reopen", False),
            ("POST", "/api/todo/{job_id}/delete", True),
        ],
    },
    "op_plan": {
        "label": "Operating Plan (OP)",
        "routes": [
            ("POST", "/api/op-plan", False),
            ("POST", "/api/op-plan/extract", False),
        ],
    },
    "rmt_plan": {
        "label": "RMT Production Plan (remarks, IPT, stock)",
        "routes": [
            ("POST", "/api/rmt-plan", False),
        ],
    },
    "rmt_avail": {
        "label": "RMT Availability (Saleable Steel plan and availability)",
        "routes": [
            ("POST", "/api/rmt-avail", False),
        ],
    },
    "abp_plan": {
        "label": "ABP Plan (plant plan versions)",
        "routes": [
            ("POST", "/api/abp-plan/version", False),
            ("POST", "/api/abp-plan/version/{version_id}", False),
            ("POST", "/api/abp-plan/version/{version_id}/select", False),
            ("DELETE", "/api/abp-plan/version/{version_id}", True),
        ],
    },
    "unique_activities": {
        "label": "Unique Activities",
        "routes": [
            ("POST", "/api/unique-activities/add", False),
            ("POST", "/api/unique-activities/{activity_id}/update", False),
            ("POST", "/api/unique-activities/{activity_id}/delete", True),
        ],
    },
    "worklog": {
        "label": "Worklog",
        "routes": [
            ("POST", "/api/worklog/add", False),
            ("POST", "/api/worklog/{entry_id}/update", False),
            ("POST", "/api/worklog/{entry_id}/delete", True),
        ],
    },
    "bf_benchmark": {
        "label": "BF Benchmarking",
        "routes": [
            ("POST", "/api/bf-benchmark/external-bfs", False),
            ("PATCH", "/api/bf-benchmark/external-bfs/{bf_id}", False),
            ("POST", "/api/bf-benchmark/external-bfs/{bf_id}/entry", False),
            ("PATCH", "/api/bf-benchmark/sail-meta", False),
        ],
    },
    "capacity": {
        "label": "Annual Capacity",
        "routes": [
            ("POST", "/api/capacity", False),
            ("PATCH", "/api/capacity/{entry_id}", False),
            ("DELETE", "/api/capacity/{entry_id}", True),
        ],
    },
    "key_highlights": {
        "label": "Key Highlights",
        "routes": [
            ("POST", "/api/page3-narrative", False),
        ],
    },
    "cost_trend": {
        "label": "Cost Trend",
        "routes": [
            ("POST", "/api/cost-trend/annual", False),
            ("POST", "/api/cost-trend/monthly", False),
            ("POST", "/api/cost-trend-extract/confirm", False),
        ],
    },
    "sail_mines": {
        "label": "SAIL Mines",
        "routes": [
            ("POST", "/api/sail-mines/monthly", False),
            ("POST", "/api/mines-production-despatch/monthly", False),
            ("POST", "/api/mines-sales-booking", False),
        ],
    },
    "sail_1page": {
        "label": "SAIL One-Page Report",
        "routes": [
            ("POST", "/api/sail-1page/confirm", False),
        ],
    },
    "steel_sector_performance": {
        "label": "Steel Sector Performance",
        "routes": [
            ("POST", "/api/steel-sector-performance/confirm", False),
        ],
    },
    "do_letter": {
        "label": "DO Letter",
        "routes": [
            ("POST", "/api/do-letter/remarks", False),
        ],
    },
    "secretary_review": {
        "label": "Secretary Review",
        "routes": [
            ("POST", "/api/secretary-review/texts", False),
            # "Reset from DB" — reverts a block to the DB default, so not a delete right
            ("DELETE", "/api/secretary-review/texts", False),
        ],
    },
    "coal_blend_targets": {
        "label": "Coal Blend Targets",
        "routes": [
            ("POST", "/api/coal-blend-targets", False),
        ],
    },
    "coal_omi": {
        "label": "Coal OMI",
        "routes": [
            ("POST", "/api/coal-omi/insert", False),
            ("POST", "/api/coal-omi/opening-stock", False),
        ],
    },
    "power_omi": {
        "label": "Power OMI",
        "routes": [
            ("POST", "/api/power-omi/insert", False),
        ],
    },
    "rake_despatch": {
        "label": "Rake Despatch (Despatch Summary Report)",
        "routes": [
            ("POST", "/api/rake-despatch/insert", False),
        ],
    },
    "rake_detention": {
        "label": "Rake Detention",
        "routes": [
            ("POST", "/api/rake-detention/master", False),
            # hides a master row; reversible, so an edit rather than a delete
            ("POST", "/api/rake-detention/master/deactivate", False),
            ("POST", "/api/rake-detention/grid", False),
        ],
    },
    "rail_report": {
        "label": "Rail Production & Dispatch",
        "routes": [
            ("POST", "/api/rail-report/grid", False),
        ],
    },
    "market_intel": {
        "label": "Market Intelligence",
        "routes": [
            ("POST", "/api/market-intel/grid", False),
        ],
    },
    "board_note": {
        "label": "Board Note Text",
        "routes": [
            # an empty text clears a row; counted as an edit, like Secretary Review's reset
            ("POST", "/api/board-note/manual-text", False),
        ],
    },
}
