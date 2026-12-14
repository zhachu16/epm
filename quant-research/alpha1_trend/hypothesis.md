# Round 13: a trend-following model

Written 2026-12-14, before any result. User instruction: "do a trend following model". Unsupervised, as rounds
7-12. Environment alpha1; data as of 2026-12-11 (the same prices as rounds 11-12, re-fetched); 100 declared names
(99 with data); declared share 100%.

**The promotion rule of alpha1 changed today:** two-sided p <= 0.10 (it was 0.05 in rounds 11-12); |corr| >= 0.01,
>= 60 dates, >= 300 forecasts as before. No earlier look qualifies under 0.10 either (lowest backend p-value so
far 0.28). With the new limit a model with no skill passes one look in ten.

## What "trend following" means here, and what was already tried

Trend following (time-series momentum) forecasts each asset from its **own** past return: up over the last
months, expect up. It differs from the momentum signals of rounds 4, 9 and 11, which were cross-sectional: each
stock measured against SPY or the basket, beta-neutral, so that every date's forecasts average zero. Those found
+0.02 to +0.05 at 21 to 63 sessions with p 0.13 to 0.7. A trend-following forecast is not centred: when most
stocks are in an up-trend, most forecasts are positive.

Published evidence (read through OpenAlex on 2026-12-14 unless marked):

- Moskowitz, Ooi & Pedersen, "Time series momentum", JFE 2012: in 58 futures, an instrument's own return over
  the past 1 to 12 months predicts its next month, with partial reversal over longer horizons. Positions are held
  one month. Their regressions are on returns scaled by the instrument's own volatility.
- Hurst, Ooi & Pedersen, "A Century of Evidence on Trend-Following Investing", JPM 2017: positive in every decade
  since 1880 across asset classes.
- Brock, Lakonishok & LeBaron, JF 1992: moving-average and range-break rules on the Dow index 1897-1986; returns
  after buy signals are higher and less volatile than after sell signals. Faber, JWM 2007: a moving-average rule.
- For single stocks: Goyal & Jegadeesh, "Cross-Sectional and Time-Series Tests of Return Predictability: What Is
  the Difference?", RFS 2018: "for individual stocks, the difference between the performances of TS and CS
  strategies is largely due to this time-varying net long investment". So in stocks, what trend following adds to
  cross-sectional momentum is a market exposure that changes over time. Lim, Wang & Yao, "Time-series momentum in
  nearly 100 years of stock returns", JBF 2018, report it in individual US stocks (title only; abstract not
  available). Han, Yang & Zhou, JFQA 2013: moving-average timing works best in high-volatility stocks.
- Against: Huang, Li, Wang & Zhou, "Time series momentum: Is it there?", JFE 2020 (abstract not available; from
  memory, they find little evidence asset by asset and that pooled tests overstate it). Georgopoulou & Wang,
  Review of Finance 2017: central-bank interventions "in recent years" hurt such portfolios.
- From this research: SPY's own 200-session trend, used to time the beta tilt, made it less reliable on
  2022-2024 (round 12).

For a basket of about a hundred large US stocks the honest prior is weak: the stock-level evidence is mostly the
market-exposure part, and the market's own trend did not help on this period.

## Candidates

| | Signal | Horizon | Why / why not |
|---|---|---|---|
| A | Own past return over L sessions, as its sign or as its size in units of the stock's own volatility (Moskowitz et al.) | 21 | **Chosen.** The standard definition, a published horizon, two free choices. |
| B | Price against its own 200-session average, or a 50/200 crossover (Brock et al.; Faber) | 21 | The same information through another filter; A's 126- and 252-session lookbacks cover it. Not run. |
| C | Breakout: close against its 252-session high | 21-63 | Run as a cross-sectional signal in round 11 (`high52w`: -0.01 to +0.01). Not run again. |

## Hypothesis (A)

| | |
|---|---|
| Statement | A stock's own return over the past L sessions is positively related to its return over the next 21 sessions, across the basket and over time. |
| Mechanism | Slow reaction to news and herding let trends persist for months (Moskowitz et al.); the other side is whoever trades against the trend early: hedgers, value buyers, rebalancers. |
| Signal | From the last L + 1 closes of the stock: daily log returns, their sum R and standard deviation s. Strength T = R / (s x sqrt(L)), the t-statistic of the trend. Forecast = slope x s x sqrt(21) x g(T), with g = sign(T) or g = T clipped at +/-2. Not centred across the basket, no market adjustment, no skipped month. |
| Horizon | **21 sessions.** The published holding period is one month; the 63-session trend changes state within weeks. Fixed; no other horizon is tried. |
| Expected sign | Positive. A reliable negative relation (stocks below their trend recover) would be mean reversion; it qualifies if it is large and stable, and would be reported as the opposite of the hypothesis. |
| Parameters | L in {63, 126, 252} (the 3, 6 and 12 months of the papers); g in {sign, strength}. **6 variants.** Slope by calibration, intercept 0. |
| What would refute it | No variant with a relation of either sign that is large and stable on the tuning period (rule below); or the chosen one fails the holdout. |

## Split

`trained_through = 2024-12-31`, as for everything on this universe since round 7. (The script suggests
2025-05-20 for a 21-session model; the earlier date is kept so that no model is tuned on months that other
models were tested on.) Holdout: forecast dates 2025-01-02 to about 2026-11-11, about 467 dates, worth about 23
independent ones at 21 sessions.

## Rule, fixed now

1. All six variants are scored on the same forecast dates, 2022-12-06 onwards (the first date the 252-session
   lookback has data), at 21 sessions. Chance figure "capped" as in round 12: the harness's, with independent
   dates limited to (dates + h - 1) / h, which is how the backend reports them.
2. The chosen variant is the one with the largest capped |t|. It goes to the holdout only if |corr| >= 0.01, its
   capped p <= 0.10 (today's promotion rule applied to the tuning period), at least 3 of 4 blocks have the sign
   of the whole period, and at least 4 of the 6 variants have that sign too. If its lookback is 63 or 126, it
   must keep its sign on the longer period its data allows (from mid-2022).
3. If it goes: slope calibrated on the tuning period, one `backtest.py oos` run, then registration in alpha1
   whatever the local result (the user asked for the backend's decision). Nothing is changed after the look.
4. If it does not go: the hypothesis is refuted on the tuning period; no look, no submission.

Also reported for the chosen variant, tuning period only: how much of the relation is cross-sectional (which
stocks) and how much is the level over time (the market-exposure part Goyal & Jegadeesh describe).

## What I know and must not use

- Fourteen earlier looks at 2025-26, all failures; at 21 sessions five of them. From memory, spring 2025 was a
  sharp fall with a fast recovery, the kind of stretch that trend rules do badly in and reversal rules do well in.
  Hence the mechanical rule; I will not argue for or against a variant on other grounds.
- The tuning period from December 2022 is a rising market: most stocks are in an up-trend most of the time, and
  what varies is mostly which stocks are not.
