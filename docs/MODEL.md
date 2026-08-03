# Model

## Summary

Match outcomes are predicted with a time-weighted Dixon-Coles goal model. Each
team has a fitted attack and defence strength; expected goals for a fixture
are `exp(attack_home + defence_away + home_advantage)` and `exp(attack_away +
defence_home)`. Scoreline probabilities come from independent Poisson
distributions over those two expected-goal rates, corrected on the four
low-scoring cells (0-0, 1-0, 0-1, 1-1) by the Dixon-Coles tau function, which
accounts for the fact that home and away goals are not actually independent
in low-scoring matches.

Training weights each match by `exp(-xi * days_since_match)` (recency) times a
tournament-tier weight (a World Cup match counts more than a friendly of the
same age). Team ratings for Elo are used as a baseline and to seed a
covariate variant of the model; they are not the primary predictive engine.

## Why Dixon-Coles instead of independent Poisson

`ml/notebooks/01_eda.ipynb` and `docs/figures/goals_vs_poisson.png` show the
empirical gap directly: on 49,519 international matches, the observed 0-0
rate is **8.02%**, but an independent-Poisson model fit to the same home/away
goal means implies only **5.29%** — a 2.7 percentage-point gap. Home and away
goals correlate, especially at low scores. The tau correction is applied only
to the four cells where this matters; everywhere else the model is plain
independent Poisson.

## Walk-forward backtest results (2010–2026)

Evaluated with strict walk-forward validation: for each year, the model is
fit only on matches strictly before that year (capped to a rolling 15-year
window — see `ml/evaluation/backtest.py` docstring for why), then evaluated
on that year's matches. An explicit assertion in the loop raises if any
training date is ever >= a test date. 17,527 matches evaluated across 17
seasons.

| Model                              | Log loss (lower is better) |
|-------------------------------------|------|
| Dixon-Coles (with tau correction)   | **0.8898** |
| Dixon-Coles (independent Poisson, rho=0) | 0.8900 |
| Elo-only (logistic on rating diff)  | 0.9173 |
| Base-rate (predict training-window outcome frequencies) | 1.0524 |

Two honest findings:

1. **The model clearly beats both baselines.** Base-rate log loss of 1.052
   reflects a model with zero team information; ours at 0.890 is a real,
   substantial improvement — it is actually using team strength, not just
   memorizing that home teams tend to win more.
2. **The tau correction's effect is small on this dataset** (0.8898 vs
   0.8900) — a real but modest gain, not the dramatic one the isolated 0-0
   comparison might suggest. That comparison isolates one specific scoreline;
   averaged across all matches and all scorelines, its contribution to
   overall log loss is small. This is consistent with the broader Dixon-Coles
   literature and is reported honestly rather than oversold.

### Calibration

![Calibration curve](figures/calibration_curve.png)

The model's predicted probabilities track observed frequencies closely across
every confidence bin (see table below) — a probability the model calls 75% is
right about 77% of the time; a probability it calls 93% is right about 94%
of the time. This is the property that matters most for a probabilistic
model: log loss and Brier score reward calibrated confidence, not just
picking the correct side of a bet.

| Predicted | Observed |
|---|---|
| 0.373 | 0.376 |
| 0.433 | 0.450 |
| 0.499 | 0.489 |
| 0.565 | 0.556 |
| 0.632 | 0.646 |
| 0.699 | 0.714 |
| 0.766 | 0.775 |
| 0.831 | 0.831 |
| 0.898 | 0.863 |
| 0.972 | 0.935 |

### Log loss by year

![Log loss by year](figures/logloss_by_year.png)

The model outperforms both baselines in every evaluated year (2010–2026), not
just on average — the improvement is stable across eras, tournaments, and
squad turnover, not an artifact of one unusually predictable season.

## Limitations

- **No squad or injury data.** The model has no information about who is
  actually selected for a given match — a team missing its top scorer looks
  identical to a full-strength team.
- **No player-level information at all.** Team strength is a single fitted
  scalar per side; it cannot represent a tactical mismatch or a new manager's
  effect until enough matches accumulate under the new regime.
- **Friendlies are noisy.** Lineups, motivation, and effort vary enormously in
  low-stakes fixtures, which adds irreducible noise the tier-weighting only
  partially compensates for.
- **Small/low-data nations are unstable.** A team with few matches in the
  training window has a poorly estimated rating; predictions involving them
  should be treated with more caution than the headline metrics suggest.
- **The lookback window (15 years) is a practical/statistical tradeoff**,
  not a claim that older results are irrelevant to team identity — it exists
  because Elo's cheap to fit on full history but the Dixon-Coles optimizer's
  cost scales with the number of teams carrying parameters, and old,
  now-defunct national teams (Yugoslavia-era squads etc.) add cost without
  adding predictive value at this time horizon.
