"""Financial identities the engine must satisfy, whatever the balance sheet."""
import pytest

from irrbb import bootstrap as bt
from irrbb import cross_border as xb
from irrbb import engine as e
from irrbb import hedge as hd
from irrbb import market as mk
from irrbb import run

BOOK = run.book()
LADDER = hd.ladder_legs("SGD", run.RECOMMENDED_NOTIONAL, run.PROGRAMME_TENORS)
ZERO = {c: {"parallel": 0.0, "short": 0.0, "long": 0.0} for c in mk.SHOCKS}


@pytest.mark.parametrize("pos", [BOOK, BOOK + LADDER], ids=["unhedged", "hedged"])
def test_zero_shock_changes_nothing(pos):
    assert abs(e.delta_eve_table(pos, shocks=ZERO).to_numpy(dtype=float)).max() == 0
    assert e.delta_nii(pos, 0) == 0


@pytest.mark.parametrize("tenor", [2, 3, 4, 5, 7, 10])
def test_new_par_swap_is_worth_zero(tenor):
    """Annual coupons on the bootstrapped OIS curve, the way SORA OIS trade: value within S$0.01m per S$1bn."""
    with bt.annual_market_conventions():
        assert abs(e.pv_exact(hd.swap_legs("SGD", 1000.0, tenor, "receive"), "SGD")) < 0.01


def test_paying_fixed_is_the_mirror_of_receiving_fixed():
    rec, pay = (hd.ladder_legs("SGD", 6000.0, (3, 5, 7), direction=d) for d in ("receive", "pay"))
    assert e.pv_exact(rec, "SGD") == pytest.approx(-e.pv_exact(pay, "SGD"), abs=1e-9)
    for s in (-200, 200):
        assert e.delta_nii(rec, s) == pytest.approx(-e.delta_nii(pay, s), abs=1e-9)
    both = e.delta_eve_table(BOOK + rec + pay)
    assert abs((both - e.delta_eve_table(BOOK)).to_numpy(dtype=float)).max() < 1e-9


def test_receive_fixed_gains_when_rates_fall():
    assert e.parallel_mtm(LADDER, "SGD", -50.0) > 0 > e.parallel_mtm(LADDER, "SGD", 50.0)


def test_pair_diagonal_is_the_regulatory_measure():
    pairs, reg = xb.scenario_pairs(BOOK), e.delta_eve_table(BOOK)["% Tier 1"]
    for s in reg.index:
        assert pairs.loc[s, s] == pytest.approx(reg[s], abs=1e-12)
    assert xb.worst_pair(BOOK)[2] >= e.worst_eve(BOOK)[1]


def test_divergence_by_hand():
    """SGD parallel down plus MYR parallel up is the sum of the two currency losses over Tier 1 of S$5,200m."""
    t = e.delta_eve_table(BOOK)
    by_hand = 100 * (t.loc["parallel_down", "SGD"] + t.loc["parallel_up", "MYR"]) / 5200
    assert xb.scenario_pairs(BOOK).loc["parallel_down", "parallel_up"] == pytest.approx(by_hand, abs=1e-9)
    assert by_hand == pytest.approx(-16.91, abs=0.005)


def test_nii_split_adds_up():
    """The two single-currency shocks sum to the joint one, because NII is translated and added by currency."""
    d = xb.nii_split(BOOK, LADDER)["Hedged (S$m)"]
    assert d.iloc[1] + d.iloc[3] == pytest.approx(d.iloc[0], abs=1e-9)


def test_translation_moves_equity_not_the_headline_and_restores_spot():
    spot = mk.SGDMYR
    t = xb.translation_table(BOOK, LADDER)
    assert mk.SGDMYR == spot == 3.21433
    assert t.loc["MYR -10%", "Translation effect on equity (S$m)"] == pytest.approx(-0.1 * 5000 / 3.21433, abs=1e-6)
    assert t["Hedged worst dEVE % T1"].max() - t["Hedged worst dEVE % T1"].min() < 1e-9      # an SGD-only loss
    assert t.loc["MYR -10%", "Same, Tier 1 after the effect"] == pytest.approx(5.42, abs=0.005)
    assert t["Hedged dNII -200bp % NII"].between(-21.91, -21.85).all()


def test_nii_breach_needs_myr_rates_to_fall_about_150bp_too():
    h = BOOK + LADDER
    pct = lambda myr: 100 * e.delta_nii(h, {"SGD": -200, "MYR": myr}) / e.base_nii(h)
    assert pct(-140) > -mk.NII_LIMIT_PCT > pct(-150)
