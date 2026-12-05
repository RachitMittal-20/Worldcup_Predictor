"""The API must keep serving predictions when the database is unreachable.

Regression test for a production outage: the free-tier Postgres expired, the
startup `create_all` raised, uvicorn exited with "Application startup failed",
and Render restarted the service in a loop -- so /teams and /predict never
answered even though neither needs the database.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# SQLite cannot open a file inside a directory that doesn't exist, so every
# connection attempt fails immediately with OperationalError -- the same class
# of error as an unreachable Postgres host, without a slow DNS lookup.
BROKEN_URL = "sqlite:////nonexistent-dir/never/worldcup.db"


@pytest.fixture
def broken_db_client(monkeypatch):
    from api.app import main
    from api.app.db.base import get_db

    broken_engine = create_engine(BROKEN_URL)
    BrokenSession = sessionmaker(bind=broken_engine)

    def broken_get_db():
        db = BrokenSession()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(main, "engine", broken_engine)  # used by create_all at startup
    main.app.dependency_overrides[get_db] = broken_get_db  # used by the routes
    try:
        with TestClient(main.app) as c:  # entering runs the lifespan (startup)
            yield c
    finally:
        main.app.dependency_overrides.pop(get_db, None)


def test_startup_survives_dead_database(broken_db_client):
    assert broken_db_client.app.state.db_available is False
    assert broken_db_client.get("/health").status_code == 200


def test_teams_served_without_database(broken_db_client):
    resp = broken_db_client.get("/teams")
    assert resp.status_code == 200
    assert len(resp.json()) == 6


def test_predict_served_without_database(broken_db_client):
    resp = broken_db_client.post(
        "/predict",
        json={"home_team": "Brazil", "away_team": "France", "neutral": True, "n_simulations": 2000},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert abs(body["p_home"] + body["p_draw"] + body["p_away"] - 1) < 1e-6


def test_prediction_log_reports_503_without_database(broken_db_client):
    assert broken_db_client.get("/predictions/recent").status_code == 503
