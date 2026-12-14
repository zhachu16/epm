# Quant research log: alpha1 (leap4trading)

Consolidated on 2026-12-14 at the user's request. Every test below is labelled with the horizon setting
(`quant.horizon_sessions`, the forecast horizon in trading sessions) it ran under, with the universe and the
promotion rule in force. Entries from 2026-12-11 onward keep the wording they had when they were written;
rounds 1-6 are summarised from their own folders (paths at the end).

**Outcome so far: 10 rounds, 154 candidates on tuning data, 9 holdout looks, nothing registered.**

---

## 1. Settings at each stage

| Date | Rounds | Mode | **Horizon** | Universe (declared basket) | Promotion rule | Split |
|---|---|---|---|---|---|---|
| 2026-12-10 | 1-2 | unsupervised | **5 sessions** | 6 names: AAPL, AMD, AVGO, MSFT, NVDA, TSM | corr >= 0.03, positive, one-sided p <= 0.05, >= 60 dates, >= 300 forecasts | trained_through 2024-12-31 |
| 2026-12-11 | 3 | unsupervised | **5 sessions** | 35 names (13F most-held / most-bought list) | same as rounds 1-2 | 2024-12-31 |
| 2026-12-11 | 4 | unsupervised | **5 sessions** | 35 names | abs(corr) >= 0.01, either sign, two-sided p <= 0.05, >= 60 dates, >= 300 forecasts | 2024-12-31 |
| 2026-12-11 | 5-6 | supervised | **5 sessions** | 35 names | as round 4 | 2024-12-31 |
| 2026-12-11 | 7-9 | unsupervised | **5 sessions** | 100 names: December 2021 S&P 100 members with data, plus APH, CRWD, MU (BK has no data: 99 usable) | as round 4 | 2024-12-31 |
| 2026-12-14 | 10 | unsupervised | **21 sessions** | the same 100 names (99 usable) | as round 4 | 2024-12-31 |

- All baskets are declared (chosen with hindsight); declared share 100% in every test.
- Data: daily adjusted OHLCV from the backend (provider yfinance), 2021-12-03 .. 2026-12-10 (round 10: 2021-12-06 ..
  2026-12-11).
- For reference only (no test was run against it): prod is at horizon 5 sessions with min_oos_corr 0.031.

---

## 2. Holdout ledger (every look)

A holdout is one universe at one horizon over 2025-01-02 onwards; each allows at most three models. "Eff. dates" is
the harness's count of independent dates (overlapping horizons and co-moving stocks allowed for).

| # | Date | Round | **Horizon** | Universe | Holdout forecast dates | Model | Holdout corr | p (two-sided) | Dates / forecasts | Eff. dates | Result |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-12-10 | 1 | **5** | 6 names | 2025-01-02 .. 2026-12-03 | Ridge v2 (reversal, 1-month, momentum) | -0.0015 | 0.95 | 482 / 2,892 | - | fail |
| 2 | 2026-12-10 | 2 | **5** | 6 names | 2025-01-02 .. 2026-12-03 | Residual momentum (12-1, market-adjusted) | +0.0225 | 0.55 | 482 / 2,892 | - | fail |
| 3 | 2026-12-11 | 3 | **5** | 35 names | 2025-01-02 .. 2026-11-10 | XGBoost (vol-scaled, depth 1, 200 trees) | -0.0249 | 0.12 | 461 / 16,135 | - | fail |
| 4 | 2026-12-11 | 4 | **5** | 35 names | 2025-01-02 .. 2026-12-03 | Moving-average distance 21/200 vs SPY | +0.0174 | 0.60 | 482 / 16,870 | - | fail |
| 5 | 2026-12-11 | 6 | **5** | 35 names | 2025-01-02 .. 2026-12-03 | Residual momentum after 5 PCA factors (W252, K5, L10) | -0.0140 | 0.41 | 482 / 16,870 | 108 | fail |
| 6 | 2026-12-11 | 8 | **5** | 100 names | 2025-01-02 .. 2026-12-03 | Earnings announcement premium v3 | -0.0026 | 0.81 | 482 / 47,718 | 105 | fail |
| 7 | 2026-12-14 | 10 | **21** | 100 names | 2025-01-02 .. 2026-11-11 | risk_beta_252d (higher beta, higher forecast) | +0.0221 | 0.81 | 467 / 46,233 | 19 | fail; backend NOT_QUALIFIED |
| 8 | 2026-12-14 | 10 | **21** | 100 names | 2025-01-02 .. 2026-11-11 | risk_ivol_252d (higher IVOL, higher forecast) | +0.0403 | 0.54 | 467 / 46,233 | 19 | fail; backend NOT_QUALIFIED |
| 9 | 2026-12-14 | 10 | **21** | 100 names | 2025-01-02 .. 2026-11-11 | Peer reversal (10 peers, 21-day lag) | -0.0008 | 0.97 | 467 / 46,233 | 51 | fail; not submitted |

Look 3 ran under the old rule (corr >= 0.03, positive); it fails under either rule. Every look passed the
harness's look-ahead check.

**Holdouts used**

| Holdout | **Horizon** | Looks used | Left |
|---|---|---|---|
| 6 names, 2025-01-02 on | **5** | 2 | universe no longer in use |
| 35 names, 2025-01-02 on | **5** | 3 | 0 |
| 100 names, 2025-01-02 on | **5** | 1 | 2, but alpha1 is now at horizon 21, so a 5-session model cannot be registered there |
| 100 names, 2025-01-02 on | **21** | 3 | 0 |

**Backend submissions:** 2, both at horizon 21 sessions (looks 7 and 8), both NOT_QUALIFIED with the same numbers
as the local test. **Registered models: none.**

---

## 3. Rounds 1-4 (2026-12-10 / 11, unsupervised): horizon 5 sessions

Source: `quant_research_summary.md` (user upload). Universe rounds 1-2: 6 names; rounds 3-4: 35 names. Validation inside
the tuning period: fold A = fit to mid-2023, test 2023 H2; fold B = fit to end-2023, test 2024.

| Round | Model (horizon 5) | Tuning / validation (fold A / fold B) | Holdout (horizon 5) | Outcome |
|---|---|---|---|---|
| 1 | Ridge v1: 3 return features + idiosyncratic vol, 6 settings | corr 0.013; vol weight opposite the published effect on 21/21 dates | not tested | design flaw, dropped |
| 1 | Ridge v2: 3 return features, lambda 10, 252-day window | corr 0.006, p 0.42 | -0.0015, p 0.95 | fail |
| 2 | XGBoost, 4 settings | A -0.020..-0.058; B -0.005..+0.026 | not tested | overfitting |
| 2 | LSTM, 2 sizes, 5-seed ensembles | A -0.038, -0.061 | not tested | overfitting |
| 2 | XGBoost + LSTM average | -0.030 / +0.009 | not tested | - |
| 2 | Residual momentum, 2 settings | +0.028 / +0.107; tuning corr 0.070, p 0.013 | +0.0225, p 0.55 | fail (lost ~2/3 of its strength) |
| 2 | Cross-asset news, 4 settings | negative everywhere | not tested | - |
| 3 | Ridge (base, vol-scaled), 8 settings | best -0.013 / -0.015 and +0.009 / -0.026 | not tested | unstable |
| 3 | XGBoost (base, vol-scaled), 8 settings | only vol-scaled depth 1, 200 trees positive on both: +0.003 / +0.005 | -0.0249, p 0.12 | fail |
| 3 | LSTM, 126- and 63-day paths, 4 settings | A -0.007..-0.021, B positive | not tested | unstable |
| 4 | Moving-average distance, 8 settings; chosen 21/200 vs SPY | 200-day settings positive on both folds (21/200: +0.020 / +0.043) | +0.0174, p 0.60 | fail (stable sign, far too weak) |

Candidates on tuning data: round 1: 12; round 2: 13; round 3: 20; round 4: 8 (53).

---

## 4. Round 5 (2026-12-11, supervised): horizon 5 sessions, 35 names

**Idea (user):** differences between moving averages over several horizons, plus volume and volatility, as features for
XGBoost or an LSTM. Pre-registered in `alpha1_mad_ml/hypothesis.md`; split 2024-12-31.

Features (ranked per date): ln MA5/MA21, MA21/MA63, MA63/MA200 of price relative to SPY; volume 5/63 days (own history,
up to t-1); 21-day volatility; vol21/vol126. Target: rank of the 5-session return. Folds A (fit to 2023-06-30, test
2023 H2) and B (fit to 2023-12-31, test 2024).

| Candidate (horizon 5) | Fold A corr | Fold B corr |
|---|---|---|
| XGB depth 1, 50 trees | -0.042 | +0.028 |
| XGB depth 1, 150 | -0.030 | +0.022 |
| XGB depth 2, 50 | -0.026 | +0.021 |
| XGB depth 2, 150 | -0.031 | +0.012 |
| Ridge lambda 1 | -0.038 | +0.032 |
| Ridge lambda 100 | -0.042 | +0.031 |
| Ridge lambda 1000 | -0.045 | +0.027 |

No candidate positive on both folds: refuted on the tuning period, **no holdout look**. Each feature alone changes sign
between half-years (mean rank IC by half-year, horizon 5: e.g. MA5/MA21 +0.101, +0.060, -0.105, +0.026, -0.050).
Candidates: 7.

---

## 5. Round 6 (2026-12-11, supervised): horizon 5 sessions, 35 names

**Hypothesis:** after removing K PCA factors of the basket's daily returns (window W), the residual move over the last L
sessions reverses. Grid W {126, 252} x K {1, 3, 5} x L {5, 10}; K = 1 as control. Pre-registered in
`alpha1_resrev/hypothesis.md`. Tuning 2023-01-03 .. 2024-12-23 (497 dates).

| W / K / L (horizon 5) | Tuning corr | Half-year blocks | p |
|---|---|---|---|
| 126 / 1 / 10 | -0.035 | -0.115, +0.004, +0.060, -0.066 | 0.17 |
| 252 / 5 / 10 | -0.020 | -0.016, -0.008, -0.023, -0.028 | 0.14 |
| 126 / 3 / 10 | -0.017 | -0.013, -0.012, -0.017, -0.023 | 0.19 |
| 252 / 3 / 10 | -0.010 | -0.001, -0.003, -0.006, -0.023 | - |

All 12 settings had the opposite sign (continuation, not reversal). With the user's approval the reversed version
(252 / 5 / 10, calibrated slope -0.0862) took the third and last look on the 35-name holdout (ledger #5): **-0.0140,
p 0.41**, the opposite sign to tuning. Candidates: 12.

---

## 6. Rounds 7-9 (2026-12-11, unsupervised): horizon 5 sessions, 100 names

*Entries as written on 2026-12-11; horizon labels added.*

**Mode change.** The user switched to unsupervised: "keep trying, researching, updating the hypothesis until
you have a model that passes the test".

**Rules I keep, regardless of how many ideas are tried:**
- The split stays at `trained_through = 2024-12-31` for everything on the 100-name universe (pre-registered in
  `alpha1_ff/hypothesis.md` before any data on that universe existed).
- Ideas, variants and parameter searches on the tuning period are unlimited. Every one is counted here.
- The 100-name holdout (2025-01-02 onwards) gets **at most three models**, the skill's limit for unsupervised
  mode. A model goes to the holdout only if it is stable on the tuning period: the same sign in at least 3 of 4
  half-year blocks, positive in 2023 H2 and in 2024, a sensible mechanism, and a tuning p-value that is not
  embarrassing. If three looks fail, I stop and report; I do not take a fourth.
- Reason: with 20 tries on one holdout, a chance pass at p = 0.05 becomes more likely than not. A model that
  passes that way would be registered in the shared alpha repository and could trade in prod.
- If a model qualifies, I register it (unsupervised mode), then report.

**Universe.** The user set `quant.declared_universe` in alpha1 to 100 names: the December 2021 S&P 100 members that
have data (WBA has none and was dropped), plus APH, CRWD and MU from the current basket. AMD was dropped to fit
the limit of 100.

**Data (17:00 UTC), horizon 5 sessions.** 100-name file pulled with SPY, IWM, IWD, IWF, MTUM, QUAL, USMV and ^VIX as
context. BK has no data from the provider (99 usable names). No unadjusted spin-off jumps; every one-day move beyond
20% is an earnings day (volume 2-17x its 63-day mean).

### Round 7: Fama-French-style factor models (horizon 5 sessions)

Pre-registered in `alpha1_ff/hypothesis.md`. Tuning 2023-01-03 .. 2024-12-23, 497 dates, 4 half-year blocks.

| Candidate (horizon 5) | corr | blocks | verdict |
|---|---|---|---|
| Factor momentum W252 J63 | -0.021 | -0.012, -0.071, +0.024, -0.020 | wrong sign, not eligible |
| Factor momentum (3 others) | -0.010..+0.009 | flips | noise |
| Low beta W252 / W126 | -0.078 / -0.068 | all 4 negative | reversed; see below |
| Low IVOL W252 / W126 | -0.056 / -0.052 | all 4 negative | reversed; see below |

Low beta / low IVOL: the reversed sign is the 2023-24 bull market. The per-date IC of the low-beta signal has
correlation -0.68 with SPY's 5-day return (IC -0.21 in up weeks, +0.16 in down weeks; 64% up weeks). A
high-beta tilt is a bet on the market rising, not a cross-sectional forecast. It would pass a holdout only if the
market rose strongly there, and I know roughly how 2025 went, so choosing it would be look-ahead. **Rejected,
no holdout look.** (Tuning p-values at horizon 5, computed 2026-12-14: low beta W252 p 0.025, W126 p 0.057; low IVOL
W252 p 0.024, W126 p 0.042. See round 10 for their re-test at horizon 21.)

**Design rule from here on:** every signal is made beta-neutral (cross-sectional regression on market beta, residual
kept). That removes the market-direction channel and its noise from the per-date evidence.

### Round 8: earnings announcement premium (horizon 5 sessions)

`alpha1_eap/`; pre-registered in its `hypothesis.md`. All numbers below are 5-session returns.
- Detection check without returns: largest relative-volume day per quarter = announcement; 3.5-4 per stock-year.
- v1 (pre-registered grid, 6 settings): all positive, +0.015..+0.021; annual cue s=3: +0.020, p 0.066, 4/4 blocks.
- Diagnosis: actual announcers earn only +0.17% more over 5 days (perfect timing would give corr 0.013). On-schedule
  announcers (flagged) earn +0.60% (median +0.34%); off-schedule announcers -0.02% (median -0.59%).
- v2 (graded cues, quarterly cue, real-time "already reported" filter, 6 settings): no gain (+0.017..+0.020). The
  offline "ideal" filter (0.027) was a look-ahead artefact: it used the coming announcement to discard recent bumps.
- Adjacent-week cues (offline, 9 variants): only noise.
- MAD 21/200 relative SPY on 100 names, beta-neutral (round-4 spec, no tuning): corr +0.0002, p 0.99. Its earlier
  stability came from the hand-picked 35 names. Not usable.
- Season split (offline, 5 buckets of days after calendar quarter end): flag corr +0.04..+0.05 in days 0-55,
  -0.02 in days 55-100. Matches Gutierrez et al. 2024 and Savor & Wilson 2016 (premium in the main season, early
  reporters). Cut fixed by an outside anchor, the 10-K deadline: **season_days = 60**; 45 and 55 as sensitivity only.
- **v3** (annual cue s=3, season <= 60 days, beta-neutral): tuning corr **+0.029**, t 2.83, p 0.006, blocks +0.037 /
  +0.045 / +0.004 / +0.032. 7 of 8 quarters positive. Winsorised 1%: +0.028; without top-10 contributions: +0.026.
  Rule-based 65 names +0.022 (p 0.055) vs hindsight 35 names +0.041: the hindsight names flatter it.
  Sensitivity: season 55 +0.027, 45 +0.023.

**Decision (holdout look 1 of 3 on the 100-name, 5-session holdout):** v3 with slack 3, season_days 60, slope from
calibration, lookback 800, context SPY. It meets every criterion set in advance (same sign on 4/4 blocks, positive
in 2023 H2 and 2024, tuning p 0.006, mechanism from the literature). Expected holdout correlation lower than tuning
(selection among ~24 harness candidates plus ~20 offline variants, and the 35 hindsight names flatter it); a pass
needs about +0.021.

**Holdout look 1 (EAP v3, horizon 5 sessions): corr -0.0026, p 0.81, 482 dates / 47,718 forecasts, 105 effective
dates, look-ahead check passed.** Not supported. Not modified or re-tested; holdout breakdown deliberately not
examined (it would inform the remaining looks).

**Lesson and stricter bar for looks 2 and 3.** About 45 variants were tried on the tuning period before look 1; a best
tuning p of 0.006 is only modestly better than the minimum of 45 null p-values (about 0.02). From here a model goes to
the holdout only if its tuning t-statistic is at least 3.3 (about Bonferroni for 50 tries), it has the same sign on
4/4 half-year blocks, and it is significant on the 65 rule-based names alone. Otherwise I stop without using the
remaining looks.

### Round 9: screen of documented anomalies (horizon 5 sessions)

`alpha1_screen/`; published definitions and signs, beta-neutral, no tuning. Tuning corr (horizon 5): 12-1 momentum
+0.010; residual momentum +0.004; 52-week high -0.000; 1-week reversal -0.002; 1-month reversal -0.003; equal-weight
composite of all eight -0.005; overnight attention reversal -0.010 (4/4 blocks wrong sign); lottery MAX -0.011 (4/4
wrong sign); abnormal volume -0.011. Peer signals (10 most correlated names): peer momentum 21d -0.021 (4/4 negative,
t -1.45, p 0.15), others smaller. Volume-conditioned momentum (Conrad, Hameed & Niden 1994; Medhat & Schmeling 2022):
+0.009 (21d), +0.006 (5d). None near the bar.

**Stopping decision (horizon 5).** 38 candidates in the harness on the 100-name tuning period (round 7: 8; round 8: 16;
round 9: 15) plus about 20 offline checks. Under no predictability at all, the largest |t| among ~40 tries is expected
around 2.5-2.8; the best was 2.83 (EAP v3, which then failed the holdout) and every other one was below 1.9. The
search as a whole is consistent with noise. No candidate meets the bar for looks 2 and 3, so they stay unused: a
look on a candidate at t of about 1.5 is a lottery ticket, and a lucky pass would be registered in the shared alpha
repository. **Nothing registered.**

---

## 7. Round 10 (2026-12-14, unsupervised): horizon 21 sessions, 100 names

*Entries as written on 2026-12-14; horizon labels added.*

**Setting.** The user changed `quant.horizon_sessions` in alpha1 to 21 (confirmed: data and model list report 21).
New data file `alpha1_h21/data.json` (as of 2026-12-11; 100 declared names, BK without data; context SPY, QQQ,
IWM, IWD, IWF, ^VIX, TLT, HYG). 1,239 matured forecast sessions.

**Split, fixed before any 21-session result:** trained_through stays 2024-12-31. Holdout 2025-01-02 onwards, about
470 dates, worth only about 22 independent dates at this horizon. This is a new holdout (new target); at most three
models on it. The same calendar period was used before at 5 sessions (1 look on 100 names, 3 on 35 names).

**User instructions (2026-12-14):** (1) try LSTM and XGBoost on OHLCV features, and cross-sectional data; (2) do
not reject a large-magnitude negative IC (the ensemble learns the sign); (3) submit to the backend earlier
candidates with a low p-value and a large negative IC.

**Earlier candidates meeting (3):** only round 7's risk signals, found at **horizon 5 sessions**: low beta W252 corr
-0.078, p 0.025; low IVOL W252 -0.056, p 0.024 (W126: -0.068 / p 0.057 and -0.052 / p 0.042). They had been rejected
because their correlation follows the market's direction (IC vs SPY 5-day return -0.68), not for their sign. The
user has made the call; that caveat goes with the submission. Cross-sectional correlation between the two signals
is about 0.59. A 5-session model cannot be registered in alpha1 any more (horizon check), so both are re-checked and
calibrated at **21 sessions**, with SPY-only definitions (`alpha1_h21/model_risk.py`: beta and market-model residual
volatility over 252 sessions).

**Risk signals at horizon 21 sessions (tuning 2023-01-03..2024-11-29, 481 dates):** low beta W252 corr -0.146, t -2.38,
p 0.025 (27 effective dates), blocks -0.29/-0.09/-0.15/-0.08; low IVOL W252 corr -0.121, t -2.72, p 0.011
(30 effective dates), blocks -0.22/-0.10/-0.10/-0.05. Both meet the user's criterion. **Decision:** submit both
(holdout looks 1 and 2 of 3 on the 21-session holdout), calibrated slopes negative (higher risk, higher forecast).
Look 3 is kept for the LSTM/XGBoost work. Caveat stated in the manifests: the relation follows the market's
direction.

**21-session holdout looks 1 and 2 (horizon 21; submitted to the backend at the user's instruction):**

| # | Model (horizon 21) | Local holdout corr / p | Backend | Result |
|---|---|---|---|---|
| 1 | risk_beta_252d (higher beta, higher forecast) | +0.0221 / 0.81 | NOT_QUALIFIED (same numbers, 467 dates, 19 effective) | fail |
| 2 | risk_ivol_252d (higher IVOL, higher forecast) | +0.0403 / 0.54 | NOT_QUALIFIED (same numbers) | fail |

Same sign as tuning, magnitude collapsed (0.146 -> 0.022; 0.121 -> 0.040). Nothing stored. One look left on the
21-session holdout, reserved for the LSTM/XGBoost model.

**LSTM / XGBoost on OHLCV and cross-sectional features (horizon 21; `alpha1_h21/hypothesis_ml.md`, pre-registered).**
27 stock features ranked across the basket, 9 market-context features, LSTM on 63-day daily sequences; target
= rank of the 21-session market-adjusted return; forecasts beta-neutral. Walk-forward, expanding window, 6
quarterly folds 2023 Q3 .. 2024 Q4, scored with the harness at horizon 21:

| Model (horizon 21) | OOF corr | p | eff. dates | folds |
|---|---|---|---|---|
| M0 ridge | -0.020 | 0.43 | 25 | -0.05 +0.03 -0.11 +0.03 +0.01 -0.06 |
| M1 XGBoost d2 | -0.035 | 0.21 | 22 | +0.01 -0.03 -0.09 +0.05 -0.01 -0.17 |
| M2 XGBoost d3 | -0.029 | 0.22 | 27 | +0.01 -0.03 -0.06 +0.04 -0.02 -0.15 |
| M3 LSTM | -0.019 | 0.54 | 20 | +0.03 +0.05 -0.15 +0.07 -0.00 -0.15 |
| M4 average | -0.032 | 0.34 | 18 | +0.03 +0.01 -0.14 +0.08 -0.01 -0.19 |

No model meets the pre-registered bar (p <= 0.10 fails for all; XGBoost d2 closest). All are negative out of fold:
what they learn reverses in the following quarter.

**Univariate scan of the 27 features (horizon 21, tuning, beta-neutral, no fitting):** best is peer_r21 (mean 21-day
return of the 10 most correlated names): corr -0.043, t -2.17, p 0.035, 49 effective dates, 4/4 half-years negative;
it is the best of 27 (the expected best p of 27 noise features is about 0.036). Spec fixed in round 9 (k 10, lag 21;
same sign at horizon 5, -0.021). Neighbours k {5,10,20} x lag {10,21,42}: all nine negative on all 4 blocks
(-0.028..-0.045). Winsorised 1%: -0.043. 65 rule-based names -0.048 (p 0.067); 35 hindsight names -0.045. 6/8 quarters
negative. Fragile: without its 5 most helpful names (AIG, USB, MET, NVDA, CVS) -0.026, p 0.20.

**Decision (21-session holdout look 3 of 3, the last):** peer reversal (model_peerrev.py, k 10, lag 21, calibrated
slope negative). Reason: best-supported candidate of the round (beats every ML model on tuning evidence), meets the
user's criterion (low p, large negative IC). Expected: weaker out of sample; a pass needs about its full tuning
strength.

**21-session holdout look 3 (horizon 21; peer reversal k 10, lag 21): corr -0.0008, p 0.97, 467 dates, 51 effective
dates, look-ahead check passed.** Not supported. Not submitted: below the 0.01 size threshold, and the backend
reproduced the local numbers exactly for looks 1 and 2. **The 21-session holdout (2025-01-02 onwards) is now used up
(3 models).**

| # | Model (horizon 21) | Holdout corr | p | Backend | Result |
|---|---|---|---|---|---|
| 1 | risk_beta_252d | +0.0221 | 0.81 | NOT_QUALIFIED | fail |
| 2 | risk_ivol_252d | +0.0403 | 0.54 | NOT_QUALIFIED | fail |
| 3 | peer reversal (k 10, lag 21) | -0.0008 | 0.97 | not submitted | fail |

Candidates on the 21-session tuning period: 2 risk signals, 5 ML models (walk-forward), 27 univariate features,
9 peer settings (sensitivity) = 43.

---

## 8. Candidate counts

| Round | Date | **Horizon** | Universe | Idea | Candidates on tuning data | Holdout looks |
|---|---|---|---|---|---|---|
| 1 | 2026-12-10 | **5** | 6 | ridge on reversal / momentum | 12 | 1 |
| 2 | 2026-12-10 | **5** | 6 | XGBoost, LSTM, residual momentum, cross-asset | 13 | 1 |
| 3 | 2026-12-11 | **5** | 35 | ridge / XGBoost / LSTM, vol-scaled | 20 | 1 |
| 4 | 2026-12-11 | **5** | 35 | moving-average distance | 8 | 1 |
| 5 | 2026-12-11 | **5** | 35 | MA differences + volume + volatility (XGBoost, ridge) | 7 | 0 |
| 6 | 2026-12-11 | **5** | 35 | residual (PCA) reversal | 12 | 1 |
| 7 | 2026-12-11 | **5** | 100 | factor momentum, low beta, low IVOL | 8 | 0 |
| 8 | 2026-12-11 | **5** | 100 | earnings announcement premium | 16 (+~20 offline checks) | 1 |
| 9 | 2026-12-11 | **5** | 100 | anomaly screen, peer, volume-conditioned momentum | 15 | 0 |
| 10 | 2026-12-14 | **21** | 100 | risk signals, LSTM / XGBoost on OHLCV, univariate scan, peer reversal | 43 | 3 |
| **Total** | | | | | **154** (+~20 offline) | **9** |

---

## 9. Files

| Folder (under `quant-research/`) | Rounds | **Horizon** | Contents |
|---|---|---|---|
| `ridge_alpha1/`, `alpha1_u35/`, `alpha1_ma/` | 1-4 | 5 | from the earlier container; not in this repository (summary uploaded as `quant_research_summary.md`) |
| `alpha1_mad_ml/` | 5 | 5 | `hypothesis.md`, `model.py`, `train.py`, `report.md`, `validation.json` |
| `alpha1_resrev/` | 6 | 5 | `hypothesis.md`, `model.py`, `params.json`, `oos.json`, `report.md`, holdout journal |
| `alpha1_ff/` | 7 | 5 | `hypothesis.md`, `model_ffmom.py`, `model_char.py`, optimizer reports |
| `alpha1_eap/` | 8 | 5 | `hypothesis.md`, `model_v3.py`, `params_final.json`, `oos_v3.json`, diagnostics, holdout journal |
| `alpha1_screen/`, `alpha1_combo/` | 8-9 | 5 | anomaly screen, peer and volume-momentum models, MAD re-test |
| `alpha1_h21/` | 10 | 21 | `hypothesis_ml.md`, `model_risk.py`, `model_ml.py`, `model_peerrev.py`, walk-forward results, bundles, backend answers, holdout journal |
| `alpha1_rounds7-9_report.md`, `alpha1_round10_report.md` | 7-10 | 5 / 21 | round reports |

Research data files (`data.json`) are not committed; they can be downloaded again with `get_research_data`.
