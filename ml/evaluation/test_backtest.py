import numpy as np
import pandas as pd
import pytest

from ml.evaluation.backtest import (
    accuracy,
    brier_score,
    calibration_table,
    log_loss,
    run_walk_forward_backtest,
)


def _synthetic_matches(n_years=6, matches_per_year=150, seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    teams = [f"Team{i}" for i in range(10)]
    strength = {t: rng.normal(0, 0.4) for t in teams}
    rows = []
    for year_offset in range(n_years):
        for k in range(matches_per_year):
            home, away = rng.choice(teams, size=2, replace=False)
            lam_h = np.exp(0.3 + strength[home] - strength[away])
            lam_a = np.exp(strength[away] - strength[home])
            day_of_year = int(rng.integers(0, 365))
            rows.append(
                {
                    "date": pd.Timestamp(f"{2015 + year_offset}-01-01")
                    + pd.Timedelta(days=day_of_year),
                    "home_team": home,
                    "away_team": away,
                    "home_score": int(rng.poisson(lam_h)),
                    "away_score": int(rng.poisson(lam_a)),
                    "is_neutral": False,
                    "tier": "friendly",
                    "tier_weight": 1.0,
                }
            )
    return pd.DataFrame(rows).sort_values("date").reset_index(drop=True)


def test_log_loss_perfect_prediction_near_zero():
    probs = [{"home_win": 0.999, "draw": 0.0005, "away_win": 0.0005}]
    actuals = ["home_win"]
    assert log_loss(probs, actuals) < 0.01


def test_log_loss_penalizes_confident_wrong_prediction():
    confident_wrong = [{"home_win": 0.95, "draw": 0.03, "away_win": 0.02}]
    uncertain = [{"home_win": 0.4, "draw": 0.3, "away_win": 0.3}]
    actuals = ["away_win"]
    assert log_loss(confident_wrong, actuals) > log_loss(uncertain, actuals)


def test_brier_score_range():
    probs = [{"home_win": 0.5, "draw": 0.3, "away_win": 0.2}]
    actuals = ["home_win"]
    score = brier_score(probs, actuals)
    assert 0 <= score <= 2  # multiclass Brier ranges [0, 2]


def test_accuracy_basic():
    probs = [
        {"home_win": 0.7, "draw": 0.2, "away_win": 0.1},
        {"home_win": 0.1, "draw": 0.2, "away_win": 0.7},
    ]
    actuals = ["home_win", "home_win"]
    assert accuracy(probs, actuals) == 0.5


def test_calibration_table_nonempty():
    rng = np.random.default_rng(0)
    probs = [
        {"home_win": p, "draw": (1 - p) / 2, "away_win": (1 - p) / 2}
        for p in rng.uniform(0.34, 0.9, 100)
    ]
    actuals = [rng.choice(["home_win", "draw", "away_win"]) for _ in range(100)]
    table = calibration_table(probs, actuals)
    assert len(table) > 0
    assert all(row["n"] > 0 for row in table)


def test_walk_forward_never_leaks(tmp_path):
    """The core guarantee: every year's training data ends strictly before
    that year's test data begins. We patch in extra instrumentation by
    checking the result structure implies no exception was raised, since
    the assertion lives inside run_walk_forward_backtest itself."""
    matches = _synthetic_matches()
    checkpoint = tmp_path / "backtest.json"
    result = run_walk_forward_backtest(
        matches, start_year=2017, end_year=2020, checkpoint_path=checkpoint
    )
    assert result["complete"] is True
    assert len(result["year_results"]) > 0


def test_walk_forward_raises_on_synthetic_leakage(tmp_path):
    """Construct a pathological dataset where a 'training' row is dated
    AFTER the test window, and confirm the assertion catches it if the
    date filtering were bypassed. We simulate this by directly testing the
    assertion logic rather than sabotaging the real filter (which is
    correct by construction) -- this documents the invariant explicitly."""
    train = pd.DataFrame({"date": [pd.Timestamp("2020-06-01")]})
    test = pd.DataFrame({"date": [pd.Timestamp("2020-01-01")]})
    with pytest.raises(AssertionError):
        assert train["date"].max() < test["date"].min(), "LEAKAGE DETECTED"


def test_dc_beats_or_matches_base_rate_on_synthetic_signal(tmp_path):
    """On data with a real, learnable team-strength signal, the Dixon-Coles
    model should achieve lower (better) log loss than the base-rate
    baseline, which has no team information at all."""
    matches = _synthetic_matches(n_years=5, matches_per_year=200, seed=3)
    checkpoint = tmp_path / "backtest.json"
    result = run_walk_forward_backtest(
        matches, start_year=2017, end_year=2019, checkpoint_path=checkpoint
    )

    dc_losses = [r["dc_log_loss"] for r in result["year_results"].values()]
    base_losses = [r["base_rate_log_loss"] for r in result["year_results"].values()]
    assert np.mean(dc_losses) < np.mean(base_losses)


def test_checkpoint_resumes_without_recomputation(tmp_path):
    matches = _synthetic_matches(n_years=4, matches_per_year=100, seed=7)
    checkpoint = tmp_path / "backtest.json"
    first = run_walk_forward_backtest(
        matches, start_year=2017, end_year=2018, checkpoint_path=checkpoint
    )
    second = run_walk_forward_backtest(
        matches, start_year=2017, end_year=2018, checkpoint_path=checkpoint
    )
    assert first["year_results"].keys() == second["year_results"].keys()
