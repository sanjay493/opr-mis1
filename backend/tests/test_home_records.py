"""Home page record highlights (home_records.py): what counts as a record."""
import home_records as hr


def test_month_beating_same_month_of_earlier_years():
    s = {"2023-11": 100, "2024-11": 110, "2025-03": 130, "2025-11": 105, "2026-11": 120}
    rec = hr.month_record(s, "2026-11", "high")
    assert (rec["value"], rec["prev"], rec["prev_period"], rec["years"]) == (120, 110, "2024-11", 4)
    assert rec["ever"] is False          # Mar'25 was higher
    assert hr.month_record({**s, "2026-11": 131}, "2026-11", "high")["ever"] is True


def test_lower_is_better_and_a_tie_is_no_record():
    s = {"2024-11": 430, "2025-11": 420, "2026-11": 419}
    assert hr.month_record(s, "2026-11", "low")["prev"] == 420
    assert hr.month_record({**s, "2026-11": 420}, "2026-11", "low") is None


def test_later_months_and_short_history_are_ignored():
    s = {"2023-11": 90, "2024-11": 100, "2025-11": 110, "2026-11": 999}
    assert hr.month_record(s, "2025-11", "high")["prev"] == 100
    assert hr.month_record({"2025-11": 1, "2026-11": 2}, "2026-11", "high") is None
    assert hr.month_record(s, "2026-12", "high") is None      # month not reported


def test_cumulate_needs_every_month_and_handles_january_to_march():
    full = {m: 10 for m in hr.ptr._fy_months(2024)}
    gap = {m: 10 for m in hr.ptr._fy_months(2025) if m != "2025-06"}
    assert hr.cumulate({**full, **gap}, "2027-02") == {2024: 110}
    assert hr.cumulate({**full, **gap}, "2026-05") == {2024: 20, 2025: 20}


def test_cum_record():
    rec = hr.cum_record({2024: 50, 2025: 60, 2026: 70}, "2027-02", "high")
    assert (rec["prev"], rec["prev_period"]) == (60, "2025-26")


def test_sail_total_needs_all_five_integrated_plants():
    plants = {p: {"2026-10": 10.0, "2026-11": 10.0} for p in hr.SAIL5}
    plants["ASP"] = {"2026-10": 1.0}
    assert hr.sail_series(plants, {"2026-10": 2.0}) == {"2026-10": 53.0, "2026-11": 50.0}
    del plants["BSL"]["2026-11"]
    assert "2026-11" not in hr.sail_series(plants)


def test_sail_techno_month_with_a_missing_plant_is_dropped():
    major = {("SAIL", "Coke Rate"): {"2026-10": 420, "2026-11": 400},
             ("BSP", "Coke Rate"): {"2026-10": 430, "2026-11": 400},
             ("DSP", "Coke Rate"): {"2026-10": 410},
             ("ISP", "Coke Rate"): {"2020-10": 500}}     # nothing this FY: does not block
    assert hr.complete_sail(major, "Coke Rate") == {"2026-10": 420}
