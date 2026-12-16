# Interest Rate Risk in the Banking Book: A Stylised Singapore Bank

[![tests](https://github.com/HuwaWei/bank-irrbb-alm-model/actions/workflows/tests.yml/badge.svg)](https://github.com/HuwaWei/bank-irrbb-alm-model/actions/workflows/tests.yml)

[ALCO memo (PDF)](report/alco_memo.pdf) · [Hedge comparison](outputs/hedge_mix_check.csv) · [Deposit scenarios](outputs/behavioural_eve_grid_hedged.csv)

**Decision.** How should a Singapore bank with a Malaysian subsidiary manage the risk of falling rates? I tested six interest rate shocks for economic value of equity (EVE) and separate parallel shocks for 12-month net interest income (NII). All balances and limits are illustrative.

**Recommendation.** Under base deposit assumptions, S$6bn of receive-fixed SORA swaps split equally across three, five and seven years reduces the largest EVE loss from 14.4% to 5.3% of Tier 1 capital. A 200 bp cut still reduces NII by 21.8%, leaving a S$25.1m excess over the 20% limit. The proposal requires a temporary exception and monthly monitoring.

**What could change the decision?** The ladder exceeds the 12% EVE limit in one of 20 deposit scenarios. If both limits must hold across the tested cases, the shorter S$0.5bn two-year and S$7bn three-year mix merits review. Its worst EVE loss is 11.94%, leaving just 0.06 percentage points of headroom. The shorter mix also concentrates refinancing risk. Market inputs are dated 10–11 December 2026.

> **Disclaimer.** An illustrative exercise for information only. It is not investment, risk-management or regulatory advice, and the bank, its balance sheet and its limits are hypothetical. Figures are as of the dates shown.

## Methodology

**Balance sheet.** An SGD book of S$53.5bn and a Malaysian subsidiary of RM58bn, translated at SGD/MYR 3.214. The positions are fixed- and floating-rate loans, SORA- and SBR-linked mortgages, hire purchase, CASA and savings, fixed deposits, interbank, and an SGS or MGS/GII HQLA portfolio. Balances, client rates and repricing profiles are in `src/irrbb/balance_sheet.py`, all marked as assumptions.

**Repricing gap.** Each position's principal is placed in the bucket where it reprices: fixed-rate at maturity, floating-rate at the next reset, and NMDs by behavioural profile. The period gap in bucket $k$ is $G_k=\sum A_k-\sum L_k$, and the cumulative gap is $\sum_{j\le k}G_j$.

**NII sensitivity.** 12-month horizon, constant balance sheet, instantaneous parallel shock $\Delta r$. A slice of balance $N$ that reprices at time $`t\lt 1`$ contributes

```math
\Delta \mathrm{NII}=\sum_i s_i\,N_i\,\max\!\big(\beta_i\,\Delta r,\;-r_i\big)\,(1-t_i),
```

where $s_i=\pm1$ for assets and liabilities and $\beta_i$ is the pass-through. The term $-r_i$ floors administered client rates (deposits, client loans) at zero, a Board-approved floor that MAS Annex 10A ¶5.38(b)(i) permits. Market-rate instruments (interbank, HQLA, bonds, swap legs) take only the MAS −100bp post-shock floor, so $-r_i$ becomes $`-1\%-r_i`$ (¶5.38(c)). NMD rates move with a one-month administered lag. MAS's regulatory ΔNII (¶5.37) uses the Annex 10C parallel shocks and is reported alongside the internal ±200bp measure.

**EVE sensitivity** follows the standardised framework of [MAS Notice 637](https://www.mas.gov.sg/regulation/notices/notice-637) (Annex 10B SA(IR) and Annex 10C, as amended 9 Oct 2025), which implements BCBS SRP31, for shocks, 19-bucket slotting, NMD caps, the −100bp post-shock floor and aggregation. BNM's IRRBB exposure draft is used as a cross-check. It does not apply the prescribed prepayment (CPR) and term-deposit redemption (TDRR) scalars or the automatic-option (AIRO) add-on. Notional repricing cash flows $CF_{c}(k)$ are netted in 19 time buckets and discounted at bucket midpoints $t_k$ on a risk-free curve:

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

**Behavioural assumptions.** Each NMD category is split into a core share $\phi$ and a non-core share $1-\phi$. The non-core share reprices overnight. The core share is spread evenly over $(0,2L]$, giving an average life of $L$, and is capped at $(\phi,L)\le$ (90%, 5y) for retail transactional, (70%, 4.5y) for retail non-transactional and (50%, 4y) for wholesale. The analysis flexes $\phi$, $L$ and $\beta$ and re-runs EVE and NII (see `outputs/results.md`).

**Hedge sizing.** A SORA OIS swap is modelled as a fixed leg paying quarterly coupons at the quoted SORA OIS rate for its tenor (Cbonds mid, 10 Dec 2026; the annual-money quote is used as the quarterly coupon, under 1bp apart) plus a floating leg that pays daily SORA compounded in arrears. A rate change therefore reaches the floating leg from the next fixing (it reprices at one business day), and over the 12-month NII horizon its expected rate is the 1Y OIS rate (1.83%), the market's expected average SORA. Because the SGD discount curve is the same OIS curve, a new swap is worth within S$0.2m of zero per S$1bn (5Y: −S$0.05m on exact dates). As a market-rate instrument the floating leg is not floored at zero in NII. The notional $N^{\ast}$ is the smallest multiple of S$250m (S$750m for the ladder) such that

```math
\max_i\ \text{EVE loss}_i(N^{\ast})\ \le\ 10\%\ \text{of Tier 1}\quad(\text{2pp headroom to the 12\% limit}).
```

Option C additionally requires the worst ΔNII under ±200bp to be at most 20%. The recommended S$6bn ladder is read from a notional scan (`outputs/hedge_notional_scan.csv`). The scan weighs the base-case limits against the adverse CASA case (core −20pp, 3-year life) and the 20-case behaviour grid.

## Key results

1. **EVE limit breached.** Worst-case ΔEVE is **−S$747m, 14.4% of Tier 1**, under the *parallel down* shock of MAS Notice 637. That breaches the 12% ALCO limit and sits just below MAS's 15% outlier test.
2. **Cause.** About S$22bn of core SGD deposits (CASA and savings) is modelled with an average life of about 4.0 years (4.5 years for transactional CASA), against assets that mostly reprice within 3 months. The bank loses value when SGD rates *fall*.
3. **NII has the same exposure, and it is asymmetric.** NII falls 30.7% under −200bp and rises 23.3% under +200bp. With CASA paying about 0.10%, deposit rates hit zero almost immediately in a rate cut.
4. **Recommendation:** S$6bn of receive-fixed SORA OIS laddered across 3Y, 5Y and 7Y. Worst-case ΔEVE falls to **5.3%** and NII under −200bp improves to −21.8%. Priced at SORA OIS quotes on 10 Dec 2026, the swaps receive 1.93% / 2.03% / 2.11% fixed and pay SORA, expected at the 1Y OIS rate (1.83%): carry of about +S$12m over 12 months (S$28m only if SORA stayed at its 1M compounded print, 1.56%). This is a risk-reduction trade. The hedged book stays within the 12% EVE limit in 19 of the 20 CASA behaviour cases tested; it breaches at 14.3% in the shortest-life corner (2-year life, core −20pp). At S$4.2bn an equal ladder passes all 20 EVE cases but misses the NII limit. A shorter 2Y/3Y mix meets both, with limited headroom ([mix check](outputs/hedge_mix_check.csv)).
5. **Main risks:** a further 50bp rise in SGD rates (roughly −S$140m mark-to-market on the swaps; PV01 S$2.84m per bp on exact dates, S$2.59m on the regulatory bucket basis), CASA behaviour assumptions, and a −200bp NII excess (21.8% vs 20%, S$25.1m) left to pricing actions: the S$7.5bn ladder that meets the NII limit on the standard grid breaches the EVE limit if CASA is less sticky, and tilting origination to fixed packages would close it only by lowering base NII and breaching the EVE limit in 2 of 20 behaviour cases.

| Metric | Unhedged | After S$6bn ladder | Limit |
|---|---|---|---|
| Worst ΔEVE, % Tier 1 (S$5.2bn) | 14.4 (parallel down) | 5.3 (parallel down) | 12.0 (ALCO), 15.0 (MAS outlier test) |
| ΔNII −200bp / +200bp, % of base NII (S$1,379m) | −30.7 / +23.3 | −21.8 / +14.5 | 20.0 |
| ΔNII, MAS parallel shocks (SGD ∓175, MYR ∓200bp), % | −26.2 / +21.1 | — | — |
| SGD PV01 (EVE change per +1bp), S$m | +4.04 | +1.45 | — |
| MYR PV01, S$m | −0.76 | −0.76 | — |

| Duration (years, rate-sensitive cash flows) | Assets | Liabilities | Duration gap |
|---|---|---|---|
| SGD book | 1.14 | 2.04 | −0.82 |
| MYR book | 1.63 | 1.27 | +0.46 |

The negative SGD duration gap is the liability-long position behind the parallel-down loss; the MYR book is asset-long and loses when rates rise.

![ΔEVE by MAS/BCBS scenario, before and after the S$6bn receive-fixed ladder](report/figures/eve_before_after.png)

![Behavioural repricing gap, SGD and MYR books in S$ equivalent](report/figures/repricing_gap.png)

- **ALCO memo (2 pages):** [PDF](report/alco_memo.pdf) · [Markdown source](report/alco_memo.md)
- **All output tables:** [`outputs/results.md`](outputs/results.md) (CSV files and `headline.json` in [`outputs/`](outputs/))

## Assumptions and limitations

### Assumptions

- **Capital and limits:** Tier 1 of S$5.2bn; EVE limit of 12% of Tier 1; hedge target of 10%; NII limit of 20% of base NII under ±200bp.
- **Discount curves:** SGD uses the SORA OIS curve, the secured risk-free curve MAS asks for. MYR uses the government curve (MYOR, MY T-bills, MGS), because no MYR OIS curve is quoted publicly; it ignores the MGS–OIS spread. The bank's own T-bill and SGS holdings keep their assumed yields (1.87% / 1.85%).
- **Floors:** MAS −100bp post-shock floor on all market rates (EVE and NII); administered client rates floored at zero in NII.
- **Cash flows include contractual coupons, discounted at risk-free rates** (permitted by MAS Annex 10A ¶5.34(c)(i) and BNM ED §19.7(a)). The direction of the resulting bias in ΔEVE is not established.
- **Conventions:** market quotes are used directly as continuously compounded zero rates (no bootstrapping); fixed positions pay annual coupons; swap fixed legs pay quarterly; NII uses simple annual rates over a 12-month horizon.
- **No commercial-margin stripping, prepayment (CPR) model, early FD redemption or option (AIRO) add-on.** These are disclosed gaps, not modelled.
- **Rate pass-through:** MYR floating mortgages reprice within 1 month of an OPR move (SBR); FD pass-through is 0.85 on rollover.
- **Recommended notional:** S$6bn sits between the EVE-only minimum (S$3bn) and the first standard ladder size meeting both base-case limits (S$7.5bn). None of the equal 3/5/7Y ladders tested from S$3bn to S$12bn in S$750m increments passes all 20 EVE cases. Finer sizing matters. At S$4.2bn worst EVE loss is 11.79% but NII loss is 24.45%. At S$7.35bn NII loss is 19.83% but three EVE cases breach. S$7.5bn is the first size that meets the NII limit on the original grid. A shorter mix, S$0.5bn 2Y + S$7bn 3Y, passes all 20 cases (worst 11.9%) and the NII limit (19.7%), but leaves 0.06pp of EVE headroom in its worst case, weaker base-case protection (8.1% vs 5.3%), S$7.3m of carry instead of S$11.5m and all its maturities in two years; it was picked on the same grid, so it needs wider behavioural and refinancing tests before it could replace the recommendation.

### Limitations

- **Single-date snapshot.** Market inputs are dated 10 December 2026 except SGD/MYR, dated 11 December.
- **Curves are built from quoted anchors, not bootstrapped.** OIS and MGS quotes are used directly as zero rates (an error of a few bp). Corrections made during development are listed in [CHANGELOG.md](CHANGELOG.md).
- **The S$NEER slope is an analyst estimate**; MAS does not publish it. It is context only and does not enter the calculations.
- **The balance sheet is stylised.** The headline percentages depend on its assumed composition and mainly show how the method behaves.
- **The behavioural assumptions dominate the result.** Worst-case EVE ranges from 4.8% to 18.2% of Tier 1 across plausible CASA settings, and the core shares are not estimated from 10 years of deposit history, as MAS (Annex 10B) and the BNM draft expect.
- **Slotting to bucket midpoints moves cash flows** (a 5Y bullet is discounted at 4.5Y). This understates the 5Y swap's ΔEVE by about 10% compared with exact discounting (`engine.pv_exact`).
- **The MAS −100bp post-shock floor does not bind** at current rate levels; even a 0% floor would leave the worst case at 14.4% of Tier 1 (`outputs/headline.json`).
- **NII uses a static balance sheet and an instantaneous parallel shock.** There are no ramped or forward-curve scenarios, no margin compression from competition, and the hedge's floating leg is held at the 1Y OIS rate (1.83%) for the 12 months. If SORA fixings stayed at the 1M compounded print (1.56%) carry would be about S$28m.
- **MYR shocks are a proxy.** MAS requires a bank to derive shocks for currencies outside Table 10C-1 (Annex 10C ¶4). The BNM exposure-draft calibration is used instead of a bank-derived series, and the BNM rules themselves may change.
- **No credit-spread risk in the banking book (CSRBB), basis risk model or optionality valuation.**

### Market data and sources

| Item | Value used | Source | As of |
|---|---|---|---|
| Fed funds target | 4.00–4.25% | [FOMC statement](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261209a.htm), +25bp, 12–0 | 9 Dec 2026 |
| MAS policy band | rate of appreciation unchanged | [MAS Monetary Policy Statement](https://www.mas.gov.sg/news/monetary-policy-statements/2026/mas-monetary-policy-statement-14oct26) | 14 Oct 2026 |
| S$NEER slope | ~1.25% p.a. | Analyst estimates (MAS does not publish the slope) | 14 Oct 2026 |
| BNM OPR | 2.75% (held 5 Nov 2026; next MPC 21 Jan 2027) | [BNM Monetary Policy Statement, 5 Nov 2026](https://www.bnm.gov.my/-/monetary-policy-statement-05112026) | 5 Nov 2026 |
| SORA, O/N (SGD O/N node) | 1.76% | [MAS daily SORA](https://eservices.mas.gov.sg/Statistics/dir/DomesticInterestRates.aspx), value date 10 Dec, read via Numbers.sg | 10 Dec 2026 |
| SGD SORA OIS, 3M–30Y (SGD curve nodes and swap fixed rates) | 3M 1.781%, 6M 1.800%, 1Y 1.832%, 2Y 1.885%, 3Y 1.932%, 4Y 1.989%, 5Y 2.028%, 6Y 2.076%, 7Y 2.113%, 10Y 2.208%, 12Y 2.243%, 15Y 2.263%, 20Y 2.223%, 30Y 2.219% | [Cbonds, OIS SGD (annual money vs SORA)](https://cbonds.com/indexes/217861/), mid quotes | 10 Dec 2026 |
| SORA, 1M compounded (carry sensitivity only) | 1.5596% | MAS compounded SORA, value date 10 Dec ([MAS domestic interest rates](https://eservices.mas.gov.sg/Statistics/dir/DomesticInterestRates.aspx); read from a site that republishes the MAS series, as the MAS page was not reachable) | 10 Dec 2026 |
| SGS 2Y / 5Y / 10Y (context only) | 2.04% / 2.04% / 2.20% | [MAS SGS benchmark closing yields](https://eservices.mas.gov.sg/statistics/fdanet/SgsBenchmarkIssuePrices.aspx), via Numbers.sg | 10 Dec 2026 |
| MYOR (MYR O/N node) | 2.75% | [BNM FMIP, MYOR data](https://financialmarkets.bnm.gov.my/data-download-myor), reference date 10 Dec | 10 Dec 2026 |
| MY T-bills (MYR 3M / 6M nodes) | 2.96% / 3.01% | [BNM FMIP YTM matrix](https://financialmarkets.bnm.gov.my/ytm-matrix), MTB | 10 Dec 2026 |
| MGS 1Y–30Y (MYR 1Y+ nodes) | 1Y 3.05%, 2Y 3.24%, 3Y 3.35%, 5Y 3.56%, 7Y 3.75%, 10Y 3.82%, 15Y 4.08%, 20Y 4.20%, 30Y 4.31% | [BNM FMIP YTM matrix](https://financialmarkets.bnm.gov.my/ytm-matrix), end of day | 10 Dec 2026 |
| SGD/MYR | 3.214 | Twelve Data spot (3.21433) | 11 Dec 2026 |
| IRRBB rules (shocks, floor, NMD caps, aggregation) | see Method | [MAS Notice 637](https://www.mas.gov.sg/regulation/notices/notice-637) Annex 10A/10B/10C (governing); cross-checks: [BCBS d578](https://www.bis.org/bcbs/publ/d578.htm), [BNM IRRBB exposure draft](https://www.bnm.gov.my/-/ed-irrbb-25) | amended 9 Oct 2025 |
| Intermediate curve nodes | see `src/irrbb/market.py` | SGD 1M: linear between O/N SORA and 3M OIS; MYR 1M: linear between MYOR and the 3M bill | — |

## How to run

Tested with Python 3.13; package versions are pinned in `requirements.txt`.

```bash
pip install -r requirements.txt
```

```bash
make all
```

`make all` runs the tests and writes every table to `outputs/` and the figures to `report/figures/`. Without `make`, run `PYTHONPATH=src python -m pytest -q` and `PYTHONPATH=src python -m irrbb.run`. `make pdf` rebuilds `report/alco_memo.pdf` and additionally needs `pandoc` and Node.js with Playwright (Chromium). `tests/test_headline.py` pins the numbers quoted in this README and the memo to the code output, and `tests/test_engine.py` checks EVE, duration and convexity against hand-computed values.

```
src/irrbb/market.py         curves, shock sizes, capital and limits (sources and as-of dates)
src/irrbb/balance_sheet.py  stylised positions
src/irrbb/behavioural.py    NMD core/non-core slotting, caps, flex
src/irrbb/curves.py         zero curves, six shock scenarios, par swap rates
src/irrbb/engine.py         gap, NII, EVE, PV01, mark-to-market
src/irrbb/hedge.py          swap legs, sizing, before/after
src/irrbb/run.py            produces outputs/, figures, headline.json
tests/                      shock tables vs BNM ED, hand-computed engine checks, headline regression
```

## Author

Huwa Jia Wei, NUS Economics & Statistics. Released under the [MIT License](LICENSE).
