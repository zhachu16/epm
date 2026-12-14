# Round 12: an update to beta_252d

Written 2026-12-14, before any result of the candidates below. User instruction: research a way to update the
best-performing model and try again. Environment alpha1, same data file as round 11 (as of 2026-12-11), same
split (`trained_through = 2024-12-31`), same promotion rule (|corr| >= 0.01, two-sided p <= 0.05).

## Which model, and why it failed

`beta_252d` at 63 sessions had the largest holdout correlation of round 11 (+0.158) and the lowest p-value
(backend 0.28). It did not fail on size. It failed because two years hold about 8 separate 63-session periods and
the relation was not steady across them.

Diagnosis on the tuning period only (`diagnose.py`): the evidence a date contributes (the cross-sectional
covariance of beta with the next return) has a correlation of +0.56 to +0.70 with SPY's return over the same
sessions. At 63 sessions it averages +25.6 when SPY rose and +0.4 when it fell; where SPY's return is zero it is
about a seventh of its mean. So the model says one thing: high-beta stocks beat low-beta stocks when the market
rises. Its t-statistic is, to a first approximation, the market's own return over its own variability, and no
choice of horizon changes that.

An update can therefore only help by saying *when* the beta tilt pays: a term m(t), known at the close of t, that
multiplies the tilt. Forecast for stock i = slope x 0.01 x z(beta_i) x m(t).

## Published evidence for a timing term

| Term m(t) | Source | What it found | After publication |
|---|---|---|---|
| Inverse variance: (1% / s21)^2, s21 = std of SPY's last 21 daily returns | Moreira & Muir, "Volatility-Managed Portfolios", Journal of Finance 2017 | Taking less risk when last month's realised variance is high raises the Sharpe ratio of the market factor (and others), because expected returns do not rise in step with variance. Monthly horizon. | Cederburg, O'Doherty, Wang & Yan (JFE 2020): the gain does not hold up out of sample across factors; Barroso & Detzel (JFE 2021): it does not survive trading costs. DeMiguel, Martin-Utrera & Uppal (JF 2024) summarise both and find a conditional multifactor version that does hold up. |
| Trend: sign(SPY / mean of its last 200 closes - 1) | Faber, "A Quantitative Approach to Tactical Asset Allocation", J. Wealth Management 2007; Moskowitz, Ooi & Pedersen, "Time series momentum", JFE 2012 | An index's own past 1 to 12 months of return predicts its next months; a moving-average rule cuts drawdowns. | Widely replicated on long samples; weak in sharp reversals. |
| Variance risk premium: (VIX^2 / 252 - s21^2) / (1%)^2 | Bollerslev, Tauchen & Zhou, "Expected Stock Returns and Variance Risk Premia", RFS 2009; Bollerslev, Marrone, Xu & Zhou, JFQA 2014 | Implied minus realised variance predicts market returns, most strongly at the quarterly horizon; a high premium predicts high returns. | Holds internationally in the 2014 paper; daily-data versions are noisier than the papers' intraday measures (the papers say so). |
| Trend x inverse variance | Moskowitz, Ooi & Pedersen 2012 scale trend positions by volatility | As above, combined. | - |

Considered and not testable here: beta is priced on days of scheduled macro announcements (Savor & Wilson, JFE
2014) and overnight rather than intraday (Hendershott, Livdan & Rosch, JFE 2020). The data has no announcement
calendar, and a forecast runs close to close.

Sources read through OpenAlex (titles, journals, abstracts) on 2026-12-14; the description of Cederburg et al.
and Barroso & Detzel is the one given in the abstract of DeMiguel et al.

## Hypothesis

| | |
|---|---|
| Statement | Across the basket, beta's relation to the next h-session return is more reliable (a larger t-statistic) when the tilt is multiplied by a timing term m(t) than when it is constant. |
| Mechanism | Beta pays when the market rises. The market's expected return per unit of variance is not constant: higher after low realised variance (Moreira & Muir), in an up-trend (Moskowitz et al.), and when implied variance exceeds realised (Bollerslev et al.). |
| Signal | z(beta_i) x m(t). Beta: OLS on SPY over the last 252 daily returns (or as many as the data holds, at least 126, so that the tuning period can start in mid-2022; the holdout and live forecasts always have 252). z: standardised across the basket, clipped at 3. m(t): one of the four terms above. |
| Horizon | 21, 42 or 63 sessions. The terms move with last month's variance and the 200-session trend; the papers' horizons are one month (Moreira & Muir), one quarter (Bollerslev et al.) and 1 to 12 months (Moskowitz et al.). |
| Expected sign | Positive, as beta_252d. A reliable negative relation would qualify as well. |
| Parameters | None tuned. Windows 252 / 21 / 200 are the published or earlier ones. Slope by calibration. |
| What would refute it | No term makes the relation more reliable than the constant tilt on the tuning period; or the chosen term fails the holdout. |

## Variants and the rule, fixed now

- 4 terms x 3 horizons = **12 variants**, plus the constant tilt at the same horizons as reference. Tuning period:
  forecast dates from mid-2022 (when 126 returns exist) to the last date whose return ended by 2024-12-31.
- Chance figure: the harness's, with the backend's limit on independent dates as round 11 found it: effective
  dates at most (dates + h - 1) / h, variance scaled to match ("capped").
- **Eligible:** |corr| >= 0.01, capped p <= 0.05, at least 3 of 4 blocks with the sign of the whole period.
- **Chosen:** the eligible variant with the largest capped |t|, and only if that exceeds the constant tilt's
  capped |t| at the same horizon. If no term beats the constant tilt, the tuning period gives no reason for an
  update; nothing is submitted and the round ends there.
- The chosen variant: slope calibrated on the tuning period, one `backtest.py oos` run, then registration in
  alpha1 whatever the local result. Nothing is changed after the look.

## What I know and must not use

- The constant tilt's holdout results: +0.158 at 63 sessions (round 11), +0.022 at 21 (round 10). Any variant
  resembles it, so this is the 15th look at 2025-26 and the 3rd on a beta tilt. A pass has to be read against that.
- From memory, 2025 had a sharp fall in the spring with a fast recovery. In such a stretch a term that cuts the
  tilt after a jump in variance tends to do badly, and one that raises it when implied variance is high tends to
  do well. That is knowledge of the holdout. The choice is therefore made by the rule above from tuning data
  alone, and I will not argue for or against a term on other grounds.
- The tuning period is mostly a rising market with low variance. Twelve variants on about 30 months are a search;
  the best of them is flattered by it.
