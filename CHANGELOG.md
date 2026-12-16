# Changelog

Corrections made while building the model, newest first. The current figures are in the [README](README.md); every number there is pinned by `tests/test_headline.py`.

- 16 Dec 2026, hedge choice. Added an exhaustive search over receive-fixed mixes ([`outputs/hedge_search.json`](outputs/hedge_search.json)), stresses outside the 20-case grid, 12-month roll-down, and a named-mix comparison ([`outputs/hedge_compare.csv`](outputs/hedge_compare.csv)), with an explicit decision rule. The recommendation is unchanged. Added a bootstrapped-curve check: worst EVE moves by 0.01–0.02pp. The memo now separates the valuation date (10 Dec) from the revision date (16 Dec) and states the conditions for cash flow hedge accounting.
- 16 Dec 2026, sizing sensitivity. Added S$4.2bn and S$7.35bn equal ladders between the standard increments. The former passes all EVE cases and misses the NII limit. The latter meets the NII limit and breaches three EVE cases.
- 16 Dec 2026, wording: README answer now states the residual NII excess; "no ladder size passes all 20 cases" narrowed to equal 3/5/7Y ladders, with a shorter 2Y/3Y mix tested ([`outputs/hedge_mix_check.csv`](outputs/hedge_mix_check.csv)); new-swap value stated as within S$0.2m of zero (5Y −S$0.05m); swap_legs docstring describes the SORA in-arrears float leg.
- Until 16 Dec 2026 the SGD swap float leg repriced at the next quarterly reset and earned 1M compounded SORA (1.56%), an IBOR-style treatment that overstated carry (S$28m) and EVE relief (5.6%); Option C was S$8.25bn (now S$7.5bn). The recommendation was unchanged.
- Until 15 Dec 2026 the model used 3 Nov 2026 data (moving to 10 Dec left the recommendation and headline percentages unchanged) with the government curve for SGD, so the 10 Dec swaps were worth about S$1.3m per S$1bn at inception.
- Until 13 Dec the swap fixed rates were par rates off that curve against a 20-day SORA average (carry about S$40m).
- Until 12 Dec the float leg paid a 12-week MAS bill rate (carry about S$9m).
- Until 9 Dec the MYR curve used 3M KLIBOR, which carries a bank credit premium.
