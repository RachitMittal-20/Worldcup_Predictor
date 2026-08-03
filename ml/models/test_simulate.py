import numpy as np
import pandas as pd
import pytest

from ml.models.dixon_coles import fit_dixon_coles
from ml.models.simulate import (
    analytic_outcome_probabilities,
    simulate_knockout_tie,
    simulate_match,
)


def _synthetic_matches(n=800, seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    teams = [f"Team{i}" for i in range(6)]
    strength = {t: rng.normal(0, 0.4) for t in teams}
    rows = []
    start = pd.Timestamp("2015-01-01")
    for k in range(n):
        home, away = rng.choice(teams, size=2, replace=False)
        lam_h = np.exp(0.3 + strength[home] - strength[away])
        lam_a = np.exp(strength[away] - strength[home])
        rows.append(
            {
                "date": start + pd.Timedelta(days=k),
                "home_team": home,
                "away_team": away,
                "home_score": rng.poisson(lam_h),
                "away_score": rng.poisson(lam_a),
                "is_neutral": False,
                "tier_weight": 1.0,
            }
        )
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def model():
    return fit_dixon_coles(_synthetic_matches())


def test_probabilities_sum_to_one(model):
    result = simulate_match(model, "Team0", "Team1", n=10_000, rng=np.random.default_rng(1))
    total = result.home_win + result.draw + result.away_win
    assert abs(total - 1.0) < 1e-9


def test_monte_carlo_agrees_with_analytic(model):
    rng = np.random.default_rng(42)
    sim = simulate_match(model, "Team0", "Team1", n=20_000, rng=rng)
    analytic = analytic_outcome_probabilities(model, "Team0", "Team1")

    assert abs(sim.home_win - analytic["home_win"]) < 0.02
    assert abs(sim.draw - analytic["draw"]) < 0.02
    assert abs(sim.away_win - analytic["away_win"]) < 0.02


def test_stronger_team_wins_more_often(model):
    # Team0 has by construction a higher home lambda in training data setup;
    # rebuild a clean strong/weak pair instead of relying on synthetic noise.
    rows = []
    start = pd.Timestamp("2015-01-01")
    for k in range(80):
        rows.append(
            {
                "date": start + pd.Timedelta(days=k),
                "home_team": "Strong",
                "away_team": "Weak",
                "home_score": 3,
                "away_score": 0,
                "is_neutral": False,
                "tier_weight": 1.0,
            }
        )
    strong_model = fit_dixon_coles(pd.DataFrame(rows))
    result = simulate_match(strong_model, "Strong", "Weak", n=10_000, rng=np.random.default_rng(2))
    assert result.home_win > result.away_win


def test_neutral_venue_removes_home_edge(model):
    rng1 = np.random.default_rng(5)
    rng2 = np.random.default_rng(5)
    home_result = simulate_match(model, "Team0", "Team1", neutral=False, n=15_000, rng=rng1)
    neutral_result = simulate_match(model, "Team0", "Team1", neutral=True, n=15_000, rng=rng2)
    if model.home_advantage > 1e-6:
        assert home_result.home_win > neutral_result.home_win


def test_top_scorelines_sorted_and_valid(model):
    result = simulate_match(model, "Team0", "Team1", n=10_000, rng=np.random.default_rng(3))
    probs = [p for _, p in result.top_scorelines]
    assert probs == sorted(probs, reverse=True)
    for (h, a), _ in result.top_scorelines:
        assert h >= 0 and a >= 0


def test_knockout_tie_probabilities_sum_to_one(model):
    result = simulate_knockout_tie(model, "Team0", "Team1", n=5_000, rng=np.random.default_rng(4))
    assert abs(result["team_a_advances"] + result["team_b_advances"] - 1.0) < 1e-9


def test_knockout_tie_favors_stronger_team():
    rows = []
    start = pd.Timestamp("2015-01-01")
    for k in range(80):
        rows.append(
            {
                "date": start + pd.Timedelta(days=k),
                "home_team": "Strong",
                "away_team": "Weak",
                "home_score": 3,
                "away_score": 0,
                "is_neutral": False,
                "tier_weight": 1.0,
            }
        )
    strong_model = fit_dixon_coles(pd.DataFrame(rows))
    result = simulate_knockout_tie(
        strong_model, "Strong", "Weak", neutral=True, n=8_000, rng=np.random.default_rng(6)
    )
    assert result["team_a_advances"] > result["team_b_advances"]
