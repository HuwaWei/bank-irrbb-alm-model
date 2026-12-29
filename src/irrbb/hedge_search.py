"""Systematic search over receive-fixed SGD OIS mixes, stresses outside the behaviour grid, and roll-down.

dEVE by currency and scenario, base NII and dNII are all linear in swap notional, so every mix is priced from
one unit swap per tenor; only the losses-only aggregation is applied after summing. ``check_linear`` confirms
the shortcut against the full engine.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from . import behavioural as bh
from . import engine as e
from . import hedge as hd
from . import market as mk

SEARCH_TENORS = (2, 3, 4, 5, 7, 10)
STEP = 250.0            # S$m
MAX_TOTAL = 12_000.0    # S$m
MAX_LEGS = 3

# The 20 deposit-behaviour cases used everywhere: retail core-share shift x retail transactional CASA life (years).
CORE_SHIFTS = (-0.20, -0.10, 0.0, 0.05)
CASA_LIVES = (2.0, 3.0, 4.0, 4.5, 5.0)
GRID = [(dc, life) for life in CASA_LIVES for dc in CORE_SHIFTS]
# Outside the grid: shorter-lived and smaller retail CASA core, and a stickier core (caps still apply).
EXTENDED = ([(dc, life) for life in (1.5, 2.0, 2.5) for dc in (-0.30, -0.25, -0.20)]
            + [(0.10, 5.0), (0.20, 5.0)])
EXTENDED = [x for x in EXTENDED if x not in GRID]      # (-20pp, 2y) is already a grid case


def flex(pos, dc: float, life: float):
    return bh.scale_nmds(bh.scale_nmds(pos, core_pct_delta=dc), core_life=life, categories=("retail_tx",))


def flexed_books(pos) -> list:
    """The book under each of the 20 cases, in GRID order."""
    return [flex(pos, dc, life) for dc, life in GRID]


def _eve_vec(positions) -> tuple[np.ndarray, np.ndarray]:
    t = e.delta_eve_table(positions)
    return t["SGD"].to_numpy(), t["MYR"].to_numpy()


def _worst(sgd: np.ndarray, myr: np.ndarray) -> np.ndarray:
    """Worst losses-only aggregate across the six scenarios, as positive % of Tier 1 (last axis = scenario)."""
    loss = np.minimum(sgd, 0) + np.minimum(myr, 0)
    return -100 * loss.min(-1) / mk.TIER1_SGD_M


def mix_legs(mix) -> list:
    return [leg for t, n in mix for leg in hd.swap_legs("SGD", float(n), t, "receive")]


class Pricer:
    """Unit-swap vectors for the base book, the grid and the extended cases."""

    def __init__(self, pos, tenors=SEARCH_TENORS, unit: float = STEP):
        self.pos, self.tenors, self.unit = pos, tenors, unit
        self.base = _eve_vec(pos)
        self.grid = [np.array(x) for x in zip(*[_eve_vec(flex(pos, dc, l)) for dc, l in GRID])]
        self.ext = [np.array(x) for x in zip(*[_eve_vec(flex(pos, dc, l)) for dc, l in EXTENDED])]
        self.nii0, self.dnii0, self.unii0 = e.base_nii(pos), e.delta_nii(pos, -200), e.delta_nii(pos, 200)
        self.u_eve, self.u_nii, self.u_dnii, self.u_unii, self.u_aged = {}, {}, {}, {}, {}
        for t in tenors:
            legs = hd.swap_legs("SGD", unit, t, "receive")
            self.u_eve[t] = _eve_vec(legs)[0]
            aged = aged_legs(((t, unit),), 1.0)
            self.u_aged[t] = _eve_vec(aged)[0] if aged else np.zeros_like(self.u_eve[t])
            self.u_nii[t], self.u_dnii[t] = e.base_nii(legs), e.delta_nii(legs, -200)
            self.u_unii[t] = e.delta_nii(legs, 200)

    def evaluate(self, tenors, units: np.ndarray) -> pd.DataFrame:
        """units: (n, k) array of unit counts per tenor."""
        units = np.atleast_2d(units)
        H = sum(units[:, [i]] * self.u_eve[t] for i, t in enumerate(tenors))      # (n, 6) SGD dEVE of hedge
        base = _worst(self.base[0] + H, self.base[1])
        Ha = sum(units[:, [i]] * self.u_aged[t] for i, t in enumerate(tenors))    # same swaps 12 months on
        aged = _worst(self.base[0] + Ha, self.base[1])
        grid = _worst(self.grid[0][None] + H[:, None, :], self.grid[1][None]).max(1)
        ext = _worst(self.ext[0][None] + H[:, None, :], self.ext[1][None]).max(1)
        b = self.nii0 + sum(units[:, i] * self.u_nii[t] for i, t in enumerate(tenors))
        d = self.dnii0 + sum(units[:, i] * self.u_dnii[t] for i, t in enumerate(tenors))
        u = self.unii0 + sum(units[:, i] * self.u_unii[t] for i, t in enumerate(tenors))
        tot = units.sum(1) * self.unit
        wam = sum(units[:, i] * t for i, t in enumerate(tenors)) * self.unit / tot
        return pd.DataFrame({
            "Mix": [" + ".join(f"{u * self.unit / 1000:g}bn {t}Y" for t, u in zip(tenors, row) if u) for row in units],
            "Total (S$m)": tot, "WAM (y)": wam, "Base worst dEVE % T1": base,
            "Worst of 20 cases % T1": grid, "Worst extended case % T1": ext,
            "dNII -200bp % NII": 100 * d / b, "dNII +200bp % NII": 100 * u / b,
            "Carry 12M (S$m)": b - self.nii0,
            "Base worst dEVE after 12M % T1": aged})


def search(pricer: Pricer, max_total: float = MAX_TOTAL, max_legs: int = MAX_LEGS) -> pd.DataFrame:
    """Every mix of up to ``max_legs`` tenors in ``STEP`` increments up to ``max_total``."""
    m = int(max_total // pricer.unit)
    out = []
    for k in range(1, max_legs + 1):
        for tens in itertools.combinations(pricer.tenors, k):
            W = np.array(np.meshgrid(*[np.arange(1, m + 1)] * k, indexing="ij")).reshape(k, -1).T
            out.append(pricer.evaluate(tens, W[W.sum(1) <= m]))
    return pd.concat(out, ignore_index=True)


def passes(df: pd.DataFrame) -> pd.Series:
    """Base EVE at or under the 10% hedge target, NII loss within 20% under both +/-200bp, and all 20 grid
    cases within the 12% limit. NII changes are signed: a loss is negative."""
    return ((df["Base worst dEVE % T1"] <= mk.EVE_HEDGE_TARGET_PCT_T1)
            & (df[["dNII -200bp % NII", "dNII +200bp % NII"]].min(axis=1) >= -mk.NII_LIMIT_PCT)
            & (df["Worst of 20 cases % T1"] <= mk.EVE_LIMIT_PCT_T1))


def meets_target(df: pd.DataFrame) -> pd.Series:
    """Criteria 1 and 2: base EVE within the 10% hedge target today and 12 months later with no new trades."""
    return ((df["Base worst dEVE % T1"] <= mk.EVE_HEDGE_TARGET_PCT_T1)
            & (df["Base worst dEVE after 12M % T1"] <= mk.EVE_HEDGE_TARGET_PCT_T1))


def aged_legs(mix, years: float) -> list:
    """The same swaps ``years`` later: fixed coupon unchanged, remaining life shortened, matured swaps gone."""
    out = []
    for t, n in mix:
        if t - years <= 1e-9:
            continue
        fixed, flt = hd.swap_legs("SGD", float(n), t, "receive")
        out += [fixed.with_(profile=[(t - years, 1.0)]), flt]
    return out


def compare(pos, mixes: dict) -> pd.DataFrame:
    """Named mixes side by side: limits, behaviour risk, durability, cost and collateral."""
    grid = flexed_books(pos)
    ext = [flex(pos, dc, l) for dc, l in EXTENDED]
    nii0 = e.base_nii(pos)
    rows = []
    for name, mix in mixes.items():
        legs = mix_legs(mix)
        h = pos + legs
        b = e.base_nii(h)
        tot = sum(n for _, n in mix)
        ext_w = [e.worst_eve(x + legs)[1] for x in ext]
        k = int(np.argmax(ext_w))
        rows.append({
            "Hedge": name, "Total (S$m)": tot,
            "Base worst dEVE % T1": e.worst_eve(h)[1],
            "Worst of 20 cases % T1": max(e.worst_eve(x + legs)[1] for x in grid),
            "Worst extended case % T1": ext_w[k],
            "Extended case": f"core {100 * EXTENDED[k][0]:+.0f}pp, life {EXTENDED[k][1]:g}y",
            "Base worst dEVE after 12M % T1": e.worst_eve(pos + aged_legs(mix, 1.0))[1],
            "dNII -200bp % NII": 100 * e.delta_nii(h, -200) / b,
            "Carry 12M (S$m)": b - nii0,
            "Hedge PV01 (S$m/bp)": e.parallel_mtm(legs, "SGD", 1.0),   # value change per +1bp
            "Hedge MTM +50bp (S$m)": e.parallel_mtm(legs, "SGD", 50.0),
            "Share maturing <= 2Y (%)": 100 * sum(n for t, n in mix if t <= 2) / tot,
        })
    return pd.DataFrame(rows)


def check_linear(pricer: Pricer, mix) -> tuple[float, float]:
    """(shortcut, full engine) base worst dEVE for one mix."""
    tens = tuple(t for t, _ in mix)
    fast = float(pricer.evaluate(tens, np.array([[n / pricer.unit for _, n in mix]]))["Base worst dEVE % T1"][0])
    return fast, e.worst_eve(pricer.pos + mix_legs(mix))[1]
