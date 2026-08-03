"""
Monte Carlo match and knockout-tournament simulation.

The Dixon-Coles model already gives us a closed-form scoreline probability
matrix (DixonColesModel.scoreline_matrix). For a single match, Monte Carlo
is redundant -- the analytic answer is exact and instant. It earns its
place for two reasons:

1. Cross-validation: if 10,000 simulated matches don't reproduce the
   analytic win/draw/loss split, something in the model is wrong. The test
   suite asserts this agreement directly.
2. Knockout progression: simulating a bracket round-by-round (with draws
   resolved by extra time / penalties, as real tournaments do) has no
   simple closed form once you chain multiple matches together with
   path-dependent outcomes. That's where simulation actually earns its
   keep over the analytic approach.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ml.models.dixon_coles import DixonColesModel

MAX_GOALS_SIM = 10
EXTRA_TIME_SCALE = 30 / 90  # extra time is 1/3 the length of normal time
PENALTY_HOME_EDGE = 0.52  # slight, well-documented shootout edge for the "home" side


@dataclass
class SimulationResult:
    home_win: float
    draw: float
    away_win: float
    expected_goals_home: float
    expected_goals_away: float
    top_scorelines: list[tuple[tuple[int, int], float]]
    n_simulations: int


def simulate_match(
    model: DixonColesModel,
    home: str,
    away: str,
    neutral: bool = False,
    n: int = 10_000,
    top_k: int = 5,
    rng: np.random.Generator | None = None,
) -> SimulationResult:
    """Simulate a single match n times via the model's fitted lambdas, drawing
    correlated scorelines from the Dixon-Coles-corrected joint distribution
    (not independent Poisson draws -- see _sample_scorelines)."""
    rng = rng or np.random.default_rng()

    matrix = model.scoreline_matrix(home, away, neutral, max_goals=MAX_GOALS_SIM)
    home_goals, away_goals = _sample_scorelines(matrix, n, rng)

    home_wins = int((home_goals > away_goals).sum())
    draws = int((home_goals == away_goals).sum())
    away_wins = int((home_goals < away_goals).sum())

    lam_home, lam_away = model.expected_goals(home, away, neutral)

    scoreline_counts: dict[tuple[int, int], int] = {}
    for h, a in zip(home_goals.tolist(), away_goals.tolist()):
        key = (h, a)
        scoreline_counts[key] = scoreline_counts.get(key, 0) + 1
    top = sorted(scoreline_counts.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
    top_scorelines = [(k, v / n) for k, v in top]

    return SimulationResult(
        home_win=home_wins / n,
        draw=draws / n,
        away_win=away_wins / n,
        expected_goals_home=lam_home,
        expected_goals_away=lam_away,
        top_scorelines=top_scorelines,
        n_simulations=n,
    )


def _sample_scorelines(
    matrix: np.ndarray, n: int, rng: np.random.Generator
) -> tuple[np.ndarray, np.ndarray]:
    """Draw n (home_goals, away_goals) pairs from the flattened joint
    probability matrix -- this samples from the CORRELATED (tau-adjusted)
    distribution, not independent marginals, so the simulation matches what
    the analytic model actually predicts."""
    flat = matrix.flatten()
    flat = flat / flat.sum()
    max_goals = matrix.shape[0] - 1
    idx = rng.choice(len(flat), size=n, p=flat)
    home_goals = idx // (max_goals + 1)
    away_goals = idx % (max_goals + 1)
    return home_goals, away_goals


def analytic_outcome_probabilities(
    model: DixonColesModel, home: str, away: str, neutral: bool = False
) -> dict[str, float]:
    """The exact (non-simulated) outcome probabilities, for comparison against
    simulate_match in tests."""
    return model.outcome_probabilities(home, away, neutral)


def simulate_knockout_tie(
    model: DixonColesModel,
    team_a: str,
    team_b: str,
    neutral: bool = True,
    n: int = 10_000,
    rng: np.random.Generator | None = None,
) -> dict[str, float]:
    """Simulate a single-leg knockout tie: 90 minutes, then extra time if
    drawn (goals scaled down for the shorter period), then penalties if
    still drawn. Returns P(team_a advances), P(team_b advances)."""
    rng = rng or np.random.default_rng()

    matrix = model.scoreline_matrix(team_a, team_b, neutral, max_goals=MAX_GOALS_SIM)
    home_goals, away_goals = _sample_scorelines(matrix, n, rng)

    a_advances = np.zeros(n, dtype=bool)
    resolved_in_90 = home_goals != away_goals
    a_advances[resolved_in_90] = home_goals[resolved_in_90] > away_goals[resolved_in_90]

    drawn_mask = ~resolved_in_90
    n_drawn = int(drawn_mask.sum())
    if n_drawn > 0:
        lam_a, lam_b = model.expected_goals(team_a, team_b, neutral)
        et_home = rng.poisson(lam_a * EXTRA_TIME_SCALE, size=n_drawn)
        et_away = rng.poisson(lam_b * EXTRA_TIME_SCALE, size=n_drawn)

        et_resolved = et_home != et_away
        drawn_idx = np.where(drawn_mask)[0]

        a_advances[drawn_idx[et_resolved]] = et_home[et_resolved] > et_away[et_resolved]

        still_drawn = drawn_idx[~et_resolved]
        n_pens = len(still_drawn)
        if n_pens > 0:
            pen_wins_a = rng.random(n_pens) < PENALTY_HOME_EDGE
            a_advances[still_drawn] = pen_wins_a

    return {
        "team_a_advances": float(a_advances.mean()),
        "team_b_advances": float((~a_advances).mean()),
        "n_simulations": n,
    }
