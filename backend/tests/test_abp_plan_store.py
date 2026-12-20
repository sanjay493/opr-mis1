"""ABP plan versions on the test database: storage, API and the summary reports."""
import io
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openpyxl import load_workbook

import abp_plan as ap
import abp_plan_report as rep
import api_abp_plan as api
from app_actual_trend import fy_months
from repo import capacity as rcap
from repo import conn as rc
from repo import misc as rmisc
from repo import production as rp
from scripts.v2 import seed_facility_data as facility


def _n():
    with rc.cursor() as cur:
        cur.execute("SELECT n FROM data_version WHERE id = 1")
        return cur.fetchone()[0]


@pytest.fixture
def client(mysql_db):
    facility.seed(True, say=lambda _: None)
    app = FastAPI()
    app.include_router(api.router)
    return TestClient(app)


def _new(client, plant="BSP", name="Pre-ABP", **kw):
    res = client.post("/api/abp-plan/version", json={"plant": plant, "fy": 2027, "name": name, **kw})
    assert res.status_code == 200, res.text
    return res.json()["id"]


def _seed_all(client):
    for p in ap.PLANTS:
        _new(client, p, "Start")


def test_first_version_is_selected_and_only_one_ever_is(client):
    n0 = _n()
    a = _new(client)
    assert _n() > n0
    b = _new(client, name="Kolkata", copy_from=a)
    assert [(r["id"], r["is_selected"]) for r in rmisc.abp_plan_rows("2027-28")] == [(a, True), (b, False)]
    assert client.post(f"/api/abp-plan/version/{b}/select").status_code == 200
    assert [(r["id"], r["is_selected"]) for r in rmisc.abp_plan_rows("2027-28")] == [(a, False), (b, True)]
    assert client.delete(f"/api/abp-plan/version/{b}").status_code == 409
    assert client.delete(f"/api/abp-plan/version/{a}").status_code == 200
    assert client.get(f"/api/abp-plan/version/{a}").status_code == 404
    assert client.post(f"/api/abp-plan/version/{a}/select").status_code == 404


def test_save_recalculates_and_a_stale_save_is_refused(client):
    vid = _new(client)
    v = client.get(f"/api/abp-plan/version/{vid}").json()
    body = {"name": "Delhi", "note": "n", "inputs": v["inputs"], "updated_at": v["updated_at"]}
    body["inputs"]["furnaces"][0]["productivity"] = 2.0
    assert client.post(f"/api/abp-plan/version/{vid}", json=body).status_code == 200
    again = client.get(f"/api/abp-plan/version/{vid}").json()
    assert again["name"] == "Delhi" and again["result"]["hm"] > v["result"]["hm"]
    body["name"] = "Lost"
    res = client.post(f"/api/abp-plan/version/{vid}", json=body)
    assert res.status_code == 409 and "Nothing was overwritten" in res.json()["detail"]
    assert rmisc.abp_plan_row(vid)["name"] == "Delhi"


def test_errors_are_clear(client):
    vid = _new(client)
    assert client.post("/api/abp-plan/version", json={"plant": "BSP", "fy": 2027, "name": "Pre-ABP"}).status_code == 409
    assert client.post("/api/abp-plan/version", json={"plant": "XXX", "fy": 2027, "name": "a"}).status_code == 400
    assert client.post("/api/abp-plan/version", json={"plant": "BSP", "fy": 2027, "name": " "}).status_code == 400
    assert client.post("/api/abp-plan/version", json={"plant": "DSP", "fy": 2027, "name": "a", "copy_from": vid}).status_code == 400
    res = client.post("/api/abp-plan/calculate", json={"plant": "BSP", "fy": 2027, "inputs": {}})
    assert res.status_code == 400 and "Blast furnaces" in res.json()["detail"]
    other = _new(client, "DSP")
    assert client.get(f"/api/abp-plan/compare?a={vid}&b={other}").status_code == 400
    assert client.get("/api/abp-plan/report/nope?fy=2027").status_code == 422


def test_copy_to_the_next_year(client):
    a = _new(client)
    res = client.post("/api/abp-plan/version", json={"plant": "BSP", "fy": 2028, "name": "x", "copy_from": a})
    v = client.get(f"/api/abp-plan/version/{res.json()['id']}").json()
    assert v["fy"] == "2028-29" and v["result"]["days"] == 365 and v["inputs"]["furnaces"][1]["cr_days"] == 365


def _rows(report, t=0):
    return {(r["cells"][0], r["cells"][1]) if t is None else r["cells"][0]: r["cells"] for r in report["tables"][t or 0]["rows"]}


def test_reports_line_up_and_open_in_excel(client):
    _seed_all(client)
    for kind in ("bf", "sms", "balance"):
        r = client.get(f"/api/abp-plan/report/{kind}?fy=2027").json()
        for t in r["tables"]:
            assert {len(x["cells"]) for x in t["rows"]} == {len(t["dec"])}
            assert sum(h["cs"] for h in t["head"][0]) == len(t["dec"])
        res = client.get(f"/api/abp-plan/report/{kind}/xlsx?fy=2027")
        assert load_workbook(io.BytesIO(res.content)).active["A1"].value == r["title"]
        assert "<table>" in rep.build_html(r, {})
    bf = client.get("/api/abp-plan/report/bf?fy=2027").json()["tables"][0]
    sail = bf["rows"][-1]["cells"]
    assert round(sail[27]) == 22653 or sail[27] == pytest.approx(sum(
        r["cells"][27] for r in bf["rows"][:-1] if r["cells"][1].startswith("BF")))
    sms = client.get("/api/abp-plan/report/sms?fy=2027").json()["tables"][0]["rows"]
    assert sms[-1]["cells"][19] == pytest.approx(sum(r["cells"][19] for r in sms if r["cells"][1].startswith("SMS")))


def test_sail_plan_is_blank_until_every_plant_has_one(client):
    _new(client)
    r = client.get("/api/abp-plan/report/bf?fy=2027").json()
    assert r["tables"][0]["rows"][-1]["cells"][27] is None
    assert any("DSP" in n and "No selected plan" in n for n in r["notes"])
    assert client.get("/api/abp-plan/report/balance?fy=2027").json()["tables"][0]["rows"][-1]["cells"][11] is None


def _cap(plant, item, value, month="2000-04"):
    rcap.save_capacity_entry_of_type("installed", plant, item, month, value, "", "t")


def test_volume_and_capacity_come_from_the_database(client):
    _seed_all(client)
    _cap("BSL", "Hot Metal", 5200)
    _cap("BSL", "BF#1", 1111, "2027-04")        # in effect from the plan year
    def rows(kind):
        rep_ = client.get(f"/api/abp-plan/report/{kind}?fy=2027").json()
        return {tuple(r["cells"][:2]): r["cells"] for r in rep_["tables"][0]["rows"]}, rep_["notes"]
    bf, notes = rows("bf")
    assert bf["BSP", "BF-7"][2:4] == [2105, 1575] and bf["BSL", "BF-1"][3] == 1111
    assert bf["BSL", "Shop"][3] == 5200                     # the plant's entry, not the furnaces' sum
    assert bf["ISP", "BF-5"][3] is None and bf["SAIL", "5 plants"][3] is None
    assert any("No installed capacity" in n and "ISP BF-5" in n for n in notes)
    assert rows("sms")[0]["RSP", "SMS-2"][2] == 3300
    with rc.tx() as cur:
        rmisc.upsert_bf_sail_meta(cur, "BSP", "BF-8", None, "2026-12-20T00:00:00+00:00")
    bf, notes = rows("bf")
    assert bf["BSP", "BF-8"][27] is None and bf["SAIL", "5 plants"][27] is None     # never understated
    assert any("No working volume for BSP BF-8" in n for n in notes)
    vid = next(r["id"] for r in rmisc.abp_plan_rows("2027-28") if r["plant"] == "BSP")
    res = client.get(f"/api/abp-plan/version/{vid}")
    assert res.status_code == 400 and "working volume" in res.json()["detail"]


def test_the_facility_script_keeps_values_and_strips_old_copies(client):
    said = []
    facility.seed(True, say=said.append)
    assert said == []                                       # a second run adds nothing
    vid = _new(client, "ISP")
    row = rmisc.abp_plan_row(vid)
    old = json.loads(row["inputs"])
    old["furnaces"][0].update(wv=9, capacity=9)
    assert rmisc.save_abp_plan(vid, row["name"], row["note"], json.dumps(old), row["updated_at"], "u")
    facility.strip_versions(True, say=said.append)
    assert len(said) == 1 and "wv" not in json.loads(rmisc.abp_plan_row(vid)["inputs"])["furnaces"][0]


def test_furnace_year_needs_full_months_or_furnaces_that_add_up(mysql_db):
    for m in fy_months(2025):
        rp.save_production_actual(m, "DSP", "Hot Metal", 100.0)
        rp.save_production_actual(m, "DSP", "BF#2", 60.0)
        if m >= "2025-10":
            rp.save_production_actual(m, "DSP", "BF#3", 40.0)
    rows = {r["cells"][1]: r["cells"] for r in rep.bf_report(2027)["tables"][0]["rows"] if r["cells"][0] == "DSP"}
    assert rows["BF-2"][10] == 720.0            # 25-26, 12 months
    assert rows["BF-3"][10] is None             # half a year, and the furnaces fall short of Hot Metal
    for m in fy_months(2025):
        rp.save_production_actual(m, "DSP", "Hot Metal", 60.0 if m < "2025-10" else 100.0)
    rows = {r["cells"][1]: r["cells"] for r in rep.bf_report(2027)["tables"][0]["rows"] if r["cells"][0] == "DSP"}
    assert rows["BF-3"][10] == 240.0            # it was down the first half


def test_version_files_and_compare(client):
    a = _new(client, "RSP")
    b = _new(client, "RSP", "More", copy_from=a)
    v = client.get(f"/api/abp-plan/version/{b}").json()
    v["inputs"]["furnaces"][0]["remarks"] = "=1+1"
    v["inputs"]["mills"][3]["plan"] = 600
    client.post(f"/api/abp-plan/version/{b}", json={k: v[k] for k in ("name", "note", "inputs", "updated_at")})
    cells = [c for r in load_workbook(io.BytesIO(client.get(f"/api/abp-plan/version/{b}/xlsx").content)).active.iter_rows() for c in r]
    assert next(c for c in cells if c.value == "=1+1").data_type != "f"
    rows = {r["cells"][0]: r["cells"] for r in client.get(f"/api/abp-plan/compare?a={a}&b={b}").json()["tables"][0]["rows"]}
    assert rows["PM plan"][3] == 25 and rows["Hot Metal"][3] == 0
    s = _new(client, "SSP")
    assert client.get(f"/api/abp-plan/version/{s}/xlsx").status_code == 200


def test_fys_offer_the_year_after_the_data(client):
    rp.save_production_actual("2026-04", "BSP", "Hot Metal", 1.0)
    assert client.get("/api/abp-plan/fys").json() == {"fys": [2027], "default": 2027}


def test_stored_inputs_hold_only_known_fields(client):
    vid = _new(client, "ISP")
    stored = json.loads(rmisc.abp_plan_row(vid)["inputs"])
    assert stored == ap.validate("ISP", 2027, stored)
