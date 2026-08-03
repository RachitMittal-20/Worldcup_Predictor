"""
Strict walk-forward backtest for the Dixon-Coles + Elo model.

The single most important property of this module: for every prediction
year Y, the model is fit ONLY on matches strictly before Jan 1 of Y, and
evaluated on matches within Y. This is enforced with an explicit assertion
inside the loop, not just by convention -- if a future data-loading change
accidentally leaks a post-cutoff match into training, this raises instead
of silently inflating the reported metrics.

This matters because the naive alternative -- random k-fold cross-validation
on a shuffled dataset -- is a common and serious bug for time series data.
A random split lets the model train on 2023 matches and "predict" a 2019
match, which is not a prediction at all; it's the model having already seen
the future relative to that match. Walk-forward validation is the only
honest way to evaluate this kind of model.

Metrics reported: log loss and Brier score (both proper scoring rules for
probabilistic multiclass predictions -- unlike accuracy, they reward
calibrated confidence, not just picking the right side), plus accuracy for
reference and a 10-bin reliability/calibration table.

Baselines, computed with the same walk-forward discipline so the comparison
is fair:
  (a) base-rate: predict the training-window empirical home/draw/away rates
      for every match, regardless of teams.
  (b) elo-only: a logistic function of Elo difference alone (no goals model).
  (c) independent Poisson: the Dixon-Coles model fit with rho forced to 0,
      isolating exactly what the tau correction buys us.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from ml.models.dixon_coles import DixonColesModel, fit_dixon_coles
from ml.models.elo import EloEngine, win_probability_from_elo_diff

RESULTS_PATH = Path(__file__).resolve().parents[1] / "results" / "backtest.json"

OUTCOME_LABELS = ["home_win", "draw", "away_win"]


def _actual_outcome(home_score: int, away_score: int) -> str:
    if home_score > away_score:
        return "home_win"
    if home_score < away_score:
        return "away_win"
    return "draw"


def _one_hot(outcome: str) -> np.ndarray:
    return np.array([1.0 if outcome == label else 0.0 for label in OUTCOME_LABELS])


def log_loss(probs: list[dict[str, float]], actuals: list[str], eps: float = 1e-12) -> float:
    total = 0.0
    for p, y in zip(probs, actuals):
        pred = max(p[y], eps)
        total -= np.log(pred)
    return total / len(actuals)


def brier_score(probs: list[dict[str, float]], actuals: list[str]) -> float:
    total = 0.0
    for p, y in zip(probs, actuals):
        pred_vec = np.array([p[label] for label in OUTCOME_LABELS])
        true_vec = _one_hot(y)
        total += np.sum((pred_vec - true_vec) ** 2)
    return total / len(actuals)


def accuracy(probs: list[dict[str, float]], actuals: list[str]) -> float:
    correct = 0
    for p, y in zip(probs, actuals):
        pred_label = max(p, key=p.get)
        correct += int(pred_label == y)
    return correct / len(actuals)


def calibration_table(
    probs: list[dict[str, float]], actuals: list[str], n_bins: int = 10
) -> list[dict]:
    """Bins predictions by predicted probability of the outcome that was
    actually predicted as most likely, and reports observed frequency in
    each bin -- a well-calibrated model has observed ~= predicted per bin."""
    predicted_conf = []
    was_correct = []
    for p, y in zip(probs, actuals):
        pred_label = max(p, key=p.get)
        predicted_conf.append(p[pred_label])
        was_correct.append(int(pred_label == y))

    predicted_conf = np.array(predicted_conf)
    was_correct = np.array(was_correct)
    bins = np.linspace(1 / 3, 1.0, n_bins + 1)  # min possible max-prob for 3 classes is 1/3

    rows = []
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        mask = (predicted_conf >= lo) & (
            predicted_conf < hi if i < n_bins - 1 else predicted_conf <= hi
        )
        if mask.sum() == 0:
            continue
        rows.append(
            {
                "bin_low": round(float(lo), 3),
                "bin_high": round(float(hi), 3),
                "n": int(mask.sum()),
                "mean_predicted": round(float(predicted_conf[mask].mean()), 4),
                "observed_accuracy": round(float(was_correct[mask].mean()), 4),
            }
        )
    return rows


def _base_rate_probs(train: pd.DataFrame, n_test: int) -> list[dict[str, float]]:
    outcomes = train.apply(lambda r: _actual_outcome(r.home_score, r.away_score), axis=1)
    rates = outcomes.value_counts(normalize=True).to_dict()
    p = {label: rates.get(label, 0.0) for label in OUTCOME_LABELS}
    return [p] * n_test


def _elo_only_probs(elo: EloEngine, test: pd.DataFrame) -> list[dict[str, float]]:
    out = []
    for row in test.itertuples():
        r_home = elo.rating_at(row.home_team, row.date)
        r_away = elo.rating_at(row.away_team, row.date)
        adv = 0.0 if row.is_neutral else 60.0
        diff = r_home + adv - r_away
        p_home = win_probability_from_elo_diff(diff)
        # Elo alone has no draw model; allocate a fixed empirical draw share
        # and rescale, which is the standard simple approach.
        p_draw = 0.24
        p_home_scaled = p_home * (1 - p_draw)
        p_away_scaled = (1 - p_home) * (1 - p_draw)
        out.append({"home_win": p_home_scaled, "draw": p_draw, "away_win": p_away_scaled})
    return out


def _dc_probs(model: DixonColesModel, test: pd.DataFrame) -> list[dict[str, float]]:
    return [
        model.outcome_probabilities(row.home_team, row.away_team, row.is_neutral)
        for row in test.itertuples()
    ]


@dataclass
class YearResult:
    year: int
    n_matches: int
    dc_log_loss: float
    dc_brier: float
    dc_accuracy: float
    dc_no_tau_log_loss: float
    elo_only_log_loss: float
    base_rate_log_loss: float
    base_rate_brier: float


def run_walk_forward_backtest(
    matches: pd.DataFrame,
    start_year: int = 2015,
    end_year: int | None = None,
    checkpoint_path: Path | None = None,
    lookback_years: int | None = 15,
) -> dict:
    """Runs the walk-forward backtest and (if checkpoint_path is given)
    saves/resumes progress year-by-year, since fitting per year is the
    expensive step.

    `lookback_years` caps the training window to the N years immediately
    before the cutoff (default 15), rather than fitting on the entire
    match history back to 1872. This is not just a performance shortcut:
    the exponential time-decay weighting (xi, ~3-year half-life) already
    makes matches older than ~15 years contribute negligibly to the fit,
    and including them balloons the number of teams (many now-defunct
    national teams) the optimizer has to carry parameters for. Capping the
    window keeps the parameter count proportional to teams that are
    actually still playing, without materially changing the fit.
    """
    if end_year is None:
        end_year = int(matches["date"].max().year)

    # NOTE: checkpoint_path=None means "do not read or write any checkpoint
    # file" (used by the CI regression gate, which must never touch the
    # committed ml/results/backtest.json). Only omitting the argument
    # entirely uses the real results file. A previous version of this
    # function used `checkpoint_path or RESULTS_PATH`, which silently
    # treated an explicit None the same as "not provided" and caused the
    # regression gate to overwrite the real 17-year backtest results with
    # its small CI-subset numbers -- exactly the bug this comment now
    # documents so it doesn't happen again.
    year_results: dict[int, dict] = {}
    if checkpoint_path is not None and checkpoint_path.exists():
        with open(checkpoint_path) as f:
            saved = json.load(f)
            year_results = {int(k): v for k, v in saved.get("year_results", {}).items()}

    all_probs, all_actuals = [], []

    for year in range(start_year, end_year + 1):
        cutoff = pd.Timestamp(f"{year}-01-01")
        elo_train = matches[matches["date"] < cutoff].reset_index(drop=True)
        train = elo_train
        if lookback_years is not None:
            window_start = cutoff - pd.DateOffset(years=lookback_years)
            train = elo_train[elo_train["date"] >= window_start].reset_index(drop=True)
        test = matches[
            (matches["date"] >= cutoff) & (matches["date"] < pd.Timestamp(f"{year + 1}-01-01"))
        ].reset_index(drop=True)

        if len(test) == 0 or len(train) < 200:
            continue

        # THE leakage guard: this must always hold, for both the (possibly
        # windowed) DC training set and the full-history Elo training set.
        assert train["date"].max() < test["date"].min(), (
            f"LEAKAGE DETECTED for year {year}: train max date {train['date'].max()} "
            f">= test min date {test['date'].min()}"
        )
        assert elo_train["date"].max() < test["date"].min(), (
            f"LEAKAGE DETECTED (elo) for year {year}: {elo_train['date'].max()} >= {test['date'].min()}"
        )

        if year in year_results:
            cached = year_results[year]
        else:
            # Elo uses full history (cheap regardless of team count); DC uses
            # the windowed training set (expensive per extra team/param).
            elo = EloEngine().fit(elo_train)
            elo_lookup = {t: elo.current_rating(t) for t in elo.histories}

            model = fit_dixon_coles(train, elo_lookup=elo_lookup, use_elo_covariate=False)

            # rho=0 variant isolates the tau correction's contribution.
            import copy

            no_tau_model = copy.deepcopy(model)
            no_tau_model.rho = 0.0

            dc_probs = _dc_probs(model, test)
            no_tau_probs = _dc_probs(no_tau_model, test)
            elo_probs = _elo_only_probs(elo, test)
            base_probs = _base_rate_probs(train, len(test))
            actuals = [_actual_outcome(r.home_score, r.away_score) for r in test.itertuples()]

            cached = {
                "year": year,
                "n_matches": len(test),
                "dc_log_loss": log_loss(dc_probs, actuals),
                "dc_brier": brier_score(dc_probs, actuals),
                "dc_accuracy": accuracy(dc_probs, actuals),
                "dc_no_tau_log_loss": log_loss(no_tau_probs, actuals),
                "elo_only_log_loss": log_loss(elo_probs, actuals),
                "base_rate_log_loss": log_loss(base_probs, actuals),
                "base_rate_brier": brier_score(base_probs, actuals),
                "dc_probs": dc_probs,
                "actuals": actuals,
            }
            year_results[year] = cached

            if checkpoint_path is not None:
                checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
                with open(checkpoint_path, "w") as f:
                    json.dump({"year_results": year_results, "complete": False}, f)

        all_probs.extend(cached["dc_probs"])
        all_actuals.extend(cached["actuals"])

    overall = {
        "n_matches": len(all_actuals),
        "dc_log_loss": log_loss(all_probs, all_actuals) if all_actuals else None,
        "dc_brier": brier_score(all_probs, all_actuals) if all_actuals else None,
        "dc_accuracy": accuracy(all_probs, all_actuals) if all_actuals else None,
        "calibration": calibration_table(all_probs, all_actuals) if all_actuals else [],
    }

    summary = {
        "year_results": year_results,
        "overall": overall,
        "complete": True,
    }
    if checkpoint_path is not None:
        with open(checkpoint_path, "w") as f:
            json.dump(summary, f, indent=2, default=str)

    return summary
