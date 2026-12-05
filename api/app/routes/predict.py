"""/predict and /predictions/recent.

/predict always answers from the in-memory model. Saving the prediction to the
database is best-effort: if the DB write fails (DB down, expired, locked), the
error is logged, the session is rolled back and the user still gets their
prediction. Only /predictions/recent, which exists purely to read that log,
reports the DB as unavailable (503).
"""

import datetime as dt
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from api.app.db.base import get_db
from api.app.db.models import Prediction, Team
from api.app.schemas import PredictionLogEntry, PredictRequest, PredictResponse, ScorelineProb
from api.app.services.model import model_service
from ml.models.simulate import simulate_match

router = APIRouter()
logger = logging.getLogger("worldcup_predictor")


def _get_or_create_team(db: Session, name: str) -> Team:
    # Teams are created lazily the first time they appear in a prediction.
    team = db.query(Team).filter_by(name=name).one_or_none()
    if team is None:
        team = Team(name=name, current_elo=model_service.elo_for(name))
        db.add(team)
        db.flush()  # assigns team.id without committing yet
    return team


def _log_prediction(db: Session, req: PredictRequest, result) -> None:
    """Writes one row to the predictions log. Never raises: a logging failure
    must not turn a successful prediction into a 500."""
    try:
        home_team = _get_or_create_team(db, req.home_team)
        away_team = _get_or_create_team(db, req.away_team)
        db.add(
            Prediction(
                match_key=f"{req.home_team}-{req.away_team}-{dt.date.today().isoformat()}",
                home_team_id=home_team.id,
                away_team_id=away_team.id,
                neutral=req.neutral,
                p_home=result.home_win,
                p_draw=result.draw,
                p_away=result.away_win,
                expected_goals_home=result.expected_goals_home,
                expected_goals_away=result.expected_goals_away,
                top_scorelines=[
                    {"home_goals": h, "away_goals": a, "probability": p}
                    for (h, a), p in result.top_scorelines
                ],
                model_version=model_service.version,
                created_at=dt.datetime.utcnow(),
            )
        )
        db.commit()
    except SQLAlchemyError as e:
        db.rollback()  # leave the session clean for the next request
        logger.warning("Prediction not logged (database unavailable): %s", e)


@router.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest, db: Session = Depends(get_db)) -> PredictResponse:
    if not model_service.loaded:
        raise HTTPException(status_code=503, detail="Model not loaded")

    # Reject teams the fitted model has never seen.
    model = model_service.model
    known_teams = {t for t in model.teams}
    if req.home_team not in known_teams:
        raise HTTPException(status_code=404, detail=f"Unknown team: {req.home_team}")
    if req.away_team not in known_teams:
        raise HTTPException(status_code=404, detail=f"Unknown team: {req.away_team}")

    # Monte Carlo simulation of the match from the Dixon-Coles goal model.
    result = simulate_match(
        model, req.home_team, req.away_team, neutral=req.neutral, n=req.n_simulations
    )

    _log_prediction(db, req, result)  # best-effort, see module docstring

    return PredictResponse(
        home_team=req.home_team,
        away_team=req.away_team,
        neutral=req.neutral,
        p_home=result.home_win,
        p_draw=result.draw,
        p_away=result.away_win,
        expected_goals_home=result.expected_goals_home,
        expected_goals_away=result.expected_goals_away,
        top_scorelines=[
            ScorelineProb(home_goals=h, away_goals=a, probability=p)
            for (h, a), p in result.top_scorelines
        ],
        home_elo=model_service.elo_for(req.home_team),
        away_elo=model_service.elo_for(req.away_team),
        model_version=model_service.version,
        n_simulations=result.n_simulations,
    )


@router.get("/predictions/recent", response_model=list[PredictionLogEntry])
def recent_predictions(limit: int = 50, db: Session = Depends(get_db)) -> list[PredictionLogEntry]:
    # This endpoint only reads the log, so a DB failure is reported honestly as 503.
    try:
        rows = db.query(Prediction).order_by(Prediction.created_at.desc()).limit(limit).all()
        out = []
        for r in rows:
            home = db.query(Team).filter_by(id=r.home_team_id).one()
            away = db.query(Team).filter_by(id=r.away_team_id).one()
            out.append(
                PredictionLogEntry(
                    id=r.id,
                    home_team=home.name,
                    away_team=away.name,
                    neutral=r.neutral,
                    p_home=r.p_home,
                    p_draw=r.p_draw,
                    p_away=r.p_away,
                    created_at=r.created_at,
                    resolved_at=r.resolved_at,
                    actual_outcome=r.actual_outcome,
                )
            )
        return out
    except SQLAlchemyError as e:
        logger.warning("Prediction log unavailable: %s", e)
        raise HTTPException(status_code=503, detail="Prediction log is temporarily unavailable")
