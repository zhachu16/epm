# Round 13 (2026-12-14, unsupervised): a trend-following model

Continues `../alpha1_beta_timed/research_log.md` (round 12). Plan written before any result: `hypothesis.md`.

## 13.1 Setting (16:03 UTC)

- User instruction: "do a trend following model".
- Environment alpha1; alpha repository empty. **Promotion rule changed since round 12: two-sided p <= 0.10** (was
  0.05); |corr| >= 0.01, >= 60 dates, >= 300 forecasts unchanged. No earlier look qualifies under 0.10 (lowest
  backend p-value so far 0.28). A model with no skill now passes one look in ten.
- Data re-fetched (as of 2026-12-11): prices, volumes and baskets identical to the file of rounds 11-12; only
  the rule it carries differs. Declared share 100%.
- Split unchanged: `trained_through = 2024-12-31`.

## 13.2 Hypothesis and model

Time-series momentum per stock (Moskowitz, Ooi & Pedersen 2012): forecast = slope x s x sqrt(h) x g(T), where
T = (sum of the last L daily log returns) / (s x sqrt(L)) is the t-statistic of the stock's own trend, s its
daily volatility over those L sessions, and g is the sign or T clipped at +/-2. Not centred across the basket.
Horizon 21 sessions (the published holding period). Variants: L in {63, 126, 252} x g in {sign, strength} = 6.
Sources and the two candidates not run are in `hypothesis.md`. `model.py`; no context symbols; lookback 253.

## 13.3 Tuning result at 21 sessions (16:04 UTC)

`scan13.py`: each variant run once through the harness on data that ends 2024-12-31. Forecast dates 2022-12-06
to 2024-11-29 (499 dates, about 25 independent). "Capped" = the harness's chance figure with independent dates
limited to (dates + h - 1) / h, as the backend reports them.

| L | g | Corr | Capped t | Capped p | Blocks | of which: which stocks | level over time |
|---|---|---|---|---|---|---|---|
| 63 | sign | -0.040 | -0.82 | 0.42 | -0.09 / -0.10 / +0.14 / -0.08 | -0.010 | -0.030 |
| 63 | strength | -0.053 | -0.91 | 0.37 | -0.08 / -0.15 / +0.12 / -0.11 | -0.020 | -0.033 |
| 126 | sign | -0.026 | -0.58 | 0.57 | -0.11 / +0.01 / +0.09 / -0.04 | -0.011 | -0.016 |
| 126 | strength | -0.032 | -0.63 | 0.54 | -0.09 / -0.02 / +0.10 / -0.10 | -0.007 | -0.025 |
| 252 | sign | -0.031 | -0.49 | 0.63 | -0.13 / -0.03 / +0.07 / -0.01 | -0.025 | -0.006 |
| 252 | strength | -0.028 | -0.35 | 0.73 | -0.21 / -0.02 / +0.15 / -0.06 | -0.016 | -0.012 |

On every date each lookback has data for (63: from 2022-03-08, 688 dates; 126: from 2022-06-07, 625 dates) the
picture is the same: -0.038 to -0.073, capped t -0.6 to -0.9.

Reading:
- **No trend-following relation.** All six correlations are negative: a stock that has risen does slightly
  worse over the next 21 sessions, not better. None is reliable (best capped p 0.37).
- Both parts point the same way. Which stocks: -0.01 to -0.03. Level over time: -0.01 to -0.03 (when more of
  the basket is in an up-trend, the basket's next month is a little weaker). The level part is the market
  exposure that Goyal & Jegadeesh say is what trend following adds in single stocks; here it subtracts.
- The negative sign is not treated as a failure. It fails on size against its own noise: |t| below 1.

**Decision (rule 2 and 4 of `hypothesis.md`):** the variant with the largest capped |t| is L 63, strength
(t -0.91, p 0.37). It does not meet p <= 0.10. The hypothesis is refuted on the tuning period at 21 sessions; no
holdout look, no submission.

## 13.4 Extension: 42 and 63 sessions (decided 16:05 UTC, before running it)

`hypothesis.md` fixed the horizon at 21 and said no other would be tried. I am adding 42 and 63 sessions because
the user's premise for this whole exercise is that each hypothesis should be looked at over its own horizon, the
papers find trends that last 1 to 12 months, and round 11's cross-sectional momentum signals grew with the
horizon (without reaching reliability). This is a departure from the plan, made after seeing the 21-session
result, so:

- the same six variants, the same forecast dates rule (from 2022-12-06), tuning period only: **12 more variants**;
- a variant from this extension goes to the holdout only with capped p <= **0.05** (half the promotion limit),
  at least 3 of 4 blocks agreeing and at least 4 of the 6 variants at its horizon sharing its sign;
- then as rule 3: calibrate, one look, submit whatever the local result. Otherwise the round ends.

## 13.5 Extension result (16:06 UTC)

Corr / capped t / capped p, forecast dates from 2022-12-06 (42 sessions: 478 dates, about 12 independent; 63
sessions: 457 dates, about 8):

| L | g | 42 sessions | 63 sessions |
|---|---|---|---|
| 63 | sign | -0.058 / -0.73 / 0.48 | -0.031 / -0.39 / 0.71 |
| 63 | strength | -0.072 / -0.73 / 0.48 | -0.045 / -0.46 / 0.66 |
| 126 | sign | -0.024 / -0.38 / 0.71 | -0.002 / -0.03 / 0.97 |
| 126 | strength | -0.021 / -0.31 / 0.76 | +0.004 / +0.05 / 0.96 |
| 252 | sign | -0.009 / -0.14 / 0.89 | -0.011 / -0.17 / 0.87 |
| 252 | strength | +0.012 / +0.14 / 0.89 | +0.020 / +0.23 / 0.83 |

Nothing: |t| at most 0.73. At 63 sessions the cross-sectional part turns slightly positive for the 63-session
lookback (+0.02), in line with round 11's momentum signals, and the level part cancels it (-0.06). No variant
meets the extension's bar.

Cross-check: `optimize.py` on the 21-session grid (`optimize_h21.json`) gives the same six correlations to six
decimals; best -0.053 against a median of -0.031, so the parameters hardly matter, which is what a weak signal
looks like.

## 13.6 Decision (16:06 UTC): refuted on the tuning period, nothing submitted

18 variants (6 at each of 21, 42 and 63 sessions), none with a relation of either sign that is reliable on
2022-12 to 2024. No holdout look was taken and nothing went to the backend.

What the result says:
- On this basket and period a stock's own trend does not continue. Where there is any relation it is the other
  way (a stock that has risen lags a little over the next one or two months), and too weak to tell from chance.
- This agrees with the evidence I had read. In single stocks, trend following is cross-sectional momentum plus a
  market exposure that moves with the trend (Goyal & Jegadeesh). The first part was already measured in rounds
  9 and 11 (small, positive, unreliable). The second was measured in round 12 through SPY (it made the beta tilt
  worse) and again here through the level part (negative).
- Trend following earns its record across many unrelated markets (Moskowitz et al.; Hurst et al.). A hundred
  large US stocks move together, so there is one trend to follow, the market's, and about 25 independent months
  to judge it on.

Not done: a reversed model. The negative sign would be no obstacle, and the calibrated slope would carry it,
but with |t| below 1 there is no relation to submit. The moving-average and breakout forms (candidates B and C)
use the same information and were not run.

## 13.7 Totals

| | Rounds 1-12 | Round 13 | Total |
|---|---|---|---|
| Candidates on tuning data | 337 (+~20 offline) | 18 | 355 (+~20) |
| Holdout looks (2025-01-02 onwards) | 14 | 0 | 14 |
| Backend submissions | 7 | 0 | 7 |
| Registered models | 0 | 0 | **0** |

## 13.8 Files (`quant-research/alpha1_trend/`)

`hypothesis.md` (plan, before results); `model.py`; `scan13.py` (needs `LEAP4_QUANT_SCRIPTS`);
`scan13_results.json`, `scan13_results_h42.json`, `scan13_results_h63.json`; `optimize_h21.json` (the official
search) and `params_tuning_best.json` (its output: the best tuning variant with its calibrated slope, kept for
the record; it is not a final model). `data.json` is not kept.
