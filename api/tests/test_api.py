import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    # Import after conftest has set ARTIFACT_PATH / DATABASE_URL env vars.
    from api.app.main import app

    with TestClient(app) as c:
        yield c


def test_health_ok(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["model_version"] == "test-version-0001"


def test_list_teams(client):
    resp = client.get("/teams")
    assert resp.status_code == 200
    teams = resp.json()
    assert len(teams) == 6
    names = {t["name"] for t in teams}
    assert "Brazil" in names


def test_list_teams_filtered(client):
    resp = client.get("/teams?q=fra")
    assert resp.status_code == 200
    teams = resp.json()
    assert all("fra" in t["name"].lower() for t in teams)


def test_predict_success(client):
    resp = client.post(
        "/predict",
        json={
            "home_team": "Brazil",
            "away_team": "Argentina",
            "neutral": True,
            "n_simulations": 2000,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    total = body["p_home"] + body["p_draw"] + body["p_away"]
    assert abs(total - 1.0) < 1e-6
    assert len(body["top_scorelines"]) == 5
    assert body["model_version"] == "test-version-0001"


def test_predict_unknown_team(client):
    resp = client.post("/predict", json={"home_team": "Narnia", "away_team": "Brazil"})
    assert resp.status_code == 404


def test_predict_identical_teams_rejected(client):
    resp = client.post("/predict", json={"home_team": "Brazil", "away_team": "Brazil"})
    assert resp.status_code == 422


def test_predict_invalid_n_simulations(client):
    resp = client.post(
        "/predict", json={"home_team": "Brazil", "away_team": "Argentina", "n_simulations": 10}
    )
    assert resp.status_code == 422


def test_predict_logs_to_recent(client):
    client.post(
        "/predict", json={"home_team": "Spain", "away_team": "England", "n_simulations": 1000}
    )
    resp = client.get("/predictions/recent?limit=5")
    assert resp.status_code == 200
    entries = resp.json()
    assert len(entries) >= 1
    assert entries[0]["home_team"] in {"Spain", "Brazil"}


def test_model_info(client):
    resp = client.get("/model/info")
    assert resp.status_code == 200
    body = resp.json()
    assert body["version"] == "test-version-0001"
    assert body["n_teams"] == 6
