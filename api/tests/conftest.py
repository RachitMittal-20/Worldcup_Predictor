import os
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


@pytest.fixture(scope="session", autouse=True)
def _build_test_artifact(tmp_path_factory):
    """Builds a small, fast model artifact for the test session so the API
    doesn't depend on the real ~50k-match dataset (slow, network-dependent)
    being available in CI."""
    from ml.models.dixon_coles import fit_dixon_coles
    from ml.models.elo import EloEngine

    rng = np.random.default_rng(0)
    teams = ["Brazil", "Argentina", "France", "Germany", "Spain", "England"]
    strength = {t: rng.normal(0, 0.4) for t in teams}
    rows = []
    start = pd.Timestamp("2020-01-01")
    for k in range(300):
        home, away = rng.choice(teams, size=2, replace=False)
        lam_h = np.exp(0.3 + strength[home] - strength[away])
        lam_a = np.exp(strength[away] - strength[home])
        rows.append(
            {
                "date": start + pd.Timedelta(days=k),
                "home_team": home,
                "away_team": away,
                "home_score": int(rng.poisson(lam_h)),
                "away_score": int(rng.poisson(lam_a)),
                "is_neutral": False,
                "tier": "friendly",
                "tier_weight": 1.0,
            }
        )
    matches = pd.DataFrame(rows)

    elo = EloEngine().fit(matches)
    elo_lookup = {t: elo.current_rating(t) for t in elo.histories}
    model = fit_dixon_coles(matches, elo_lookup=elo_lookup)

    artifact_dir = tmp_path_factory.mktemp("artifacts")
    artifact_path = artifact_dir / "latest.pkl"
    with open(artifact_path, "wb") as f:
        pickle.dump(
            {
                "model": model,
                "elo_ratings": elo.ratings_table().to_dict(orient="records"),
                "version": "test-version-0001",
                "train_cutoff": "2020-12-31",
                "n_train_matches": len(matches),
            },
            f,
        )

    db_path = artifact_dir / "test.db"
    os.environ["ARTIFACT_PATH"] = str(artifact_path)
    os.environ["DATABASE_URL"] = f"sqlite:///{db_path}"
    yield
