"""Pydantic request/response models for the API."""

from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, Field, field_validator


class HealthResponse(BaseModel):
    status: str
    model_version: str | None
    uptime_seconds: float


class TeamOut(BaseModel):
    name: str
    elo: float
    matches_played: int


class PredictRequest(BaseModel):
    home_team: str
    away_team: str
    neutral: bool = False
    n_simulations: int = Field(default=10_000, ge=100, le=100_000)

    @field_validator("away_team")
    @classmethod
    def teams_must_differ(cls, v: str, info) -> str:
        home = info.data.get("home_team")
        if home is not None and v.strip().lower() == home.strip().lower():
            raise ValueError("home_team and away_team must be different")
        return v


class ScorelineProb(BaseModel):
    home_goals: int
    away_goals: int
    probability: float


class PredictResponse(BaseModel):
    home_team: str
    away_team: str
    neutral: bool
    p_home: float
    p_draw: float
    p_away: float
    expected_goals_home: float
    expected_goals_away: float
    top_scorelines: list[ScorelineProb]
    home_elo: float
    away_elo: float
    model_version: str
    n_simulations: int


class PredictionLogEntry(BaseModel):
    id: str
    home_team: str
    away_team: str
    neutral: bool
    p_home: float
    p_draw: float
    p_away: float
    created_at: dt.datetime
    resolved_at: dt.datetime | None
    actual_outcome: str | None


class ModelInfoResponse(BaseModel):
    version: str
    train_cutoff: str
    n_train_matches: int
    n_teams: int
    rho: float
    home_advantage: float
    backtest_log_loss: float | None
    backtest_brier: float | None
    backtest_accuracy: float | None
