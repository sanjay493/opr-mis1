"""BF Furnace-wise report: best/worst month marks."""
import techno_bf_period as bf

MONTHS = ["2026-04", "2026-05", "2026-06", "2026-07"]


def _marks(monkeypatch, key, monthly, production):
    monkeypatch.setattr(bf, "_sail_period_values", lambda plant, unit, m, period: {key: monthly.get(m)})
    monkeypatch.setattr(bf._tc, "_unit_production", lambda plant, unit, months: {
        m: production[m] for m in months if m in production})
    rep = bf.build_range_report(bf.resolve_furnaces(["BSP:BF-8"]), bf.resolve_params([key]), MONTHS)
    values = rep["sections"][0]["rows"][0]["values"]
    return [values[p].get("mark") for p in rep["periods"]]


def test_low_is_better_skips_shutdown_and_cumulative(monkeypatch):
    marks = _marks(monkeypatch, "coke_rate",
                   dict(zip(MONTHS, [450.0, 0.0, 400.0, 425.0])),
                   {"2026-04": 10.0, "2026-06": 10.0, "2026-07": 10.0})
    assert marks == ["worst", None, "best", None, None]


def test_high_is_better_ranks_exact_values(monkeypatch):
    marks = _marks(monkeypatch, "cdi", dict(zip(MONTHS, [100.0, 120.2, 119.9, 110.0])),
                   dict.fromkeys(MONTHS, 10.0))
    assert marks == ["worst", "best", None, None, None]


def test_no_marks_without_direction_or_spread(monkeypatch):
    prod = dict.fromkeys(MONTHS, 10.0)
    assert not any(_marks(monkeypatch, "slag_mgo", dict(zip(MONTHS, [8.0, 9.0, 10.0, 11.0])), prod))
    assert not any(_marks(monkeypatch, "coke_rate", dict(zip(MONTHS, [400.1, 400.2, 400.3, 400.4])), prod))


def test_production_marks(monkeypatch):
    marks = _marks(monkeypatch, "production", {}, dict(zip(MONTHS, [10.0, 0.0, 30.0, 20.0])))
    assert marks == ["worst", None, "best", None, None]


def test_hm_sulphur_low_is_better_at_three_decimals(monkeypatch):
    marks = _marks(monkeypatch, "sulphur_in_hm", dict(zip(MONTHS, [0.023, 0.031, 0.022, 0.025])),
                   dict.fromkeys(MONTHS, 10.0))
    assert marks == [None, "worst", "best", None, None]
