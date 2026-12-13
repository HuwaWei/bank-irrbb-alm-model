"""Regression guard: the numbers quoted in report/alco_memo.md and README.md."""
import pytest

from irrbb.run import headline

EXPECTED = {
    "worst_eve_scenario": "parallel_down",
    "worst_eve_pct_t1": 14.4,
    "post_worst_eve_pct_t1": 5.6,
    "nii_m200_pct": -30.6,
    "nii_p200_pct": 23.3,
    "post_nii_m200_pct": -22.6,
    "hedge_carry_12m_sgd_m": 27.9,
    "base_nii_sgd_m": 1383.8,
    "worst_eve_sgd_m": 748.5,
    "post_nii_p200_pct": 15.4,
    "sgd_pv01_before": 4.05,
    "sgd_pv01_after": 1.55,
    "myr_pv01": -0.76,
    "hedge_pv01_slotted_sgd_m": 2.5,
    "hedge_pv01_exact_sgd_m": 2.77,
    "hedge_mtm_p50bp_exact_sgd_m": -136.7,
    "hedge_carry_12m_fwd_sgd_m": 11.5,
    "option_a_notional_sgd_m": 3000.0,
    "option_c_notional_sgd_m": 8250.0,
    "hedged_adverse_core_m20_life3_pct_t1": 10.1,
    "hedged_adverse_option_c_pct_t1": 13.1,
    "hedged_grid_max_pct_t1": 14.0,
    "hedged_grid_cells_above_limit": 1,
    "unhedged_grid_min_pct_t1": 4.8,
    "unhedged_grid_max_pct_t1": 18.2,
    "nii_p200_sgd_m": 321.8,
    "nii_p200_sgd_beta050_sgd_m": 212.7,
    "house_view_dnii_sgd_m": 40.2,
    "worst_eve_pct_t1_zero_floor": 14.4,
    "nii_reg_parallel_up_pct": 21.1,
    "nii_reg_parallel_down_pct": -26.1,
    "option_c_grid_cells_above_limit": 5,
    "post_worst_eve_scenario": "parallel_down",
    "sgd_duration_assets_y": 1.14,
    "sgd_duration_liabilities_y": 2.04,
    "sgd_duration_gap_y": -0.82,
    "myr_duration_assets_y": 1.63,
    "myr_duration_liabilities_y": 1.27,
    "myr_duration_gap_y": 0.45,
    "hedge_carry_12m_sora_float_sgd_m": 27.9,
    "sgd_3m_node_pct": 1.84,
}

_HL = None


def _headline():
    global _HL
    if _HL is None:
        _HL = headline()
    return _HL


@pytest.mark.parametrize("key", EXPECTED)
def test_headline(key):
    assert _headline()[key] == EXPECTED[key]


def test_myr_curve_is_the_fmip_government_curve():
    """Changed 9 Dec 2026: MYR nodes are MYOR, MY T-bills and the BNM FMIP MGS YTM matrix (end of day,
    3 Nov 2026), the same government-curve treatment as SGD. 1M is interpolated between O/N and 3M."""
    import numpy as np
    from irrbb import market as mk
    expected = {0.25: 2.98, 0.5: 3.03, 1: 3.10, 2: 3.30, 3: 3.41, 5: 3.67, 7: 3.87, 10: 3.89, 15: 4.16, 20: 4.26, 30: 4.35}
    for t, y in expected.items():
        i = int(np.argmin(np.abs(mk.TENORS - t)))
        assert mk.CURVES["MYR"][i] * 100 == pytest.approx(y, abs=1e-9)
    assert mk.CURVES["MYR"][0] * 100 == pytest.approx(2.75)              # MYOR
    w = (0.083 - 0.0028) / (0.25 - 0.0028)                               # 1M: linear between O/N and 3M
    assert mk.CURVES["MYR"][1] * 100 == pytest.approx(2.75 + w * (2.98 - 2.75), abs=1e-3)


def test_sora_float_carry_hand_computed():
    """S$2bn each at the 10 Dec 2026 SORA OIS quotes, float at 1M compounded SORA (1.5596%).
    2000 x [(1.93183 + 2.0275 + 2.1125)% - 3 x 1.5596%] = 2000 x 1.39303% = S$27.86m."""
    from irrbb import market as mk
    k = [mk.SORA_OIS[t] for t in (3, 5, 7)]
    assert k == [0.0193183, 0.020275, 0.021125]
    carry = sum(2000 * (r - mk.SORA_1M_COMPOUNDED) for r in k)
    assert carry == pytest.approx(27.9, abs=0.05)
    assert _headline()["hedge_carry_12m_sora_float_sgd_m"] == pytest.approx(round(carry, 1))
