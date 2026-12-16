"""Bootstrapped zero curves, to measure the error of using par quotes directly as zero rates.

The model's base curves (``market.CURVES``) take each quote as a continuously compounded zero rate. This module
builds the zero curves the quotes actually imply and reports the difference, node by node and in worst dEVE.

SGD: SORA OIS, annual fixed vs SORA compounded, single curve. Up to 1Y one payment at maturity, so
     DF(T) = 1 / (1 + S T). Beyond 1Y the par condition is S_T * sum_i DF(i) = 1 - DF(T) over annual dates.
MYR: O/N MYOR and T-bills as simple money-market yields; MGS yields treated as par yields of semi-annual
     coupon bonds, c/2 * sum_k DF(k/2) + DF(T) = 1. Benchmark MGS trade near par, so this is an approximation.
Both: whole-year accruals (no day counts or holiday calendars); log-linear discount factors between nodes.
"""
from __future__ import annotations

import math
from contextlib import contextmanager

import numpy as np
from . import market as mk

_W1M = (0.083 - 0.0028) / (0.25 - 0.0028)


def _df_interp(nodes: dict[float, float], t: float) -> float:
    """Log-linear (flat-forward) discount factor between known nodes; DF(0) = 1."""
    ts = np.array(sorted([0.0, *nodes])); lds = np.array([0.0] + [math.log(nodes[x]) for x in ts[1:]])
    return float(math.exp(np.interp(t, ts, lds)))


def _solve_node(nodes: dict[float, float], T: float, pricing_error) -> float:
    """Discount factor at T such that pricing_error(trial_nodes) == 0, intermediate dates log-linear."""
    def f(df_T):
        trial = {**nodes, T: df_T}
        return pricing_error(lambda t: _df_interp(trial, t))
    lo, hi = 1e-6, 1.5                       # f rises with DF(T) for both instruments: bisect
    for _ in range(200):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if f(mid) > 0 else (mid, hi)
        if hi - lo < 1e-15:
            break
    return (lo + hi) / 2


def _money_market(nodes: dict, t: float, rate: float) -> None:
    nodes[t] = 1.0 / (1.0 + rate * t)


def sgd_discount_nodes() -> dict[float, float]:
    nodes: dict[float, float] = {}
    _money_market(nodes, mk.TENORS[0], mk.SORA_ON)
    q3m = mk.SORA_OIS[0.25]
    _money_market(nodes, mk.TENORS[1], mk.SORA_ON + _W1M * (q3m - mk.SORA_ON))
    for T, S in sorted(mk.SORA_OIS.items()):
        if T <= 1:
            _money_market(nodes, T, S)
            continue
        dates = np.arange(1, int(round(T)) + 1, dtype=float)
        nodes[T] = _solve_node(nodes, T, lambda df: S * sum(df(t) for t in dates) - (1 - df(T)))
    return nodes


MYR_MONEY = {mk.TENORS[0]: 0.0275, 0.25: 0.0296, 0.5: 0.0301}       # MYOR, MY T-bills 3M / 6M
MYR_MGS = {1: 0.0305, 2: 0.0324, 3: 0.0335, 5: 0.0356, 7: 0.0375, 10: 0.0382, 15: 0.0408, 20: 0.0420, 30: 0.0431}


def myr_discount_nodes() -> dict[float, float]:
    nodes: dict[float, float] = {}
    for t, r in MYR_MONEY.items():
        _money_market(nodes, t, r)
    _money_market(nodes, mk.TENORS[1], MYR_MONEY[mk.TENORS[0]] + _W1M * (MYR_MONEY[0.25] - MYR_MONEY[mk.TENORS[0]]))
    for T, c in sorted(MYR_MGS.items()):
        dates = np.arange(1, int(round(2 * T)) + 1) / 2
        nodes[T] = _solve_node(nodes, T, lambda df: c / 2 * sum(df(t) for t in dates) + df(T) - 1)
    return nodes


def zero_curve(ccy: str) -> np.ndarray:
    """Continuously compounded zero rates at ``market.TENORS`` implied by the quotes."""
    nodes = sgd_discount_nodes() if ccy == "SGD" else myr_discount_nodes()
    return np.array([-math.log(_df_interp(nodes, t)) / t for t in mk.TENORS])


def node_differences_bp() -> dict[str, np.ndarray]:
    """Bootstrapped minus model zero rate at each tenor node, in bp."""
    return {c: 1e4 * (zero_curve(c) - mk.CURVES[c]) for c in ("SGD", "MYR")}


@contextmanager
def bootstrapped_curves():
    """Temporarily replace the model's base curves with the bootstrapped ones."""
    saved = {c: v.copy() for c, v in mk.CURVES.items()}
    try:
        for c in ("SGD", "MYR"):
            mk.CURVES[c] = zero_curve(c)
        yield
    finally:
        mk.CURVES.update(saved)

@contextmanager
def annual_market_conventions():
    """Annual SGD fixed coupons and full log-linear discount curves for both books."""
    saved = mk.SGD_COUPON_FREQ
    try:
        mk.SGD_COUPON_FREQ = 1
        with bootstrapped_curves():
            from .curves import FULL_NODES
            token = FULL_NODES.set({"SGD": sgd_discount_nodes(), "MYR": myr_discount_nodes()})
            try:
                yield
            finally:
                FULL_NODES.reset(token)
    finally:
        mk.SGD_COUPON_FREQ = saved
