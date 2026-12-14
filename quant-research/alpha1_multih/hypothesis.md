# Round 11: the earlier hypotheses, each at its own horizon

Written 2026-12-14, before any result of this round. Environment `alpha1` (sandbox), data as of 2026-12-11
(1,260 sessions from 2021-12-06; 100 declared names, BK without data; context SPY, QQQ, IWM, IWD, IWF, MTUM, USMV,
^VIX). Promotion rule of alpha1: |corr| >= 0.01, >= 60 dates, >= 300 forecasts, two-sided p <= 0.05.

## What changed since rounds 1-10

1. Each model declares its own horizon (1 to 63 sessions). Rounds 1-9 could only be scored at 5 sessions, round 10
   only at 21.
2. The ensemble weights are regression coefficients on standardised forecasts, so a model with a large, reliable
   negative correlation is used reversed. Sign is not a criterion anywhere in this round.

User instruction (2026-12-14): rerun the earlier hypotheses across horizons, do not disqualify a negative IC,
submit to the backend and let it decide, list the approved signals at the end.

## What stays fixed

- **Split:** `trained_through = 2024-12-31`, as in every earlier round. Nothing in this round is fitted, tuned or
  chosen on later data. Holdout: forecast dates from 2025-01-02 whose return has ended by 2026-12-11.
- **Signals:** the definitions and parameters of rounds 1-10 (published definitions; no parameter is re-tuned).
  The earlier code is not in this container, so each signal is rebuilt from the log's description; where the log
  leaves a detail open the choice is written below, before any result.
- **Design rule of round 7:** every signal except beta and IVOL themselves is made beta-neutral per date
  (cross-sectional regression on a constant and the 252-session beta to SPY, residual kept), then divided by its
  cross-sectional standard deviation and clipped at +/-3. Beta and IVOL are standardised only.
- **Start:** a forecast needs 252 daily returns (for beta), so every signal starts on about 2022-12-07.

## What is searched, and only on the tuning period

The horizon: **1, 5, 10, 21, 42, 63 sessions** for every signal. Each (signal, horizon) pair is one variant and is
counted.

## Signals (24)

| # | Name | Calculation at the close of t | From | Mechanism horizon | Expected sign |
|---|---|---|---|---|---|
| 1 | rev_5d | return t-5..t | rounds 1, 9; Lehmann 1990 | 1-5 | - |
| 2 | rev_21d | return t-21..t | rounds 1, 9; Jegadeesh 1990 | 5-21 | - |
| 3 | mom_12_1 | return t-252..t-21 | rounds 1, 9; Jegadeesh & Titman 1993 | 21-63 | + |
| 4 | resmom_12_1 | sum of market-adjusted daily returns (r - beta * r_SPY) over t-252..t-21, over their std * sqrt(n) | round 2, 9; Blitz, Huij & Martens 2011 | 21-63 | + |
| 5 | high52w | close / highest close of 252 sessions | round 9; George & Hwang 2004 | 21-63 | + |
| 6 | mad_21_200 | ln(MA21 / MA200) of price relative to SPY | round 4; Avramov, Kaplanski & Subrahmanyam 2021 | 21-63 | + |
| 7 | ma_5_21 | ln(MA5 / MA21) of price relative to SPY | round 5 | 5-10 | ? |
| 8 | ma_21_63 | ln(MA21 / MA63) of price relative to SPY | round 5 | 10-21 | ? |
| 9 | ma_63_200 | ln(MA63 / MA200) of price relative to SPY | round 5 | 21-63 | + |
| 10 | rvol_21 | std of 21 daily returns | round 5 | 21 | - |
| 11 | rvol_21_126 | std of 21 daily returns / std of 126 | round 5 | 5-21 | ? |
| 12 | abvol_5_63 | ln(mean volume t-5..t-1 / mean volume t-68..t-6), own history | rounds 5, 9; Gervais, Kaniel & Mingelgrin 2001 | 5-21 | + |
| 13 | pcares_252_5_10 | standardised daily returns of the basket over 252 sessions, 5 principal components removed, residual summed over the last 10 sessions | round 6; Avellaneda & Lee 2010 | 1-10 | - |
| 14 | beta_252 | OLS beta to SPY over 252 daily returns | rounds 7, 10; Frazzini & Pedersen 2014 | 21-63 | - |
| 15 | ivol_252 | std of the market-model residual over 252 daily returns | rounds 7, 10; Ang, Hodrick, Xing & Zhang 2006 | 21-63 | - |
| 16 | facmom_252_63 | loadings on IWM-SPY, IWD-IWF, MTUM-SPY, USMV-SPY (252-session regression with SPY) times each factor's 63-session return | round 7; Ehsani & Linnainmaa 2022 | 21-63 | + |
| 17 | eap_annual | 1 if the stock's announcement of a year ago (largest relative-volume day of its calendar quarter, relative volume = volume / mean of the 20 sessions before, over the basket's median that day) plus 252 sessions falls within t-2 .. t+h+3, and t is within 60 calendar days after a calendar quarter end; else 0. Beta-neutral, not rescaled | round 8 (v3: annual cue, slack 3, season 60); Frazzini & Lamont 2007; Savor & Wilson 2016 | 5-10 | + |
| 18 | overnight_21 | sum of ln(open / previous close) over 21 sessions | round 9; Lou, Polk & Skouras 2019; Berkman et al. 2012 | 5-21 | - |
| 19 | max_21 | highest daily return of 21 sessions | round 9; Bali, Cakici & Whitelaw 2011 | 21 | - |
| 20 | peer_r21 | mean 21-session return of the 10 names most correlated with the stock (252 daily returns) | rounds 9, 10; Moskowitz & Grinblatt 1999; Cohen & Frazzini 2008 | 5-21 | + (found - before) |
| 21 | peer_r5 | the same with the 5-session return | round 9 | 1-5 | + |
| 22 | volmom_21 | z(21-session return) x z(ln(mean volume t-21..t-1 / mean volume t-147..t-22)) | round 9; Medhat & Schmeling 2022; Conrad, Hameed & Niden 1994 | 21 | + |
| 23 | volmom_5 | z(5-session return) x z(abvol_5_63) | round 9 | 5 | + |
| 24 | comp8 | mean of the z-scores of 3, 4, 5, 12 (as is) and 1, 2, 18, 19 (reversed) | round 9 | 21 | + |

Not rebuilt as its own signal: round 1's ridge (three return features) and round 2's "cross-asset news" (code and
exact definition lost). The ridge is covered by the fitted models below, the cross-asset idea by 16, 20 and 21.

`eap_annual` is the one signal whose forecast depends on the horizon (the window it looks ahead over).

## Fitted models (rounds 2, 3, 5, 10)

Features: signals 1-13, 15, 18-21 and beta (raw, ranked across the basket per date). Target: rank of the
h-session return across the basket. Walk-forward, expanding window, 6 quarterly test folds 2023 Q3 .. 2024 Q4,
with h sessions left out between the last training date and the fold (training returns must have ended).
Models: ridge (lambda 100); XGBoost depth 2 and depth 3 (150 trees, learning rate 0.05, subsample 0.7); LSTM on
63-session sequences (market-adjusted return, high-low range, relative volume; hidden 16, 3 seeds); the average of
the three kinds. Horizons 1, 5, 10, 21, 42, 63 (LSTM: 5, 21, 63). Out-of-fold forecasts are beta-neutralised and
scored by the harness's own scoring functions.

## Which candidates go to the holdout and the backend

A mechanical rule, so that what I remember of the 2025-26 holdout (nine earlier looks, all failures, at 5 and 21
sessions) cannot steer the choice:

1. A (signal, horizon) pair is **eligible** when, on the tuning period, |corr| >= 0.01, the harness's two-sided
   p-value is <= 0.05 (the promotion rule itself, applied to the tuning period), and at least 3 of 4 consecutive
   blocks have the sign of the whole period. Sign is not looked at otherwise.
2. A signal with an eligible pair is submitted **once**, at the eligible horizon with the lowest p-value.
3. A fitted model is eligible on its out-of-fold forecasts by the same numbers, with at least 4 of 6 folds
   agreeing in sign; it is then refitted on the whole tuning period and submitted once.
4. Each submitted model: calibrate the slope on the tuning period (`optimize.py --calibrate slope`), one local
   holdout run (`backtest.py oos`), then registration in alpha1 whatever the local result, because the user asked
   for the backend's decision. Nothing is changed after a holdout result.
5. A pair identical to an earlier holdout look (same signal, same horizon) is still submitted, and the earlier
   result is reported next to it.

A signal with no eligible pair is not submitted: with no relation of either sign on the tuning period there is
nothing for the backend to confirm, and a pass would be chance.

## What is known in advance about the evidence

- 24 signals x 6 horizons = 144 tuning tests (plus the fitted models). With no predictability at all, about 5% of
  them have p <= 0.05, in clusters, because neighbouring horizons share most of their returns.
- Every submission is one more look at the same 2025-26 period. With no skill, each has a 5% chance of passing.
  The number of submissions and the number expected to pass by chance go in the report.
- All baskets are declared (chosen with hindsight): declared share 100%.
- The tuning period is 2022-12 .. 2024-12, a rising market. Signals that are bets on market direction look strong
  there.
