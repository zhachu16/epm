# Round 12 (2026-12-14, unsupervised): an update to beta_252d

Continues `../alpha1_multih/research_log.md` (round 11). Plan written before any result: `hypothesis.md`.

## 12.1 Setting (15:40 UTC)

User instruction: research a way to update the best-performing model and try again. Best performer of round 11:
`beta_252d` at 63 sessions (holdout corr +0.158; backend p 0.28, about 8 independent periods). Environment alpha1,
the data file of round 11 (as of 2026-12-11), split 2024-12-31, rule |corr| >= 0.01 and two-sided p <= 0.05.

## 12.2 Why the model failed (tuning data only, `diagnose.py`)

The evidence a date contributes (cross-sectional covariance of beta with the next return) against SPY's return
over the same sessions, forecast dates 2022-12-06 to 2024:

| Horizon | Correlation with SPY's return | Mean evidence when SPY rose | when SPY fell | Share of dates SPY rose |
|---|---|---|---|---|
| 1 | +0.70 | +18.1 | -16.6 | 57% |
| 21 | +0.64 | +24.4 | -11.4 | 75% |
| 63 | +0.56 | +25.6 | +0.4 | 90% |

The model says one thing: high-beta stocks beat low-beta stocks when the market rises. Its t-statistic is a
weaker copy of the market's own. SPY's mean 63-session return over the same dates has t 3.6 (21 sessions: 3.2);
the beta tilt has 2.4 (2.3), about 70% of it. No horizon changes that. A market that rises at an ordinary pace
does not give such a model a p-value of 5% in two years; the tuning period did only because 2023-24 was an
exceptional run.

## 12.3 Published ways to time a beta tilt (read 2026-12-14, through OpenAlex)

- Moreira & Muir, "Volatility-Managed Portfolios", Journal of Finance 2017: less risk after high realised
  variance raises the Sharpe ratio of the market factor. Out of sample and after costs it is disputed
  (Cederburg, O'Doherty, Wang & Yan, JFE 2020; Barroso & Detzel, JFE 2021, both as summarised in the abstract of
  DeMiguel, Martin-Utrera & Uppal, JF 2024).
- Faber, J. Wealth Management 2007; Moskowitz, Ooi & Pedersen, "Time series momentum", JFE 2012: an index's own
  trend predicts its next months.
- Bollerslev, Tauchen & Zhou, "Expected Stock Returns and Variance Risk Premia", RFS 2009; Bollerslev, Marrone,
  Xu & Zhou, JFQA 2014: implied minus realised variance predicts market returns, most at the quarterly horizon.
- Not testable with this data: beta is priced on macro-announcement days (Savor & Wilson, JFE 2014) and overnight
  rather than intraday (Hendershott, Livdan & Rosch, JFE 2020).

## 12.4 Scan on the tuning period (15:51 UTC)

`beta_timed.py`: forecast = slope x 0.01 x z(beta) x m(t). `scan12.py`: each term run once through the harness on
data that ends 2024-12-31, scored at 21, 42 and 63 sessions. 4 terms x 3 horizons = **12 variants**. "Capped" =
the harness's figure with independent dates limited to (dates + h - 1) / h, as the backend reports them.

Pre-registered period, forecast dates 2022-06-07 onwards (625 / 604 / 583 dates). Corr / capped t / capped p /
blocks agreeing:

| Term m(t) | h=21 | h=42 | h=63 |
|---|---|---|---|
| none (the constant tilt, reference) | +0.104 / 1.75 / 0.090 / 4 | +0.139 / 1.68 / 0.115 / 4 | +0.164 / 1.67 / 0.129 / 4 |
| inverse variance | +0.041 / 0.52 / 0.61 / 3 | +0.063 / 0.66 / 0.52 / 3 | +0.086 / 1.00 / 0.34 / 2 |
| trend | +0.063 / 1.03 / 0.31 / 3 | +0.103 / 1.19 / 0.25 / 3 | +0.122 / 1.17 / 0.27 / 3 |
| variance risk premium | +0.082 / 1.49 / 0.15 / 4 | +0.077 / 0.85 / 0.41 / 3 | +0.071 / 0.58 / 0.58 / 3 |
| trend x inverse variance | +0.023 / 0.29 / 0.77 / 2 | +0.049 / 0.51 / 0.62 / 2 | +0.071 / 0.82 / 0.43 / 2 |

Robustness, round 11's period (forecast dates from 2022-12-06; not the basis of the choice):

| Term m(t) | h=21 | h=42 | h=63 |
|---|---|---|---|
| none | +0.157 / 2.35 / 0.028 / 4 | +0.206 / 2.28 / 0.043 / 4 | +0.233 / 2.37 / 0.048 / 4 |
| inverse variance | +0.054 / 0.58 / 0.57 / 3 | +0.082 / 0.75 / 0.47 / 3 | +0.108 / 1.14 / 0.29 / 3 |
| trend | +0.076 / 1.05 / 0.31 / 4 | +0.116 / 1.14 / 0.28 / 4 | +0.140 / 1.19 / 0.27 / 4 |
| variance risk premium | +0.131 / 2.00 / 0.057 / 4 | +0.174 / 1.66 / 0.12 / 4 | +0.194 / 1.45 / 0.19 / 4 |
| trend x inverse variance | +0.025 / 0.27 / 0.79 / 3 | +0.052 / 0.47 / 0.65 / 3 | +0.076 / 0.77 / 0.46 / 3 |

Findings:
1. **No timing term beats the constant tilt**, at any horizon, on either period. All twelve are less reliable
   than doing nothing. None is eligible (best capped p 0.15).
2. Why: the trend term reverses the tilt in the second half of 2022 and is caught by the recovery; the inverse
   variance term carries a full tilt into the calm before August 2024 and a small one through the rebound; the
   variance risk premium is the least harmful and only at 21 sessions.
3. **The constant tilt itself is not significant once the second half of 2022 is included** (capped p 0.09 to
   0.13, against 0.03 to 0.05 from December 2022). Its place among the eligible signals of round 11 came from a
   tuning period that began near the bottom of the 2022 fall, because the 252-session beta needed a year of data.

## 12.5 Decision (15:53 UTC): no update, nothing submitted

The rule fixed in `hypothesis.md`: the best eligible variant is submitted only if it beats the constant tilt at
its horizon; "if no term beats the constant tilt, the tuning period gives no reason for an update; nothing is
submitted and the round ends there." That is the case. No holdout look was taken and nothing went to the backend.

Not done, and why:
- Submitting one of the twelve anyway. None has a low p-value on the tuning period, so it is not what the user's
  criterion asks for (a large correlation with a low p-value); it would be a ticket with a 5% chance.
- Adding the opposite of the inverse-variance term (a larger tilt after a jump in variance) now. It is a
  published idea too, but I would be adding it after seeing its opposite fail, and I remember the spring of 2025
  as the kind of stretch it does well in. That is choosing on the holdout.
- Another horizon for the constant tilt. The evidence does not depend on it (12.2), and round 11 gave the reason.

## 12.6 What this says about the beta model

It is a real premium and the wrong kind of thing for this test. Beta is paid for by the market's rise, and how
reliably the market rises is what limits the evidence: t is about (Sharpe ratio of the market) x sqrt(years),
times about 0.7 for the tilt. At a Sharpe ratio of 0.5 (an assumption, in the range usually quoted for US
equities over long periods) two years give t of about 0.5 and a p-value of 5% needs decades. The tuning period
(t 2.4) and the holdout (backend t 1.2) are both above that pace, and only the first reached 5%. No rewording of
the signal changes this; only a term that times the market could, and the three documented ones do not on this
data.

## 12.7 Totals

| | Rounds 1-11 | Round 12 | Total |
|---|---|---|---|
| Candidates on tuning data | 325 (+~20 offline) | 12 | 337 (+~20) |
| Holdout looks (2025-01-02 onwards) | 14 | 0 | 14 |
| Backend submissions | 7 | 0 | 7 |
| Registered models | 0 | 0 | **0** |

## 12.8 Files (`quant-research/alpha1_beta_timed/`)

`hypothesis.md` (plan, before results); `diagnose.py`; `beta_timed.py`; `scan12.py`; `scan12_results.json`
(pre-registered period) and `scan12_results_from_2022-12-06.json` (robustness). The scripts read the data file of
round 11 (`../alpha1_multih/data.json`, not kept) and need `LEAP4_QUANT_SCRIPTS`.
