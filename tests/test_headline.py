"""Regression guard: the numbers quoted in report/alco_memo.md and README.md."""
import pytest

from irrbb.run import headline

EXPECTED = {
    "bootstrap_sgd_max_abs_diff_bp": 2.3,
    "bootstrap_myr_max_abs_diff_bp": 10.6,
    "worst_eve_pct_t1_bootstrapped": 14.39,
    "post_worst_eve_pct_t1_bootstrapped": 5.27,
    "worst_eve_scenario": "parallel_down",
    "worst_eve_pct_t1": 14.4,
    "post_worst_eve_pct_t1": 5.3,
    "nii_m200_pct": -30.8,
    "nii_p200_pct": 23.3,
    "post_nii_m200_pct": -21.9,
    "hedge_carry_12m_sgd_m": 11.5,
    "base_nii_sgd_m": 1374.6,
    "worst_eve_sgd_m": 747.4,
    "post_nii_p200_pct": 14.5,
    "sgd_pv01_before": 4.04,
    "sgd_pv01_after": 1.45,
    "myr_pv01": -0.76,
    "hedge_pv01_slotted_sgd_m": -2.59,
    "hedge_pv01_exact_sgd_m": -2.84,
    "hedge_mtm_p50bp_exact_sgd_m": -140.2,
    "hedge_carry_12m_fwd_sgd_m": 11.5,
    "option_a_notional_sgd_m": 3000.0,
    "option_c_notional_sgd_m": 7500.0,
    "hedged_adverse_core_m20_life3_pct_t1": 10.5,
    "hedged_adverse_option_c_pct_t1": 12.5,
    "hedged_grid_max_pct_t1": 14.3,
    "hedged_grid_cells_above_limit": 1,
    "unhedged_grid_min_pct_t1": 4.8,
    "unhedged_grid_max_pct_t1": 18.2,
    "nii_p200_sgd_m": 320.9,
    "nii_p200_sgd_beta050_sgd_m": 211.8,
    "house_view_dnii_sgd_m": 40.1,
    "worst_eve_pct_t1_zero_floor": 14.4,
    "nii_reg_parallel_up_pct": 21.2,
    "nii_reg_parallel_down_pct": -26.2,
    "option_c_grid_cells_above_limit": 4,
    "post_worst_eve_scenario": "parallel_down",
    "sgd_duration_assets_y": 1.14,
    "sgd_duration_liabilities_y": 2.04,
    "sgd_duration_gap_y": -0.82,
    "myr_duration_assets_y": 1.63,
    "myr_duration_liabilities_y": 1.27,
    "myr_duration_gap_y": 0.46,
    "hedge_carry_12m_sora_float_sgd_m": 27.9,
    "sgd_3m_node_pct": 1.781,
    "post_nii_reg_parallel_up_pct": 13.5,
    "post_nii_reg_parallel_down_pct": -18.5,
    "divergence_sgd_down_myr_up_pct_t1": 16.9,
    "post_divergence_sgd_down_myr_up_pct_t1": 7.8,
    "divergence_worst_pair": "SGD parallel_down, MYR steepener",
    "divergence_worst_pair_pct_t1": 17.8,
    "post_divergence_worst_pair": "SGD parallel_down, MYR steepener",
    "post_divergence_worst_pair_pct_t1": 8.7,
    "post_divergence_grid_cells_above_limit": 2,
    "nii_m200_sgd_only_pct": -24.1,
    "post_nii_m200_sgd_only_pct": -15.3,
    "myr_subsidiary_equity_sgd_m": 1556,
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
    """MYR nodes are MYOR, MY T-bills and the BNM FMIP MGS YTM matrix (end of day, 10 Dec 2026).
    1M is interpolated between O/N and 3M."""
    import numpy as np
    from irrbb import market as mk
    expected = {0.25: 2.96, 0.5: 3.01, 1: 3.05, 2: 3.24, 3: 3.35, 5: 3.56, 7: 3.75, 10: 3.82, 15: 4.08, 20: 4.20, 30: 4.31}
    for t, y in expected.items():
        i = int(np.argmin(np.abs(mk.TENORS - t)))
        assert mk.CURVES["MYR"][i] * 100 == pytest.approx(y, abs=1e-9)
    assert mk.CURVES["MYR"][0] * 100 == pytest.approx(2.75)              # MYOR
    w = (0.083 - 0.0028) / (0.25 - 0.0028)                               # 1M: linear between O/N and 3M
    assert mk.CURVES["MYR"][1] * 100 == pytest.approx(2.75 + w * (2.96 - 2.75), abs=1e-3)


def test_sgd_curve_is_the_sora_ois_curve_on_the_hedge_date():
    """Changed 15 Dec 2026: SGD discounting uses the 10 Dec 2026 SORA OIS quotes, the same date as the swaps."""
    from irrbb import market as mk
    assert mk.AS_OF == mk.HEDGE_PRICED_AS_OF == "2026-12-10"
    for i, t in enumerate(mk.TENORS):
        if t in mk.SORA_OIS:
            assert mk.CURVES["SGD"][i] == pytest.approx(mk.SORA_OIS[t])
    assert mk.CURVES["SGD"][0] == pytest.approx(0.0176)                  # O/N SORA, 10 Dec


def test_forward_carry_hand_computed():
    """Changed 16 Dec 2026. S$2bn each at the 10 Dec 2026 SORA OIS quotes, float leg at the 1Y OIS rate
    (the market's expected average SORA over the 12-month horizon):
    2000 x [(1.93183 + 2.0275 + 2.1125)% - 3 x 1.83167%] = 2000 x 0.57682% = S$11.54m."""
    from irrbb import market as mk
    k = [mk.SORA_OIS[t] for t in (3, 5, 7)]
    assert k == [0.0193183, 0.020275, 0.021125]
    carry = sum(2000 * (r - mk.SORA_OIS[1]) for r in k)
    assert carry == pytest.approx(11.54, abs=0.01)
    assert _headline()["hedge_carry_12m_sgd_m"] == pytest.approx(round(carry, 1))


def test_carry_if_sora_stays_at_the_1m_compounded_print():
    """Sensitivity: if SORA fixings stayed at the 1M compounded print (1.5596%) the carry would be S$27.9m."""
    from irrbb import market as mk
    carry = sum(2000 * (mk.SORA_OIS[t] - mk.SORA_1M_COMPOUNDED) for t in (3, 5, 7))
    assert _headline()["hedge_carry_12m_sora_float_sgd_m"] == pytest.approx(round(carry, 1))


def test_nii_excess_and_package_tilt():
    """Added 16 Dec 2026. The NII excess left by the S$6bn ladder, and why tilting origination to fixed
    packages is not the remedy: it lowers base NII and breaks the EVE limit in 2 of 20 behaviour cases."""
    h = _headline()
    assert h["post_nii_m200_excess_sgd_m"] == 26.0
    for k in ("package_tilt_at_client_rate", "package_tilt_at_ftp"):
        t = h[k]
        assert 1850 <= t["shift_sgd_m"] <= 1950
        assert t["base_nii_change_sgd_m"] < 0
        assert t["grid_cells_above_limit"] == 2
    assert h["package_tilt_at_client_rate"]["grid_max_pct_t1"] == 15.2
    assert h["package_tilt_at_ftp"]["grid_max_pct_t1"] == 15.1
    assert h["package_tilt_at_client_rate"]["base_nii_change_sgd_m"] == -7.8
    assert h["package_tilt_at_ftp"]["base_nii_change_sgd_m"] == -5.6


def test_maturity_mix_check():
    # the notional scan covers equal 3/5/7Y ladders only; a shorter mix passes every grid case, at a cost
    from irrbb.run import book, mix_check
    m = mix_check(book()).set_index("Hedge")
    rec, alt = m.loc["S$6bn equal 3/5/7Y (recommended)"], m.loc["S$0.5bn 2Y + S$7bn 3Y"]
    assert rec["Cases > 12%"] == 1 and rec["dNII -200bp % NII"] == pytest.approx(-21.88, abs=0.01)
    assert alt["Cases > 12%"] == 0 and alt["Worst of 20 cases dEVE % T1"] == pytest.approx(11.94, abs=0.01)
    assert alt["dNII -200bp % NII"] == pytest.approx(-19.78, abs=0.01)
    assert alt["Base worst dEVE % T1"] == pytest.approx(8.14, abs=0.01)
    assert alt["Carry 12M (S$m)"] == pytest.approx(7.28, abs=0.01) and rec["Carry 12M (S$m)"] == pytest.approx(11.54, abs=0.01)


def test_new_swap_value_near_zero():
    from irrbb import engine as e, hedge as hd
    for t in (3, 5, 7):
        assert abs(e.pv_exact(hd.swap_legs("SGD", 1000, t, "receive"), "SGD")) < 0.2
    assert e.pv_exact(hd.swap_legs("SGD", 1000, 5, "receive"), "SGD") == pytest.approx(-0.053, abs=0.001)


def test_sizing_increment_changes_feasibility():
    from irrbb.run import book, mix_check, notional_scan
    p = book()
    coarse = notional_scan(p)
    assert (coarse["Grid cells > 12%"] > 0).all()
    assert coarse.loc[coarse["dNII -200bp % NII"] >= -20, "Notional (S$m)"].min() == 7500
    m = mix_check(p).set_index("Hedge")
    small = m.loc["S$4.2bn equal 3/5/7Y (finer sizing)"]
    large = m.loc["S$7.35bn equal 3/5/7Y (finer sizing)"]
    assert small["Cases > 12%"] == 0
    assert small["Worst of 20 cases dEVE % T1"] == pytest.approx(11.79, abs=.005)
    assert small["dNII -200bp % NII"] == pytest.approx(-24.53, abs=.005)
    assert large["Cases > 12%"] == 3
    assert large["dNII -200bp % NII"] == pytest.approx(-19.90, abs=.005)


def test_readme_and_memo_quote_the_model():
    """The headline and cross-border figures appear in both documents as the model produces them."""
    from irrbb.run import ROOT
    h = _headline()
    readme, memo = (ROOT.joinpath(p).read_text(encoding="utf-8") for p in ("README.md", "report/alco_memo.md"))
    quoted = [f"{h[k]:.1f}%" for k in ("worst_eve_pct_t1", "post_worst_eve_pct_t1")]
    quoted += [f"{-h[k]:.1f}%" for k in ("post_nii_m200_pct", "post_nii_m200_sgd_only_pct")]
    for text in (readme, memo):
        assert all(q in text for q in quoted)
        assert "S$1.56bn" in text and "S$156m" in text and round(h["myr_subsidiary_equity_sgd_m"], -1) == 1560
    for k in ("divergence_sgd_down_myr_up", "divergence_worst_pair"):
        before, after = h[f"{k}_pct_t1"], h[f"post_{k}_pct_t1"]
        assert f"| −{before} | −{after} |" in readme and f"{before}%" in memo and f"{after}%" in memo
    assert f"{h['post_nii_reg_parallel_down_pct']}".replace("-", "−") + f" / +{h['post_nii_reg_parallel_up_pct']}" in readme
