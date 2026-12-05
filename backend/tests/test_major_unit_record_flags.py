"""page_major_unit_records: a record set in the report month is flagged
*_this_month (its own shade), apart from records set earlier in the FY."""
import page_major_unit_records as mur


class _Conn:
    def cursor(self):
        return None

    def close(self):
        pass


def test_this_month_vs_rest_of_fy(monkeypatch):
    units = [{"label": "BF-1", "item_names": ["HM1"], "unit": "T"},
             {"label": "BF-2", "item_names": ["HM2"], "unit": "T"}]
    best = {"HM1": {"month_best": {"value": 9, "month": "2026-11"}, "fy_best": None},
            "HM2": {"month_best": {"value": 8, "month": "2026-06"}, "fy_best": None}}
    daily = {"BF-1": {"value": 3, "record_date": "2026-05-02", "remarks": None},
             "BF-2": {"value": 4, "record_date": "2026-11-22", "remarks": None}}
    monkeypatch.setattr(mur.dbengine, "connect", lambda: _Conn())
    monkeypatch.setattr(mur, "registry_for", lambda plant: units)
    monkeypatch.setattr(mur, "best_for_unit", lambda cur, plant, items, is_rate, upto_month=None: best[items[0]])
    monkeypatch.setattr(mur, "_fmt_pair", lambda pair: "")
    monkeypatch.setattr(mur.rmisc, "get_major_unit_daily_records_all", lambda: {"BSP": daily})
    monkeypatch.setattr(mur.rmisc, "get_major_unit_daily_history_all", lambda: {})

    p = mur.generate_major_unit_page("BSP", "2026-11")
    bf1, bf2 = p["rows"]
    assert bf1["monthly_this_month"] and bf1["monthly_same_fy"]          # Nov'26 month best
    assert not bf1["daily_this_month"] and bf1["daily_same_fy"]         # May'26: earlier in FY
    assert not bf2["monthly_this_month"] and bf2["monthly_same_fy"]      # Jun'26
    assert bf2["daily_this_month"]                                       # 22-11-2026
    assert p["this_month_label"] == "Nov'26" and p["same_fy_label"] == "2026-27"

    p = mur.generate_major_unit_page("BSP", "2026-12")                   # nothing set in Dec
    assert p["this_month_label"] == "" and not any(
        r["monthly_this_month"] or r["daily_this_month"] for r in p["rows"])


def test_daily_as_of_falls_back_to_the_replaced_record():
    cur = {"value": 9, "record_date": "2026-12-03"}
    hist = [{"value": 7, "record_date": "2026-08-10"}, {"value": 5, "record_date": "2025-02-01"}]
    assert mur._daily_as_of(cur, hist, "2026-12") is cur
    assert mur._daily_as_of(cur, hist, "2026-11") is hist[0]      # Dec record not in Nov
    assert mur._daily_as_of(cur, hist, "2026-07") is hist[1]
    assert mur._daily_as_of(cur, hist, "2024-12") is None
    assert mur._daily_as_of(cur, hist, None) is cur
