"""Techno Period Analysis: detail rows (monthly value + weight) and build_period_trace."""
import pytest

import techno_period as tp


def _pdef(name):
    return next(p for p in tp.MAJOR_TECHNO_PARAMS if p["display_name"] == name)


@pytest.fixture
def two_months(monkeypatch):
    monkeypatch.setattr(tp, "_plant_month_values", lambda plant, key, units, months, _dcache=None: {
        "2026-01": (100.0, "BF_Shop"), "2026-02": (200.0, "BF_Shop")})
    monkeypatch.setattr(tp._tc, "_plant_production", lambda plant, item, months: {
        "2026-01": 10.0, "2026-02": 30.0})


def test_plant_detail_weights(two_months):
    r = tp.plant_period_value("BSP", _pdef("Coke Rate"), ["2026-01", "2026-02"])
    assert r["value"] == 175.0
    assert r["detail"] == [
        {"month": "2026-01", "unit": "BF_Shop", "value": 100.0, "weight": 10.0},
        {"month": "2026-02", "unit": "BF_Shop", "value": 200.0, "weight": 30.0},
    ]


def test_missing_weight_falls_back(monkeypatch, two_months):
    monkeypatch.setattr(tp._tc, "_plant_production", lambda plant, item, months: {"2026-01": 10.0})
    r = tp.plant_period_value("BSP", _pdef("Coke Rate"), ["2026-01", "2026-02"])
    assert r["method_used"] == "average" and r["value"] == 150.0
    assert r["detail"][1]["weight"] is None
    assert r["warnings"]


def test_trace_never_uses_reported_cum(monkeypatch, two_months):
    def boom(*a, **k):
        raise AssertionError("reported cum used")
    monkeypatch.setattr(tp, "_reported_cum_cell", boom)
    out = tp.build_period_trace(["BSP"], ["Coke Rate"], ["2026-04", "2026-05"])
    assert out["sections"][0]["rows"][0]["method_used"] == "weighted"


def test_trace_dedups_and_sorts(two_months):
    out = tp.build_period_trace(["BSP"], ["Coke Rate"], ["2026-02", "2026-01", "2026-02"])
    assert out["months"] == ["2026-01", "2026-02"]


def test_trace_section_meta(two_months):
    sec = tp.build_period_trace(["BSP"], ["Coke Rate"], ["2026-01"])["sections"][0]
    assert (sec["parameter"], sec["method"], sec["basis"]) == ("Coke Rate", "weighted", "hm")


def test_sail_detail_lists_plants(two_months):
    r = tp.sail_period_value(_pdef("Coke Rate"), ["2026-01", "2026-02"])
    assert {d["plant"] for d in r["detail"]} == set(tp.PLANTS)
    assert all(d["weight"] == 40.0 for d in r["detail"])


# ── Endpoints / Excel ───────────────────────────────────────────────────────
import io
import openpyxl
from fastapi.testclient import TestClient

_FAKE = {"months": ["2026-01", "2026-02"], "sections": [{
    "parameter": "Coke Rate", "unit": "kg/thm", "method": "weighted", "basis": "hm",
    "rows": [
        {"plant": "BSP", "value": 175.0, "display": "175", "method_used": "weighted", "warnings": [],
         "detail": [{"month": "2026-01", "unit": "BF_Shop", "value": 100.0, "weight": 10.0},
                    {"month": "2026-02", "unit": "BF_Shop", "value": 200.0, "weight": 30.0}]},
        {"plant": "SAIL", "value": 175.0, "display": "175", "method_used": "weighted", "warnings": [],
         "detail": [{"plant": "BSP", "value": 175.0, "weight": 40.0}]},
    ]}]}


@pytest.fixture
def client(monkeypatch):
    import main
    monkeypatch.setattr(main.techno_period, "build_period_trace", lambda p, q, m: _FAKE)
    return TestClient(main.app)


def _body(**kw):
    b = {"plants": ["BSP", "SAIL"], "params": ["Coke Rate"], "months": ["2026-01", "2026-02"]}
    b.update(kw)
    return b


def test_trace_endpoint_ok(client):
    r = client.post("/api/techno-period-trace", json=_body())
    assert r.status_code == 200 and r.json() == _FAKE


@pytest.mark.parametrize("months", [["2026-13"], [], [f"2024-{m:02d}" for m in range(1, 13)] * 0 +
                                    [f"{2020 + i // 12}-{i % 12 + 1:02d}" for i in range(37)]])
def test_trace_endpoint_bad_months(client, months):
    assert client.post("/api/techno-period-trace", json=_body(months=months)).status_code == 400


def test_trace_excel(client):
    r = client.post("/api/techno-period-trace/excel", json=_body())
    assert r.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Summary", "Workings"]
