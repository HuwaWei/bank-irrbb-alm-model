"""Hedge-mix search, outside-grid stress, roll-down and the bootstrapped-curve check."""
import math

import numpy as np
import pytest

from irrbb import bootstrap as bt
from irrbb import engine as e
from irrbb import hedge_search as hs
from irrbb import market as mk
from irrbb.run import COMPARE_MIXES, book, hedge_search_results


def test_sgd_bootstrap_reprices_every_ois_quote():
    nodes = bt.sgd_discount_nodes()
    for T, S in mk.SORA_OIS.items():
        if T <= 1:
            assert bt._df_interp(nodes, T) == pytest.approx(1 / (1 + S * T), abs=1e-14)
        else:
            dates = np.arange(1, int(round(T)) + 1)
            fixed = S * sum(bt._df_interp(nodes, t) for t in dates)
            assert fixed == pytest.approx(1 - bt._df_interp(nodes, T), abs=1e-12)


def test_myr_bootstrap_prices_each_mgs_at_par():
    nodes = bt.myr_discount_nodes()
    for T, c in bt.MYR_MGS.items():
        dates = np.arange(1, int(round(2 * T)) + 1) / 2
        price = c / 2 * sum(bt._df_interp(nodes, t) for t in dates) + bt._df_interp(nodes, T)
        assert price == pytest.approx(1.0, abs=1e-12)


def test_bootstrap_error_is_small_and_curves_are_restored():
    d = bt.node_differences_bp()
    assert abs(d["SGD"]).max() < 2.5 and abs(d["MYR"][mk.TENORS <= 10]).max() < 2.5
    assert abs(d["MYR"]).max() == pytest.approx(10.6, abs=0.05)      # 30Y MGS, steep long end
    before = mk.CURVES["SGD"].copy()
    with bt.bootstrapped_curves():
        assert not np.allclose(mk.CURVES["SGD"], before)
    assert np.array_equal(mk.CURVES["SGD"], before)


def test_linear_shortcut_matches_full_engine():
    p = hs.Pricer(book())
    for mix in (((2, 500.0), (3, 7000.0)), ((3, 2000.0), (5, 2000.0), (7, 2000.0))):
        fast, full = hs.check_linear(p, mix)
        assert fast == pytest.approx(full, abs=1e-9)


@pytest.fixture(scope="module")
def results():
    return hedge_search_results(book())


def test_no_mix_passes_with_real_headroom(results):
    s, ok, _ = results
    assert s["mixes_tested"] == 363128 and s["mixes_passing"] == 664
    assert s["passing_worst_of_20_min_pct_t1"] == pytest.approx(11.81, abs=0.005)
    assert s["passing_worst_of_20_max_pct_t1"] == pytest.approx(12.0, abs=0.005)
    assert s["passing_wam_max_y"] < 3 and s["passing_extended_min_pct_t1"] > 15
    assert s["best_passing_mix"] == "6.75bn 2Y + 0.75bn 10Y"
    assert s["lowest_worst_of_20_ignoring_nii_pct_t1"] == pytest.approx(11.67, abs=0.005)
    assert math.isclose(*s["linear_shortcut_check"], abs_tol=1e-9)


def test_unwinding_the_7y_tranche_clears_the_corner_case(results):
    s = results[0]
    assert s["corner_ladder_pct_t1"] == pytest.approx(14.27, abs=0.005)
    assert s["corner_without_7y_pct_t1"] == pytest.approx(10.36, abs=0.005)


def test_named_mix_comparison(results):
    c = results[2].set_index("Hedge")
    lad, short = c.loc["S$6bn 3/5/7Y ladder (recommended)"], c.loc["S$0.5bn 2Y + S$7bn 3Y"]
    assert lad["Base worst dEVE after 12M % T1"] == pytest.approx(7.10, abs=0.005)
    assert short["Base worst dEVE after 12M % T1"] == pytest.approx(10.09, abs=0.005)
    assert lad["Worst extended case % T1"] == pytest.approx(18.45, abs=0.005)
    assert short["Worst extended case % T1"] == pytest.approx(16.06, abs=0.005)
    assert lad["Hedge MTM +50bp (S$m)"] == pytest.approx(-140.15, abs=0.01)
    assert short["Hedge MTM +50bp (S$m)"] == pytest.approx(-106.29, abs=0.01)
    assert set(c.index) == set(COMPARE_MIXES)


def test_aged_swaps_drop_matured_legs():
    legs = hs.aged_legs(((2, 1000.0), (3, 1000.0)), 2.0)
    assert len(legs) == 2 and legs[0].profile == [(1.0, 1.0)]


def test_aged_column_matches_full_engine():
    """The search's 12-month figure equals the full engine on the aged swaps (ladder and the short mix)."""
    p = hs.Pricer(book())
    for mix in (((3, 2000.0), (5, 2000.0), (7, 2000.0)), ((2, 500.0), (3, 7000.0))):
        tens = tuple(t for t, _ in mix)
        units = np.array([[n / p.unit for _, n in mix]])
        fast = p.evaluate(tens, units)["Base worst dEVE after 12M % T1"].iloc[0]
        full = e.worst_eve(book() + hs.aged_legs(mix, 1.0))[1]
        assert fast == pytest.approx(full, abs=1e-9)


def test_ranking_trade_off(results):
    """Criteria 1 and 2 leave many mixes, so the ranking decides; the figures the README quotes."""
    s = results[0]
    assert s["mixes_meeting_criteria_1_2"] == 294648
    assert s["passing_still_within_target_after_12m"] == 1
    assert s["passing_still_within_target_after_12m_mixes"] == ["1.25bn 2Y + 6bn 3Y + 0.25bn 7Y"]
    assert s["ladder_after_12m_pct_t1"] == pytest.approx(7.10, abs=0.005)
    b = s["best_worst_of_20_at_ladder_nii"]
    assert b["mix"] == "5bn 2Y + 0.25bn 4Y + 1bn 10Y"
    assert b["worst_of_20_pct_t1"] == pytest.approx(11.76, abs=0.005)
    assert b["after_12m_pct_t1"] == pytest.approx(9.84, abs=0.005)
    assert s["best_worst_of_20_at_ladder_nii_and_12m_headroom"]["worst_of_20_pct_t1"] == pytest.approx(14.04, abs=0.005)


def test_annual_coupon_check_overlaps_the_main_convention(results):
    """Most mixes pass under both conventions; the two that last a year here just miss that target there."""
    a = results[0]["annual_coupons_full_bootstrap"]
    assert (a["mixes_passing"], a["mixes_passing_under_both_conventions"]) == (668, 580)
    assert a["passing_still_within_target_after_12m_mixes"] == ["0.25bn 2Y + 7.25bn 3Y", "0.75bn 2Y + 6.5bn 3Y + 0.25bn 5Y"]
    assert all(10.0 < x < 10.02 for x in a["those_mixes_after_12m_main_convention_pct_t1"])
