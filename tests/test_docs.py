"""The tables and search counts quoted in the README and the memo match the files in outputs/."""
import json
import re

import pandas as pd
import pytest

from irrbb.run import ROOT

OUT = ROOT / "outputs"
README = (ROOT / "README.md").read_text(encoding="utf-8")
MEMO = (ROOT / "report" / "alco_memo.md").read_text(encoding="utf-8")


def rows(text: str, header: str) -> list[list[str]]:
    """Cells of the Markdown table whose header row starts with `header`."""
    lines = text.split("\n")
    i = next(k for k, line in enumerate(lines) if line.startswith(header))
    out = []
    for line in lines[i + 2:]:
        if not line.startswith("|"):
            break
        out.append([c.strip().replace("**", "") for c in line.strip("|").split("|")])
    return out


def nums(cell: str) -> list[float]:
    """Every number in a cell, with a typographic minus sign read as a minus."""
    return [float(x.replace(",", "")) for x in re.findall(r"[-+]?\d[\d,]*\.?\d*", cell.replace("\u2212", "-"))]


def close(quoted: str, value: float, decimals: int) -> bool:
    return nums(quoted)[0] == pytest.approx(value, abs=0.5 * 10 ** -decimals + 1e-9)


def test_readme_hedge_table():
    table = rows(README, "| Hedge (receive fixed")
    out = pd.read_csv(OUT / "hedge_compare.csv")
    cols = [("Base worst dEVE % T1", 1), ("Base worst dEVE after 12M % T1", 1), ("Worst of 20 cases % T1", 1),
            ("Worst extended case % T1", 1), ("dNII -200bp % NII", 1), ("Carry 12M (S$m)", 1), ("Hedge MTM +50bp (S$m)", 0)]
    assert len(table) == len(out)
    for cells, (_, r) in zip(table, out.iterrows()):
        for cell, (c, d) in zip(cells[1:], cols, strict=True):
            assert close(cell, r[c], d), (cells[0], c, cell, r[c])


def test_memo_options_table():
    table = rows(MEMO, "| Option | Notional")
    out = pd.read_csv(OUT / "hedge_options.csv", index_col=0).drop("Unhedged")
    assert len(table) == len(out)
    for (_, notional, eve, nii, carry, pv01), (_, r) in zip(table, out.iterrows()):
        assert nums(notional)[0] * 1000 == r["Notional (S$m)"]
        assert close(eve, r["Worst dEVE % T1"], 1) and close(carry, r["Carry 12M (S$m)"], 1)
        assert nums(nii) == [round(float(r["dNII -200bp % NII"]), 1), round(float(r["dNII +200bp % NII"]), 1)]
        assert close(pv01, r["SGD PV01 (S$m/bp)"], 1)


def test_memo_scenario_table():
    table = rows(MEMO, "| Scenario | Parallel up")
    out = pd.read_csv(OUT / "hedge_before_after_eve.csv", index_col=0)
    for cells, col in zip(table, ("Before % T1", "After % T1"), strict=True):
        assert [nums(c)[0] for c in cells[1:]] == [pytest.approx(round(float(x), 1)) for x in out[col]]


def test_readme_duration_and_divergence_tables():
    dur = pd.read_csv(OUT / "duration.csv", index_col=0)
    for cells, c in zip(rows(README, "| Duration (years"), ("SGD", "MYR"), strict=True):
        for cell, col in zip(cells[1:], ("Duration assets (y)", "Duration liabilities (y)", "Duration gap (y)"), strict=True):
            assert close(cell, dur.loc[c, col], 2)
    pairs = pd.read_csv(OUT / "cross_border_eve.csv", index_col=0)
    keep = [0, 1, 3]                          # the README leaves out the SGD-up, MYR-down pair (no loss)
    for cells, (_, r) in zip(rows(README, "| \u0394EVE, % of Tier 1, losses only"), pairs.iloc[keep].iterrows(), strict=True):
        assert close(cells[1], r["Unhedged % T1"], 1) and close(cells[2], r["Hedged % T1"], 1)


def test_readme_opening():
    """The opening paragraphs quote the headline results."""
    h = json.loads((OUT / "headline.json").read_text())
    n = json.loads((OUT / "hedge_search.json").read_text())["mixes_tested"]
    top = README.split("## Results at a glance")[0]
    assert f"S${h['hedge_notional_sgd_m'] / 1000:.0f}bn of receive-fixed SORA swaps" in top
    assert f"from {h['worst_eve_pct_t1']}% to {h['post_worst_eve_pct_t1']}% of Tier 1 capital" in top
    assert f"{n:,} swap mixes" in top
    moves = [abs(h[f"{k}_bootstrapped"] - h[f"{k}_unrounded"]) for k in ("worst_eve_pct_t1", "post_worst_eve_pct_t1")]
    assert round(max(moves), 2) <= 0.02 and "at most 0.02 percentage points" in top


def test_search_counts():
    s = json.loads((OUT / "hedge_search.json").read_text())
    annual = s["annual_coupons_full_bootstrap"]
    for n in (s["mixes_tested"], s["mixes_meeting_criteria_1_2"], s["mixes_passing"]):
        assert f"{n:,}" in README and f"{n:,}" in MEMO
    assert f"{annual['mixes_passing']} pass, {annual['mixes_passing_under_both_conventions']} of them" in README


def test_only_the_larger_ladder_has_more_carry_and_more_room():
    """The README and memo compare the recommended ladder with option C; the comparison must hold in the outputs."""
    c = pd.read_csv(OUT / "hedge_compare.csv").set_index("Hedge")
    lad, opt_c = c.iloc[0], c.iloc[1]
    assert opt_c["Carry 12M (S$m)"] > lad["Carry 12M (S$m)"] > c.iloc[2:]["Carry 12M (S$m)"].max()
    room = "Base worst dEVE after 12M % T1"
    assert opt_c[room] < lad[room] < c.iloc[2:][room].min()
