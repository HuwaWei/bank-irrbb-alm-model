# Changelog

Corrections made while building the model, newest first. The current figures are in the [README](README.md); every number there is pinned by `tests/test_headline.py`.

- Until 16 Dec 2026 the SGD swap float leg repriced at the next quarterly reset and earned 1M compounded SORA (1.56%), an IBOR-style treatment that overstated carry (S$28m) and EVE relief (5.6%).
- Until 15 Dec 2026 the model used 3 Nov 2026 data with the government curve for SGD, so the 10 Dec swaps were worth about S$1.3m per S$1bn at inception.
- Until 13 Dec the swap fixed rates were par rates off that curve against a 20-day SORA average (carry about S$40m).
- Until 12 Dec the float leg paid a 12-week MAS bill rate (carry about S$9m).
- Until 9 Dec the MYR curve used 3M KLIBOR, which carries a bank credit premium.
