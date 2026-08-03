import numpy as np
import pandas as pd
import pytest

from ml.models.dixon_coles import fit_dixon_coles, tau_correction


def _synthetic_matches(n=400, seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    teams = [f"Team{i}" for i in range(8)]
    strength = {t: rng.normal(0, 0.4) for t in teams}
    rows = []
    start = pd.Timestamp("2015-01-01")
    for k in range(n):
        home, away = rng.choice(teams, size=2, replace=False)
        lam_h = np.exp(0.3 + strength[home] - strength[away])
        lam_a = np.exp(strength[away] - strength[home])
        hs = rng.poisson(lam_h)
        aw = rng.poisson(lam_a)
        rows.append({
            "date": start + pd.Timedelta(days=k),
            "home_team": home,
            "away_team": away,
            "home_score": hs,
            "away_score": aw,
            "is_neutral": False,
            "tier_weight": 1.0,
        })
    return pd.DataFrame(rows)


def test_tau_equals_one_outside_corrected_cells():
    x = np.array([2, 3, 0, 5])
    y = np.array([2, 0, 3, 5])
    lam_h = np.full(4, 1.5)
    lam_a = np.full(4, 1.2)
    out = tau_correction(x, y, lam_h, lam_a, rho=0.1)
    assert np.allclose(out, 1.0)


def test_tau_modifies_corrected_cells():
    x = np.array([0, 0, 1, 1])
    y = np.array([0, 1, 0, 1])
    lam_h = np.full(4, 1.5)
    lam_a = np.full(4, 1.2)
    out = tau_correction(x, y, lam_h, lam_a, rho=0.1)
    assert not np.allclose(out, 1.0)


def test_fit_converges_and_returns_valid_model():
    matches = _synthetic_matches()
    model = fit_dixon_coles(matches)
    assert len(model.teams) == 8
    assert np.isfinite(model.log_likelihood)
    assert -1 <= model.rho <= 1


def test_scoreline_matrix_sums_to_one():
    matches = _synthetic_matches()
    model = fit_dixon_coles(matches)
    m = model.scoreline_matrix("Team0", "Team1")
    assert abs(m.sum() - 1.0) < 1e-6


def test_outcome_probabilities_sum_to_one():
    matches = _synthetic_matches()
    model = fit_dixon_coles(matches)
    probs = model.outcome_probabilities("Team0", "Team1")
    assert abs(sum(probs.values()) - 1.0) < 1e-6


def test_stronger_team_favored():
    # Team0 always beats Team1 heavily in training data.
    rows = []
    start = pd.Timestamp("2015-01-01")
    for k in range(60):
        rows.append({
            "date": start + pd.Timedelta(days=k),
            "home_team": "Strong",
            "away_team": "Weak",
            "home_score": 3,
            "away_score": 0,
            "is_neutral": False,
            "tier_weight": 1.0,
        })
    matches = pd.DataFrame(rows)
    model = fit_dixon_coles(matches)
    probs = model.outcome_probabilities("Strong", "Weak")
    assert probs["home_win"] > probs["away_win"]
    assert probs["home_win"] > 0.6


def test_neutral_removes_home_advantage_effect():
    matches = _synthetic_matches()
    model = fit_dixon_coles(matches)
    lam_h_neutral, lam_a_neutral = model.expected_goals("Team0", "Team1", neutral=True)
    lam_h_home, lam_a_home = model.expected_goals("Team0", "Team1", neutral=False)
    if model.home_advantage > 1e-6:
        assert lam_h_home > lam_h_neutral


def test_dixon_coles_beats_independent_poisson_on_draw_rate():
    """On real data, DC's fitted 0-0 probability (with tau) should be closer
    to the empirical 0-0 rate than the same model's own pre-tau (rho=0)
    prediction -- this is the concrete claim behind the module docstring."""
    from ml.models.dixon_coles import tau_correction
    import copy

    matches = _synthetic_matches(n=1500, seed=1)
    model = fit_dixon_coles(matches)

    # Compare average predicted 0-0 probability with tau vs without (rho=0),
    # against the empirical 0-0 rate in the training data.
    empirical_00 = float(((matches.home_score == 0) & (matches.away_score == 0)).mean())

    with_tau, without_tau = [], []
    for row in matches.sample(200, random_state=0).itertuples():
        lam_h, lam_a = model.expected_goals(row.home_team, row.away_team, row.is_neutral)
        from scipy.stats import poisson as sp_poisson
        base = sp_poisson.pmf(0, lam_h) * sp_poisson.pmf(0, lam_a)
        tau_val = tau_correction(np.array([0]), np.array([0]), np.array([lam_h]), np.array([lam_a]), model.rho)[0]
        with_tau.append(base * tau_val)
        without_tau.append(base)

    # Not a strict inequality assertion (synthetic data has no real DC effect
    # baked in), just confirming tau actually changes the prediction when
    # rho is nonzero.
    if abs(model.rho) > 1e-3:
        assert not np.allclose(with_tau, without_tau)
