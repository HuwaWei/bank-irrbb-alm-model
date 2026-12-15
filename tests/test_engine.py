import numpy as np
import pytest

from irrbb import balance_sheet as bs
from irrbb import behavioural as bh
from irrbb import engine as e
from irrbb import hedge as hd
from irrbb import market as mk
from irrbb.balance_sheet import Position

BOOK = bs.SGD_BOOK + bs.MYR_BOOK


def test_profiles_sum_to_one():
    for p in BOOK:
        if p.kind in ("fixed", "floating"):
            assert sum(w for _, w in p.profile) == pytest.approx(1.0)
        if p.kind == "nmd":
            assert sum(w for _, w in bh.nmd_profile(p)) == pytest.approx(1.0)


def test_gap_table_balances():
    for c in ("SGD", "MYR"):
        g = e.gap_table(BOOK, c)
        assert g.loc["Cumulative gap"].iloc[-1] == pytest.approx(0.0, abs=1e-6)


def test_nmd_caps_enforced():
    p = bs.SGD_BOOK[9].with_(core_pct=0.95)
    with pytest.raises(ValueError):
        bh.nmd_profile(p)
    flexed = bh.scale_nmds(BOOK, core_pct_delta=0.5, core_life=10)
    for q in flexed:
        if q.kind == "nmd":
            bh.check_caps(q)  # clipped to caps, so no exception


def test_single_fixed_asset_eve_matches_closed_form():
    # 100 zero-coupon asset repricing at 5Y mid-bucket (4.5y) -> dEVE = 100(e^{-(r+s)t}-e^{-rt})
    p = Position("zc", "SGD", "A", 100, 0.0, "fixed", [(4.5, 1.0)])
    r = float(np.interp(4.5, mk.TENORS, mk.CURVES["SGD"]))
    expected = 100 * (np.exp(-(r + 0.0175) * 4.5) - np.exp(-r * 4.5))
    got = e.eve([p], "SGD", "parallel_up") - e.eve([p], "SGD")
    assert got == pytest.approx(expected, rel=1e-9)


def test_nii_floating_asset_and_floor():
    a = Position("frn", "SGD", "A", 1000, 0.03, "floating", [(0.25, 1.0)])
    assert e.delta_nii([a], 100) == pytest.approx(1000 * 0.01 * 0.75)
    dep = Position("casa", "SGD", "L", 1000, 0.001, "nmd", beta=0.5, core_pct=0.5, core_life=2,
                   nmd_category="retail_tx")
    # -200bp x 0.5 beta = -100bp, but client rate floored at 0 -> only -10bp passes through
    assert e.delta_nii([dep], -200) == pytest.approx(1000 * 0.001 * (1 - bh.ADMIN_RATE_LAG))


def test_losses_only_aggregation():
    t = e.delta_eve_table(BOOK)
    for _, r in t.iterrows():
        assert r["Aggregate (losses only)"] == pytest.approx(min(0, r["SGD"]) + min(0, r["MYR"]))


def test_receive_fixed_swap_reduces_sgd_pv01_and_is_par():
    legs = hd.swap_legs("SGD", 1000, 5, "receive")
    # Near par: the fixed rate is the 10 Dec 2026 OIS quote and the engine discounts on the same SORA OIS
    # quotes (used as zeros), so the legs net to about S$0.2m per S$1bn. The residual is the float leg paying
    # 1M compounded SORA rather than the forward rate, and quotes used as zeros without a bootstrap.
    assert abs(e.pv_exact(legs, "SGD")) < 0.5
    assert e.pv01(BOOK + legs, "SGD") < e.pv01(BOOK, "SGD")


def test_hedge_sizing_meets_target():
    n = hd.size_hedge(BOOK, "SGD", 5, "receive")
    assert e.worst_eve(BOOK + hd.swap_legs("SGD", n, 5, "receive"))[1] <= mk.EVE_HEDGE_TARGET_PCT_T1
    assert e.worst_eve(BOOK + hd.swap_legs("SGD", n - 250, 5, "receive"))[1] > mk.EVE_HEDGE_TARGET_PCT_T1


def test_market_rate_floor_is_mas_minus_100bp_not_zero():
    # A floating swap leg at 1.84%: -200bp passes through in full (post-shock -0.16% > -1%).
    leg = Position("IRS float", "SGD", "L", 1000, 0.0184, "floating", [(0.125, 1.0)],
                   off_bs=True, market_rate=True)
    assert e.delta_nii([leg], -200) == pytest.approx(-1000 * -0.02 * 0.875)
    # At 0.50% the MAS -100bp post-shock floor binds: only -150bp passes through.
    low = leg.with_(rate=0.005)
    assert e.delta_nii([low], -200) == pytest.approx(-1000 * -0.015 * 0.875)


def test_swap_legs_flagged_as_market_rate():
    assert all(p.market_rate for p in hd.swap_legs("SGD", 1000, 5, "receive"))


# --- Hand-computed checks (literal numbers, independent of the model's curve code) ---
# SGD zero rates at the two bucket midpoints used, by linear interpolation of the 10 Dec 2026 SORA OIS curve:
#   1.25y: 1.83167% + 0.25 x (1.885% - 1.83167%) = 1.845003%     4.5y: 1.93183% + 0.75 x (2.0275% - 1.93183%) = 2.003583%
# Discount factors e^{-rt}:  e^{-0.01845003 x 1.25} = 0.977201     e^{-0.02003583 x 4.5} = 0.913784
# After +175bp parallel:     e^{-0.03595003 x 1.25} = 0.956057     e^{-0.03753583 x 4.5} = 0.844584
TWO_FLOWS = Position("two zero-coupon flows", "SGD", "A", 100, 0.0, "fixed", [(1.25, 0.5), (4.5, 0.5)])


def test_eve_hand_computed():
    # PV  = 50 x 0.977201 + 50 x 0.913784 = 94.5493
    # dEVE = 50 x (0.956057 - 0.977201) + 50 x (0.844584 - 0.913784) = -4.5172
    assert e.eve([TWO_FLOWS], "SGD") == pytest.approx(94.5493, abs=1e-4)
    assert e.eve([TWO_FLOWS], "SGD", "parallel_up") - e.eve([TWO_FLOWS], "SGD") == pytest.approx(-4.5172, abs=1e-4)


def test_duration_convexity_hand_computed():
    # D = (1.25 x 48.8601 + 4.5 x 45.6892) / 94.5493 = 2.8205 years
    # C = (1.25^2 x 48.8601 + 4.5^2 x 45.6892) / 94.5493 = 10.5929 years^2
    pv, d, c = e.pv_duration_convexity([TWO_FLOWS], "SGD", "A")
    assert pv == pytest.approx(94.5493, abs=1e-4)
    assert d == pytest.approx(2.8205, abs=1e-4)
    assert c == pytest.approx(10.5929, abs=1e-4)
    # A single zero-coupon flow at t has D = t and C = t^2 exactly.
    zc = Position("zc", "SGD", "A", 100, 0.0, "fixed", [(4.5, 1.0)])
    assert e.pv_duration_convexity([zc], "SGD", "A")[1:] == pytest.approx((4.5, 20.25))


def test_dollar_duration_reproduces_pv01_and_parallel_shock():
    dt = e.duration_table(BOOK)
    for c in ("SGD", "MYR"):
        dd, dc = dt.loc[c, "Dollar duration (SGD m)"], dt.loc[c, "Dollar convexity (SGD m)"]
        assert -dd * 1e-4 == pytest.approx(e.pv01(BOOK, c), rel=1e-3)
        dr = mk.SHOCKS[c]["parallel"] / 1e4
        full = e.delta_eve_table(BOOK).loc["parallel_up", c]
        assert -dd * dr + 0.5 * dc * dr ** 2 == pytest.approx(full, rel=0.02)  # second-order expansion; third-order term is ~1%


def test_sora_ois_interpolation_and_hedge_legs():
    """SGD swaps price off the 10 Dec 2026 OIS quotes: quoted tenors exact, 8Y linear between 7Y and 10Y."""
    from irrbb import market as mk
    from irrbb.curves import sora_ois_rate
    from irrbb.hedge import swap_legs
    assert sora_ois_rate(5) == pytest.approx(0.020275)
    assert sora_ois_rate(8) == pytest.approx(0.021125 + (0.022075 - 0.021125) / 3)
    fixed, flt = swap_legs("SGD", 1000, 5, "receive")
    assert fixed.rate == pytest.approx(0.020275) and flt.rate == pytest.approx(mk.SORA_OIS[1])
    assert flt.profile == [(1 / 365, 1.0)]          # compounded in arrears: reprices from the next fixing


def test_hedge_sizing_edge_cases():
    """A book already inside the target needs no hedge; the search never goes above its cap."""
    assert hd.size_hedge(BOOK, "SGD", 5, "receive", target_pct=100.0) == 0.0
    assert hd.size_programme(BOOK, eve_target=100.0, nii_limit=100.0) == 0.0
    n = hd.size_hedge(BOOK, "SGD", 5, "receive", step=750.0, max_notional=1000.0)
    assert n != n or n <= 1000.0                    # nan (not reachable) or within the cap
