"""RMT Availability report: repo.misc rmt_avail_manual / save_rmt_avail_manual
and rmt_avail's row mapping and calculation."""
from repo import conn as rc
from repo import misc as rmisc


def _n():
    with rc.cursor() as cur:
        cur.execute("SELECT n FROM data_version WHERE id = 1")
        return cur.fetchone()[0]


def _row(key, **kw):
    return {"row_key": key, "export_qty": None, "ps_ic": None, "stock": None,
            "app_typed": None, "op_typed": None, "remarks": None, **kw}


def test_save_read_replace(mysql_db):
    assert rmisc.rmt_avail_manual("2026-11") is None
    n0 = _n()
    rmisc.save_rmt_avail_manual("2026-11", [
        _row("BSP.wire_rods", ps_ic=3, export_qty=0, remarks="**UTS-90**"),
        _row("BSL.semis", op_typed=60.5)], "a@sail.in")
    assert _n() > n0
    m = rmisc.rmt_avail_manual("2026-11")
    assert m["BSP.wire_rods"]["ps_ic"] == 3 and m["BSP.wire_rods"]["export_qty"] == 0   # 0 kept as 0
    assert m["BSP.wire_rods"]["stock"] is None and m["BSL.semis"]["op_typed"] == 60.5
    rmisc.save_rmt_avail_manual("2026-11", [_row("BSP.mm", ps_ic=4)], None)
    assert list(rmisc.rmt_avail_manual("2026-11")) == ["BSP.mm"]
    rmisc.save_rmt_avail_manual("2026-11", [], None)
    assert rmisc.rmt_avail_manual("2026-11") is None


# ── rmt_avail.compute: mapping and the sheet's formulas ─────────────────────
import pytest

import rmt_avail


def _by_key(rows):
    return {r["key"]: r for r in rows}


def _compute(cells=None, ipt=None, manual=None):
    return _by_key(rmt_avail.compute(cells or {}, ipt or {}, manual or {}))


def test_mapped_cells_and_net_availability():
    r = _compute({("BSP", "WIRERODS"): {"app": 44.4314, "op": 44}},
                 manual={"BSP.wire_rods": {"ps_ic": 3}})["BSP.wire_rods"]
    assert (r["app"], r["op"], r["app_mapped"], r["op_mapped"], r["op_is_app"]) == (44.4314, 44, True, True, False)
    assert r["avail"] == 41


def test_ipt_lands_on_semis_and_reduces_availability():
    r = _compute({("BSL", "Saleable Semis"): {"app": 50, "op": 60}}, ipt={"BSL": 60})
    assert r["BSL.semis"]["ipt"] == 60 and r["BSL.semis"]["avail"] == 0
    assert r["BSL.hrc"]["ipt"] is None


def test_op_defaults_to_app_and_stock_rows_add_stock():
    r = _compute(manual={"RSP.npm": {"app_typed": 107, "export_qty": 0.3, "ps_ic": 1, "stock": 2}})["RSP.npm"]
    assert r["op_is_app"] and r["op"] == 107 and r["app_mapped"] is False
    assert r["avail"] == pytest.approx(107 + 2 - 0.3 - 1)


def test_typed_op_beats_db_and_zero_is_kept():
    r = _compute({("DSP", "MM"): {"app": 38, "op": 38}}, manual={"DSP.mm": {"op_typed": 0}})["DSP.mm"]
    assert r["op"] == 0 and r["avail"] == 0


def test_missing_mapped_item_is_blank_and_ignored_in_totals():
    out = _compute({("BSP", "MM"): {"app": 61, "op": 49}})
    assert out["BSP.wire_rods"]["app"] is None and out["BSP.wire_rods"]["avail"] is None
    assert out["BSP.total"]["app"] == 61 and out["BSP.total"]["op"] == 49


def test_rsp_ssl_rows_are_left_out_of_the_total_and_groups_follow_the_sheet():
    out = _compute(manual={"RSP.hrp_ssl_old": {"app_typed": 10}, "RSP.npm": {"app_typed": 107},
                           "BSP.plates": {"app_typed": 120}, "BSP.mm": {"app_typed": 61},
                           "DSP.mm": {"app_typed": 38}, "ISP.usm": {"app_typed": 59.5},
                           "BSL.hrc": {"app_typed": 100}, "ASP.main": {"app_typed": 11.34}})
    assert out["RSP.total"]["app"] == 107
    assert out["G.5isp"]["app"] == 120 + 61 + 38 + 59.5 + 107 + 100
    assert out["G.lp"]["app"] == 61 + 38 + 59.5          # BSP total - BSP plates + DSP + ISP
    assert out["G.fp"]["app"] == 120 + 107 + 100         # BSP plates + RSP + BSL
    assert out["G.sail"]["app"] == out["G.5isp"]["app"] + 11.34


def test_every_key_is_unique_and_form_keys_are_the_editable_rows():
    keys = [r["key"] for r in rmt_avail.ROWS]
    assert len(keys) == len(set(keys))
    assert "BSP.wire_rods" in rmt_avail.form_keys() and "BSP.total" in rmt_avail.form_keys()
    assert "G.sail" in rmt_avail.form_keys()      # remarks can be typed on every row


# ── API ──────────────────────────────────────────────────────────────────────
import io

from fastapi.testclient import TestClient


@pytest.fixture
def tc(mysql_db, monkeypatch):
    import main
    monkeypatch.setattr(main, "_is_gated", lambda method, path: False)
    return TestClient(main.app, raise_server_exceptions=False)


def test_save_then_form_returns_typed_values(tc):
    body = {"month": "2026-11", "rows": [{"row_key": "BSP.wire_rods", "ps_ic": 3, "remarks": " note "},
                                        {"row_key": "BSP.mm"}]}
    assert tc.post("/api/rmt-avail", json=body).json() == {"status": "ok", "rows": 1}   # empty row dropped
    rows = {r["key"]: r for r in tc.get("/api/rmt-avail/form?month=2026-11").json()["rows"]}
    assert rows["BSP.wire_rods"]["typed"]["ps_ic"] == 3 and rows["BSP.wire_rods"]["typed"]["remarks"] == "note"
    assert rows["BSP.wire_rods"]["ps_ic"] == 3


def test_unknown_row_and_bad_month_are_400(tc):
    assert tc.post("/api/rmt-avail", json={"month": "2026-11", "rows": [{"row_key": "NOPE"}]}).status_code == 400
    assert tc.get("/api/rmt-avail?month=2026-13").status_code == 400


def test_xlsx_download_has_title_and_rows(tc):
    from openpyxl import load_workbook
    tc.post("/api/rmt-avail", json={"month": "2026-11", "rows": [{"row_key": "BSP.wire_rods", "ps_ic": 3}]})
    r = tc.get("/api/rmt-avail/xlsx?month=2026-11")
    assert r.status_code == 200 and "RMT_Availability_2026-11.xlsx" in r.headers["content-disposition"]
    ws = load_workbook(io.BytesIO(r.content)).active
    assert "Nov'26" in ws["B1"].value
    labels = [c.value for c in ws["B"]]
    assert "Wire Rods" in labels and "SAIL (Total)" in labels


def test_pdf_is_one_page(tc):
    import pypdfium2
    tc.post("/api/rmt-avail", json={"month": "2026-11", "rows": [{"row_key": "BSP.wire_rods", "remarks": "UTS-90 <b>"}]})
    r = tc.get("/api/rmt-avail/pdf?month=2026-11")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")
    assert len(pypdfium2.PdfDocument(r.content)) == 1


def test_preview_calculates_without_saving(tc):
    body = {"month": "2026-11", "rows": [{"row_key": "RSP.npm", "app_typed": 107, "ps_ic": 1, "stock": 2}]}
    rows = {r["key"]: r for r in tc.post("/api/rmt-avail/preview", json=body).json()["rows"]}
    assert rows["RSP.npm"]["app"] == 107 and rows["RSP.npm"]["avail"] == pytest.approx(107 + 2 - 1)
    assert rows["RSP.npm"]["has_stock"] and rows["RSP.npm"]["editable"]
    assert tc.get("/api/rmt-avail/form?month=2026-11").json()["rows"][0]["kind"] == "plant"
    assert rmisc.rmt_avail_manual("2026-11") is None            # nothing was saved


# ── auto-filled plant remarks ───────────────────────────────────────────────

def _plant_cells():
    cells = {}
    for plant, hm, cs, ss in (("BSP", 577, 564, 506), ("DSP", 174, 159, 151)):
        cells[(plant, "Hot Metal")] = {"app": hm, "op": hm}
        cells[(plant, "Total Crude Steel")] = {"app": cs, "op": cs + 1.4}
        cells[(plant, "Saleable Steel")] = {"app": ss, "op": ss + 5}
    return cells


def test_plant_header_and_total_remarks_are_filled_from_the_database():
    out = _compute(_plant_cells())
    assert out["BSP.hdr"]["remarks"] == "APP (HM:577; CS:564; SS:506)"
    assert out["BSP.total"]["remarks"] == "OP (HM:577; CS:565; SS:511)"
    assert out["BSP.hdr"]["remarks_auto"] == out["BSP.hdr"]["remarks"]
    assert out["G.5isp"]["remarks"] == "APP (HM:751; CS:723; SS:657)\nOP (HM:751; CS:726; SS:667)"
    assert out["BSP.wire_rods"]["remarks"] is None and out["BSP.wire_rods"]["remarks_auto"] is None


def test_typed_remark_replaces_the_auto_text_and_blank_does_not():
    out = _compute(_plant_cells(), manual={"BSP.hdr": {"remarks": "Own text"}, "BSP.total": {"remarks": "  "}})
    assert out["BSP.hdr"]["remarks"] == "Own text" and out["BSP.hdr"]["remarks_auto"].startswith("APP (HM:577")
    assert out["BSP.total"]["remarks"].startswith("OP (HM:577")


def test_no_plan_data_means_no_auto_remark_and_a_missing_figure_is_left_out():
    assert _compute()["BSP.hdr"]["remarks"] is None
    cells = {("BSP", "Hot Metal"): {"app": 577, "op": 577}}
    assert _compute(cells)["BSP.hdr"]["remarks"] == "APP (HM:577)"


# ── Saleable Steel remark = the plant's mill remarks, concatenated ──────────

def test_subtotal_remark_is_the_op_line_then_the_mills_remarks_in_order():
    manual = {"DSP.msm": {"remarks": "MSM **note**"}, "DSP.mm": {"remarks": " MM note "},
              "DSP.wheel": {"remarks": "  "}, "BSP.mm": {"remarks": "other plant"}}
    out = _compute(_plant_cells(), manual=manual)
    assert out["DSP.total"]["remarks"] == "OP (HM:174; CS:160; SS:156)\nMSM **note**\nMM note"
    assert out["DSP.total"]["remarks_auto"] == out["DSP.total"]["remarks"]
    assert out["BSP.total"]["remarks"] == "OP (HM:577; CS:565; SS:511)\nother plant"


def test_subtotal_remark_without_plan_data_is_just_the_mills_and_typed_wins():
    out = _compute(manual={"DSP.msm": {"remarks": "MSM note"}, "DSP.mm": {"remarks": "MM note"}})
    assert out["DSP.total"]["remarks"] == "MSM note\nMM note"
    out = _compute(manual={"DSP.msm": {"remarks": "MSM note"}, "DSP.total": {"remarks": "Own"}})
    assert out["DSP.total"]["remarks"] == "Own" and out["DSP.total"]["remarks_auto"] == "MSM note"
    assert _compute()["DSP.total"]["remarks"] is None


def test_spu_jagdishpur_and_sm_map_from_the_database_but_kandrori_has_no_item():
    out = _compute({("DSP", "SPU Jagdishpur"): {"app": 10, "op": 10}, ("DSP", "SM"): {"app": 9, "op": 9}})
    assert (out["DSP.spu_j"]["app"], out["DSP.spu_j"]["op"], out["DSP.spu_j"]["app_mapped"]) == (10, 10, True)
    assert out["DSP.sm"]["app_mapped"] is True
    assert out["DSP.spu_k"]["app"] is None and out["DSP.spu_k"]["app_mapped"] is False


def test_remark_formatting_reaches_excel_and_pdf(tc):
    import rmt_avail_pdf
    from openpyxl import load_workbook
    from openpyxl.cell.rich_text import CellRichText
    tc.post("/api/rmt-avail", json={"month": "2026-11", "rows": [
        {"row_key": "DSP.msm", "remarks": "Closed **w.e.f 17.10.25** [red]urgent[/red]"}]})
    ws = load_workbook(io.BytesIO(tc.get("/api/rmt-avail/xlsx?month=2026-11").content), rich_text=True).active
    cells = [c.value for c in ws["J"] if c.value]
    assert any(isinstance(v, CellRichText) and "w.e.f 17.10.25" in str(v) and "**" not in str(v) for v in cells)
    html = rmt_avail_pdf.build_html(tc.get("/api/rmt-avail?month=2026-11").json(), {})
    assert "<b>w.e.f 17.10.25</b>" in html and 'class="rk-red"' in html


# ── RMT Production Plan: Saleable Steel remarks come from the mills' remarks here ──
import rmt_plan


def test_mill_remarks_by_plant_concatenates_in_row_order():
    got = rmt_avail.mill_remarks_by_plant({"DSP.mm": {"remarks": "MM note"}, "DSP.msm": {"remarks": " MSM **x** "},
                                           "DSP.wheel": {"remarks": "  "}, "BSP.mm": {"remarks": "BSP mm"},
                                           "DSP.total": {"remarks": "not a mill"}})
    assert got == {"DSP": "MSM **x**\nMM note", "BSP": "BSP mm"}


def test_plan_saleable_steel_remarks_are_mapped_from_the_availability_mills(mysql_db):
    rmisc.save_rmt_avail_manual("2026-11", [_row("DSP.msm", remarks="MSM: C/R from 06.01.27"),
                                           _row("DSP.mm", remarks="MM note"), _row("RSP.npm", remarks="NPM note")], None)
    page = {s["key"]: {r["row"]: r["remarks"] for r in s["rows"]} for s in rmt_plan.generate("2026-11")["page1"]}
    assert page["SS"]["DSP"] == "MSM: C/R from 06.01.27\nMM note" and page["SS"]["RSP"] == "NPM note"
    assert page["SS"]["BSP"] is None and page["CS"]["DSP"] is None and page["HM"]["DSP"] is None
    # a remark typed on the plan's own Saleable Steel row wins; blank does not
    rmisc.save_rmt_plan_manual("2026-11", None, None, [{"section": "SS", "row_label": "DSP", "remarks": "Own"},
                                                        {"section": "SS", "row_label": "RSP", "remarks": "  "}], [], [], None)
    page = {s["key"]: {r["row"]: r["remarks"] for r in s["rows"]} for s in rmt_plan.generate("2026-11")["page1"]}
    assert page["SS"]["DSP"] == "Own" and page["SS"]["RSP"] == "NPM note"


def test_plan_form_lists_the_mapped_saleable_steel_remarks(tc):
    rmisc.save_rmt_avail_manual("2026-11", [_row("DSP.msm", remarks="MSM note")], None)
    body = tc.get("/api/rmt-plan/form?month=2026-11").json()
    assert body["mapped_notes"] == {"SS|DSP": "MSM note"}
