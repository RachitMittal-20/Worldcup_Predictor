import datetime as dt

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from api.app.db.base import Base
from api.app.db.models import Match, ModelRun, Prediction, Team


@pytest.fixture
def session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    s = Session()
    yield s
    s.close()


def test_create_team(session):
    t = Team(name="Brazil", confederation="CONMEBOL", current_elo=2080.0)
    session.add(t)
    session.commit()
    fetched = session.query(Team).filter_by(name="Brazil").one()
    assert fetched.current_elo == 2080.0


def test_team_name_unique(session):
    session.add(Team(name="Brazil"))
    session.commit()
    session.add(Team(name="Brazil"))
    with pytest.raises(Exception):
        session.commit()


def test_create_match(session):
    home = Team(name="Argentina")
    away = Team(name="France")
    session.add_all([home, away])
    session.commit()

    m = Match(
        date=dt.datetime(2022, 12, 18),
        home_team_id=home.id,
        away_team_id=away.id,
        home_score=3,
        away_score=3,
        neutral=True,
        tournament="FIFA World Cup",
        tier="world_cup",
    )
    session.add(m)
    session.commit()
    fetched = session.query(Match).one()
    assert fetched.home_score == 3


def test_prediction_logged_before_resolution(session):
    home = Team(name="Spain")
    away = Team(name="Germany")
    session.add_all([home, away])
    session.commit()

    p = Prediction(
        match_key="spain-germany-2026-06-15",
        home_team_id=home.id,
        away_team_id=away.id,
        neutral=False,
        p_home=0.55,
        p_draw=0.22,
        p_away=0.23,
        expected_goals_home=1.8,
        expected_goals_away=1.1,
        top_scorelines=[{"score": "2-1", "prob": 0.09}],
        model_version="v1.0.0-abc123",
        created_at=dt.datetime.utcnow(),
    )
    session.add(p)
    session.commit()

    fetched = session.query(Prediction).one()
    assert fetched.resolved_at is None
    assert fetched.actual_outcome is None
    assert fetched.top_scorelines[0]["score"] == "2-1"


def test_prediction_resolution_updates_outcome(session):
    home = Team(name="Portugal")
    away = Team(name="Morocco")
    session.add_all([home, away])
    session.commit()

    p = Prediction(
        match_key="portugal-morocco-2026-06-20",
        home_team_id=home.id,
        away_team_id=away.id,
        neutral=True,
        p_home=0.5,
        p_draw=0.25,
        p_away=0.25,
        expected_goals_home=1.5,
        expected_goals_away=1.0,
        model_version="v1.0.0-abc123",
        created_at=dt.datetime.utcnow(),
    )
    session.add(p)
    session.commit()

    p.resolved_at = dt.datetime.utcnow()
    p.actual_outcome = "home_win"
    session.commit()

    fetched = session.query(Prediction).one()
    assert fetched.actual_outcome == "home_win"
    assert fetched.resolved_at is not None


def test_model_run_stores_params_json(session):
    run = ModelRun(
        version="v1.0.0-abc123",
        trained_at=dt.datetime.utcnow(),
        train_cutoff_date=dt.datetime(2026, 8, 1),
        log_loss=0.89,
        brier=0.517,
        params={"xi": 0.0006, "rho": -0.05, "home_advantage": 0.24},
    )
    session.add(run)
    session.commit()
    fetched = session.query(ModelRun).filter_by(version="v1.0.0-abc123").one()
    assert fetched.params["rho"] == -0.05
