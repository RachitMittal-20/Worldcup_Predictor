"""
Time-weighted Dixon-Coles goal model.

Why not independent Poisson? ml/notebooks/01_eda.ipynb shows the empirical
gap directly: on ~49.5k international matches, the observed 0-0 rate is
8.02%, but an independent Poisson model fit to the same home/away goal
means implies only 5.29% -- a 2.7 percentage-point gap. Home and away goals
are not independent, especially in low-scoring matches: teams sitting on a
lead play more conservatively, teams chasing a game push more players
forward, and 0-0 specifically reflects a mutual-caution dynamic neither
marginal distribution captures alone.

Dixon & Coles (1997) fix this with a small multiplicative correction, tau,
applied only to the four low-scoring cells (0-0, 1-0, 0-1, 1-1), governed by
a single correlation parameter rho:

    tau(0,0) = 1 - lambda_home * lambda_away * rho
    tau(0,1) = 1 + lambda_home * rho
    tau(1,0) = 1 + lambda_away * rho
    tau(1,1) = 1 - rho
    tau(x,y) = 1                                   for all other (x, y)

Everything outside those four cells is left as plain independent Poisson --
the correction is deliberately minimal and localized to where the data says
independence breaks down.

Time weighting: older matches matter less, both because team quality drifts
and because the sport itself changes (tactics, fitness, squad depth). Match
i is weighted by exp(-xi * days_since_match_i), an exponential half-life
decay, combined with the tournament-tier weight already engineered in
ml/data/ingest.py (a friendly counts for less than a World Cup match of the
same vintage).

Identifiability: attack/defence parameters have a scale ambiguity (you can
add a constant to every attack rating and subtract it from every defence
rating without changing any lambda). Rather than a hard equality constraint,
we add a small L2 penalty anchoring mean(attack) and mean(defence) toward
zero -- simpler to implement correctly than a constrained optimizer, and
negligible in effect once teams have more than a handful of matches.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import poisson

DEFAULT_XI = 0.0006  # ~3-year half-life: ln(2)/0.0006 ~= 1155 days
IDENTIFIABILITY_PENALTY = 5.0
RIDGE_PENALTY = 0.001
RHO_BOUNDS = (-0.2, 0.2)


def tau_correction(
    x: np.ndarray, y: np.ndarray, lam_home: np.ndarray, lam_away: np.ndarray, rho: float
) -> np.ndarray:
    """Dixon-Coles low-score correction, vectorized."""
    out = np.ones_like(lam_home, dtype=float)
    m00 = (x == 0) & (y == 0)
    m01 = (x == 0) & (y == 1)
    m10 = (x == 1) & (y == 0)
    m11 = (x == 1) & (y == 1)
    out = np.where(m00, 1 - lam_home * lam_away * rho, out)
    out = np.where(m01, 1 + lam_home * rho, out)
    out = np.where(m10, 1 + lam_away * rho, out)
    out = np.where(m11, 1 - rho, out)
    return out


@dataclass
class DixonColesModel:
    teams: list[str]
    team_index: dict[str, int]
    attack: np.ndarray
    defence: np.ndarray
    home_advantage: float
    rho: float
    elo_beta: float | None
    elo_lookup: dict[str, float] | None
    xi: float
    train_cutoff: pd.Timestamp
    log_likelihood: float

    def _rating_term(self, team: str) -> float:
        if self.elo_beta is None or self.elo_lookup is None:
            return 0.0
        elo = self.elo_lookup.get(team, 1500.0)
        return self.elo_beta * (elo - 1500.0) / 400.0

    def expected_goals(self, home: str, away: str, neutral: bool = False) -> tuple[float, float]:
        i = self.team_index.get(home)
        j = self.team_index.get(away)
        a_home = self.attack[i] if i is not None else 0.0
        d_home = self.defence[i] if i is not None else 0.0
        a_away = self.attack[j] if j is not None else 0.0
        d_away = self.defence[j] if j is not None else 0.0

        home_adv = 0.0 if neutral else self.home_advantage
        lam_home = np.exp(a_home + d_away + home_adv + self._rating_term(home))
        lam_away = np.exp(a_away + d_home + self._rating_term(away))
        return float(lam_home), float(lam_away)

    def scoreline_matrix(
        self, home: str, away: str, neutral: bool = False, max_goals: int = 10
    ) -> np.ndarray:
        """P(home scores i, away scores j) for i, j in [0, max_goals], with
        the Dixon-Coles tau correction applied to the four low-score cells."""
        lam_home, lam_away = self.expected_goals(home, away, neutral)
        goals = np.arange(0, max_goals + 1)
        p_home = poisson.pmf(goals, lam_home)
        p_away = poisson.pmf(goals, lam_away)
        matrix = np.outer(p_home, p_away)

        xx, yy = np.meshgrid(goals, goals, indexing="ij")
        tau = tau_correction(
            xx,
            yy,
            np.full_like(xx, lam_home, dtype=float),
            np.full_like(yy, lam_away, dtype=float),
            self.rho,
        )
        matrix = matrix * tau
        matrix = np.clip(matrix, 0, None)
        matrix = matrix / matrix.sum()
        return matrix

    def outcome_probabilities(
        self, home: str, away: str, neutral: bool = False, max_goals: int = 10
    ) -> dict[str, float]:
        m = self.scoreline_matrix(home, away, neutral, max_goals)
        p_home_win = float(np.tril(m, -1).sum())
        p_draw = float(np.trace(m))
        p_away_win = float(np.triu(m, 1).sum())
        return {"home_win": p_home_win, "draw": p_draw, "away_win": p_away_win}


def _neg_log_likelihood(
    params: np.ndarray,
    n_teams: int,
    home_idx: np.ndarray,
    away_idx: np.ndarray,
    home_goals: np.ndarray,
    away_goals: np.ndarray,
    is_neutral: np.ndarray,
    weights: np.ndarray,
    elo_diff_std: np.ndarray | None,
) -> float:
    attack = params[:n_teams]
    defence = params[n_teams : 2 * n_teams]
    home_adv = params[2 * n_teams]
    rho = params[2 * n_teams + 1]
    elo_beta = params[2 * n_teams + 2] if elo_diff_std is not None else 0.0

    a_home = attack[home_idx]
    d_home = defence[home_idx]
    a_away = attack[away_idx]
    d_away = defence[away_idx]

    home_adv_term = np.where(is_neutral, 0.0, home_adv)
    elo_term = elo_beta * elo_diff_std if elo_diff_std is not None else 0.0

    lam_home = np.exp(a_home + d_away + home_adv_term + elo_term)
    lam_away = np.exp(a_away + d_home - (elo_term if elo_diff_std is not None else 0.0))

    lam_home = np.clip(lam_home, 1e-6, 50)
    lam_away = np.clip(lam_away, 1e-6, 50)

    log_pmf_home = poisson.logpmf(home_goals, lam_home)
    log_pmf_away = poisson.logpmf(away_goals, lam_away)

    tau = tau_correction(home_goals, away_goals, lam_home, lam_away, rho)
    tau = np.clip(tau, 1e-10, None)
    log_tau = np.log(tau)

    ll = weights * (log_pmf_home + log_pmf_away + log_tau)
    total_ll = ll.sum()

    penalty = IDENTIFIABILITY_PENALTY * (attack.mean() ** 2 + defence.mean() ** 2)
    ridge = RIDGE_PENALTY * (np.sum(attack**2) + np.sum(defence**2))

    return -(total_ll) + penalty + ridge


def _neg_log_likelihood_grad(
    params: np.ndarray,
    n_teams: int,
    home_idx: np.ndarray,
    away_idx: np.ndarray,
    home_goals: np.ndarray,
    away_goals: np.ndarray,
    is_neutral: np.ndarray,
    weights: np.ndarray,
    elo_diff_std: np.ndarray | None,
) -> np.ndarray:
    """Analytic gradient of _neg_log_likelihood.

    Without this, scipy falls back to finite-difference gradients, which
    cost ~2 * n_params extra function evaluations PER OPTIMIZER STEP. With
    ~200-300 teams (400-600 free parameters once attack+defence are
    counted), that made fitting on real data too slow to be practical.
    The Poisson log-likelihood gradient has a clean closed form
    (d/d(log-lambda) of Poisson log-pmf is `observed - lambda`), and the
    tau correction's gradient is a short chain rule away, so it's worth
    deriving directly rather than eating the finite-difference cost.

    Only used when there is no Elo covariate (the backtest's default path);
    falls back to numerical differentiation otherwise.
    """
    attack = params[:n_teams]
    defence = params[n_teams : 2 * n_teams]
    home_adv = params[2 * n_teams]
    rho = params[2 * n_teams + 1]

    a_home = attack[home_idx]
    d_home = defence[home_idx]
    a_away = attack[away_idx]
    d_away = defence[away_idx]

    home_adv_term = np.where(is_neutral, 0.0, home_adv)

    lam_home = np.exp(a_home + d_away + home_adv_term)
    lam_away = np.exp(a_away + d_home)
    lam_home = np.clip(lam_home, 1e-6, 50)
    lam_away = np.clip(lam_away, 1e-6, 50)

    tau = tau_correction(home_goals, away_goals, lam_home, lam_away, rho)
    tau = np.clip(tau, 1e-10, None)

    m00 = (home_goals == 0) & (away_goals == 0)
    m01 = (home_goals == 0) & (away_goals == 1)
    m10 = (home_goals == 1) & (away_goals == 0)
    m11 = (home_goals == 1) & (away_goals == 1)

    dtau_dlamh = np.zeros_like(lam_home)
    dtau_dlamh = np.where(m00, -lam_away * rho, dtau_dlamh)
    dtau_dlamh = np.where(m01, rho, dtau_dlamh)

    dtau_dlama = np.zeros_like(lam_away)
    dtau_dlama = np.where(m00, -lam_home * rho, dtau_dlama)
    dtau_dlama = np.where(m10, rho, dtau_dlama)

    dtau_drho = np.zeros_like(lam_home)
    dtau_drho = np.where(m00, -lam_home * lam_away, dtau_drho)
    dtau_drho = np.where(m01, lam_home, dtau_drho)
    dtau_drho = np.where(m10, lam_away, dtau_drho)
    dtau_drho = np.where(m11, -1.0, dtau_drho)

    # d(log tau)/d(log lam_home) = (dtau/dlam_home * lam_home) / tau, since
    # lam_home = exp(u) means d lam_home/d u = lam_home.
    dlogtau_du_home = (dtau_dlamh * lam_home) / tau  # u_home = a_home + d_away + home_adv
    dlogtau_du_away = (dtau_dlama * lam_away) / tau  # u_away = a_away + d_home

    # Poisson term: d/du [x*u - exp(u)] = x - exp(u) = observed - lambda.
    poisson_grad_home = home_goals - lam_home  # w.r.t. u_home
    poisson_grad_away = away_goals - lam_away  # w.r.t. u_away

    total_grad_home = weights * (poisson_grad_home + dlogtau_du_home)
    total_grad_away = weights * (poisson_grad_away + dlogtau_du_away)

    grad_attack = np.zeros(n_teams)
    grad_defence = np.zeros(n_teams)
    np.add.at(grad_attack, home_idx, total_grad_home)  # u_home depends on a_home
    np.add.at(grad_defence, away_idx, total_grad_home)  # u_home depends on d_away
    np.add.at(grad_attack, away_idx, total_grad_away)  # u_away depends on a_away
    np.add.at(grad_defence, home_idx, total_grad_away)  # u_away depends on d_home

    grad_home_adv = float(np.sum(total_grad_home * (~is_neutral)))
    grad_rho = float(np.sum(weights * dtau_drho / tau))

    # Negate (we're computing grad of NLL = -LL), then add penalty/ridge grads.
    grad_attack = (
        -grad_attack
        + 2 * IDENTIFIABILITY_PENALTY * attack.mean() / n_teams
        + 2 * RIDGE_PENALTY * attack
    )
    grad_defence = (
        -grad_defence
        + 2 * IDENTIFIABILITY_PENALTY * defence.mean() / n_teams
        + 2 * RIDGE_PENALTY * defence
    )
    grad_home_adv = -grad_home_adv
    grad_rho = -grad_rho

    return np.concatenate([grad_attack, grad_defence, [grad_home_adv, grad_rho]])


def fit_dixon_coles(
    matches: pd.DataFrame,
    xi: float = DEFAULT_XI,
    reference_date: pd.Timestamp | None = None,
    elo_lookup: dict[str, float] | None = None,
    use_elo_covariate: bool = False,
) -> DixonColesModel:
    """Fit a time-weighted Dixon-Coles model by maximum likelihood.

    `matches` must have columns: date, home_team, away_team, home_score,
    away_score, is_neutral, tier_weight. All matches are assumed to be
    strictly in the training window -- the caller (ml/evaluation/backtest.py)
    is responsible for enforcing the train/test date cutoff.
    """
    if reference_date is None:
        reference_date = matches["date"].max()

    teams = sorted(set(matches["home_team"]) | set(matches["away_team"]))
    team_index = {t: i for i, t in enumerate(teams)}
    n_teams = len(teams)

    home_idx = matches["home_team"].map(team_index).to_numpy()
    away_idx = matches["away_team"].map(team_index).to_numpy()
    home_goals = matches["home_score"].to_numpy(dtype=float)
    away_goals = matches["away_score"].to_numpy(dtype=float)
    is_neutral = matches["is_neutral"].to_numpy(dtype=bool)

    days_ago = (reference_date - matches["date"]).dt.days.to_numpy(dtype=float)
    days_ago = np.clip(days_ago, 0, None)
    recency_weight = np.exp(-xi * days_ago)
    tier_weight = matches["tier_weight"].to_numpy(dtype=float) if "tier_weight" in matches else 1.0
    weights = recency_weight * tier_weight

    elo_diff_std = None
    if use_elo_covariate and elo_lookup is not None:
        home_elo = matches["home_team"].map(lambda t: elo_lookup.get(t, 1500.0)).to_numpy()
        away_elo = matches["away_team"].map(lambda t: elo_lookup.get(t, 1500.0)).to_numpy()
        elo_diff_std = (home_elo - away_elo) / 400.0

    n_extra = 3 if use_elo_covariate else 2
    x0 = np.zeros(2 * n_teams + n_extra)
    x0[2 * n_teams] = 0.25  # home_advantage init (log-scale, roughly +28% goals)

    bounds = [(-3, 3)] * n_teams + [(-3, 3)] * n_teams + [(-1, 1), RHO_BOUNDS]
    if use_elo_covariate:
        bounds += [(-2, 2)]

    jac = None
    if not use_elo_covariate:
        jac = _neg_log_likelihood_grad

    result = minimize(
        _neg_log_likelihood,
        x0,
        args=(
            n_teams,
            home_idx,
            away_idx,
            home_goals,
            away_goals,
            is_neutral,
            weights,
            elo_diff_std,
        ),
        method="L-BFGS-B",
        jac=jac,
        bounds=bounds,
        options={"maxiter": 300},
    )

    params = result.x
    attack = params[:n_teams]
    defence = params[n_teams : 2 * n_teams]
    home_adv = params[2 * n_teams]
    rho = params[2 * n_teams + 1]
    elo_beta = params[2 * n_teams + 2] if use_elo_covariate else None

    log_likelihood = -_neg_log_likelihood(
        params,
        n_teams,
        home_idx,
        away_idx,
        home_goals,
        away_goals,
        is_neutral,
        weights,
        elo_diff_std,
    )

    return DixonColesModel(
        teams=teams,
        team_index=team_index,
        attack=attack,
        defence=defence,
        home_advantage=home_adv,
        rho=rho,
        elo_beta=elo_beta,
        elo_lookup=elo_lookup if use_elo_covariate else None,
        xi=xi,
        train_cutoff=reference_date,
        log_likelihood=log_likelihood,
    )
