"""HM / HM to PCM & Others / CS per plant and month for an FY, plus the
CS-to-HM ratio (Analyse -> Dashboards -> HM & CS).

HM and CS are the plants' monthly production actuals ('000 t, production_table
'Hot Metal' / 'Total Crude Steel'); HM to PCM & Others is the manual
Key Parameters entry (techno_data unit "General", key
hm_to_pcm_sandpit_drypit, '000 t).
"""
from datetime import date
from typing import Dict, List, Optional

import month_utils
import techno_cumulative as _tc
from repo import techno as rt

PLANTS = ["BSP", "DSP", "RSP", "BSL", "ISP"]
_PCM_KEY = "hm_to_pcm_sandpit_drypit"


def available_fys() -> List[int]:
    """FY start years, newest first: from the earliest stored techno month to the current FY."""
    today = date.today()
    last = today.year if today.month >= 4 else today.year - 1
    months = rt.get_techno_months() or []
    first = min((int(m[:4]) if int(m[5:7]) >= 4 else int(m[:4]) - 1 for m in months), default=last)
    return list(range(last, min(first, last) - 1, -1))


def _total(vals: List[Optional[float]]) -> Optional[float]:
    got = [v for v in vals if v is not None]
    return round(sum(got), 3) if got else None


def _ratio(cs: Optional[float], hm: Optional[float]) -> Optional[float]:
    return round(cs / hm, 4) if cs is not None and hm else None


def build(fy: int) -> Dict:
    months = month_utils.get_fy_months(f"{fy}-04")
    plants = []
    for plant in PLANTS:
        hm = _tc._plant_production(plant, "Hot Metal", months)
        cs = _tc._plant_production(plant, "Total Crude Steel", months)
        pcm = {}
        for m in months:
            v = rt.get_techno_data(plant, m).get("General", {}).get("month", {}).get(_PCM_KEY)
            try:
                if v is not None:
                    pcm[m] = float(v)
            except (TypeError, ValueError):
                pass
        series = {
            "hm": [hm.get(m) for m in months],
            "pcm": [pcm.get(m) for m in months],
            "cs": [cs.get(m) for m in months],
        }
        # Ratio is CS / (HM - HM sent to PCM & others): only the HM that went
        # to the steel shops counts. A month with no PCM entry counts as 0.
        net = [None if h is None else h - (p or 0) for h, p in zip(series["hm"], series["pcm"])]
        ratio = [_ratio(c, h) for c, h in zip(series["cs"], net)]
        # FY ratio only over months where both net HM and CS exist, so a month
        # with just one of them doesn't skew it.
        both = [(c, h) for c, h in zip(series["cs"], net) if c is not None and h]
        fy_ratio = _ratio(sum(c for c, _ in both), sum(h for _, h in both)) if both else None
        plants.append({
            "plant": plant,
            **{k: {"months": v, "total": _total(v)} for k, v in series.items()},
            "ratio": {"months": ratio, "total": fy_ratio},
        })
    return {"fy": fy, "fy_label": f"{fy}-{(fy + 1) % 100:02d}", "months": months, "plants": plants}
