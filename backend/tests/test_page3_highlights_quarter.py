"""Page 3 highlights: best-ever quarter vs best same-numbered quarter."""
import page3_highlights as p3


class _Conn:
    def cursor(self):
        return None

    def close(self):
        pass


def _quarter(months, total):
    return {m: total / 3 for m in months}


def test_best_ever_quarter_is_separate(monkeypatch):
    q3_now, q3_prev = ["2026-10", "2026-11", "2026-12"], ["2025-10", "2025-11", "2025-12"]
    q4_prev = ["2024-01", "2024-02", "2024-03"]
    monthly = {n: {} for n, _ in p3._ITEMS}
    monthly["Hot Metal"] = {**_quarter(q3_now, 5372), **_quarter(q3_prev, 5111), **_quarter(q4_prev, 5343)}
    monthly["Total Crude Steel"] = {**_quarter(q3_now, 5042), **_quarter(q3_prev, 4847), **_quarter(q4_prev, 5091)}
    monkeypatch.setattr(p3.dbengine, "connect", _Conn)
    monkeypatch.setattr(p3, "_monthly_totals", lambda cur, month: monthly)
    monkeypatch.setattr(p3, "_month_records", lambda monthly, month: [])
    assert p3.generate_page3_highlights("2026-12") == [
        "SAIL achieved best ever quarterly production for following:-",
        "Hot Metal :: 5.372 MT (Previous best 5.343 MT in Q4 (Jan-Mar) 2023-24)",
        "SAIL achieved best Q3 (Oct-Dec) 2026-27 production for following:-",
        "Crude Steel :: 5.042 MT (Previous best 4.847 MT in Q3 (Oct-Dec) 2025-26)",
    ]
