"""Market environment, curves and regulatory parameters.

Market and policy inputs cite their source and as-of date. Numbers marked [A]
are author assumptions for the illustrative bank (balances, limits, curve
shape between quoted anchors).
"""
from __future__ import annotations

import numpy as np

AS_OF = "2026-12-10"

# --- Macro / policy backdrop: value, source, as-of (documentation only) -------
# Moved from 3 Nov to 10 Dec 2026 on 15 Dec 2026, so the balance sheet, curves and swap quotes share one date.
ENVIRONMENT = {
    "Fed funds target": ("4.00-4.25%", "Federal Reserve FOMC statement (+25bp, 9 Dec 2026)", "2026-12-09"),
    "MAS policy band": ("rate of appreciation unchanged", "MAS Monetary Policy Statement", "2026-10-14"),
    "S$NEER slope": ("~1.25% p.a.", "estimate from the author's S$NEER tracker (HuwaWei/sgd-neer-policy-tracker); MAS does not publish the slope", "2026-10-14"),
    "BNM OPR": ("2.75%", "BNM Monetary Policy Committee (held 5 Nov 2026)", "2026-11-05"),
    "SORA (O/N)": ("1.76%", "MAS SORA, value date 10 Dec 2026 (published 11 Dec, checked against MAS); SGD O/N node", "2026-12-10"),
    "SGD SORA OIS 3M / 6M / 1Y / 2Y": ("1.781% / 1.800% / 1.832% / 1.885%", "Cbonds, OIS SGD (annual money vs SORA), London close", "2026-12-10"),
    "SGD SORA OIS 3Y / 5Y / 7Y": ("1.932% / 2.028% / 2.113%", "Cbonds, OIS SGD (annual money vs SORA), London close; SGD curve and swap fixed rates", "2026-12-10"),
    "SGD SORA OIS 10Y / 15Y / 20Y / 30Y": ("2.208% / 2.263% / 2.223% / 2.219%", "Cbonds, OIS SGD (annual money vs SORA), London close", "2026-12-10"),
    "SORA, 1M compounded": ("1.5596%", "MAS compounded SORA, value date 10 Dec; carry sensitivity only", "2026-12-10"),
    "SGS 2Y / 5Y / 10Y": ("2.04% / 2.04% / 2.20%", "MAS SGS benchmark closing yields (context; not a curve input)", "2026-12-10"),
    "MYOR": ("2.75%", "BNM Malaysia Overnight Rate, reference date 10 Dec (BNM FMIP)", "2026-12-10"),
    "MY T-bills 3M / 6M": ("2.96% / 3.01%", "BNM FMIP YTM matrix, MTB bands 4 and 7", "2026-12-10"),
    "MGS 1Y / 2Y / 3Y / 5Y / 7Y": ("3.05% / 3.24% / 3.35% / 3.56% / 3.75%", "BNM FMIP YTM matrix, end of day", "2026-12-10"),
    "MGS 10Y / 15Y / 20Y / 30Y": ("3.82% / 4.08% / 4.20% / 4.31%", "BNM FMIP YTM matrix, end of day", "2026-12-10"),
    "SGD/MYR": ("3.214", "Twelve Data spot (3.21433, 11 Dec 17:23 UTC)", "2026-12-11"),
}

# --- Hedge pricing: SGD SORA OIS, 10 Dec 2026 ---------------------------------------------------------
# Fixed rates are SGD OIS (annual money vs SORA) rates from Cbonds, London close 10 Dec 2026, 3M-30Y; the float leg pays
# daily SORA compounded in arrears (see SGD_OIS_FLOAT_RESET_Y below). Traded SORA OIS pay annually; the model pays the
# quoted rate in quarterly instalments [A]. 12-month accrual (carry, NII) is the same; on this curve (quotes used as
# continuously compounded zeros) the quarterly convention prices the 3/5/7Y ladder near par. Test annual payments on the full bootstrap separately.
HEDGE_PRICED_AS_OF = "2026-12-10"
SORA_OIS = {  # tenor (years) -> rate (decimal)
    0.25: 0.0178125, 0.5: 0.018, 0.75: 0.0182, 1: 0.0183167, 2: 0.01885, 3: 0.0193183, 4: 0.0198928,
    5: 0.020275, 6: 0.02076, 7: 0.021125, 10: 0.022075, 12: 0.022425, 15: 0.022625, 20: 0.022225, 30: 0.0221852,
}
SORA_1M_COMPOUNDED = 0.015596  # MAS 1M compounded SORA, value date 10 Dec 2026 (sensitivity only; see below)
# SGD swap float leg. A SORA OIS pays daily SORA compounded IN ARREARS over each period, so:
#  - a rate change reaches the float leg from the next day's fixing: it reprices at t = 1 business day,
#    not at the next quarterly payment date (that was an IBOR habit: SOR was fixed in advance);
#  - over the 12-month NII horizon the floating accrual is approximated
#    using the 1Y OIS rate, not today's backward-looking 1M compounded print.
SGD_COUPON_FREQ = 4  # benchmark approximation, annual in the convention sensitivity
SGD_OIS_FLOAT_RESET_Y = 1 / 365

# Transfer price of a 2-3Y fixed mortgage package [A]: 2.5Y SORA OIS (1.9084%, interpolated from the 10 Dec quotes)
# plus an assumed 65bp term liquidity premium (the 7Y point of an illustrative FTP liquidity curve).
# The package's client rate here is 2.45%, i.e. about 11bp below its transfer price.
PACKAGE_FTP = 0.02558415
SORA_ON = 0.0176               # MAS SORA, value date 10 Dec 2026

SGDMYR = 3.21433  # MYR per 1 SGD (Twelve Data, 11 Dec 2026); translates the MYR book to SGD

# --- Base zero curves (continuously compounded, decimal), 10 Dec 2026 --------
# SGD: the SORA OIS curve as the risk-free curve (SORA is an unsecured overnight risk-free benchmark). O/N = O/N SORA (1.76%);
#      1M linearly interpolated between O/N and 3M [A]; 3M-30Y = the Cbonds SORA OIS rates above.
#      Until 15 Dec 2026 the SGD curve was the government curve on 3 Nov (MAS bills / T-bills to 1Y, SGS beyond).
# MYR: government curve as the risk-free proxy (MYOR OIS trade, but the market is nascent and no free public
#      source of quotes was found). O/N 2.75% (MYOR,
#      BNM, 10 Dec 2026); 1M linearly interpolated between O/N and 3M [A]; 3M 2.96% and 6M 3.01% (MY T-bills,
#      BNM FMIP YTM matrix, 10 Dec 2026); 1Y-30Y from the BNM FMIP MGS YTM matrix, end of day 10 Dec 2026:
#      1Y 3.05, 2Y 3.24, 3Y 3.35, 5Y 3.56, 7Y 3.75, 10Y 3.82, 15Y 4.08, 20Y 4.20, 30Y 4.31.
# Market quotes are used directly as continuously compounded zero rates (no
# bootstrapping or day-count conversion) [A]. bootstrap.py measures the error: at most 2.3bp (SGD) and
# 10.6bp (MYR 30Y) at the nodes, and about 0.02pp of Tier 1 on worst dEVE.
TENORS = np.array([0.0028, 0.083, 0.25, 0.5, 1, 2, 3, 5, 7, 10, 15, 20, 30])
_W1M = (0.083 - 0.0028) / (0.25 - 0.0028)
CURVES = {
    "SGD": np.array([SORA_ON * 100, SORA_ON * 100 + _W1M * (1.78125 - SORA_ON * 100), 1.78125, 1.80, 1.83167,
                     1.885, 1.93183, 2.0275, 2.1125, 2.2075, 2.2625, 2.2225, 2.21852]) / 100,
    "MYR": np.array([2.75, 2.75 + _W1M * (2.96 - 2.75), 2.96, 3.01, 3.05, 3.24, 3.35, 3.56, 3.75, 3.82, 4.08, 4.20,
                     4.31]) / 100,
}

# --- Specified shocks (bp): parallel, short, long ---------------------------
# SGD: MAS Notice 637 Annex 10C Table 10C-1, effective 31 Dec 2025 (= BCBS SRP31.90
#      Table 2 as recalibrated July 2024, d578; implement by
#      1 Jan 2026): 175 / 250 / 225 (2016 calibration was 150 / 200 / 100).
#      Cross-checked to BNM IRRBB Exposure Draft (30 Sep 2025) App. 5 Table 8.
# MYR: not in Table 10C-1 (Annex 10C para 4: bank-derived); BNM Exposure Draft
#      App. 5 Table 6 bucket
#      values imply 200 / 175 / 225 (back-solved; reproduced to +/-1bp in tests).
SHOCKS = {
    "SGD": {"parallel": 175, "short": 250, "long": 225},
    "MYR": {"parallel": 200, "short": 175, "long": 225},
}
SHOCKS_2016 = {  # for comparison only
    "SGD": {"parallel": 150, "short": 200, "long": 100},
}
SHORT_DECAY_X = 4.0  # MAS Annex 10C para 7 / BCBS SRP31.91, x = 4

# Post-shock floor: MAS Notice 637 Annex 10C para 8 floors all post-shock rates
# (excluding commercial margins) at -100bp. Applied to EVE discounting and to
# market-rate instruments in NII (Annex 10A para 5.38(c): no other floor allowed).
# Client rates are floored at 0% in NII. Para 5.38(b)(i) permits a Board-approved floor [A] on rates
# the bank administers (deposits). On client loans the floor never binds: lowest rate 2.45%, shocks to 200bp.
EVE_POST_SHOCK_FLOOR = -0.01
MARKET_RATE_FLOOR = -0.01

# MAS / BCBS 19 time buckets: (lower, upper) in years and midpoint
BUCKETS = [
    ("O/N", 0.0, 1 / 365, 0.0028), ("O/N-1M", 1 / 365, 1 / 12, 0.0417),
    ("1M-3M", 1 / 12, 0.25, 0.1667), ("3M-6M", 0.25, 0.5, 0.375),
    ("6M-9M", 0.5, 0.75, 0.625), ("9M-1Y", 0.75, 1.0, 0.875),
    ("1Y-1.5Y", 1.0, 1.5, 1.25), ("1.5Y-2Y", 1.5, 2.0, 1.75),
    ("2Y-3Y", 2.0, 3.0, 2.5), ("3Y-4Y", 3.0, 4.0, 3.5), ("4Y-5Y", 4.0, 5.0, 4.5),
    ("5Y-6Y", 5.0, 6.0, 5.5), ("6Y-7Y", 6.0, 7.0, 6.5), ("7Y-8Y", 7.0, 8.0, 7.5),
    ("8Y-9Y", 8.0, 9.0, 8.5), ("9Y-10Y", 9.0, 10.0, 9.5),
    ("10Y-15Y", 10.0, 15.0, 12.5), ("15Y-20Y", 15.0, 20.0, 17.5),
    (">20Y", 20.0, 50.0, 25.0),
]


# --- Capital and limits ------------------------------------------------------
TIER1_SGD_M = 5_200.0           # [A] Tier 1 capital, SGD m (book equity ~S$5.6bn less deductions)
EVE_LIMIT_PCT_T1 = 12.0         # [A] internal ALCO limit on worst-case dEVE / Tier 1
EVE_OUTLIER_PCT_T1 = 15.0       # MAS Notice 637 Annex 10A para 5.33 outlier test (15% of Tier 1)
EVE_HEDGE_TARGET_PCT_T1 = 10.0  # [A] hedge to 10% to leave 2pp headroom to limit
NII_LIMIT_PCT = 20.0            # [A] max 12M NII decline vs base NII under +/-200bp
