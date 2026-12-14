# Round 14 (2026-12-14, unsupervised): a regression refitted at every forecast date

Continues `../alpha1_trend/research_log.md` (round 13). Plan written before any result: `hypothesis.md`.

## 14.1 Setting (16:14 UTC)

- User instruction: the regressions so far were fitted once and reused; fit the regression for each period on a
  trailing window (its length a parameter), on cross-sectional and OHLCV features; try plain linear regression
  and ridge.
- Environment alpha1; repository empty; rule |corr| >= 0.01, two-sided p <= 0.10. Data: the file of round 13 (as
  of 2026-12-11). Split 2024-12-31. Declared share 100%.

## 14.2 Model (`model.py`)

On every call, for the W most recent dates whose h-session return has ended: 13 features per stock (returns over
5, 21, 63 sessions and from t-126 to t-21; 21-session volatility, its ratio to 126, largest daily return;
overnight gaps, high-low range, position of the close in the day's range; relative volume; beta to the basket;
return of the 10 most correlated names), standardised across the basket per date; target = return over the next
h sessions relative to the basket. Pooled regression, b = (X'X/n + lambda I)^-1 X'y/n; forecast = features
today . b. No stored coefficients, no context symbols.

Checks before any score: each feature equals a plain pandas calculation to 1e-14; the fit equals numpy's least
squares to 1e-10; the last training return ends on the forecast date; the harness's look-ahead check passes;
0.01 s per date (limit about 0.11).

## 14.3 Tuning result (16:22 UTC)

`scan14.py`: each of the 18 variants run once through the harness on data that ends 2024-12-31. Forecast dates
2023-07-11 onwards (5 sessions: 368 dates, about 74 independent; 21 sessions: 352 dates, about 18).
Corr / capped t / capped p / blocks agreeing (of 4):

| Horizon | W | lambda 0 (least squares) | lambda 1 | lambda 10 |
|---|---|---|---|---|
| 5 | 63 | **-0.053 / -2.36 / 0.021 / 4** | -0.055 / -2.14 / 0.036 / 4 | -0.051 / -1.91 / 0.060 / 4 |
| 5 | 126 | -0.037 / -1.43 / 0.16 / 3 | -0.028 / -0.96 / 0.34 / 3 | -0.021 / -0.70 / 0.48 / 2 |
| 5 | 252 | -0.008 / -0.29 / 0.77 / 2 | +0.004 / +0.15 / 0.88 / 2 | +0.010 / +0.36 / 0.72 / 3 |
| 21 | 63 | -0.124 / -2.22 / 0.041 / 4 | -0.098 / -1.72 / 0.10 / 4 | -0.083 / -1.45 / 0.17 / 4 |
| 21 | 126 | -0.066 / -1.19 / 0.25 / 3 | -0.048 / -0.81 / 0.43 / 3 | -0.042 / -0.67 / 0.51 / 2 |
| 21 | 252 | -0.004 / -0.07 / 0.95 / 2 | +0.013 / +0.22 / 0.83 / 3 | +0.016 / +0.27 / 0.79 / 3 |

On every date a setting has data for: W 63 at 5 sessions (from 2022-09-13, 574 dates) -0.039 / -2.03 / 0.044,
4 of 4 blocks (lambda 1: -0.037 / -1.68 / 0.095; lambda 10: -0.032 / -1.41 / 0.16); W 63 at 21 sessions (from
2022-10-05, 542 dates) -0.068 / -1.52 / 0.14, 3 of 4 blocks.

Reading:
- **The relation is negative, and it has a shape.** The shorter the training window, the more wrong-signed the
  forecasts: -0.05 (5 sessions) and -0.12 (21 sessions) with a 63-session window, half that with 126, nothing
  with 252. All four blocks agree for every 63-session variant. What the last quarter's regression says is paid,
  is paid the other way over the next week and month. That is the opposite of the persistence the hypothesis
  expected (factor momentum), and the same thing rounds 10 and 11 saw in their fitted models.
- Plain least squares and ridge agree; shrinking weakens the relation slightly. With 6,000 rows for 13
  coefficients there is little for ridge to do.
- A refit on a year of data (W 252) forecasts nothing, like the fixed fits of earlier rounds.

**Decision (rule 2 of `hypothesis.md`):** the largest capped |t| is horizon 5, W 63, lambda 0: -2.36. It meets
every condition: |corr| 0.053 >= 0.01; capped p 0.021 <= 0.10; 4 of 4 blocks; 7 of the 9 five-session variants
share its sign; the sign holds on the longer period (-0.039, p 0.044). **It goes to the holdout as it is**, with
whatever slope calibration fits (negative): the model then forecasts the reverse of what the last quarter's
regression says. The sign is not a reason to hold it back.

Expectations, written before the look:
- Best of 18 variants: its tuning t of -2.4 is flattered by the choice. With no real relation, the largest |t|
  of 18 such variants is typically around 2, so this is only a little better than chance would give; what speaks
  for it is the ordered pattern across windows and horizons, not the size.
- The 5-session holdout has about 483 dates, worth about 97 independent ones; a pass needs |t| of about 1.66.
  If the relation is real at its tuning size, the look passes roughly every second time; if it is not, one time
  in ten.
- This is the 15th look at 2025-26 and the 3rd on the 5-session holdout (both earlier ones were the earnings
  flag). It is the first fitted model to be looked at there.

## 14.4 Final model and the holdout look (16:25 UTC)

Final model: `model.py` with `params.json` (train_window 63, ridge 0, slope -0.2726 from
`optimize.py --calibrate slope` on every tuning date it has, 2022-09-13 to 2024-12-23, corr -0.0391; intercept
0). Horizon 5, lookback 200. The negative slope means the model states the reverse of the regression's forecast.

One `backtest.py oos` run:

| | Tuning (from 2023-07-11) | Tuning (from 2022-09-13) | **Holdout 2025-01-02 .. 2026-12-04** |
|---|---|---|---|
| Correlation of the regression's own forecast with the next 5-session return | -0.053 | -0.039 | **-0.007** |
| As the calibrated model states it | +0.053 | +0.039 | **+0.0067** |
| t / p | 2.36 / 0.021 (capped) | 2.03 / 0.044 (capped) | 0.31 / 0.76 |
| Dates / forecasts / independent dates | 368 / - / 74 | 574 / - / 116 | 483 / 47,817 / 97 |

Does not qualify: the correlation is below 0.01 in size (and p 0.76 against a limit of 0.10). Look-ahead check
passed, no failed dates, 2 seconds per portfolio update of 30 allowed. Declared share 100%. Holdout look 15 on
this calendar period, the 3rd at 5 sessions.

## 14.5 Backend (16:26 UTC)

Submitted as planned, whatever the local result: `rolling_regression_63d`, horizon 5, request id
`quant-rolling_regression_63d-2026-12-14`, bundle sha256 9c80e416.... Answer: **NOT_QUALIFIED**, "out-of-sample
correlation 0.0067 is below the threshold 0.0100 in magnitude"; its numbers equal the local ones (corr +0.00672,
p 0.757, 483 dates, 97.4 independent). Nothing was stored; the repository is still empty.

## 14.6 What the round says

- **Refitting every period does not find what a fixed fit missed.** With a year of training data the refitted
  regression forecasts nothing, exactly like the fixed fits of rounds 1 to 11. With a quarter of training data
  its forecasts were wrong-signed in an orderly way on 2022-09 to 2024, and that did not continue into 2025-26:
  -0.039 became -0.007. The tuning pattern was either particular to those two years or the best of 18 tries; the
  holdout cannot tell which, and for a model it makes no difference.
- **Least squares or ridge makes no difference here.** 63 dates x 99 stocks is about 6,000 rows for 13
  coefficients; there is nothing for the penalty to stabilise. Ridge would matter with many more features or far
  fewer rows.
- No sign was held against the model. It went to the holdout and the backend with its negative relation as found.

Not done:
- The same model at 21 sessions (W 63, least squares: -0.124, capped p 0.041 on the common dates; -0.068, p 0.14
  on all its dates). The rule sent one variant; a second look at a near-copy after the first failed would be a
  second ticket at one chance in ten.
- Any change to features, window or penalty after the look.

## 14.7 Totals

| | Rounds 1-13 | Round 14 | Total |
|---|---|---|---|
| Candidates on tuning data | 355 (+~20 offline) | 18 | 373 (+~20) |
| Holdout looks (2025-01-02 onwards) | 14 | 1 | 15 |
| Backend submissions | 7 | 1 | 8 |
| Registered models | 0 | 0 | **0** |

Holdouts used on the 100-name universe: 5 sessions 3 looks (EAP v3, earnings_season_flag, rolling regression);
21 sessions 5; 42 sessions 1; 63 sessions 1.

## 14.8 Files (`quant-research/alpha1_rollreg/`)

`hypothesis.md` (plan, before results); `model.py`; `scan14.py` and `scan14_results.json` (needs
`LEAP4_QUANT_SCRIPTS`; reads `../alpha1_trend/data.json`, which is not kept); `optimize.json`, `params.json`;
`oos.json` (the holdout look); `bundle.json`; `backend.json` (the backend's answer). The look is also recorded in
`../alpha1_multih/data.journal.jsonl`.
