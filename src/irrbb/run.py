"""Run the full IRRBB analysis and write tables / figures to outputs/ and report/figures/.

    python -m irrbb.run          (with src/ on PYTHONPATH; see Makefile)
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from . import balance_sheet as bs
from . import behavioural as bh
from . import engine as e
from . import bootstrap as bt
from . import cross_border as xb
from . import hedge as hd
from . import hedge_search as hs
from . import market as mk
from .curves import SCENARIOS, sora_ois_rate, zero_rate

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "outputs"
FIG = ROOT / "report" / "figures"

PROGRAMME_TENORS = (3, 5, 7)
RECOMMENDED_NOTIONAL = 6_000.0  # SGD m; trade-off between the NII excess and EVE robustness to
                                # CASA behaviour, read from notional_scan (see memo section 5)
ADVERSE = (-0.20, 3.0)          # adverse CASA case: retail core share -20pp, transactional life 3 years


def book() -> list[bs.Position]:
    return bs.SGD_BOOK + bs.MYR_BOOK


def balance_sheet_table() -> pd.DataFrame:
    rows = []
    for p in book():
        rows.append({"Ccy": p.ccy, "Side": p.side, "Position": p.name, "Balance (m)": p.balance,
                     "Rate %": round(100 * p.rate, 2), "Type": p.kind,
                     "Beta": p.beta if p.kind in ("nmd", "fixed", "floating") and p.side == "L" else "",
                     "Core %": f"{p.core_pct:.0%}" if p.kind == "nmd" else "",
                     "Core life (y)": p.core_life if p.kind == "nmd" else ""})
    return pd.DataFrame(rows)


def nii_table(pos) -> pd.DataFrame:
    base = e.base_nii(pos)
    rows = {}
    for s in (-200, -100, 100, 200):
        d = e.delta_nii(pos, s, by_ccy=True)
        rows[f"{s:+d}bp"] = {"SGD book": d["SGD"], "MYR book (in SGD)": d["MYR"],
                             "Total": sum(d.values()), "% base NII": 100 * sum(d.values()) / base}
    return pd.DataFrame(rows).T


def house_view(pos) -> dict:
    """Analyst scenario linked to the current environment (not a regulatory shock):
    SGD +25bp (USD hikes leak into SORA despite MAS holding the S$NEER slope);
    MYR +25bp (BNM left room for a hike in January 2027; some houses expect 3.00%)."""
    d = e.delta_nii(pos, {"SGD": 25, "MYR": 25}, by_ccy=True)
    return {"SGD +25bp / MYR +25bp dNII (SGD m)": round(sum(d.values()), 1)}


def behavioural_grid(pos) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(a) worst dEVE %T1 by core-share shift (all retail NMDs, SGD and MYR) x core
    life of retail transactional CASA (SGD and MYR); (b) dNII by SGD retail
    transactional CASA beta (MYR held at its base 0.20, so the 0.15 row is the
    base case)."""
    eve_rows = {}
    for life in hs.CASA_LIVES:
        r = {}
        for dc in hs.CORE_SHIFTS:
            r[f"core {100 * dc:+.0f}pp"] = round(e.worst_eve(hs.flex(pos, dc, life))[1], 1)
        eve_rows[f"retail CASA core life {life:g}y"] = r
    nii_rows = {}
    for beta in (0.05, 0.15, 0.30, 0.50):
        p2 = bh.scale_nmds(pos, beta=beta, categories=("retail_tx",), ccys=("SGD",))
        b = e.base_nii(p2)
        nii_rows[f"SGD retail CASA beta {beta:.2f}"] = {
            "dNII -200bp": round(e.delta_nii(p2, -200), 1),
            "dNII +200bp": round(e.delta_nii(p2, 200), 1),
            "-200bp % NII": round(100 * e.delta_nii(p2, -200) / b, 1),
        }
    return pd.DataFrame(eve_rows).T, pd.DataFrame(nii_rows).T


def hedged_behavioural_grid(pos, legs) -> pd.DataFrame:
    """Worst dEVE %T1 of the HEDGED book over the same grid as behavioural_grid(a)."""
    rows = {}
    for life in hs.CASA_LIVES:
        r = {}
        for dc in hs.CORE_SHIFTS:
            sc, w = e.worst_eve(hs.flex(pos, dc, life) + legs)
            r[f"core {100 * dc:+.0f}pp"] = f"{w:.1f} ({sc})"
        rows[f"retail CASA core life {life:g}y"] = r
    return pd.DataFrame(rows).T


def notional_scan(pos) -> pd.DataFrame:
    """3/5/7Y ladder notional vs base-case limits and CASA-behaviour robustness."""
    adverse, grid = hs.flex(pos, *ADVERSE), hs.flexed_books(pos)
    nii0 = e.base_nii(pos)
    rows = []
    for n in range(3000, 12001, 750):
        legs = hd.ladder_legs("SGD", float(n), PROGRAMME_TENORS)
        h = pos + legs
        b = e.base_nii(h)
        cells = [e.worst_eve(g + legs)[1] for g in grid]
        rows.append({"Notional (S$m)": n, "Worst dEVE % T1": round(e.worst_eve(h)[1], 1),
                     "dNII -200bp % NII": round(100 * e.delta_nii(h, -200) / b, 1),
                     "dNII +200bp % NII": round(100 * e.delta_nii(h, 200) / b, 1),
                     "Adverse CASA dEVE % T1": round(e.worst_eve(adverse + legs)[1], 1),
                     "Grid cells > 12%": int(sum(w > mk.EVE_LIMIT_PCT_T1 for w in cells)),
                     "Carry 12M (S$m)": round(b - nii0, 1)})
    return pd.DataFrame(rows)


ALT_MIX = ((2, 500.0), (3, 7000.0))   # S$0.5bn 2Y + S$7bn 3Y receive-fixed, a shorter mix that passes both limits
LADDER_MIX = "2bn 3Y + 2bn 5Y + 2bn 7Y"   # the recommended S$6bn ladder as the search names it


def mix_check(pos) -> pd.DataFrame:
    """Compare standard sizes, two intermediate notionals and a shorter mix on the same 20 cases.

    S$4.2bn and S$7.35bn relax the S$750m increment to check whether it drives the conclusion.
    """
    grid, nii0 = hs.flexed_books(pos), e.base_nii(pos)
    mixes = {"S$6bn equal 3/5/7Y (recommended)": hd.ladder_legs("SGD", 6000.0, PROGRAMME_TENORS),
             "S$4.2bn equal 3/5/7Y (finer sizing)": hd.ladder_legs("SGD", 4200.0, PROGRAMME_TENORS),
             "S$7.35bn equal 3/5/7Y (finer sizing)": hd.ladder_legs("SGD", 7350.0, PROGRAMME_TENORS),
             "S$7.5bn equal 3/5/7Y": hd.ladder_legs("SGD", 7500.0, PROGRAMME_TENORS),
             "S$0.5bn 2Y + S$7bn 3Y": [leg for t, n in ALT_MIX for leg in hd.swap_legs("SGD", n, t, "receive")]}
    rows = []
    for name, legs in mixes.items():
        h = pos + legs
        b = e.base_nii(h)
        cells = [e.worst_eve(g + legs)[1] for g in grid]
        rows.append({"Hedge": name, "Base worst dEVE % T1": e.worst_eve(h)[1],
                     "Worst of 20 cases dEVE % T1": max(cells),
                     "Cases > 12%": int(sum(w > mk.EVE_LIMIT_PCT_T1 for w in cells)),
                     "dNII -200bp % NII": 100 * e.delta_nii(h, -200) / b, "Carry 12M (S$m)": b - nii0})
    return pd.DataFrame(rows)


def hedge_robustness(pos, legs) -> pd.DataFrame:
    """Worst dEVE %T1 with and without the recommended hedge if behaviour is wrong."""
    cases = {
        "Base (core +0pp, CASA life 4.5y)": pos,
        "Less sticky: CASA life 3y": bh.scale_nmds(pos, core_life=3.0, categories=("retail_tx",)),
        "Less sticky: core -20pp, life 3y": hs.flex(pos, *ADVERSE),
        "Stickier: CASA life 5y (cap)": bh.scale_nmds(pos, core_life=5.0, categories=("retail_tx",)),
    }
    rows = {}
    for k, p2 in cases.items():
        s0, w0 = e.worst_eve(p2)
        s1, w1 = e.worst_eve(p2 + legs)
        rows[k] = {"Unhedged worst % T1": w0, "Unhedged scenario": s0,
                   "Hedged worst % T1": w1, "Hedged scenario": s1}
    return pd.DataFrame(rows).T


def hedge_options(pos) -> pd.DataFrame:
    n_min5 = hd.size_hedge(pos, "SGD", 5, "receive")
    n_full = hd.size_programme(pos, tenors=PROGRAMME_TENORS)
    opts = {
        "A: EVE minimum (5Y only)": hd.swap_legs("SGD", n_min5, 5, "receive"),
        "B: Recommended ladder 3/5/7Y": hd.ladder_legs("SGD", RECOMMENDED_NOTIONAL, PROGRAMME_TENORS),
        "C: Meets EVE and NII limits": hd.ladder_legs("SGD", n_full, PROGRAMME_TENORS),
    }
    notionals = {"A: EVE minimum (5Y only)": n_min5, "B: Recommended ladder 3/5/7Y": RECOMMENDED_NOTIONAL,
                 "C: Meets EVE and NII limits": n_full}
    nii0 = e.base_nii(pos)
    rows = {"Unhedged": {"Notional (S$m)": 0.0, "Worst dEVE % T1": e.worst_eve(pos)[1],
                         "Worst scenario": e.worst_eve(pos)[0], "Carry 12M (S$m)": 0.0,
                         "dNII -200bp % NII": 100 * e.delta_nii(pos, -200) / nii0,
                         "dNII +200bp % NII": 100 * e.delta_nii(pos, 200) / nii0,
                         "SGD PV01 (S$m/bp)": e.pv01(pos, "SGD")}}
    for k, legs in opts.items():
        h = pos + legs
        b = e.base_nii(h)
        sc, w = e.worst_eve(h)
        rows[k] = {"Notional (S$m)": notionals[k], "Worst dEVE % T1": w, "Worst scenario": sc,
                   "Carry 12M (S$m)": b - nii0,
                   "dNII -200bp % NII": 100 * e.delta_nii(h, -200) / b,
                   "dNII +200bp % NII": 100 * e.delta_nii(h, 200) / b,
                   "SGD PV01 (S$m/bp)": e.pv01(h, "SGD")}
    return pd.DataFrame(rows).T


COMPARE_MIXES = {
    "S$6bn 3/5/7Y ladder (recommended)": ((3, 2000.0), (5, 2000.0), (7, 2000.0)),
    "S$7.5bn 3/5/7Y ladder (option C)": ((3, 2500.0), (5, 2500.0), (7, 2500.0)),
    "S$0.5bn 2Y + S$7bn 3Y": ALT_MIX,
    "S$4bn 2Y + S$2bn 3Y + S$1.5bn 5Y": ((2, 4000.0), (3, 2000.0), (5, 1500.0)),
    "S$6.75bn 2Y + S$0.75bn 10Y (best in search)": ((2, 6750.0), (10, 750.0)),
    "S$4bn 3/5Y (ladder with the 7Y tranche unwound)": ((3, 2000.0), (5, 2000.0)),
}
CORNER = (-0.20, 2.0)   # the one grid cell the recommended ladder breaches: core -20pp, CASA life 2y


def hedge_search_results(pos) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    """Exhaustive mix search, the named-mix comparison and a summary for the memo."""
    pricer = hs.Pricer(pos)
    df = hs.search(pricer)
    ok = df[hs.passes(df)].sort_values("Worst of 20 cases % T1")
    cmp_ = hs.compare(pos, COMPARE_MIXES)
    corner = hs.flex(pos, *CORNER)
    summary = {
        "tenors": list(hs.SEARCH_TENORS), "step_sgd_m": hs.STEP, "max_total_sgd_m": hs.MAX_TOTAL,
        "max_tenors_per_mix": hs.MAX_LEGS, "mixes_tested": int(len(df)), "mixes_passing": int(len(ok)),
        "passing_worst_of_20_min_pct_t1": round(float(ok["Worst of 20 cases % T1"].min()), 2),
        "passing_worst_of_20_max_pct_t1": round(float(ok["Worst of 20 cases % T1"].max()), 2),
        "passing_wam_max_y": round(float(ok["WAM (y)"].max()), 2),
        "passing_extended_min_pct_t1": round(float(ok["Worst extended case % T1"].min()), 2),
        "best_passing_mix": ok.iloc[0]["Mix"],
        "lowest_worst_of_20_ignoring_nii_pct_t1": round(float(
            df.loc[df["Base worst dEVE % T1"] <= mk.EVE_HEDGE_TARGET_PCT_T1, "Worst of 20 cases % T1"].min()), 2),
        "corner_case": f"core {100 * CORNER[0]:+.0f}pp, CASA life {CORNER[1]:g}y",
        "corner_ladder_pct_t1": round(e.worst_eve(corner + hs.mix_legs(COMPARE_MIXES[
            "S$6bn 3/5/7Y ladder (recommended)"]))[1], 2),
        "corner_without_7y_pct_t1": round(e.worst_eve(corner + hs.mix_legs(COMPARE_MIXES[
            "S$4bn 3/5Y (ladder with the 7Y tranche unwound)"]))[1], 2),
        "linear_shortcut_check": [round(x, 6) for x in hs.check_linear(pricer, ALT_MIX)],
    }
    # Criteria 1 and 2 (pass/fail), then the trade-off the ranking has to make.
    lad = df[df["Mix"] == LADDER_MIX].iloc[0]
    tgt = df[hs.meets_target(df)]
    ok_aged = ok[ok["Base worst dEVE after 12M % T1"] <= mk.EVE_HEDGE_TARGET_PCT_T1]
    same_nii = tgt[tgt["dNII -200bp % NII"] >= lad["dNII -200bp % NII"]].sort_values("Worst of 20 cases % T1")
    same_nii_aged = same_nii[same_nii["Base worst dEVE after 12M % T1"] <= lad["Base worst dEVE after 12M % T1"]]
    summary.update({
        "mixes_meeting_criteria_1_2": int(len(tgt)),
        "passing_still_within_target_after_12m": int(len(ok_aged)),
        "passing_still_within_target_after_12m_mixes": ok_aged["Mix"].tolist(),
        "passing_after_12m_min_pct_t1": round(float(ok["Base worst dEVE after 12M % T1"].min()), 2),
        "ladder_after_12m_pct_t1": round(float(lad["Base worst dEVE after 12M % T1"]), 2),
        "best_worst_of_20_at_ladder_nii": {
            "mix": same_nii.iloc[0]["Mix"],
            "worst_of_20_pct_t1": round(float(same_nii.iloc[0]["Worst of 20 cases % T1"]), 2),
            "dnii_minus200_pct": round(float(same_nii.iloc[0]["dNII -200bp % NII"]), 2),
            "after_12m_pct_t1": round(float(same_nii.iloc[0]["Base worst dEVE after 12M % T1"]), 2)},
        "best_worst_of_20_at_ladder_nii_and_12m_headroom": {
            "mix": same_nii_aged.iloc[0]["Mix"],
            "worst_of_20_pct_t1": round(float(same_nii_aged.iloc[0]["Worst of 20 cases % T1"]), 2)},
    })
    # Valuation-convention check: annual fixed coupons (as traded SORA OIS pay) on fully bootstrapped curves.
    strict = ok[ok["Base worst dEVE after 12M % T1"] <= mk.EVE_HEDGE_TARGET_PCT_T1]
    with bt.annual_market_conventions():
        adf = hs.search(hs.Pricer(pos))
        aok = adf[hs.passes(adf)]
        astrict = aok[aok["Base worst dEVE after 12M % T1"] <= mk.EVE_HEDGE_TARGET_PCT_T1]
        alad = adf[adf["Mix"] == LADDER_MIX].iloc[0]
        summary["annual_coupons_full_bootstrap"] = {
            "ladder_base_pct_t1": round(float(alad["Base worst dEVE % T1"]), 2),
            "ladder_after_12m_pct_t1": round(float(alad["Base worst dEVE after 12M % T1"]), 2),
            "ladder_worst_of_20_pct_t1": round(float(alad["Worst of 20 cases % T1"]), 2),
            "mixes_passing": int(len(aok)),
            "mixes_passing_under_both_conventions": int(aok["Mix"].isin(ok["Mix"]).sum()),
            "passing_still_within_target_after_12m_mixes": astrict["Mix"].tolist(),
            # the same mixes under the main convention: they pass today and just miss the 10% target after a year
            "those_mixes_after_12m_main_convention_pct_t1": [
                round(float(x), 3) for x in ok.set_index("Mix")["Base worst dEVE after 12M % T1"].reindex(astrict["Mix"])],
            "main_convention_12m_passes_that_also_pass_here": int(strict["Mix"].isin(astrict["Mix"]).sum()),
        }
    return summary, ok, cmp_


def bootstrap_check(pos, legs) -> dict:
    """How far the par-quote-as-zero shortcut moves the curves and the headline EVE numbers."""
    diff = bt.node_differences_bp()
    with bt.bootstrapped_curves():
        w0, w1 = e.worst_eve(pos)[1], e.worst_eve(pos + legs)[1]
    return {
        "bootstrap_sgd_max_abs_diff_bp": round(float(abs(diff["SGD"]).max()), 1),
        "bootstrap_myr_max_abs_diff_bp": round(float(abs(diff["MYR"]).max()), 1),
        "bootstrap_myr_max_abs_diff_to_10y_bp": round(float(abs(diff["MYR"][mk.TENORS <= 10]).max()), 1),
        "worst_eve_pct_t1_bootstrapped": round(w0, 2),
        "post_worst_eve_pct_t1_bootstrapped": round(w1, 2),
        "worst_eve_pct_t1_unrounded": round(e.worst_eve(pos)[1], 2),
        "post_worst_eve_pct_t1_unrounded": round(e.worst_eve(pos + legs)[1], 2),
    }


def figures(pos, legs) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    blue, orange, ink, muted, grid = "#2a78d6", "#eb6834", "#0b0b0b", "#52514e", "#e4e3df"
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": muted, "axes.labelcolor": ink,
                         "xtick.color": muted, "ytick.color": muted, "axes.spines.top": False,
                         "axes.spines.right": False})
    FIG.mkdir(parents=True, exist_ok=True)

    # 1. Repricing gap (SGD-equivalent, both books)
    g = e.gap_table(pos, "SGD").loc["Period gap"].drop("Non-sensitive") + \
        e.gap_table(pos, "MYR").loc["Period gap"].drop("Non-sensitive") / mk.SGDMYR
    fig, ax = plt.subplots(figsize=(7, 2.8))
    ax.bar(g.index, g.values / 1000, color=blue, width=0.6, label="Period gap")
    ax.plot(g.index, g.cumsum().values / 1000, color=orange, lw=2, marker="o", ms=4, label="Cumulative gap")
    ax.axhline(0, color=muted, lw=0.8)
    ax.yaxis.grid(True, color=grid, lw=0.6); ax.set_axisbelow(True)
    ax.set_ylabel("S$ bn"); ax.legend(frameon=False, loc="upper right")
    ax.set_title("Behavioural repricing gap, group (S$ equivalent)", loc="left", color=ink)
    fig.tight_layout(); fig.savefig(FIG / "repricing_gap.png", dpi=200); plt.close(fig)

    # 2. EVE before / after hedge by scenario
    before = e.delta_eve_table(pos)["% Tier 1"]
    after = e.delta_eve_table(pos + legs)["% Tier 1"]
    x = range(len(SCENARIOS))
    fig, ax = plt.subplots(figsize=(7, 2.8))
    ax.bar([i - 0.18 for i in x], before.values, width=0.34, color=blue, label="Unhedged")
    ax.bar([i + 0.18 for i in x], after.values, width=0.34, color=orange, label="After S$6bn receive-fixed ladder")
    ax.axhline(-mk.EVE_LIMIT_PCT_T1, color=ink, lw=1, ls="--")
    ax.text(len(SCENARIOS) - 0.5, -mk.EVE_LIMIT_PCT_T1 + 0.4, "ALCO limit -12%", ha="right", color=ink, fontsize=8)
    ax.axhline(-mk.EVE_OUTLIER_PCT_T1, color=muted, lw=1, ls=":")
    ax.text(len(SCENARIOS) - 0.5, -mk.EVE_OUTLIER_PCT_T1 + 0.4, "MAS outlier test -15%", ha="right", color=muted, fontsize=8)
    ax.set_xticks(list(x), [s.replace("_", " ") for s in SCENARIOS])
    ax.set_ylim(-17, 1); ax.set_ylabel("ΔEVE, % of Tier 1")
    ax.yaxis.grid(True, color=grid, lw=0.6); ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="center right", fontsize=8)
    ax.set_title("ΔEVE by MAS Notice 637 scenario (losses only, SGD + MYR)", loc="left", color=ink)
    fig.tight_layout(); fig.savefig(FIG / "eve_before_after.png", dpi=200); plt.close(fig)


def package_tilt(pos, legs, rate: float, grid_cells) -> dict:
    """Close the hedged book's -200bp NII excess by moving floating SORA mortgages into 2-3Y fixed packages
    at client rate `rate` (same repricing profile as today's packages). Returns the shift needed and what
    it costs: base NII change, worst dEVE and behaviour-grid breaches."""
    pkg = next(p for p in bs.SGD_BOOK if p.name == "Mortgages: 2-3Y fixed packages")

    def shifted(book, x):
        out = [p.with_(balance=p.balance - x) if p.name == "Mortgages: floating (3M SORA)" else p for p in book]
        return out + [pkg.with_(name="Mortgages: shifted to fixed packages", balance=x, rate=rate)]

    def excess(x):
        h = shifted(pos, x) + legs
        return -e.delta_nii(h, -200) - mk.NII_LIMIT_PCT / 100 * e.base_nii(h)

    lo, hi = 0.0, 14_000.0
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if excess(mid) > 0 else (lo, mid)
    x = (lo + hi) / 2
    cells = [e.worst_eve(shifted(g, x) + legs)[1] for g in grid_cells]
    return {"client_rate_pct": round(100 * rate, 3), "shift_sgd_m": round(x, 0),
            "base_nii_change_sgd_m": round(e.base_nii(shifted(pos, x) + legs) - e.base_nii(pos + legs), 1),
            "worst_eve_pct_t1": round(e.worst_eve(shifted(pos, x) + legs)[1], 1),
            "grid_max_pct_t1": round(max(cells), 1),
            "grid_cells_above_limit": int(sum(w > mk.EVE_LIMIT_PCT_T1 for w in cells))}


def headline() -> dict:
    pos = book()
    legs = hd.ladder_legs("SGD", RECOMMENDED_NOTIONAL, PROGRAMME_TENORS)
    h = pos + legs
    sc0, w0 = e.worst_eve(pos)
    sc1, w1 = e.worst_eve(h)
    nii0, nii1 = e.base_nii(pos), e.base_nii(h)
    adverse = hs.flex(pos, *ADVERSE)
    option_c = hd.size_programme(pos, tenors=PROGRAMME_TENORS)
    option_c_legs = hd.ladder_legs("SGD", option_c, PROGRAMME_TENORS)
    grids = hs.flexed_books(pos)
    g_u = [e.worst_eve(g)[1] for g in grids]
    g_h = [e.worst_eve(g + legs)[1] for g in grids]
    reg_up = {c: mk.SHOCKS[c]["parallel"] for c in mk.SHOCKS}
    reg_dn = {c: -mk.SHOCKS[c]["parallel"] for c in mk.SHOCKS}
    floor0 = mk.EVE_POST_SHOCK_FLOOR
    try:
        mk.EVE_POST_SHOCK_FLOOR = 0.0  # sensitivity: 0% floor instead of the MAS -100bp floor
        worst_zero_floor = e.worst_eve(pos)[1]
    finally:
        mk.EVE_POST_SHOCK_FLOOR = floor0
    pairs_u, pairs_h = xb.worst_pair(pos), xb.worst_pair(h)
    div_u, div_h = (xb.scenario_pairs(x).loc["parallel_down", "parallel_up"] for x in (pos, h))
    return {
        **bootstrap_check(pos, legs),
        "total_assets_sgd_m": round(bs.totals(bs.SGD_BOOK)["assets"] + bs.totals(bs.MYR_BOOK)["assets"] / mk.SGDMYR),
        "base_nii_sgd_m": round(nii0, 1),
        "worst_eve_scenario": sc0, "worst_eve_pct_t1": round(w0, 1),
        "worst_eve_sgd_m": round(w0 * mk.TIER1_SGD_M / 100, 1),
        "nii_m200_pct": round(100 * e.delta_nii(pos, -200) / nii0, 1),
        "nii_p200_pct": round(100 * e.delta_nii(pos, 200) / nii0, 1),
        "nii_m100_pct": round(100 * e.delta_nii(pos, -100) / nii0, 1),
        "hedge_notional_sgd_m": RECOMMENDED_NOTIONAL,
        "hedge_fixed_quotes_pct": {t: round(100 * sora_ois_rate(t), 3) for t in PROGRAMME_TENORS},
        "post_worst_eve_scenario": sc1, "post_worst_eve_pct_t1": round(w1, 1),
        "post_nii_m200_pct": round(100 * e.delta_nii(h, -200) / nii1, 1),
        "post_nii_p200_pct": round(100 * e.delta_nii(h, 200) / nii1, 1),
        "hedge_carry_12m_sgd_m": round(nii1 - nii0, 1),
        "sgd_pv01_before": round(e.pv01(pos, "SGD"), 2), "sgd_pv01_after": round(e.pv01(h, "SGD"), 2),
        "myr_pv01": round(e.pv01(pos, "MYR"), 2),
        # hedge risk: regulatory (bucket-midpoint) vs mark-to-market (exact dates)
        "hedge_pv01_slotted_sgd_m": round(e.pv01(legs, "SGD"), 2),
        "hedge_pv01_exact_sgd_m": round(e.parallel_mtm(legs, "SGD", 1.0), 2),
        "hedge_mtm_p50bp_exact_sgd_m": round(e.parallel_mtm(legs, "SGD", 50.0), 1),
        "hedge_mtm_p50bp_slotted_sgd_m": round(e.parallel_mtm(legs, "SGD", 50.0, exact=False), 1),
        # carry if SORA fixings over the next 12 months follow the 1Y OIS rate (the market's expected SORA path)
        "hedge_carry_12m_fwd_sgd_m": round(sum(
            l.balance * (l.rate - sora_ois_rate(1.0)) for l in legs if l.kind == "fixed"), 1),
        # carry with the float leg held at today's 1M compounded SORA
        "hedge_carry_12m_sora_float_sgd_m": round(sum(
            l.balance * (l.rate - mk.SORA_1M_COMPOUNDED) for l in legs if l.kind == "fixed"), 1),
        "sgd_3m_node_pct": round(100 * float(zero_rate("SGD", 0.25)), 3),
        "option_c_notional_sgd_m": option_c,
        "option_a_notional_sgd_m": hd.size_hedge(pos, "SGD", 5, "receive"),
        "hedged_adverse_core_m20_life3_pct_t1": round(e.worst_eve(adverse + legs)[1], 1),
        "hedged_adverse_option_c_pct_t1": round(e.worst_eve(adverse + option_c_legs)[1], 1),
        "hedged_grid_max_pct_t1": round(max(g_h), 1),
        "hedged_grid_cells_above_limit": int(sum(w > mk.EVE_LIMIT_PCT_T1 for w in g_h)),
        "unhedged_grid_min_pct_t1": round(min(g_u), 1), "unhedged_grid_max_pct_t1": round(max(g_u), 1),
        "nii_p200_sgd_m": round(e.delta_nii(pos, 200), 1),
        "nii_p200_sgd_beta050_sgd_m": round(e.delta_nii(
            bh.scale_nmds(pos, beta=0.50, categories=("retail_tx",), ccys=("SGD",)), 200), 1),
        "house_view_dnii_sgd_m": round(e.delta_nii(pos, {"SGD": 25, "MYR": 25}), 1),
        # MAS Annex 10A para 5.37: regulatory dNII under Annex 10C parallel shocks
        "nii_reg_parallel_up_pct": round(100 * e.delta_nii(pos, reg_up) / nii0, 1),
        "nii_reg_parallel_down_pct": round(100 * e.delta_nii(pos, reg_dn) / nii0, 1),
        "post_nii_reg_parallel_up_pct": round(100 * e.delta_nii(h, reg_up) / nii1, 1),
        "post_nii_reg_parallel_down_pct": round(100 * e.delta_nii(h, reg_dn) / nii1, 1),
        # Supplementary Singapore-Malaysia checks (cross_border.py); not part of the regulatory measure
        "divergence_sgd_down_myr_up_pct_t1": round(-float(div_u), 1),
        "post_divergence_sgd_down_myr_up_pct_t1": round(-float(div_h), 1),
        "divergence_worst_pair": f"SGD {pairs_u[0]}, MYR {pairs_u[1]}",
        "divergence_worst_pair_pct_t1": round(pairs_u[2], 1),
        "post_divergence_worst_pair": f"SGD {pairs_h[0]}, MYR {pairs_h[1]}",
        "post_divergence_worst_pair_pct_t1": round(pairs_h[2], 1),
        "post_divergence_grid_cells_above_limit": int(sum(
            xb.worst_pair(g + legs)[2] > mk.EVE_LIMIT_PCT_T1 for g in grids)),
        "nii_m200_sgd_only_pct": round(100 * e.delta_nii(pos, {"SGD": -200, "MYR": 0}) / nii0, 1),
        "post_nii_m200_sgd_only_pct": round(100 * e.delta_nii(h, {"SGD": -200, "MYR": 0}) / nii1, 1),
        "myr_subsidiary_equity_sgd_m": round(xb.subsidiary_equity_sgd_m()),
        "option_c_grid_cells_above_limit": int(sum(e.worst_eve(g + option_c_legs)[1] > mk.EVE_LIMIT_PCT_T1 for g in grids)),
        "worst_eve_pct_t1_zero_floor": round(worst_zero_floor, 1),
        # NII excess left by the recommended hedge, in S$: -dNII(-200bp) less 20% of hedged base NII
        "post_nii_m200_excess_sgd_m": round(-e.delta_nii(h, -200) - mk.NII_LIMIT_PCT / 100 * nii1, 1),
        # Closing that excess by tilting origination to fixed packages, at today's price and at its FTP
        "package_tilt_at_client_rate": package_tilt(pos, legs, 0.0245, grids),
        "package_tilt_at_ftp": package_tilt(pos, legs, mk.PACKAGE_FTP, grids),
        **{f"{c.lower()}_{k}": round(float(e.duration_table(pos).loc[c, col]), 2)
           for c in ("SGD", "MYR")
           for k, col in (("duration_assets_y", "Duration assets (y)"),
                          ("duration_liabilities_y", "Duration liabilities (y)"),
                          ("duration_gap_y", "Duration gap (y)"))},
    }


def csv(df: pd.DataFrame, name: str, **kw) -> None:
    """Write a table to outputs/ with floats rounded, so reruns are byte-identical."""
    # float_format only reaches float-dtype columns; mixed (object) columns are rounded here.
    df = df.apply(lambda s: s.map(lambda v: round(v, 6) if isinstance(v, float) else v)
                  if s.dtype == object else s)
    df.to_csv(OUT / name, float_format="%.6f", **kw)


def md(df: pd.DataFrame, fmt: str = "{:,.1f}") -> str:
    d = df.copy()
    for c in d.columns:
        d[c] = [fmt.format(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v for v in d[c]]
    return d.to_markdown()


def main() -> None:
    OUT.mkdir(exist_ok=True)
    pos = book()
    legs = hd.ladder_legs("SGD", RECOMMENDED_NOTIONAL, PROGRAMME_TENORS)

    sections: list[tuple[str, str]] = []
    bst = balance_sheet_table()
    csv(bst, "balance_sheet.csv", index=False)
    sections.append(("Balance sheet (local ccy m, illustrative)", bst.to_markdown(index=False)))
    for c in ("SGD", "MYR"):
        g = e.gap_table(pos, c)
        csv(g, f"gap_{c}.csv")
        sections.append((f"Repricing gap, {c} book ({c} m, behavioural)", md(g, "{:,.0f}")))
    nt = nii_table(pos); csv(nt, "nii_sensitivity.csv")
    sections.append((f"12M NII sensitivity (S$m; base NII S${e.base_nii(pos):,.0f}m)", md(nt)))
    hv = house_view(pos)
    sections.append(("House-view scenario", "\n".join(f"- {k}: {v}" for k, v in hv.items())))
    et = e.delta_eve_table(pos); csv(et, "eve_sensitivity.csv")
    sections.append((f"dEVE by scenario (S$m; Tier 1 S${mk.TIER1_SGD_M:,.0f}m)", md(et)))
    et16 = e.delta_eve_table(pos, shocks={**mk.SHOCKS, **mk.SHOCKS_2016})
    sections.append(("dEVE with 2016 SGD calibration (150/200/100) for comparison", md(et16)))
    dt = e.duration_table(pos); csv(dt, "duration.csv")
    sections.append(("Duration and convexity of rate-sensitive cash flows (regulatory bucket basis, "
                     "continuous compounding)", md(dt, "{:,.2f}")))
    g1, g2 = behavioural_grid(pos)
    csv(g1, "behavioural_eve_grid.csv"); csv(g2, "behavioural_nii_beta.csv")
    sections.append(("Behavioural: worst dEVE % T1 by retail core share shift (pp) and retail CASA core life (base: +0pp, 4.5y)", md(g1)))
    sections.append(("Behavioural: NII by SGD retail transactional CASA beta (S$m; base 0.15)", md(g2)))
    gh = hedged_behavioural_grid(pos, legs); csv(gh, "behavioural_eve_grid_hedged.csv")
    sections.append(("Behavioural: worst dEVE % T1 AFTER the S$6bn ladder, same grid (limit 12%)", gh.to_markdown()))
    menu = hd.hedge_menu(pos); csv(menu, "hedge_menu.csv", index=False)
    sections.append(("Single-tenor receive-fixed SGD OIS needed for dEVE <= 10% T1", menu.to_markdown(index=False)))
    ho = hedge_options(pos); csv(ho, "hedge_options.csv")
    sections.append(("Hedge options", md(ho, "{:,.2f}")))
    sc = notional_scan(pos); csv(sc, "hedge_notional_scan.csv", index=False)
    sections.append(("Ladder notional scan (base-case limits: EVE 12% / target 10%, NII 20%; "
                     "adverse CASA = core -20pp, life 3y)", sc.to_markdown(index=False)))
    mc = mix_check(pos); csv(mc, "hedge_mix_check.csv", index=False)
    sections.append(("Maturity mix check: equal ladders vs a shorter 2Y/3Y mix, same 20-case grid",
                     mc.round(2).to_markdown(index=False)))
    hr = hedge_robustness(pos, legs); csv(hr, "hedge_robustness.csv")
    sections.append(("Recommended hedge under alternative CASA behaviour", md(hr)))
    ba = hd.before_after(pos, legs)
    csv(ba["eve"], "hedge_before_after_eve.csv"); csv(ba["nii"], "hedge_before_after_nii.csv")
    sections.append(("Recommended hedge: dEVE before / after", md(ba["eve"])))
    sections.append(("Recommended hedge: dNII before / after", md(ba["nii"])))

    dv = xb.divergence_table(pos, legs); csv(dv, "cross_border_eve.csv")
    sections.append(("Supplementary: SGD and MYR curves moving apart (losses only, % of Tier 1; not a regulatory "
                     "measure)", md(dv)))
    ns = xb.nii_split(pos, legs); csv(ns, "cross_border_nii.csv")
    sections.append(("Supplementary: 12M dNII when SGD and MYR rates move separately", md(ns)))
    tr = xb.translation_table(pos, legs); csv(tr, "cross_border_fx.csv")
    sections.append(("Supplementary: MYR 10% weaker or stronger against SGD", md(tr, "{:,.2f}")))

    summary, ok, cmp_ = hedge_search_results(pos)
    csv(ok, "hedge_search_passing.csv", index=False)
    csv(cmp_, "hedge_compare.csv", index=False)
    (OUT / "hedge_search.json").write_text(json.dumps(summary, indent=2))
    sections.append((f"Mix search: {summary['mixes_tested']:,} receive-fixed mixes of "
                     f"{'/'.join(f'{t}Y' for t in hs.SEARCH_TENORS)} (S$250m steps, up to S$12bn, up to 3 tenors); "
                     f"{summary['mixes_passing']} meet the 10% EVE target, the 20% NII limit and 12% in all 20 "
                     "cases. Ten with the lowest worst-of-20:", ok.head(10).round(2).to_markdown(index=False)))
    sections.append(("Named mixes: limits, behaviour risk (extended = core -30 to -20pp with CASA life "
                     "1.5-2.5y, or core +10/+20pp at 5y), base worst dEVE after 12 months with no new trades, "
                     "cost and collateral", cmp_.round(2).to_markdown(index=False)))

    hl = headline()
    (OUT / "headline.json").write_text(json.dumps(hl, indent=2))
    body = "\n\n".join(f"## {t}\n\n{s}" for t, s in sections)
    (OUT / "results.md").write_text(
        f"# Model output (as of {mk.AS_OF}) - generated by `make run`, do not edit\n\n"
        f"Illustrative bank; not any real institution.\n\n{body}\n")
    figures(pos, legs)
    print(json.dumps(hl, indent=2))


if __name__ == "__main__":
    main()
