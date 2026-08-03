"""ORM models.

predictions exists so we can log a prediction BEFORE the match is played and
score it later (resolved_at / actual_outcome), which is what lets the
frontend's /log page show a genuine, tamper-proof track record rather than a
backtest number that could in principle be cherry-picked after the fact.
"""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from api.app.db.base import Base

JSONType = JSON().with_variant(JSONB(), "postgresql")


def _uuid() -> str:
    return str(uuid.uuid4())


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    confederation: Mapped[str | None] = mapped_column(String, nullable=True)
    current_elo: Mapped[float] = mapped_column(Float, default=1500.0)
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime, default=dt.datetime.utcnow, onupdate=dt.datetime.utcnow
    )


class Match(Base):
    __tablename__ = "matches"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    date: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False, index=True)
    home_team_id: Mapped[str] = mapped_column(String, ForeignKey("teams.id"), nullable=False)
    away_team_id: Mapped[str] = mapped_column(String, ForeignKey("teams.id"), nullable=False)
    home_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    away_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    neutral: Mapped[bool] = mapped_column(Boolean, default=False)
    tournament: Mapped[str | None] = mapped_column(String, nullable=True)
    tier: Mapped[str | None] = mapped_column(String, nullable=True)


class ModelRun(Base):
    __tablename__ = "model_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    version: Mapped[str] = mapped_column(String, unique=True, nullable=False, index=True)
    trained_at: Mapped[dt.datetime] = mapped_column(DateTime, default=dt.datetime.utcnow)
    train_cutoff_date: Mapped[dt.datetime] = mapped_column(DateTime, nullable=False)
    log_loss: Mapped[float | None] = mapped_column(Float, nullable=True)
    brier: Mapped[float | None] = mapped_column(Float, nullable=True)
    params: Mapped[dict | None] = mapped_column(JSONType, nullable=True)


class Prediction(Base):
    """A logged prediction. resolved_at / actual_outcome are filled in later
    by the daily resolution job (api/app/services/resolve.py) once the real
    match result is known -- never backfilled retroactively before the
    match is played, which is what makes /predictions/recent a genuine
    forward-looking track record rather than a backtest presented as one."""

    __tablename__ = "predictions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=_uuid)
    match_key: Mapped[str] = mapped_column(String, index=True, nullable=False)
    home_team_id: Mapped[str] = mapped_column(String, ForeignKey("teams.id"), nullable=False)
    away_team_id: Mapped[str] = mapped_column(String, ForeignKey("teams.id"), nullable=False)
    neutral: Mapped[bool] = mapped_column(Boolean, default=False)

    p_home: Mapped[float] = mapped_column(Float, nullable=False)
    p_draw: Mapped[float] = mapped_column(Float, nullable=False)
    p_away: Mapped[float] = mapped_column(Float, nullable=False)
    expected_goals_home: Mapped[float] = mapped_column(Float, nullable=False)
    expected_goals_away: Mapped[float] = mapped_column(Float, nullable=False)
    top_scorelines: Mapped[list | None] = mapped_column(JSONType, nullable=True)

    model_version: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime, default=dt.datetime.utcnow, index=True
    )

    resolved_at: Mapped[dt.datetime | None] = mapped_column(DateTime, nullable=True)
    actual_outcome: Mapped[str | None] = mapped_column(String, nullable=True)
