# Round 14: a regression refitted at every forecast date

Written 2026-12-14, before any result. User instruction: the regressions so far were fitted once and reused; now
fit the regression afresh for each period on a trailing window whose length is a parameter, on cross-sectional
and OHLCV features, and try both plain linear regression and ridge. Unsupervised, as rounds 7-13. Environment
alpha1; data as of 2026-12-11 (the file of round 13); 100 declared names (99 with data); declared share 100%.
Promotion rule today: |corr| >= 0.01, two-sided p <= 0.10, >= 60 dates, >= 300 forecasts.

## What was done before, and what is new

Rounds 1, 3, 5, 10 and 11 fitted a ridge once (or once a quarter on all earlier data) and scored the fixed
coefficients on later dates: +0.003 to +0.012 at 1 to 63 sessions in round 11, never reliable; round 5 found
each feature's relation changing sign between half-years. A fixed fit assumes a feature is paid the same way all
the time. A fit on only the last months assumes something else: that what has been paid recently goes on being
paid for a while.

Published evidence (read through OpenAlex on 2026-12-14 unless marked):

- Haugen & Baker, "Commonality in the determinants of expected stock returns", JFE 1996: monthly cross-sectional
  regressions of returns on firm characteristics, the coefficients of the trailing months used to forecast the
  next month (abstract not available; from memory of the paper).
- Ehsani & Linnainmaa, "Factor Momentum and the Momentum Factor", Journal of Finance 2022: "most factors are
  positively autocorrelated: the average factor earns a monthly return of six basis points following a year of
  losses and 51 basis points following a positive year". Gupta & Kelly, "Factor Momentum Everywhere", JPM 2019:
  65 characteristic factors "can be reliably timed based on their own recent performance". This is the mechanism
  a rolling regression relies on.
- Against, for this universe: Green, Hand & Zhang, RFS 2017: with 94 characteristics in Fama-MacBeth regressions,
  "return predictability sharply fell in 2003", and outside microcaps the hedge returns "have been
  insignificantly different from zero since 2003". McLean & Pontiff, Journal of Finance 2016: predictor returns
  are 58% lower after publication. Gu, Kelly & Xiu, RFS 2020: the gains over linear regressions come from
  nonlinear interactions; the dominant signals are "variations on momentum, liquidity, and volatility".
- From this research: round 7's factor momentum through style ETFs was noise, and rounds 10 and 11 found that
  what the fitted models learn tends to reverse in the following quarter.

## Hypothesis

| | |
|---|---|
| Statement | The cross-sectional relation between a stock's price-and-volume characteristics and its next h-session return, estimated on the last W sessions, holds over the next h sessions. |
| Mechanism | Payoffs to characteristics persist for months (factor momentum): flows into styles, slow rotation between them. The other side is whoever trades each characteristic at its long-run average payoff. If payoffs reverse instead of persisting, the forecasts will be reliably wrong-signed, which qualifies as well and would mean style reversal. |
| Signal | At the close of t, for every date s from t-h-W+1 to t-h (the W most recent dates whose h-session return has ended), 13 features per stock, each standardised across the basket on its date and clipped at 3; target = the stock's return from s to s+h minus the basket's mean, clipped at 3 cross-sectional standard deviations. One pooled regression without intercept, coefficients b = (X'X/n + lambda I)^-1 X'y/n. Forecast = (features at t) . b: the expected return relative to the basket. |
| Features | From closes: returns over 5, 21 and 63 sessions; return from t-126 to t-21; standard deviation of 21 daily returns; its ratio to that of 126; largest daily return of 21. From open, high, low: sum of overnight gaps over 21 sessions; mean high-low range over 21; mean position of the close in the day's range over 5. From volume: mean of the 5 sessions before t over the mean of the 63 before those. From the cross-section: beta to the basket's equal-weighted return over 126 sessions; mean 21-session return of the 10 names most correlated with the stock (126 daily returns, peers chosen at t). |
| Horizon | 5 or 21 sessions. The short features (5-session return, close position, volume) act over days, the rest over a month; factor momentum is documented at the monthly horizon. Both are run; each counts. |
| Expected sign | Positive (persistence). Earlier rounds point to the opposite at 21 sessions. Either sign qualifies if it is large and stable. |
| Parameters | W in {63, 126, 252}; lambda in {0 (plain least squares), 1, 10} (features have unit variance, so 1 shrinks moderately and 10 pulls the coefficients towards the single-feature covariances). 2 horizons x 3 x 3 = **18 variants**. Slope by calibration. |
| What would refute it | No variant with a relation of either sign that is large and stable on the tuning period (rule below); or the chosen one fails the holdout. |

Nothing is fitted outside the model: it carries no coefficients, only W, lambda and the calibrated slope. Every
training return ends at or before the forecast date, so the fit uses nothing a live forecast would not have.

## Split and tuning dates

`trained_through = 2024-12-31`, as before. The longest setting needs 252 + 21 + 126 = 399 sessions of data, so
the first common forecast date is 2023-07-11. That leaves about 350 dates for a 21-session model (about 18
independent) and about 365 for a 5-session one (about 75). It is a short tuning period; the data has no more.

## Rule, fixed now

1. All 18 variants are scored on forecast dates from 2023-07-11. Chance figure "capped": the harness's, with
   independent dates limited to (dates + h - 1) / h, as the backend reports them.
2. The chosen variant is the one with the largest capped |t|. It goes to the holdout only if |corr| >= 0.01, its
   capped p <= 0.10 (today's promotion rule applied to the tuning period), at least 3 of 4 blocks have the sign
   of the whole period, and at least 5 of the 9 variants at its horizon have that sign too. A variant with
   W = 63 or 126 must also keep its sign on the longer period its data allows.
3. If it goes: slope calibrated on the tuning period, one `backtest.py oos` run, then registration in alpha1
   whatever the local result. Nothing is changed after the look.
4. If it does not go: refuted on the tuning period; no look, no submission.

## What I know and must not use

Fourteen earlier looks at 2025-26, all failures (two at 5 sessions, five at 21). None was a fitted model, so I
have no holdout result for this family. The rule above is mechanical so that nothing else enters the choice.
