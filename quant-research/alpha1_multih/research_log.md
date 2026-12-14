# Round 11 (2026-12-14, unsupervised): the earlier hypotheses, each at its own horizon

Continues `research_log_rounds1-10.md` (the consolidated log of rounds 1-10, copied here unchanged). Entries are
written when the decision is made.

## 11.1 Setting (15:02 UTC)

- User instruction: rerun the earlier hypotheses across horizons (each model now declares its own, 1 to 63
  sessions); do not disqualify a negative IC (the ensemble now uses such a model reversed); submit to the backend
  and let it decide; list the approved signals.
- Environment alpha1 (sandbox, paper). Alpha repository: empty. Promotion rule: |corr| >= 0.01, >= 60 dates,
  >= 300 forecasts, two-sided p <= 0.05. `in_use` false in alpha1 (quant forecasts drive no portfolio there yet).
- Data: as of 2026-12-11, 1,260 sessions from 2021-12-06, 100 declared names (BK without data, 99 usable), context
  SPY, QQQ, IWM, IWD, IWF, MTUM, USMV, ^VIX. Declared share 100% (one recorded session, 2026-12-11).
- Plan written before any result: `hypothesis.md` (split 2024-12-31 unchanged; 24 signals rebuilt from the log;
  horizons 1, 5, 10, 21, 42, 63; a sign-blind selection rule).
- The code of rounds 1-10 is not in this container. Every signal is a reconstruction from the log; numbers differ
  somewhat from the earlier ones for that reason (cross-sectional standardisation in particular).

## 11.2 Horizon scan on the tuning period (15:10 UTC)

`scan.py`: each signal run once through the harness on data that ends 2024-12-31, the same forecasts scored
against the returns of each horizon with the harness's scoring (eap_annual run once per horizon). Forecast dates
2022-12-06 .. 2024-12-30 (519 dates at 1 session, 457 at 63). 24 signals x 6 horizons = **144 variants**.

Pooled correlation / harness p-value / blocks agreeing (of 4). `*` = eligible by the rule of `hypothesis.md`.

| Signal | h=1 | h=5 | h=10 | h=21 | h=42 | h=63 |
|---|---|---|---|---|---|---|
| rev_5d | -0.001 / 0.92 / 2 | +0.005 / 0.73 / 2 | +0.010 / 0.46 / 2 | +0.000 / 0.99 / 2 | -0.002 / 0.90 / 3 | +0.002 / 0.88 / 2 |
| rev_21d | +0.004 / 0.54 / 2 | +0.006 / 0.65 / 2 | +0.004 / 0.85 / 2 | -0.015 / 0.61 / 3 | +0.002 / 0.94 / 1 | +0.017 / 0.49 / 2 |
| mom_12_1 | +0.003 / 0.69 / 1 | +0.009 / 0.61 / 1 | +0.015 / 0.55 / 2 | +0.024 / 0.51 / 2 | +0.041 / 0.16 / 2 | +0.049 / 0.13 / 3 |
| resmom_12_1 | +0.003 / 0.74 / 1 | +0.008 / 0.62 / 1 | +0.014 / 0.53 / 2 | +0.023 / 0.47 / 2 | +0.040 / 0.10 / 3 | +0.048 / 0.07 / 3 |
| high52w | -0.003 / 0.69 / 2 | -0.004 / 0.77 / 2 | -0.007 / 0.77 / 3 | -0.010 / 0.79 / 3 | +0.008 / 0.82 / 2 | +0.013 / 0.60 / 1 |
| mad_21_200 | +0.004 / 0.67 / 1 | +0.008 / 0.63 / 1 | +0.011 / 0.67 / 1 | +0.015 / 0.72 / 1 | +0.023 / 0.56 / 1 | +0.024 / 0.46 / 2 |
| ma_5_21 | +0.006 / 0.38 / 3 | +0.012 / 0.35 / 2 | +0.010 / 0.53 / 2 | -0.010 / 0.71 / 3 | -0.000 / 0.99 / 3 | +0.013 / 0.52 / 2 |
| ma_21_63 | +0.001 / 0.85 / 2 | +0.003 / 0.86 / 2 | +0.004 / 0.87 / 2 | +0.011 / 0.70 / 1 | +0.029 / 0.29 / 3 | +0.036 / 0.17 / 2 |
| ma_63_200 | +0.003 / 0.74 / 2 | +0.006 / 0.71 / 2 | +0.007 / 0.78 / 2 | +0.005 / 0.89 / 1 | +0.008 / 0.83 / 2 | +0.007 / 0.85 / 2 |
| rvol_21 | +0.003 / 0.64 / 2 | +0.006 / 0.53 / 3 | +0.012 / 0.40 / 3 | +0.016 / 0.48 / 2 | +0.017 / 0.54 / 2 | +0.028 / 0.43 / 2 |
| rvol_21_126 | +0.003 / 0.56 / 3 | +0.006 / 0.54 / 3 | +0.011 / 0.44 / 3 | +0.016 / 0.47 / 3 | +0.011 / 0.62 / 3 | +0.020 / 0.30 / 2 |
| abvol_5_63 | -0.003 / 0.61 / 2 | -0.011 / 0.24 / 3 | -0.011 / 0.38 / 2 | -0.002 / 0.92 / 2 | -0.013 / 0.50 / 3 | -0.009 / 0.49 / 3 |
| pcares_252_5_10 | +0.006 / 0.27 / 4 | +0.012 / 0.19 / 4 | +0.015 / 0.20 / 3 | +0.004 / 0.78 / 1 | +0.011 / 0.47 / 1 | +0.014 / 0.31 / 3 |
| **beta_252** | +0.031 / 0.027 / 4 * | +0.072 / 0.035 / 4 * | +0.105 / 0.033 / 4 * | +0.157 / 0.022 / 4 * | +0.206 / 0.010 / 4 * | +0.233 / 0.004 / 4 * |
| **ivol_252** | +0.025 / 0.012 / 4 * | +0.057 / 0.017 / 4 * | +0.083 / 0.018 / 4 * | +0.125 / 0.010 / 4 * | +0.166 / 0.003 / 4 * | +0.186 / 0.005 / 4 * |
| facmom_252_63 | +0.001 / 0.93 / 3 | -0.000 / 0.99 / 2 | -0.005 / 0.82 / 2 | +0.000 / 0.99 / 2 | -0.009 / 0.82 / 3 | -0.021 / 0.64 / 2 |
| **eap_annual** | +0.015 / 0.014 / 4 * | +0.025 / 0.015 / 4 * | +0.024 / 0.027 / 4 * | +0.024 / 0.008 / 4 * | +0.035 / 0.000 / 4 * | +0.025 / 0.032 / 3 * |
| overnight_21 | +0.002 / 0.79 / 2 | +0.001 / 0.96 / 2 | -0.004 / 0.82 / 3 | -0.022 / 0.43 / 3 | +0.010 / 0.57 / 2 | +0.018 / 0.53 / 3 |
| max_21 | +0.004 / 0.37 / 3 | +0.006 / 0.55 / 3 | +0.006 / 0.66 / 2 | -0.003 / 0.82 / 2 | +0.016 / 0.21 / 3 | +0.025 / 0.37 / 3 |
| **peer_r21** | -0.009 / 0.24 / 3 | -0.027 / 0.052 / 4 | -0.035 / 0.038 / 4 * | -0.048 / 0.017 / 4 * | -0.053 / 0.006 / 4 * | -0.037 / 0.000 / 4 * |
| **peer_r5** | +0.001 / 0.90 / 2 | -0.012 / 0.39 / 3 | -0.016 / 0.23 / 3 | -0.030 / 0.001 / 4 * | -0.018 / 0.008 / 4 * | -0.028 / 0.000 / 4 * |
| volmom_21 | +0.005 / 0.33 / 3 | +0.011 / 0.24 / 3 | +0.009 / 0.45 / 3 | -0.001 / 0.97 / 3 | -0.003 / 0.91 / 2 | -0.009 / 0.77 / 2 |
| volmom_5 | +0.005 / 0.35 / 3 | +0.003 / 0.69 / 2 | +0.006 / 0.52 / 2 | +0.008 / 0.36 / 2 | +0.005 / 0.74 / 1 | +0.001 / 0.93 / 2 |
| comp8 | -0.001 / 0.85 / 2 | -0.003 / 0.82 / 2 | -0.001 / 0.97 / 2 | +0.017 / 0.45 / 3 | +0.009 / 0.11 / 2 | +0.008 / 0.29 / 3 |

25 of 144 pairs are eligible, all in five signals: beta_252 and ivol_252 (every horizon, positive: higher risk,
higher return, the opposite of the published low-risk effect, as in rounds 7 and 10), eap_annual (every horizon,
positive, as hypothesised), peer_r21 (10 to 63 sessions, negative: a stock whose peers rose falls behind, the
opposite of the lead-lag hypothesis, as in rounds 9 and 10) and peer_r5 (21 to 63, negative). The other 19 signals
have no relation of either sign at any horizon: best p 0.07 (resmom_12_1 at 63). Momentum and trend signals
strengthen with the horizon but stay inside chance.

The earlier numbers are reproduced in kind: beta and IVOL at 21 sessions +0.157 / +0.125 here against 0.146 /
0.121 (round 10); peer_r21 at 21 sessions -0.048 against -0.043; EAP at 5 sessions +0.025 against +0.029 (v3).

## 11.3 The chance figure is not reliable at long horizons (15:15 UTC)

Some eligible pairs carry a p-value that cannot be right: eap_annual at 42 sessions has t 9.99 with "456
independent dates" out of 478, peer_r5 at 63 sessions 373 out of 457, peer_r21 at 63 sessions 156. Overlapping
63-session returns cannot give that many independent dates.

Cause (`robust.py`, tuning data only): the harness sums, per date, the product of standardised forecast and
return, and lets dates fewer than h sessions apart covary with equal weights. That sum of sample covariances is
not guaranteed to be positive. When it comes out below the plain variance the harness falls back to treating every
date as independent ("floored"): eap_annual at 42 (the flag is on for about 41 sessions and off for 22 in every
quarter, a pattern whose covariances over 41 lags sum to less than zero), peer_r5 at 42, comp8 at 42. When it is
positive but far too small (peer_r5 at 21 and 63, peer_r21 at 63) the p-value is too low by the same mechanism.

Cross-check on non-overlapping dates (every h-th date, mean t over the h offsets):

| Signal | h=1 | h=5 | h=10 | h=21 | h=42 | h=63 |
|---|---|---|---|---|---|---|
| beta_252: t (p) | 2.22 (0.027) | 2.19 (0.031) | 2.13 (0.039) | 2.34 (0.029) | 2.24 (0.046) | 2.25 (0.059) |
| ivol_252 | 2.53 (0.012) | 2.51 (0.014) | 2.42 (0.019) | 2.59 (0.016) | 2.60 (0.025) | 2.56 (0.037) |
| eap_annual | 2.48 (0.014) | 2.20 (0.030) | 1.71 (0.093) | 1.39 (0.18) | 1.59 (0.14) | 0.45 (0.67) |
| peer_r21 | -1.19 (0.24) | -1.71 (0.091) | -1.73 (0.091) | -1.68 (0.11) | -1.47 (0.17) | -1.02 (0.34) |
| peer_r5 | 0.13 (0.90) | -0.72 (0.47) | -0.64 (0.53) | -0.99 (0.33) | -0.42 (0.68) | -0.56 (0.59) |

(The non-overlapping test is too strict for a signal that changes faster than the horizon, such as peer_r5: it
throws away dates that do carry independent forecasts. With the covariances implied by how fast each forecast
changes, the peer signals come to t of about -2 at 10 to 42 sessions.)

Reading: beta and IVOL are the same strength at every horizon (t 2.2 to 2.6), as a slowly changing signal must be.
EAP is a short-horizon effect (1 to 5 sessions) and fades beyond 10; its "t = 9.99" at 42 is an artefact. The peer
signals are borderline (t about -2) at their best.

**This matters for the backend's decision too.** The backend applies the same chance figure. At 42 and 63 sessions
the 2025-26 holdout holds about 7 to 11 independent periods, and for a fast or seasonal forecast the figure can be
far too favourable. A pass at a long horizon with an implausible number of effective dates is to be reported as
such, with the cross-check next to it.

## 11.4 Amendment to the selection rule, before any holdout look of this round (15:17 UTC)

`hypothesis.md` rule 2 said: submit each eligible signal once, at the eligible horizon with the lowest p-value.
The lowest p-values are the artefacts above (it would send eap_annual at 42 and both peer signals at 63). Changed
to what the skill prescribes for choosing a horizon, using the mechanism ranges written in `hypothesis.md` before
the scan:

> A signal with an eligible pair is submitted once: at the eligible horizon **inside its mechanism range** with
> the lowest p-value; if none of its eligible horizons is inside the range, at the eligible horizon nearest to it.

Eligibility itself (rule 1) is unchanged: it is the backend's own rule applied to the tuning period.

| Signal | Mechanism range | Eligible horizons | Submitted at | Tuning corr | p (harness) | t, non-overlapping |
|---|---|---|---|---|---|---|
| beta_252 | 21-63 | all | **63** | +0.233 | 0.004 | 2.25 |
| ivol_252 | 21-63 | all | **42** | +0.166 | 0.003 | 2.60 |
| eap_annual | 5-10 | all | **5** | +0.025 | 0.015 | 2.20 |
| peer_r21 | 5-21 | 10, 21, 42, 63 | **21** | -0.048 | 0.017 | -1.68 |
| peer_r5 | 1-5 | 21, 42, 63 | **21** (nearest) | -0.030 | 0.001 (too low, see 11.3) | -0.99 |

What I know and did not use: at 21 sessions beta and IVOL failed the holdout in round 10 (looks 7 and 8), peer
reversal with a 21-session lag failed at 21 (look 9), EAP v3 failed at 5 (look 6). The rule sends two signals to a
horizon that has, in effect, been looked at before (eap_annual at 5, peer_r21 at 21); they are rebuilt models, so
the numbers may differ, and the earlier results are reported next to the new ones.

## 11.5 Fitted models across horizons (15:26 UTC)

`ml_walkforward.py`, as pre-registered: 19 ranked features (built through the harness), target = rank of the
h-session return, expanding walk-forward over 6 quarterly folds 2023 Q3 .. 2024 Q4 with h sessions left out
before each fold; LSTM on 63-session sequences of return, range and relative volume (hidden 16, 3 seeds).
Out-of-fold forecasts beta-neutralised and scored with the harness's functions. Corr / p / folds agreeing:

| Model | h=1 | h=5 | h=10 | h=21 | h=42 | h=63 |
|---|---|---|---|---|---|---|
| Ridge (lambda 100) | +0.003 / 0.63 / 4 of 6 | +0.010 / 0.44 / 4 | +0.007 / 0.70 / 5 | +0.003 / 0.91 / 3 | +0.012 / 0.18 / 5 | +0.005 / 0.31 / 3 of 5 |
| XGBoost depth 2 | +0.003 / 0.61 / 4 | +0.004 / 0.74 / 3 | +0.002 / 0.93 / 2 | -0.008 / 0.75 / 3 | +0.006 / 0.84 / 3 | -0.008 / 0.81 / 1 of 5 |
| XGBoost depth 3 | +0.001 / 0.87 / 4 | -0.006 / 0.64 / 3 | -0.010 / 0.62 / 4 | +0.004 / 0.89 / 3 | +0.007 / 0.79 / 3 | -0.003 / 0.92 / 2 of 5 |
| LSTM | - | -0.011 / 0.36 / 5 | - | -0.040 / 0.11 / 3 | - | +0.000 / 0.99 / 2 of 5 |
| Average | +0.002 / 0.74 / 4 | -0.002 / 0.86 / 3 | +0.001 / 0.94 / 3 | -0.018 / 0.51 / 3 | +0.011 / 0.45 / 3 | -0.003 / 0.90 / 3 of 5 |

27 variants, none eligible (best p 0.11, the LSTM at 21 sessions, with folds split 3 to 3). As in rounds 2, 3, 5
and 10, at 5 and 21 sessions and now at every horizon: the fitted models find nothing that lasts into the next
quarter. Nothing is refitted or submitted.

## 11.6 Final selection, before the holdout (15:26 UTC)

Variants on the tuning period in this round: 144 (signals x horizons) + 27 (fitted) = **171**. Five models go
to the holdout and the backend, each once. Standalone scripts in `models/`, calibrated with
`optimize.py --calibrate slope` (grid: window 252 only; nothing is searched). Each reproduces its scan
correlation to six decimals.

| Model | Signal | Horizon | Lookback | Tuning corr | Blocks | Calibrated slope |
|---|---|---|---|---|---|---|
| beta_252d | beta_252 | 63 | 253 | +0.2325 | +0.46 / +0.15 / +0.21 / +0.09 | +3.232 |
| ivol_252d | ivol_252 | 42 | 253 | +0.1656 | +0.32 / +0.15 / +0.15 / +0.05 | +1.929 |
| earnings_season_flag | eap_annual | 5 | 345 | +0.0253 | +0.013 / +0.066 / +0.006 / +0.019 | +0.303 |
| peer_return_21d | peer_r21 | 21 | 253 | -0.0482 | -0.052 / -0.031 / -0.038 / -0.070 | -0.382 |
| peer_return_5d | peer_r5 | 21 | 253 | -0.0303 | -0.039 / -0.015 / -0.017 / -0.047 | -0.240 |

Check of the announcement detection without returns: for ORCL and WMT all four detected days of 2023 are real
announcement days, for JPM three of four, for AAPL two, for XOM none (its largest volume days were other news).
The flag is a noisy proxy, as in round 8. About 20 names are flagged on a date in season; a third of all dates
(the last month of each quarter) have no flag.

Expectations, written before the looks:
- With no skill, each of the five has a 5% chance of passing: about 0.25 chance passes expected in this round, on
  top of nine earlier failed looks at the same calendar period.
- beta_252d and ivol_252d: the tuning relation is a rising market paying for risk (2023-24); both failed at 21
  sessions in round 10 with the same sign and a fifth of the size. At 63 and 42 sessions the holdout is worth
  only about 7 and 11 independent periods. I expect failure by p-value; a pass would need checking against 11.3.
- earnings_season_flag at 5 and peer_return_21d at 21 repeat, as rebuilt models, earlier looks that failed
  (-0.003 and -0.001). I expect failure.
- peer_return_5d at 21: new. Tuning evidence borderline (t about -2 once the overlap is allowed for properly).

## 11.7 Holdout looks and backend answers (15:27-15:29 UTC)

One `backtest.py oos` run per model (look-ahead check passed, no failed dates, speed fine for all five), then
`backtest.py register --environment alpha1` for each, whatever the local result, as the user asked. Nothing was
changed between the look and the submission. Declared share 100%.

| # | Model | Horizon | Holdout forecast dates | Tuning corr | Holdout corr | Local p / eff. dates | Backend p / eff. dates | Backend |
|---|---|---|---|---|---|---|---|---|
| 10 | beta_252d | 63 | 2025-01-02 .. 2026-09-14 (425) | +0.233 | **+0.158** | 0.108 / 15 | 0.278 / 7.7 | NOT_QUALIFIED |
| 11 | ivol_252d | 42 | 2025-01-02 .. 2026-10-13 (446) | +0.166 | **+0.085** | 0.243 / 18 | 0.325 / 11.6 | NOT_QUALIFIED |
| 12 | earnings_season_flag | 5 | 2025-01-02 .. 2026-12-04 (483) | +0.025 | **-0.003** | 0.748 / 117 | 0.748 / 97 | NOT_QUALIFIED |
| 13 | peer_return_21d | 21 | 2025-01-02 .. 2026-11-11 (467) | -0.048 | **+0.001** | 0.961 / 65 | 0.961 / 23 | NOT_QUALIFIED |
| 14 | peer_return_5d | 21 | 2025-01-02 .. 2026-11-11 (467) | -0.030 | **+0.000** | 0.983 / 221 | 0.984 / 23 | NOT_QUALIFIED |

Request ids `quant-<model>-2026-12-14`; bundle hashes: beta_252d 69adf900..., ivol_252d 7e8a6a32...,
earnings_season_flag ee4e4ebd..., peer_return_21d c55a25e1..., peer_return_5d 45732f07... The backend's
correlations, dates and forecast counts equal the local ones exactly. **Nothing was stored; the alpha
repository is still empty.**

Reading:
- **beta_252d, ivol_252d.** Same sign as on the tuning period and a sizeable correlation (0.16 and 0.09), but
  two years of holdout hold fewer than 8 and 12 separate 63- and 42-session periods, and the relation is not
  steady enough across them: a model with no skill gets this far 28% and 32% of the time. This is the
  market-direction relation of rounds 7 and 10 again (round 10, 21 sessions: +0.02 and +0.04, p 0.81 and 0.54). A
  longer horizon makes the correlation larger and the evidence thinner by the same factor; the t-statistic of a
  slow signal does not depend on the horizon (11.3), so no other horizon would decide differently.
- **earnings_season_flag.** No relation out of sample (-0.003), the same as EAP v3 at 5 sessions in round 8
  (-0.003). Two independent builds of the idea, the same answer.
- **peer_return_21d, peer_return_5d.** Nothing out of sample (+0.001, +0.000), the same as round 10's peer
  reversal (-0.001). The tuning relation (-0.05, -0.03) was chance.
- No model failed for its sign. The two with a negative tuning correlation went to the backend like the others.

**The backend's chance figure is stricter than the local script's.** For the same forecasts the backend reports
fewer effective dates (never more than the holdout's span divided by the horizon: 7.7, 11.6, 97.4, 23.2, 23.2)
and, at 42 and 63 sessions, a larger p-value (0.28 against 0.11; 0.32 against 0.24). The plugin's
`alpha_harness.py` does not have that limit, so "qualifies" from the local script is not a safe prediction of the
backend's answer at long horizons, and the tuning p-values of 11.2 are too low for the same reason. With the
backend's limit the peer signals would not have been eligible on the tuning period at all (p about 0.10 and
0.34, as the non-overlapping cross-check of 11.3 said). The backend's version removes the artefact described in
11.3; the scripts in the plugin should be brought in line with it.

## 11.8 Stopping (15:31 UTC)

Not done, deliberately: the five signals have 20 more eligible (signal, horizon) pairs on the tuning period (beta
and IVOL at five other horizons each, the earnings flag at five, peer_return_21d at three, peer_return_5d at two).
Sending them now would be choosing the horizon after seeing the holdout. For beta and IVOL the evidence does not
depend on the horizon; for the other three the holdout correlation is zero. The 19 signals and 27 fitted models
without any relation on the tuning period were not sent either: a pass there would be chance.

## 11.9 Updated totals

| | Rounds 1-10 | Round 11 | Total |
|---|---|---|---|
| Candidates on tuning data | 154 (+~20 offline) | 171 (144 signal x horizon, 27 fitted) | 325 (+~20) |
| Holdout looks (2025-01-02 onwards) | 9 | 5 | 14 |
| Backend submissions | 2 | 5 | 7 |
| Registered models | 0 | 0 | **0** |

Holdouts used on the 100-name universe, 2025-01-02 onwards: 5 sessions 2 looks (EAP v3, earnings_season_flag);
21 sessions 5 looks (beta, IVOL, peer reversal, peer_return_21d, peer_return_5d); 42 sessions 1 (ivol_252d);
63 sessions 1 (beta_252d). The same calendar period has now been looked at 14 times, with three universes.

## 11.10 Files (`quant-research/alpha1_multih/`)

| File | Contents |
|---|---|
| `hypothesis.md` | the plan of this round, written before any result |
| `signals_model.py`, `scan.py`, `scan_results.json` | the 24 signals, the horizon scan (set `LEAP4_QUANT_SCRIPTS` to the folder of the skill's scripts), its results |
| `robust.py`, `scan_robust.json` | cross-check of the chance figure (11.3) |
| `features_model.py`, `build_features.py`, `ml_walkforward.py`, `ml_results_*.json`, `lstm_run.log` | fitted models |
| `models/<name>.py`, `.params.json`, `.optimize.json` | the five submitted models, parameters, calibration reports |
| `models/<name>.oos.json`, `.bundle.json`, `.backend.json` | local holdout result, bundle, the backend's answer |
| `data.journal.jsonl` | the harness's record of the five holdout looks |
| `research_log_rounds1-10.md` | the consolidated log of rounds 1-10, unchanged |

`data.json` and `fc/` (forecasts, feature panel) are not kept; `get_research_data` and the scripts rebuild them.
