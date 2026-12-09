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
