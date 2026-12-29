"""Singapore-Malaysia checks outside the regulatory scenario set.

The six MAS/BCBS scenarios move SGD and MYR rates the same way. MAS sets an exchange rate path and Bank Negara
Malaysia a policy rate, so the two curves can part. These tables let them, split the NII shock by currency and
flex SGD/MYR. They are supplementary: the headline EVE measure still pairs each scenario with itself.
"""
from __future__ import annotations

import pandas as pd

from . import balance_sheet as bs
from . import engine as e
from . import market as mk
from .curves import SCENARIOS


def scenario_pairs(pos) -> pd.DataFrame:
    """Losses-only dEVE, % of Tier 1, for every SGD scenario (rows) with every MYR scenario (columns).
    The diagonal is the regulatory measure."""
    t = e.delta_eve_table(pos)
    loss = t[["SGD", "MYR"]].clip(upper=0)
    return pd.DataFrame({m: 100 * (loss["SGD"] + loss.loc[m, "MYR"]) / mk.TIER1_SGD_M for m in SCENARIOS})


def worst_pair(pos) -> tuple[str, str, float]:
    """(SGD scenario, MYR scenario, loss as positive % of Tier 1)."""
    s = scenario_pairs(pos).stack()
    sgd, myr = s.idxmin()
    return sgd, myr, -float(s.min())


def divergence_table(pos, legs) -> pd.DataFrame:
    """Regulatory worst case against the two curves moving apart, before and after the hedge."""
    before, after = scenario_pairs(pos), scenario_pairs(pos + legs)
    sgd, myr, _ = worst_pair(pos)
    cases = {"Regulatory worst case (both parallel down)": ("parallel_down", "parallel_down"),
             "SGD parallel down, MYR parallel up": ("parallel_down", "parallel_up"),
             "SGD parallel up, MYR parallel down": ("parallel_up", "parallel_down"),
             f"Worst pair (SGD {sgd.replace('_', ' ')}, MYR {myr.replace('_', ' ')})": (sgd, myr)}
    return pd.DataFrame({k: {"Unhedged % T1": before.loc[c], "Hedged % T1": after.loc[c]}
                         for k, c in cases.items()}).T


def nii_split(pos, legs) -> pd.DataFrame:
    """12M dNII when SGD rates fall 200bp and MYR rates fall, hold or rise 25bp."""
    h = pos + legs
    rows = {}
    for name, s in {"SGD -200bp, MYR -200bp (internal limit test)": {"SGD": -200, "MYR": -200},
                    "SGD -200bp, MYR unchanged": {"SGD": -200, "MYR": 0},
                    "SGD -200bp, MYR +25bp": {"SGD": -200, "MYR": 25},
                    "SGD unchanged, MYR -200bp": {"SGD": 0, "MYR": -200}}.items():
        rows[name] = {"Unhedged (S$m)": e.delta_nii(pos, s), "Unhedged % NII": 100 * e.delta_nii(pos, s) / e.base_nii(pos),
                      "Hedged (S$m)": e.delta_nii(h, s), "Hedged % NII": 100 * e.delta_nii(h, s) / e.base_nii(h)}
    return pd.DataFrame(rows).T


def subsidiary_equity_sgd_m() -> float:
    t = bs.totals(bs.MYR_BOOK)
    return (t["assets"] - t["liabilities"]) / mk.SGDMYR


def translation_table(pos, legs) -> pd.DataFrame:
    """MYR worth 10% less or more in SGD: translation effect on equity and on the hedged rate-risk measures.
    Ratios use Tier 1 before and after it absorbs the translation effect."""
    spot, rows = mk.SGDMYR, {}
    equity = subsidiary_equity_sgd_m()
    h = pos + legs
    try:
        for move in (-10, 0, 10):
            mk.SGDMYR = spot / (1 + move / 100)
            effect = subsidiary_equity_sgd_m() - equity
            w = e.worst_eve(h)[1]
            rows[f"MYR {move:+d}%" if move else "Base"] = {
                "SGD/MYR": mk.SGDMYR, "Translation effect on equity (S$m)": effect,
                "Hedged worst dEVE % T1": w,
                "Same, Tier 1 after the effect": w * mk.TIER1_SGD_M / (mk.TIER1_SGD_M + effect),
                "Hedged dNII -200bp % NII": 100 * e.delta_nii(h, -200) / e.base_nii(h)}
    finally:
        mk.SGDMYR = spot
    return pd.DataFrame(rows).T
