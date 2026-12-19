"""HM sent to ASP must be taken off Hot Metal exactly once: the Key Parameters
manual entry already includes it, the Pig Iron fallback does not."""
import page5_6


def test_asp_is_counted_once(monkeypatch):
    items = {"Pig Iron": {"2026-04": 8.5, "2026-05": 8.5},
             "Hot Metal to ASP": {"2026-04": 2.0, "2026-05": 2.0, "2026-06": 2.0}}
    monkeypatch.setattr(page5_6, "_fetch_monthly_item", lambda cur, plant, item, months: items[item])
    monkeypatch.setattr(page5_6.rt, "unit_plants_months_rows", lambda *a: [
        ("DSP", "2026-04", '{"month": {"hm_to_pcm_sandpit_drypit": 5.0}}')])
    got = page5_6._fetch_pcm_monthly(None, "DSP", ["2026-04", "2026-05", "2026-06", "2026-07"])
    assert got == {"2026-04": 5.0, "2026-05": 12.0, "2026-06": 2.0}
    assert page5_6._ratio3(90.0, 105.0, got["2026-04"]) == 0.9
