"""
Time-aware Elo rating engine for international football.

Two properties matter for correctness here, both of which are directly tested:

1. Ratings are stored as a full time series per team, not just a final value.
   `rating_at(team, date)` returns the rating as it stood strictly BEFORE that
   date. Using a team's end-of-history rating to "predict" an old match would
   be a leakage bug -- the walk-forward backtest (ml/evaluation/backtest.py)
   depends on this method being correct.

2. K-factor is scaled by tournament tier and by goal-difference margin, per
   the World Football Elo Ratings methodology (eloratings.net), so a World
   Cup final moves ratings far more than a friendly, and a 4-0 win moves
   ratings more than a 1-0 win.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

BASE_K = 40.0
HOME_ADVANTAGE = 60.0  # Elo points added to the home team's effective rating
INITIAL_RATING = 1500.0

TIER_K_MULTIPLIER = {
    "world_cup": 1.3,
    "continental": 1.1,
    "qualifier": 1.0,
    "other": 0.85,
    "friendly": 0.65,
}


def _margin_multiplier(goal_diff: int) -> float:
    """Margin-of-victory multiplier, World Football Elo Ratings formula."""
    gd = abs(goal_diff)
    if gd <= 1:
        return 1.0
    if gd == 2:
        return 1.5
    return (11 + gd) / 8


def _expected_score(rating_a: float, rating_b: float) -> float:
    return 1.0 / (1.0 + 10 ** ((rating_b - rating_a) / 400.0))


@dataclass
class EloHistory:
    """Rating time series for one team: parallel arrays of (date, rating)
    recorded immediately AFTER each match the team played, in chronological
    order."""

    team: str
    dates: list = field(default_factory=list)
    ratings: list = field(default_factory=list)

    def append(self, date: pd.Timestamp, rating: float) -> None:
        self.dates.append(date)
        self.ratings.append(rating)

    def rating_at(self, date: pd.Timestamp) -> float:
        """Rating strictly before `date`. If the team has no prior match,
        returns INITIAL_RATING."""
        if not self.dates:
            return INITIAL_RATING
        idx = np.searchsorted(np.array(self.dates), date, side="left")
        if idx == 0:
            return INITIAL_RATING
        return self.ratings[idx - 1]

    def current(self) -> float:
        return self.ratings[-1] if self.ratings else INITIAL_RATING


class EloEngine:
    def __init__(self, base_k: float = BASE_K, home_advantage: float = HOME_ADVANTAGE):
        self.base_k = base_k
        self.home_advantage = home_advantage
        self.histories: dict[str, EloHistory] = {}

    def _history(self, team: str) -> EloHistory:
        if team not in self.histories:
            self.histories[team] = EloHistory(team=team)
        return self.histories[team]

    def rating_at(self, team: str, date: pd.Timestamp) -> float:
        return self._history(team).rating_at(date)

    def current_rating(self, team: str) -> float:
        return self._history(team).current()

    def fit(self, matches: pd.DataFrame) -> "EloEngine":
        """Process matches in chronological order, updating ratings after
        each one. `matches` must already be sorted by date ascending
        (ml.data.ingest.load_results guarantees this)."""
        for row in matches.itertuples(index=False):
            self._update_one(
                date=row.date,
                home=row.home_team,
                away=row.away_team,
                home_score=row.home_score,
                away_score=row.away_score,
                is_neutral=row.is_neutral,
                tier=row.tier,
            )
        return self

    def _update_one(
        self,
        date: pd.Timestamp,
        home: str,
        away: str,
        home_score: int,
        away_score: int,
        is_neutral: bool,
        tier: str,
    ) -> None:
        home_hist = self._history(home)
        away_hist = self._history(away)

        r_home = home_hist.current()
        r_away = away_hist.current()

        effective_home = r_home + (0.0 if is_neutral else self.home_advantage)

        expected_home = _expected_score(effective_home, r_away)
        expected_away = 1.0 - expected_home

        if home_score > away_score:
            actual_home, actual_away = 1.0, 0.0
        elif home_score < away_score:
            actual_home, actual_away = 0.0, 1.0
        else:
            actual_home, actual_away = 0.5, 0.5

        goal_diff = home_score - away_score
        k = self.base_k * TIER_K_MULTIPLIER.get(tier, 0.85) * _margin_multiplier(goal_diff)

        new_r_home = r_home + k * (actual_home - expected_home)
        new_r_away = r_away + k * (actual_away - expected_away)

        home_hist.append(date, new_r_home)
        away_hist.append(date, new_r_away)

    def ratings_table(self) -> pd.DataFrame:
        """Current rating for every team, sorted descending."""
        rows = [
            {"team": team, "elo": hist.current(), "matches_played": len(hist.ratings)}
            for team, hist in self.histories.items()
        ]
        return pd.DataFrame(rows).sort_values("elo", ascending=False).reset_index(drop=True)


def win_probability_from_elo_diff(elo_diff: float) -> float:
    """Convenience: standard Elo win probability from a rating difference."""
    return _expected_score(elo_diff, 0.0)
