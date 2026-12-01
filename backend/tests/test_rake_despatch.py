"""Rake despatch (Despatch Summary Report): the PDF extractor against the
Oct'26 sample, the insight functions on small hand-made figures, and the
repo save / report build end to end in a throwaway database."""
import pytest

from conftest import find_sample

SAMPLE = "Miscellaneous/Despatch Summary Report 2026-10.pdf"


@pytest.fixture(scope="module")
def extracted():
    path = find_sample(SAMPLE)
    if not path:
        pytest.skip(f"sample not found: {SAMPLE}")
    from excel_extractors.pdf_extractor_rake_despatch import extract
    return extract(path)


# ── extractor ────────────────────────────────────────────────────────────────

def test_month_and_fy(extracted):
    assert (extracted["as_on"], extracted["report_month"], extracted["fy"]) == ("2026-11-01", "2026-10", "2026-27")


def test_nov26_sample_reads():
    """Nov'26 PDF: printed 'REPORT AS ON 31 . 11. 2026' (no such day) and its
    page 2 / page 5 tables sit at other x positions than Oct'26's."""
    path = find_sample("Miscellaneous/Dispatch_report_2026-11.pdf")
    if not path:
        pytest.skip("Nov'26 sample not found")
    from excel_extractors.pdf_extractor_rake_despatch import extract
    r = extract(path)
    assert (r["as_on"], r["report_month"], r["fy"]) == ("2026-12-01", "2026-11", "2026-27")
    c = r["commodities"]
    assert c["BSP"]["IRON_STEEL"] == {"plan_per_day": 7.4, "rakes": 203}
    assert c["BSP"]["IRON_STEEL_DMT"] == {"plan_per_day": None, "rakes": 100}
    # by-product columns sit elsewhere than in Oct'26; BSP coke is 0.33/day, 10 rakes
    assert c["BSP"]["COKE"] == {"plan_per_day": 0.33, "rakes": 10}
    assert c["RSP"]["SLAG"] == {"plan_per_day": 1, "rakes": 25} and c["ISP"]["SINTER"]["rakes"] == 0
    assert not any("iron & steel rakes" in x for x in r["checks"])   # pages 1, 2, 5 agree for Nov


def test_page1_commodities(extracted):
    c = extracted["commodities"]
    assert c["BSP"]["IRON_STEEL"] == {"plan_per_day": 7, "rakes": 198}
    # BSP's DMT part, printed under the main CUMM. figure
    assert c["BSP"]["IRON_STEEL_DMT"] == {"plan_per_day": None, "rakes": 107}
    assert c["RSP"]["SLAG"] == {"plan_per_day": 0.97, "rakes": 23} and c["RSP"]["COKE"]["rakes"] == 1
    assert c["BSP"]["COKE"] == {"plan_per_day": 0, "rakes": 11}
    # BSL prints no sinter cells; only BSP has a DMT part
    assert "SINTER" not in c["BSL"] and [p for p in c if "IRON_STEEL_DMT" in c[p]] == ["BSP"]
    assert set(c) == {"BSP", "DSP", "RSP", "BSL", "ISP"}


def test_slab(extracted):
    assert extracted["slab"] == [{"from": "BSP", "to": "RSP", "rakes": 0, "qty_mt": 0.0},
                                 {"from": "BSL", "to": "RSP", "rakes": 3, "qty_mt": 7548.6}]
    assert extracted["slab_note"] == "A. no BRN rake under loading at BSL for RSP"


def test_wagon_types(extracted):
    types = extracted["types"]
    assert sorted(types) == [f"2026-{m:02d}" for m in range(4, 11)]
    assert types["2026-10"]["BSP"] == {"BOST": 19, "BRN": 3, "FOULAD": 62, "LRN": 3, "DMT": 107, "BOXN": 0, "BOSM": 4}
    assert types["2026-04"]["RSP"]["CONCOR"] == 46       # printed as CONCORD
    assert sum(types["2026-10"]["BSL"].values()) == 108


def test_history(extracted):
    h = extracted["history"]
    assert len(h) == 79 and min(h) == "2020-04" and max(h) == "2026-10"
    assert h["2025-10"] == {"BSP": 206, "DSP": 42, "RSP": 108, "BSL": 118, "ISP": 62}
    assert h["2020-04"]["BSP"] == 85


def test_export(extracted):
    rows = {(e["destination"], e["plant"]): e for e in extracted["export"]}
    assert len(extracted["export"]) == 45
    assert rows[("RAXAUL (RXL)", "BSL")]["prog"] == 2.0 and rows[("RAXAUL (RXL)", "BSL")]["actual"] == 2.0
    assert rows[("HALDIA (HDCG)", "BSP")]["group"] == "PORT"
    assert sum(e["actual"] for e in extracted["export"]) == 10.0


def test_checks_report_the_pdfs_own_inconsistencies(extracted):
    checks = extracted["checks"]
    assert "SAIL 2026-05: page 2 shows 489 rakes but page 5 shows 535." in checks
    assert "Page 5: ISP 2026-27 CUMM is printed as 399 but its months add up to 456." in checks
    assert not any(c.startswith("Page 1") for c in checks)


def test_not_a_despatch_report(tmp_path):
    from excel_extractors.pdf_extractor_rake_despatch import extract
    pdf = find_sample("Miscellaneous/Average Plant Detention Report for the period_(01-08-2026 to 31-08-2026.pdf")
    if not pdf:
        pytest.skip("detention sample not found")
    with pytest.raises(ValueError, match="Not a Despatch Summary Report"):
        extract(pdf)


# ── insights (pure) ──────────────────────────────────────────────────────────

def _totals():
    import rake_despatch_report as r
    hist = []
    for fy in (2024, 2025):
        for i, m in enumerate(r.fy_months(fy)):
            for p, base in (("BSP", 200), ("DSP", 50), ("RSP", 100), ("BSL", 120), ("ISP", 60)):
                hist.append({"report_month": m, "plant_code": p, "rakes": base + (fy - 2024) * 5 + i})
    types = []
    for m in r.fy_months(2026)[:7]:
        for p, (a, b) in (("BSP", (150, 50)), ("DSP", (30, 15)), ("RSP", (80, 30)), ("BSL", (90, 20)), ("ISP", (50, 10))):
            types += [{"report_month": m, "plant_code": p, "wagon_type": "BOST", "rakes": a},
                      {"report_month": m, "plant_code": p, "wagon_type": "BOSM", "rakes": b + (m >= "2026-10") * 10}]
    return types, r.monthly_totals(types, hist)


POS = {p: {"IRON_STEEL": {"plan_per_day": v, "rakes": None}}
       for p, v in {"BSP": 7.0, "DSP": 1.5, "RSP": 4.0, "BSL": 3.5, "ISP": 2.0}.items()}


def test_consistency():
    import rake_despatch_report as r
    out = r.consistency(
        [{"report_month": "2026-10", "plant_code": "BSP", "commodity": "IRON_STEEL", "plan_per_day": 7, "rakes": 198},
         {"report_month": "2026-10", "plant_code": "BSP", "commodity": "SLAG", "plan_per_day": 1, "rakes": 30}],
        [{"report_month": "2026-10", "plant_code": "BSP", "wagon_type": "BOXN", "rakes": 100},
         {"report_month": "2026-10", "plant_code": "BSP", "wagon_type": "BOST", "rakes": 98},
         {"report_month": "2026-05", "plant_code": "DSP", "wagon_type": "BOST", "rakes": 38}],
        [{"report_month": "2026-10", "plant_code": "BSP", "rakes": 198},
         {"report_month": "2026-05", "plant_code": "DSP", "rakes": 47},
         {"report_month": "2025-05", "plant_code": "DSP", "rakes": 50}])   # one source only: not listed
    assert out == [
        {"report_month": "2026-05", "plant": "DSP", "page1": None, "page2": 38, "page5": 47, "match": False},
        {"report_month": "2026-10", "plant": "BSP", "page1": 198, "page2": 198, "page5": 198, "match": True}]


def test_monthly_totals_prefer_wagon_types():
    import rake_despatch_report as r
    t = r.monthly_totals([{"report_month": "2026-05", "plant_code": "DSP", "wagon_type": "BOST", "rakes": 38}],
                         [{"report_month": "2026-05", "plant_code": "DSP", "rakes": 47},
                          {"report_month": "2026-05", "plant_code": "BSP", "rakes": 200}])
    assert t["2026-05"] == {"DSP": 38, "BSP": 200, "SAIL": 238}


def test_headline_and_ranking():
    import rake_despatch_report as r
    _types, totals = _totals()
    h = r.headline("2026-10", totals, POS, {})
    assert h["month_actual"] == 210 + 55 + 120 + 120 + 70           # 575 incl. +10 BOSM each
    assert h["month_plan"] == round(18.0 * 31, 1)
    assert h["month_attainment"] == round(100 * 575 / 558, 1)
    assert h["ly_month_actual"] == sum(b + 5 + 6 for b in (200, 50, 100, 120, 60))
    assert h["fytd_plan"] is None                                     # earlier months not uploaded
    rank = r.ranking("2026-10", totals, POS)
    assert rank[-1]["plant"] == "SAIL"
    atts = [x["attainment"] for x in rank[:-1]]
    assert atts == sorted(atts)
    dsp = next(x for x in rank if x["plant"] == "DSP")
    assert dsp["status"] == "ok" and dsp["attainment"] == round(100 * 55 / 46.5, 1)


def test_wagon_mix_falls_back_to_h1_vs_since():
    import rake_despatch_report as r
    types, _t = _totals()
    mix = r.wagon_mix("2026-10", types)
    assert mix["basis"] == "h1_vs_since"
    sail = next(p for p in mix["plants"] if p["plant"] == "SAIL")
    bosm = next(t for t in sail["types"] if t["type"] == "BOSM")
    assert bosm["shift_pp"] > 0 and sail["biggest_shift"]["type"] in ("BOSM", "BOST")


def test_records_and_run_rate():
    import rake_despatch_report as r
    _types, totals = _totals()
    rec = {x["plant"]: x for x in r.records("2026-10", totals)}
    # BSP Oct: 210 (2026), 211 (2025), 206 (2024)
    assert rec["BSP"]["same_month_rank"] == 2 and rec["BSP"]["same_month_count"] == 3
    assert rec["DSP"]["same_month_rank"] == 3                       # 55 vs 61 (2025), 56 (2024)
    assert rec["BSP"]["best_fy"]["fy"] == "2025-26"
    rate = {x["plant"]: x for x in r.run_rate("2026-10", totals, POS)}
    sail = rate["SAIL"]
    assert sail["remaining_days"] == 151
    assert sail["required_avg_day_ly"] == round((sail["ly_total"] - sail["fytd_actual"]) / 151, 2)


def test_export_watch_totals():
    import rake_despatch_report as r
    rows = [{"destination": "A", "plant_code": "BSP", "dest_group": "NEPAL", "sort_order": 1, "prog": 2.0, "actual": 1.0},
            {"destination": "A", "plant_code": "DSP", "dest_group": "NEPAL", "sort_order": 1, "prog": 0.0, "actual": 2.0},
            {"destination": "P", "plant_code": "BSP", "dest_group": "PORT", "sort_order": 2, "prog": 1.0, "actual": 0.0}]
    out = {x["destination"]: x for x in r.export_watch(rows)}
    assert (out["A"]["prog"], out["A"]["actual"], out["A"]["flag"]) == (2.0, 3.0, "excess")
    assert out["TOTAL PORT"]["flag"] == "shortfall"
    assert (out["GRAND TOTAL"]["prog"], out["GRAND TOTAL"]["actual"]) == (3.0, 3.0)


# ── save + report, end to end ────────────────────────────────────────────────

def test_save_and_build_report(mysql_db, extracted):
    import rake_despatch_report
    from repo import conn as rc
    from repo import rake as rrake

    def n():
        with rc.cursor() as cur:
            cur.execute("SELECT n FROM data_version WHERE id = 1")
            return cur.fetchone()[0]

    assert rake_despatch_report.build_report("2026-10")["available"] is False
    n0 = n()
    saved = rrake.save_rake_despatch(extracted, "Dispatch_report.pdf", "a@sail.in")
    assert n() > n0
    assert saved["report_month"] == "2026-10" and len(saved["history_months"]) == 79
    assert [m["report_month"] for m in rrake.rake_despatch_months()] == ["2026-10"]

    rep = rake_despatch_report.build_report("2026-10")
    assert rep["available"] and rep["fy"] == "2026-27"
    h = rep["headline"]
    assert h["month_actual"] == 533 and h["ly_month_actual"] == 536
    assert h["month_plan"] == round(19.48 * 31, 1)
    assert h["fytd_actual"] == 3739                    # page 2 (May 489), not page 5 (535)
    assert rep["source"]["commodities"]["SAIL"]["IRON_STEEL"]["rakes"] == 533
    assert "IRON_STEEL_DMT" not in rep["source"]["commodities"]["SAIL"]
    bad = [(x["report_month"], x["plant"]) for x in rep["source"]["consistency"] if not x["match"]]
    assert ("2026-05", "DSP") in bad and ("2026-10", "BSP") not in bad
    assert len(rep["key_points"]) >= 3
    assert [r["plant"] for r in rep["ranking"]][-1] == "SAIL"
    assert rep["export"][-1]["destination"] == "GRAND TOTAL" and rep["export"][-1]["actual"] == 10.0
    assert rep["trend"]["SAIL"][1]["total"] == 6579    # FY 2025-26 from page 5

    # A later file only writes its report month: a revised earlier month is
    # listed as a difference but not saved; the report month is replaced.
    import api_rake_despatch as api
    may = {r["plant_code"]: r["rakes"] for r in rrake.rake_despatch_type_rows("2026-05", "2026-05")
           if r["wagon_type"] == "BOST"}
    extracted2 = {**extracted,
                  "types": {**extracted["types"], "2026-05": {"DSP": {"BOST": 47}}, "2026-10": {"DSP": {"BOST": 9}}},
                  "history": {**extracted["history"], "2025-05": {**extracted["history"]["2025-05"], "BSP": 1}}}
    changes, diffs = api._changes(extracted2)
    assert len(changes) == 1 and "2026-10 has already been uploaded" in changes[0]
    assert any("DSP 2026-05 (page 2)" in d for d in diffs) and any("BSP 2025-05: saved" in d for d in diffs)
    saved = rrake.save_rake_despatch(extracted2, None, None)
    assert (saved["type_months"], saved["history_months"]) == (["2026-10"], ["2026-10"])
    assert {r["plant_code"]: r["rakes"] for r in rrake.rake_despatch_type_rows("2026-05", "2026-05")
            if r["wagon_type"] == "BOST"} == may
    assert [(r["plant_code"], r["rakes"]) for r in rrake.rake_despatch_type_rows("2026-10", "2026-10")] == [("DSP", 9)]
    assert ("BSP", 1) not in {(r["plant_code"], r["rakes"]) for r in rrake.rake_despatch_history_rows("2025-05", "2025-05")}


# ── manual entry ─────────────────────────────────────────────────────────────

def test_manual_entry_end_to_end(mysql_db, extracted):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    import api_rake_despatch as api
    import page_rail_logistics
    from repo import rake as rrake

    app = FastAPI()
    app.include_router(api.router)
    app.dependency_overrides[api._auth.require_editor_or_admin] = lambda: {"email": "e@sail.in", "role": "editor"}
    client = TestClient(app)

    # a month with no PDF: the pages print once plan and wagon types are typed
    assert page_rail_logistics.generate_rail_logistics("2026-11", "summary")["available"] is False
    got = client.get("/api/rake-despatch/manual?month=2026-11").json()
    assert got["source_file"] is None and got["types"] == {} and "BOXN" in got["wagon_types"]
    body = {"report_month": "2026-11", "plan_avg_day": {"BSP": 7, "DSP": 3.5, "RSP": None},
            "types": {"BSP": {"boxn": 100, "BRN": 50, "BOST": None}, "DSP": {"BOXN": 40}}}
    res = client.post("/api/rake-despatch/manual", json=body)
    assert res.status_code == 200, res.text
    got = res.json()
    assert got["source_file"] == "manual entry" and got["plan_avg_day"]["BSP"] == 7 and got["plan_avg_day"]["RSP"] is None
    assert got["types"] == {"BSP": {"BOXN": 100, "BRN": 50}, "DSP": {"BOXN": 40}}
    assert {(r["plant_code"], r["rakes"]) for r in rrake.rake_despatch_history_rows("2026-11", "2026-11")} == {
        ("BSP", 150), ("DSP", 40)}
    for part in ("summary", "history", "wagon"):
        assert page_rail_logistics.generate_rail_logistics("2026-11", part)["available"] is True
    h = rake_despatch_report_build("2026-11")["headline"]
    assert h["month_actual"] == 190

    # an uploaded month keeps its upload row and other commodity figures
    rrake.save_rake_despatch(extracted, "Dispatch_report.pdf", "a@sail.in")
    assert client.post("/api/rake-despatch/manual", json={
        "report_month": "2026-10", "plan_avg_day": {"BSP": 8}, "types": {"BSP": {"BOXN": 1}}}).status_code == 200
    assert rrake.rake_despatch_upload("2026-10")["source_file"] == "Dispatch_report.pdf"
    com = {(r["plant_code"], r["commodity"]): (r["plan_per_day"], r["rakes"])
           for r in rrake.rake_despatch_month_rows("2026-10", "2026-10")}
    # BSP's plan and rakes follow the entry (rakes = its wagon types); its slag and other plants stay
    assert com[("BSP", "IRON_STEEL")] == (8, 1) and com[("BSP", "SLAG")] == (1.45, 30)
    assert com[("DSP", "IRON_STEEL")] == (1.68, 47)

    for bad in ({"plan_avg_day": {"XYZ": 1}}, {"plan_avg_day": {"BSP": -1}}, {"types": {"BSP": {"BOXN": 1.5}}},
                {"types": {"BSP": {"BO XN": 1}}}, {"plan_avg_day": {"BSP": None}}, {}):
        assert client.post("/api/rake-despatch/manual", json={"report_month": "2026-11", **bad}).status_code == 422, bad


def rake_despatch_report_build(month):
    import rake_despatch_report
    return rake_despatch_report.build_report(month)
