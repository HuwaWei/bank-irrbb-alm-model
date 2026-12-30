# Bank IRRBB and ALM Hedging Model

Interest rate risk in the banking book (IRRBB) and asset and liability management (ALM) for an illustrative Singapore bank.

[![tests](https://github.com/HuwaWei/bank-irrbb-alm-model/actions/workflows/tests.yml/badge.svg)](https://github.com/HuwaWei/bank-irrbb-alm-model/actions/workflows/tests.yml)

[ALCO memo](report/alco_memo.md) · [Hedge comparison](outputs/hedge_compare.csv) · [Mix search](outputs/hedge_search.json) · [Deposit scenarios](outputs/behavioural_eve_grid_hedged.csv) · [Abbreviations](#abbreviations)

**Decision.** How should an illustrative Singapore bank with a Malaysian subsidiary manage the risk of falling rates? I tested the six MAS Notice 637 rate shocks for economic value of equity (EVE), ±200 bp shocks for 12-month net interest income (NII), and 20 deposit behaviour scenarios. All balances and limits are hypothetical.

**Recommendation.** S$6bn of receive-fixed SORA swaps, split equally across three, five and seven years, cuts the worst-case EVE loss across the six shocks from 14.4% to 5.3% of Tier 1 capital under base deposit assumptions. I compared it with 363,128 swap mixes. Repricing on a bootstrapped curve, where zero rates are derived from the swap quotes, changes the result by at most 0.02 percentage points. A 200 bp cut in both currencies still reduces NII by 21.9%, leaving a S$26.0m excess over the 20% limit, so the proposal needs a temporary exception and monthly monitoring. The [ALCO memo](report/alco_memo.pdf) sets out the NII and deposit-behaviour trade-offs. Market inputs are dated 10–11 December 2026.

## Results at a glance

| Metric | Unhedged | After S$6bn ladder | Limit |
|---|---|---|---|
| Worst ΔEVE, % Tier 1 (S$5.2bn) | 14.4 (parallel down) | 5.3 (parallel down) | 12.0 (ALCO), 15.0 (MAS outlier test) |
| ΔNII −200bp / +200bp, % of base NII (S$1,375m unhedged, S$1,386m hedged) | −30.8 / +23.3 | **−21.9** / +14.5 | 20.0 |
| ΔNII if only SGD rates fall 200bp, % | −24.1 | −15.3 | 20.0 |
| ΔNII, MAS parallel shocks (SGD ∓175, MYR ∓200bp), % | −26.2 / +21.2 | −18.5 / +13.5 | — |
| *Outside the regulatory set:* SGD rates down, MYR rates up, ΔEVE % Tier 1 | 16.9 | 7.8 | 12.0 (for reference) |
| SGD PV01 (EVE change per +1bp), S$m | +4.04 | +1.45 | — |
| MYR PV01, S$m | −0.76 | −0.76 | — |

![ΔEVE by MAS/BCBS scenario, before and after the S$6bn receive-fixed ladder](report/figures/eve_before_after.png)

The parallel-up and steepener bars do not move because those losses are all in the MYR book. The SGD book gains in both, before and after the swaps, and the rule counts losses only.

- **ALCO memo:** [PDF](report/alco_memo.pdf) · [Markdown source](report/alco_memo.md)
- **All output tables:** [`outputs/results.md`](outputs/results.md) (CSV files and `headline.json` in [`outputs/`](outputs/))

> **Disclaimer.** An illustrative exercise for information only. It is not investment, risk-management or regulatory advice, and the bank, its balance sheet and its limits are hypothetical. Figures are as of the dates shown.

## Key results

1. **EVE limit breached.** Worst-case ΔEVE is **−S$747m, 14.4% of Tier 1**, under the *parallel down* shock of MAS Notice 637. That breaches the 12% ALCO limit and sits just below MAS's 15% outlier test.
2. **Cause.** About S$22bn of core SGD deposits (CASA and savings) is modelled with an average life of about 4.0 years (4.5 years for transactional CASA), against assets that mostly reprice within 3 months. The bank loses value when SGD rates *fall*.
3. **NII has the same exposure, and it is asymmetric.** NII falls 30.8% under −200bp and rises 23.3% under +200bp. Retail CASA pays 0.10%, so its rate can fall by only 10bp before it hits the zero floor, while floating loan yields fall in full.
4. **Recommendation:** S$6bn of receive-fixed SORA OIS laddered across 3Y, 5Y and 7Y. Worst-case ΔEVE falls to **5.3%** and NII under −200bp improves to −21.9%. Priced at SORA OIS quotes on 10 Dec 2026, the swaps receive 1.93% / 2.03% / 2.11% fixed and pay SORA, expected at the 1Y OIS rate (1.83%): carry of about +S$11.5m over 12 months (S$28m only if SORA stayed at its 1M compounded print, 1.56%). This is a risk-reduction trade. The hedged book stays within the 12% EVE limit in 19 of the 20 CASA behaviour cases tested; it breaches at 14.3% in the shortest-life corner (2-year life, core −20pp). At S$4.2bn an equal ladder passes all 20 EVE cases but misses the NII limit. Shorter mixes meet both limits with at most 0.19pp of EVE headroom ([How the hedge was chosen](#how-the-hedge-was-chosen)).
5. **Main risks:** a further 50bp rise in SGD rates (roughly −S$140m mark-to-market on the swaps; the swaps lose about S$2.84m per +1bp on exact dates, S$2.59m on the regulatory bucket basis), CASA behaviour assumptions, and a −200bp NII excess (21.9% vs 20%, S$26.0m) left to pricing actions: the S$7.5bn ladder, the smallest standard ladder that meets the NII limit in the base case, breaches the EVE limit if CASA is less sticky, and tilting origination to fixed packages would close it only by lowering base NII and breaching the EVE limit in 2 of 20 behaviour cases.

| Duration (years, rate-sensitive cash flows) | Assets | Liabilities | Duration gap |
|---|---|---|---|
| SGD book | 1.14 | 2.04 | −0.82 |
| MYR book | 1.63 | 1.27 | +0.46 |

The negative SGD duration gap is the liability-long position behind the parallel-down loss; the MYR book is asset-long and loses when rates rise.

![Behavioural repricing gap, SGD and MYR books in S$ equivalent](report/figures/repricing_gap.png)

## Singapore and Malaysia: when the two curves part

The six regulatory shocks move SGD and MYR rates the same way. In practice they can part: MAS sets a path for the exchange rate, while Bank Negara Malaysia (BNM) sets a policy rate. The SGD book loses when rates fall and the MYR book loses when they rise, so SGD down with MYR up is worse than either regulatory parallel shock.

| ΔEVE, % of Tier 1, losses only | Unhedged | After S$6bn ladder |
|---|---|---|
| Regulatory worst case: both parallel down | −14.4 | −5.3 |
| SGD parallel down, MYR parallel up | −16.9 | −7.8 |
| Worst pair of the 36: SGD parallel down, MYR steepener | −17.8 | −8.7 |

- **The hedge still holds.** Under base deposit assumptions every pair stays inside the 12% limit. Taking the worst of the 36 pairs in each of the 20 deposit scenarios, two breach it (14.4% and 12.2%, both with SGD rates up and a 2-year CASA life), against one under the regulatory pairing.
- **The NII breach needs MYR rates to fall too.** A 200bp cut in both currencies costs 21.9% of hedged NII. If only SGD rates fall 200bp, the loss is 15.3%, inside the 20% limit. It passes 20% once MYR rates fall by about 150bp as well.
- **Exchange rate.** The subsidiary's equity is RM5bn, about S$1.56bn. A 10% fall in the ringgit takes about S$156m, or 3% of Tier 1, through the translation reserve. The worst EVE loss is all in SGD, so it does not change; measured against the lower Tier 1 it is 5.4% instead of 5.3%. The swaps do not hedge this.

This stress is supplementary. Annex 10B applies one scenario to every currency at a time, so the regulatory 14.4% and 5.3% are unaffected. Code: [`cross_border.py`](src/irrbb/cross_border.py). Tables: [`cross_border_eve.csv`](outputs/cross_border_eve.csv), [`cross_border_nii.csv`](outputs/cross_border_nii.csv), [`cross_border_fx.csv`](outputs/cross_border_fx.csv).

## How the hedge was chosen

Criteria 1 and 2 are pass/fail. Criteria 3 to 5 rank the hedges that pass, and they pull in different directions, so the ranking is a stated trade-off rather than a strict order.

1. **Base-case EVE within the 10% hedge target.** EVE is the regulatory measure, with the 12% ALCO limit and MAS's 15% outlier test above the target.
2. **Still within 10% after 12 months with no new trades**, curve and balance sheet unchanged, so the hedge does not need topping up within the year.
3. **Robustness to deposit behaviour.** Lowest worst EVE across the 20-case grid, then across harsher cases outside it (core −30 to −20pp with a CASA life of 1.5–2.5 years, or core +10/+20pp at 5 years, clipped to the caps).
4. **NII under −200bp within 20%.** It is a 12-month earnings limit, so a temporary, monitored exception is acceptable.
5. **Cost:** carry, and collateral on a 50bp adverse move.

| Hedge (receive fixed, S$m) | Base EVE % T1 | After 12M | Worst of 20 | Worst outside grid | NII −200bp | Carry 12M | MTM +50bp |
|---|---|---|---|---|---|---|---|
| **S$6bn 3/5/7Y ladder (recommended)** | **5.3** | **7.1** | 14.3 | 18.4 | −21.9% | +11.5 | −140 |
| S$7.5bn 3/5/7Y ladder (option C) | 3.4 | 5.3 | 16.4 | 20.5 | −19.7% | +14.4 | −175 |
| S$0.5bn 2Y + S$7bn 3Y | 8.1 | 10.1 | 11.9 | 16.1 | −19.8% | +7.3 | −106 |
| S$4bn 2Y + S$2bn 3Y + S$1.5bn 5Y | 8.0 | 10.2 | 11.9 | 16.1 | −19.8% | +7.1 | −103 |
| S$6.75bn 2Y + S$0.75bn 10Y (best in search) | 8.0 | 10.3 | 11.8 | 16.0 | −19.8% | +6.4 | −99 |
| S$4bn 3/5Y (7Y tranche unwound) | 9.6 | 10.8 | 13.4 | 14.5 | −24.9% | +5.9 | −76 |

Source: [`outputs/hedge_compare.csv`](outputs/hedge_compare.csv). The worst case outside the grid is core −30pp with a 1.5-year CASA life for every hedge. There, every hedge in the table except the unwound ladder exceeds the 15% outlier test, so in that state the answer is a smaller hedge, not a different mix. The receive-fixed position itself loses when deposits run off fast and rates rise.

Criteria 1 and 2 leave 294,648 of the 363,128 mixes, so the ranking decides, and it is a trade-off between staying power and robustness to deposit behaviour:

- **Mixes built on 2Y swaps are more robust today but wear off within the year.** At the ladder's NII cost, S$5bn 2Y + S$0.25bn 4Y + S$1bn 10Y keeps all 20 behaviour cases within the 12% limit (worst 11.8% against the ladder's 14.3%), but after 12 months it sits at 9.8% of Tier 1, 0.2pp inside the 10% target, and S$5bn of its S$6.25bn matures within two years.
- **The ladder keeps 2.9pp of headroom after a year** (7.1%) and carries more than the short mixes in the table (S$11.5m against S$6.4–7.3m). Among mixes that keep that headroom at no greater NII cost, none lowers the worst behaviour case by more than 0.23pp (best 14.0%).
- **664 mixes pass every limit today, but none with more than 0.19pp of headroom in the behaviour grid.** The best is S$6.75bn 2Y + S$0.75bn 10Y (worst case 11.81%), and all of them have an average maturity under three years. Only one (S$1.25bn 2Y + S$6bn 3Y + S$0.25bn 7Y) is still within the 10% target after a year, at 10.0%, and it has 0.01pp of headroom in the grid.

The search covered 363,128 receive-fixed mixes: 2, 3, 4, 5, 7 and 10 years, up to three tenors, S$250m steps, up to S$12bn.

The S$6bn ladder is the recommendation because it keeps far more room over the year than the short mixes and breaches the 12% limit in only one behaviour case. The S$7.5bn ladder has more room after a year (5.3% of Tier 1) and more carry (S$14.4m), but it breaches in four. The S$6bn ladder's cost is a worst behaviour case of 14.3%, above the 12% limit, which the quarterly CASA trigger below is there to catch. The 10% target is ALCO's own buffer, not a limit, so if ALCO treats the NII limit as binding, the S$0.5bn 2Y + S$7bn 3Y mix is the fallback, with a plan to re-hedge within the year. Figures: [`outputs/hedge_search.json`](outputs/hedge_search.json). **Trigger:** if the quarterly re-estimate puts the transactional CASA life below 3 years or the core share down by more than 10pp, ALCO should reconsider the 7Y tranche. Without it the 2-year corner falls from 14.3% to 10.4%, but the grid's worst case is still 13.4% (5-year life, core +5pp), above the 12% limit, and the NII loss rises to 24.9%. The search uses the linearity of ΔEVE and ΔNII in swap notional; [`hedge_search.py`](src/irrbb/hedge_search.py) checks the shortcut against the full engine.

## Methodology

**Balance sheet.** An SGD book of S$53.5bn and a Malaysian subsidiary of RM58bn, translated at SGD/MYR 3.214. The positions are fixed- and floating-rate loans, SORA- and SBR-linked mortgages, hire purchase, CASA and savings, fixed deposits, interbank, and an SGS or MGS/GII HQLA portfolio. Balances, client rates and repricing profiles are in `src/irrbb/balance_sheet.py`, all marked as assumptions.

**Repricing gap.** Each position's principal is placed in the bucket where it reprices: fixed-rate at maturity, floating-rate at the next reset, and NMDs by behavioural profile. The period gap in bucket $k$ is $G_k=\sum A_k-\sum L_k$, and the cumulative gap is $\sum_{j\le k}G_j$.

**NII sensitivity.** 12-month horizon, constant balance sheet, instantaneous parallel shock $\Delta r$. A slice of balance $N$ that reprices at time $`t\lt 1`$ contributes

```math
\Delta \mathrm{NII}=\sum_i s_i\,N_i\,\max\!\big(\beta_i\,\Delta r,\;-r_i\big)\,(1-t_i),
```

where $s_i=\pm1$ for assets and liabilities and $\beta_i$ is the pass-through. The term $-r_i$ floors client rates at zero. MAS Annex 10A ¶5.38(b)(i) permits this for rates the bank itself administers, such as deposit rates, if the Board has approved the floor (assumed here). It does not cover SORA-linked loans, but on client loans the floor never binds: the lowest loan rate is 2.45% and the largest shock is 200bp. Market-rate instruments (interbank, HQLA, bonds, swap legs) take only the MAS −100bp post-shock floor, so $-r_i$ becomes $`-1\%-r_i`$ (¶5.38(c)). NMD rates move with a one-month administered lag. MAS's regulatory ΔNII (¶5.37) uses the Annex 10C parallel shocks and is reported alongside the internal ±200bp measure.

**EVE sensitivity** follows the standardised framework of [MAS Notice 637](https://www.mas.gov.sg/regulation/notices/notice-637) (Annex 10B SA(IR) and Annex 10C, as amended 9 Oct 2025), which implements BCBS SRP31, for shocks, 19-bucket slotting, NMD caps, the −100bp post-shock floor and aggregation. BNM's IRRBB exposure draft is used as a cross-check. The model does not apply the prescribed prepayment (CPR) and term-deposit redemption (TDRR) scalars or the automatic-option (AIRO) add-on. Notional repricing cash flows $CF_{c}(k)$ are netted in 19 time buckets and discounted at bucket midpoints $t_k$ on a risk-free curve:

```math
\mathrm{EVE}_{i,c}=\sum_{k=1}^{19} CF_{c}(k)\,e^{-R_{i,c}(t_k)\,t_k},\qquad \Delta\mathrm{EVE}_{i,c}=\mathrm{EVE}_{i,c}-\mathrm{EVE}_{0,c}.
```

The shocked curve is $R_{i,c}(t)=R_{0,c}(t)+\Delta R_{i,c}(t)$, with the six scenarios defined as

```math
\begin{aligned}
\Delta R_{\text{parallel}}(t) &= \pm\bar R_{\text{parallel},c}\\
\Delta R_{\text{short}}(t) &= \pm\bar R_{\text{short},c}\,e^{-t/4}\\
\Delta R_{\text{long}}(t) &= \bar R_{\text{long},c}\,\big(1-e^{-t/4}\big)\\
\Delta R_{\text{steepener}}(t) &= -0.65\,|\Delta R_{\text{short}}(t)| + 0.9\,|\Delta R_{\text{long}}(t)|\\
\Delta R_{\text{flattener}}(t) &= +0.8\,|\Delta R_{\text{short}}(t)| - 0.6\,|\Delta R_{\text{long}}(t)|
\end{aligned}
```

| Shock sizes, bp | Parallel | Short | Long | Source |
|---|---|---|---|---|
| SGD | 175 | 250 | 225 | MAS Notice 637 Annex 10C Table 10C-1 (effective 31 Dec 2025; BCBS d578 recalibration); cross-checked to BNM ED Table 8 |
| MYR | 200 | 175 | 225 | Not in Table 10C-1; Annex 10C ¶4 requires bank-derived shocks. BNM ED (30 Sep 2025) App. 5 Table 6 values used, back-solved and reproduced to ±1bp in `tests/test_shocks.py` |

After the shock, all rates are floored at −100bp (Annex 10C ¶8; non-binding at current levels). Currency results are aggregated with gains set to zero (MAS Annex 10B ¶6.3; the same rule is in BNM ED §21.2):

```math
\text{EVE risk}=\max_{i\in\{1..6\}}\;\Big|\sum_{c:\,\Delta\mathrm{EVE}_{i,c}\lt 0}\Delta\mathrm{EVE}_{i,c}\Big|,
```

and reported as a percentage of Tier 1. MAS treats a bank as an outlier above 15% of Tier 1 (Annex 10A ¶5.33).

**Duration and convexity.** Computed on the same bucketed cash flows, separately for rate-sensitive assets and liabilities. Rates are continuously compounded, so Macaulay and modified duration coincide:

```math
D=\frac{1}{PV}\sum_{k} t_k\,CF(k)\,e^{-R(t_k)\,t_k},\qquad C=\frac{1}{PV}\sum_{k} t_k^{2}\,CF(k)\,e^{-R(t_k)\,t_k},\qquad D_{\text{gap}}=D_A-\frac{PV_L}{PV_A}\,D_L .
```

For a parallel shift $\Delta r$, $`\Delta\mathrm{EVE}\approx-(PV_A D_A-PV_L D_L)\,\Delta r+\tfrac12\,(PV_A C_A-PV_L C_L)\,\Delta r^{2}`$, and PV01 is the first term at $`\Delta r=1`$bp. The tests check this expansion against the full revaluation.

**Behavioural assumptions.** Each NMD category is split into a core share $\phi$ and a non-core share $1-\phi$. The non-core share reprices overnight. The core share is spread evenly over $(0,2L]$, giving an average life of $L$, and is capped at $(\phi,L)\le$ (90%, 5y) for retail transactional, (70%, 4.5y) for retail non-transactional and (50%, 4y) for wholesale. The analysis flexes $\phi$, $L$ and $\beta$ and re-runs EVE and NII (see `outputs/results.md`). In the 20-case grid the core-share shift applies to retail transactional and non-transactional deposits in both currencies, and the life applies to transactional CASA in both currencies (base 4.5 years SGD, 4.0 years MYR), clipped to the caps; wholesale deposits are not flexed. The beta sensitivity flexes SGD transactional CASA only.

**Hedge sizing.** A SORA OIS swap is modelled as a fixed leg paying the quoted SORA OIS rate for its tenor in quarterly instalments (Cbonds, 10 Dec 2026) plus a floating leg that pays daily SORA compounded in arrears. A rate change therefore reaches the floating leg from the next fixing (it reprices at one business day), and over the 12-month NII horizon its expected rate is the 1Y OIS rate (1.83%), the market's expected average SORA. Because the SGD discount curve is the same OIS curve, a new swap is close to zero value: per S$1bn on exact dates, within S$0.15m for the 2Y, 3Y, 5Y and 7Y tenors and up to S$0.65m for 4Y, 6Y and 10Y. Traded SORA OIS pay annually. Quarterly instalments leave 12-month accrued carry and NII unchanged, and on this curve (quotes used as continuously compounded zeros) they price the 3/5/7Y ladder near par. With annual coupons on a fully bootstrapped curve every new swap prices at par (within S$0.01m per S$1bn); the results under that convention are under [Assumptions](#assumptions). As a market-rate instrument the floating leg is not floored at zero in NII. The notional $N^{\ast}$ is the smallest multiple of S$250m (S$750m for the ladder) such that

```math
\max_i\ \text{EVE loss}_i(N^{\ast})\ \le\ 10\%\ \text{of Tier 1}\quad(\text{2pp headroom to the 12\% limit}).
```

Option C additionally requires the worst ΔNII under ±200bp to be at most 20%. The recommended S$6bn ladder is read from a notional scan (`outputs/hedge_notional_scan.csv`). The scan weighs the base-case limits against the adverse CASA case (core −20pp, 3-year life) and the 20-case behaviour grid.

## Assumptions and limitations

### Assumptions

- **Capital and limits:** Tier 1 of S$5.2bn; EVE limit of 12% of Tier 1; hedge target of 10%; NII limit of 20% of base NII under ±200bp.
- **Discount curves:** SGD uses the SORA OIS curve as the risk-free curve (SORA, Singapore's risk-free benchmark, is an unsecured overnight interbank rate). MYR uses the government curve (MYOR, MY T-bills, MGS). MYOR OIS do trade, and their market conventions are published on BNM's portal, but BNM's Financial Markets Committee still called the MYOR derivatives market nascent in [September 2026](https://www.bnm.gov.my/-/fmc-mtg-210926), and I found no free public source of MYOR OIS rates. Using MGS ignores the MGS–OIS spread. The bank's own T-bill and SGS holdings keep their assumed yields (1.87% / 1.85%).
- **Floors:** MAS −100bp post-shock floor on all market rates (EVE and NII); client rates floored at zero in NII, which binds only on deposits.
- **Cash flows include contractual coupons, discounted at risk-free rates** (permitted by MAS Annex 10A ¶5.34(c)(i) and BNM ED §19.7(a)). The direction of the resulting bias in ΔEVE is not established.
- **Conventions:** market quotes are used directly as continuously compounded zero rates. Bootstrapping them ([`bootstrap.py`](src/irrbb/bootstrap.py)) moves SGD zero rates by at most 2.3bp and MYR by at most 2.3bp out to 10 years (10.6bp at 30 years), and moves worst EVE by at most 0.02pp, from 14.37% to 14.39% unhedged and from 5.26% to 5.27% hedged. Fixed positions pay annual coupons; swap fixed legs pay quarterly; NII uses simple annual rates over a 12-month horizon. As a check, pricing the swaps with annual coupons on the full bootstrap leaves the ladder at 5.24% of Tier 1 today, 7.08% after 12 months and 14.29% in the worst behaviour case, so the recommendation holds. The mixes that only just pass change: 668 pass, 580 of them also among the 664 that pass under the main convention. Two stay within the target after a year. Both are among the 664, but under the main convention they miss that 12-month target by less than 0.02pp ([`outputs/hedge_search.json`](outputs/hedge_search.json)).
- **No commercial-margin stripping, prepayment (CPR) model, early FD redemption or option (AIRO) add-on.** These are disclosed gaps, not modelled.
- **Rate pass-through:** MYR floating mortgages reprice within 1 month of an OPR move (SBR); FD pass-through is 0.85 on rollover.
- **Recommended notional:** S$6bn sits between the EVE-only minimum (S$3bn) and the first standard ladder size meeting both base-case limits (S$7.5bn). None of the equal 3/5/7Y ladders tested from S$3bn to S$12bn in S$750m increments passes all 20 EVE cases. Finer sizing matters. At S$4.2bn worst EVE loss is 11.79% but NII loss is 24.53%. At S$7.35bn NII loss is 19.90% but three EVE cases breach. S$7.5bn is the first size on the S$750m ladder grid that meets the NII limit. Mixes of other tenors are compared in [How the hedge was chosen](#how-the-hedge-was-chosen).

### Limitations

- **Single-date snapshot.** Market inputs are dated 10 December 2026 except SGD/MYR, dated 11 December.
- **Curves use quotes as zero rates.** The bootstrapped check above uses whole-year accruals, no holiday calendars, and treats MGS yields as par yields; the headline figures use the quotes directly. Corrections made during development are listed in [CHANGELOG.md](CHANGELOG.md).
- **The S$NEER slope is an estimate** (from my policy band tracker); MAS does not publish it. It is context only and does not enter the calculations.
- **The balance sheet is stylised.** The headline percentages depend on its assumed composition and mainly show how the method behaves.
- **The behavioural assumptions dominate the result.** Worst-case EVE ranges from 4.8% to 18.2% of Tier 1 across plausible CASA settings, and the core shares are assumptions, not estimates from observed deposit volumes over the past 10 years as BCBS SRP31.109 expects.
- **Slotting to bucket midpoints moves cash flows** (a 5Y bullet is discounted at 4.5Y). This understates the 5Y swap's ΔEVE by about 9% compared with exact discounting (`engine.pv_exact`).
- **The MAS −100bp post-shock floor does not bind** at current rate levels; even a 0% floor would leave the worst case at 14.4% of Tier 1 (`outputs/headline.json`).
- **NII uses a static balance sheet and an instantaneous parallel shock.** There are no ramped or forward-curve scenarios, no margin compression from competition, and the hedge's floating leg is held at the 1Y OIS rate (1.83%) for the 12 months. If SORA fixings stayed at the 1M compounded print (1.56%) carry would be about S$28m.
- **MYR shocks are a proxy.** MAS requires a bank to derive shocks for currencies outside Table 10C-1 (Annex 10C ¶4). The BNM exposure-draft calibration is used instead of a bank-derived series, and the BNM rules themselves may change.
- **Market capacity is not modelled.** All over-the-counter SGD interest rate derivatives together traded US$18.5bn a day in April 2025 ([BIS Triennial Survey](https://www.bis.org/statistics/rpfx25_ir.pdf)). That covers every product and tenor, so it does not show how much 7Y SORA OIS a dealer would absorb.
- **Translation of the subsidiary is measured, not hedged** ([above](#singapore-and-malaysia-when-the-two-curves-part)).
- **No credit-spread risk in the banking book (CSRBB), basis risk model or optionality valuation.**

### Market data and sources

| Item | Value used | Source | As of |
|---|---|---|---|
| Fed funds target | 4.00–4.25% | [FOMC statement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm), +25bp, 12–0 | 9 Dec 2026 |
| MAS policy band | rate of appreciation unchanged | [MAS Monetary Policy Statement](https://www.mas.gov.sg/news/monetary-policy-statements/2026/mas-monetary-policy-statement-14oct26) | 14 Oct 2026 |
| S$NEER slope | ~1.25% p.a. (estimate) | My [policy band tracker](https://github.com/HuwaWei/sgd-neer-policy-tracker); MAS does not publish the slope | 14 Oct 2026 |
| BNM OPR | 2.75% (held 5 Nov 2026; next MPC ends 21 January 2027) | [BNM Monetary Policy Statement, 5 Nov 2026](https://www.bnm.gov.my/-/monetary-policy-statement-05112026) | 5 Nov 2026 |
| SORA, O/N (SGD O/N node) | 1.76% | [MAS daily SORA](https://eservices.mas.gov.sg/Statistics/dir/DomesticInterestRates.aspx), value date 10 Dec, published 11 Dec, read via Numbers.sg | 10 Dec 2026 |
| SGD SORA OIS, 3M–30Y (SGD curve nodes and swap fixed rates) | 3M 1.781%, 6M 1.800%, 1Y 1.832%, 2Y 1.885%, 3Y 1.932%, 4Y 1.989%, 5Y 2.028%, 6Y 2.076%, 7Y 2.113%, 10Y 2.208%, 12Y 2.243%, 15Y 2.263%, 20Y 2.223%, 30Y 2.219% | [Cbonds, OIS SGD (annual money vs SORA)](https://cbonds.com/indexes/217861/), rates at the London close | 10 Dec 2026 |
| SORA, 1M compounded (carry sensitivity only) | 1.5596% | MAS compounded SORA for SORA value date 10 Dec, published 11 Dec ([MAS domestic interest rates](https://eservices.mas.gov.sg/Statistics/dir/DomesticInterestRates.aspx)), read via Numbers.sg | 10 Dec 2026 |
| SGS 2Y / 5Y / 10Y (context only) | 2.04% / 2.04% / 2.20% | [MAS SGS benchmark closing yields](https://eservices.mas.gov.sg/statistics/fdanet/SgsBenchmarkIssuePrices.aspx), via Numbers.sg | 10 Dec 2026 |
| MYOR (MYR O/N node) | 2.75% | [BNM Open Data, MYOR](https://data.bnm.gov.my/data-catalogue/myor_daily), reference date 10 Dec | 10 Dec 2026 |
| MY T-bills (MYR 3M / 6M nodes) | 2.96% / 3.01% | Malaysian Treasury bills, up to 3 months and 3 to 6 months ([BNM Open Data, short-term bill yields](https://data.bnm.gov.my/data-catalogue/short_term_bill_yields_daily)) | 10 Dec 2026 |
| MGS 1Y–30Y (MYR 1Y+ nodes) | 1Y 3.05%, 2Y 3.24%, 3Y 3.35%, 5Y 3.56%, 7Y 3.75%, 10Y 3.82%, 15Y 4.08%, 20Y 4.20%, 30Y 4.31% | YTM matrix, end of day, on BNM's Financial Markets Investor Portal (FMIP). On 31 Dec 2026 the portal's address opened BNM's home page instead. The 3Y, 7Y, 10Y, 20Y and 30Y benchmark closes for the same day on [BNM Open Data](https://data.bnm.gov.my/data-catalogue/benchmark_yields_daily) are within 1bp | 10 Dec 2026 |
| SGD/MYR | 3.214 | Twelve Data spot (3.21433) | 11 Dec 2026 |
| IRRBB rules (shocks, floor, NMD caps, aggregation) | see Method | [MAS Notice 637](https://www.mas.gov.sg/regulation/notices/notice-637) Annex 10A/10B/10C (governing); cross-checks: [BCBS d578](https://www.bis.org/bcbs/publ/d578.htm), [BNM IRRBB exposure draft](https://www.bnm.gov.my/-/ed-irrbb-25) | amended 9 Oct 2025; the 15 Dec 2026 amendment (effective 1 Jan 2027) does not change Part X or its annexes |
| Intermediate curve nodes | see `src/irrbb/market.py` | SGD 1M: linear between O/N SORA and 3M OIS; MYR 1M: linear between MYOR and the 3M bill | — |

## Abbreviations

| Term | Meaning |
|---|---|
| ALCO | Asset and liability committee, which oversees the bank's interest rate and liquidity risk |
| BCBS | Basel Committee on Banking Supervision |
| bp, pp | Basis point (0.01%); percentage point |
| CASA | Current account and savings account deposits |
| ED | Exposure draft, a proposed rule issued for comment |
| EVE, NII | Economic value of equity; net interest income |
| FD | Fixed deposit |
| HQLA | High-quality liquid assets, the bank's liquidity buffer |
| MGS, GII, SGS | Malaysian Government Securities; Government Investment Issues, the Islamic equivalent; Singapore Government Securities |
| MTM | Mark-to-market, the change in the swaps' value |
| MYOR, OPR, SBR | Malaysia Overnight Rate; Bank Negara's Overnight Policy Rate; Standardised Base Rate, the reference rate for Malaysian floating-rate mortgages |
| NMD | Non-maturity deposit, one with no fixed end date, such as CASA |
| OIS | Overnight index swap, a fixed rate exchanged for a compounded overnight rate (here SORA) |
| PV01 | Change in value for a 1bp rise in rates |
| SORA | Singapore Overnight Rate Average |

## How to run

Tested with Python 3.13; package versions are pinned in `requirements.txt`.

```bash
pip install -r requirements.txt
```

```bash
make all
```

`make all` runs the tests and writes every table to `outputs/` and the figures to `report/figures/`. Without `make`, run `PYTHONPATH=src python -m pytest -q` and `PYTHONPATH=src python -m irrbb.run`. `make pdf` rebuilds `report/alco_memo.pdf` and additionally needs `pandoc`, Chrome or Chromium, and `pip install pypdf`. `tests/test_headline.py` pins the headline numbers to the code output, `tests/test_docs.py` checks the opening figures, tables and search counts quoted in this README and the memo against the files in `outputs/`, and `tests/test_engine.py` checks EVE, duration and convexity against hand-computed values. `tests/test_invariants.py` checks identities that must always hold: a zero shock changes nothing, a new par swap is worth zero, and paying fixed is the mirror of receiving fixed.

```
src/irrbb/market.py         curves, shock sizes, capital and limits (sources and as-of dates)
src/irrbb/balance_sheet.py  stylised positions
src/irrbb/behavioural.py    NMD core/non-core slotting, caps, flex
src/irrbb/curves.py         zero curves, six shock scenarios, par swap rates
src/irrbb/engine.py         gap, NII, EVE, PV01, mark-to-market
src/irrbb/hedge.py          swap legs, sizing, before/after
src/irrbb/hedge_search.py   mix search, stresses outside the grid, 12-month ageing
src/irrbb/bootstrap.py      bootstrapped-curve check
src/irrbb/cross_border.py   SGD and MYR rates moving apart, NII by currency, translation
src/irrbb/run.py            produces outputs/, figures, headline.json
scripts/memo_pdf.py         memo PDF build (pandoc + Chrome)
tests/                      shock tables vs BNM ED, hand-computed engine checks, financial identities, headline and document checks
```

## Author

Huwa Jia Wei, NUS Economics & Statistics. Released under the [MIT License](LICENSE).
