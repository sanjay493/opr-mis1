"""ABP plan: the calculation against the workbook, validation and checks (no DB)."""
import copy

import pytest

import abp_plan as t
from scripts.v2.seed_facility_data import WORKING_VOLUME as WV


def _start(plant, n=0, fy=2027):
    return t.starting_versions(plant, fy)[n][2]


def _run(plant, n=0, days=None):
    return t.compute(plant, 2027, t.validate(plant, 2027, _start(plant, n)), WV.get(plant, {}), days=days)


# plant, version -> the workbook's HM, CS, finished, semis surplus, gross sinter, coke surplus (365 days)
WORKBOOK = {
    ("BSP", 0): (6630.1, None, 5610, None, 9241.1, 27.8),
    ("DSP", 0): (2530.5, 2362.9, 1482, 760.1, 3616.8, 107.9),
    ("RSP", 0): (4730.3, 4537.5, 4621, -444.6, 6665.6, -10.8),
    ("RSP", 1): (5150.2, 4941.6, 4621, -40.5, None, -281.1),
    ("BSL", 0): (5500.3, 5269.9, 4451.4, 527.6, 6843.9, 109.7),
    ("ISP", 0): (3200.2, 3008.5, 2350, 554.0, 4357.1, -125.1),
}


@pytest.mark.parametrize("key", WORKBOOK)
def test_a_365_day_year_reproduces_the_workbook(key):
    plant, n = key
    inputs = _start(plant, n)
    for f in inputs["furnaces"]:
        f["cr_days"] = min(f["cr_days"], 365)
    r = t.compute(plant, 2027, inputs, WV[plant], days=365)
    got = (r["hm"], r["cs"], r["finished"], r["surplus"], r["sinter"]["gross"], r["coke"]["surplus"])
    for g, want in zip(got, WORKBOOK[key]):
        if want is not None:
            assert g == pytest.approx(want, abs=9 if g is r["sinter"]["gross"] else 5)


# the spec's starting table (366 days)
@pytest.mark.parametrize("plant,n,hm,cs,finished,surplus", [
    ("BSP", 0, 6648, 6516, 5610, 412), ("DSP", 0, 2538, 2368, 1482, 765), ("RSP", 0, 4743, 4547, 4621, -435),
    ("RSP", 1, 5165, 4952, 4621, -30), ("BSL", 0, 5516, 5284, 4451, 542), ("ISP", 0, 3209, 3017, 2350, 562)])
def test_starting_values_on_366_days(plant, n, hm, cs, finished, surplus):
    r = _run(plant, n)
    assert r["days"] == 366
    assert [round(r[k]) for k in ("hm", "cs", "finished", "surplus")] == [hm, cs, finished, surplus]


def test_converter_days_drive_crude_steel():
    r = _run("BSP")
    sms3 = r["shops"][1]
    assert sms3["rest_days"] == 327
    assert sms3["production"] == pytest.approx((39 * 52 + 327 * 64.9) * 168 / 1000)
    assert "3 conv. for 327 days @ 64.9" in sms3["text"]


def test_shop_productivity_ignores_furnaces_that_are_down():
    r = _run("BSP")
    assert r["furnaces"][1]["available"] == 0 and r["furnaces"][1]["tpd"] is None
    assert r["productivity"] == pytest.approx(2.24, abs=0.01)


def test_semis_types_add_up_to_crude_steel():
    for plant in t.LAYOUT:
        r = _run(plant)
        assert sum(s["planned"] for s in r["semis"]) + r["ingot"] == pytest.approx(r["cs"])
        assert sum(s["surplus"] for s in r["semis"]) + r["ingot"] == pytest.approx(r["surplus"])


def test_a_shortage_is_not_taken_off_saleable_steel():
    r = _run("RSP")
    assert r["semis_for_sale"] == 0 and r["saleable"] == r["finished"]


def test_fy_days():
    assert [t.fy_days(y) for y in (2026, 2027, 2028, 2099)] == [365, 366, 365, 365]


def test_copying_a_leap_year_plan_keeps_a_down_furnace_down():
    out = t.fit_to_fy(_start("BSP"), 2028)
    assert out["furnaces"][1]["cr_days"] == 365
    t.validate("BSP", 2028, out)
    assert t.fit_to_fy(out, 2027)["furnaces"][1]["cr_days"] == 366


def test_copying_a_fully_covered_shop_to_a_shorter_year_still_validates():
    inputs = _start("ISP")
    inputs["shops"][0]["lines"] = [{"conv": "3 conv.", "days": 366, "rate": 52}]
    t.validate("ISP", 2028, t.fit_to_fy(inputs, 2028))


@pytest.mark.parametrize("path,value,word", [
    (("furnaces", 0, "productivity"), "2.1", "productivity"), (("furnaces", 0, "cr_days"), 360, "exceed"),
    (("furnaces", 0, "cr_days"), -1, "CR days"), (("shops", 0, "heat_weight"), 0, "heat weight"),
    (("shops", 0, "nil_days"), 300, "exceed"), (("mills", 0, "yield"), 0, "yield"),
    (("mills", 0, "plan"), None, "plan"), (("mills", 0, "plan"), float("nan"), "plan"),
    (("semis", "billet", "planned"), None, "Billet"), (("sinter", "return_pct"), 100, "Return"),
    (("coke", "batteries"), [], "batteries"), (("furnaces",), [], "furnaces"), (("semis",), None, "Semis"),
    (("sinter",), None, "burden"), (("coke",), None, "Coke")])
def test_bad_inputs_are_refused_by_name(path, value, word):
    inputs = _start("BSP")
    at = inputs
    for k in path[:-1]:
        at = at[k]
    at[path[-1]] = value
    with pytest.raises(ValueError, match=word):
        t.validate("BSP", 2027, inputs)


def test_validate_drops_unknown_fields():
    inputs = {**_start("ISP"), "x": 1}
    inputs["furnaces"][0].update(wv=1, capacity=2)      # versions saved before they moved to the database
    out = t.validate("ISP", 2027, inputs)
    assert "x" not in out and not {"wv", "capacity"} & set(out["furnaces"][0])


def test_a_running_furnace_needs_a_working_volume_and_a_down_one_does_not():
    wv = {k: v for k, v in WV["BSP"].items() if k != "BF-5"}       # BF-5 is down all year
    assert t.compute("BSP", 2027, _start("BSP"), wv)["hm"] == _run("BSP")["hm"]
    with pytest.raises(ValueError, match="BSP BF-8 has no working volume"):
        t.compute("BSP", 2027, _start("BSP"), {**wv, "BF-8": None})


def test_every_furnace_down_calculates_without_error():
    inputs = _start("ISP")
    inputs["furnaces"][0]["cr_days"], inputs["furnaces"][0]["sd_days"] = 366, 0
    r = t.compute("ISP", 2027, t.validate("ISP", 2027, inputs), WV["ISP"])
    assert r["hm"] == 0 and r["productivity"] is None and r["cs_hm_pct"] is None
    assert "No Hot Metal planned." in t.checks("ISP", inputs, r, {})


def test_checks():
    inputs = _start("RSP")
    r = t.compute("RSP", 2027, inputs, WV["RSP"])
    assert any("Slab short by 435" in c for c in t.checks("RSP", inputs, r, {}))
    more = copy.deepcopy(inputs)
    more["mills"][1]["plan"] = 2900
    out = t.checks("RSP", more, t.compute("RSP", 2027, more, WV["RSP"]),
                   {"mill_capacity": {"PM": 500}, "productivity": {"BF-5": 2.72}, "heat_weight": {"SMS-2": 150}})
    for word in ("HSM-2 saleable 2900", "PM plan 575", "BF-5 productivity 2.88", "SMS-2 heat weight"):
        assert any(word in c for c in out), word


def test_small_plants_are_typed_totals():
    r = _run("SSP")
    assert (r["cs"], r["saleable"], r["finished"]) == (180, 320, None)
