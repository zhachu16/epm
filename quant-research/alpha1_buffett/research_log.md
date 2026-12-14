# Round 15 (2026-12-14): the Buffett Indicator

User instruction: try the model on currentmarketvaluation.com's Buffett Indicator page. That host is blocked from
this session, so the definition comes from Wikipedia ("Buffett indicator", read 2026-12-14) and the evidence
from OpenAlex: the market value of US stocks (Wilshire 5000) over US GDP, proposed by Buffett in 2001 as a
measure of how expensive the whole market is. Swinkels & Umlauft, "The Buffett Indicator: International
Evidence" (SSRN 2022), find it explains a large share of **ten-year** return variation across 14 developed
markets (as summarised on Wikipedia; the paper itself was not read).

## Why it was not built or submitted

1. **The data a model needs is not there.** A model sees daily bars of the basket and up to 8 symbols. There
   is no GDP; a GDP series written into the parameters would hold values released after the forecast dates
   (look-ahead) and could not be updated once registered. Without GDP what remains is the market's price
   against a fixed growth path: a different model, which the skill says not to substitute.
2. **It is the same number for every stock.** It times the whole market; it says nothing about which stock of
   the basket will do better.
3. **The backend's test cannot see it, even if it is exactly right.** `power.py`, on SPY up to 2024-12-31 only:
   if the market's value relative to GDP returns to trend over ten years, the forecast it implies moves by
   0.1% to 0.25% between dates, against a realised 21- to 63-session return that moves by 4.6% to 7.0%. The
   largest correlation a perfectly right model could reach is 0.02 to 0.04. With the 8 to 23 independent
   periods of the 2025-26 holdout, its chance of a p-value of 0.10 or less is **10%: the same as a model with no
   skill.** Even if valuations snapped back to trend in two years, the chance is 13-14%.

| Horizon | Best possible corr | Holdout periods | Chance to pass if exactly right (no skill: 10%) |
|---|---|---|---|
| 21 | 0.020 | 23 | 10% |
| 42 | 0.029 | 12 | 10% |
| 63 | 0.036 | 8 | 10% |

Assumptions: nominal GDP grows 5% a year; the ratio returns to its trend over ten years (5 and 2 as
sensitivity). A submission would be a ticket with the same odds whether the indicator works or not, and a lucky
pass would put a market-timing coin-flip into the ensemble.

What would make it testable: a point-in-time GDP feature in the backend (as first released, on its release
dates), **and** a test at the horizon the indicator speaks to (years), which needs decades of history and a
horizon far beyond the backend's limit of 63 sessions. Inside this test it belongs with the portfolio's
discretionary view of the market's level, not with the quant models.

No candidate, no holdout look, no submission. Totals unchanged: 373 candidates (+~20 offline), 15 holdout looks,
8 backend submissions, 0 registered.

Files: `power.py` (needs `LEAP4_QUANT_SCRIPTS`; reads `../alpha1_trend/data.json`, not kept).
