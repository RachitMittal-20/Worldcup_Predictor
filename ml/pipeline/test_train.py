import pickle

import pandas as pd

from ml.pipeline.train import train


def test_train_produces_versioned_artifact(tmp_path, monkeypatch):
    import ml.pipeline.train as train_module

    def fake_load_or_build():
        import numpy as np

        rng = np.random.default_rng(0)
        teams = [f"Team{i}" for i in range(8)]
        strength = {t: rng.normal(0, 0.4) for t in teams}
        rows = []
        start = pd.Timestamp("2020-01-01")
        for k in range(500):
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
        return pd.DataFrame(rows)

    monkeypatch.setattr(train_module, "load_or_build", fake_load_or_build)

    metadata = train("2021-06-01", tmp_path, lookback_years=5)

    assert (tmp_path / "latest.pkl").exists()
    assert (tmp_path / f"model_{metadata['version']}.pkl").exists()
    assert (tmp_path / f"model_{metadata['version']}.json").exists()

    with open(tmp_path / "latest.pkl", "rb") as f:
        artifact = pickle.load(f)
    assert artifact["version"] == metadata["version"]
    assert "model" in artifact
    assert artifact["n_train_matches"] > 0


def test_train_version_includes_timestamp(tmp_path, monkeypatch):
    import numpy as np

    import ml.pipeline.train as train_module

    def fake_load_or_build():
        rng = np.random.default_rng(1)
        teams = ["A", "B", "C", "D"]
        rows = []
        start = pd.Timestamp("2020-01-01")
        for k in range(100):
            home, away = rng.choice(teams, size=2, replace=False)
            rows.append(
                {
                    "date": start + pd.Timedelta(days=k),
                    "home_team": home,
                    "away_team": away,
                    "home_score": int(rng.poisson(1.3)),
                    "away_score": int(rng.poisson(1.1)),
                    "is_neutral": False,
                    "tier": "friendly",
                    "tier_weight": 1.0,
                }
            )
        return pd.DataFrame(rows)

    monkeypatch.setattr(train_module, "load_or_build", fake_load_or_build)
    metadata = train("2020-06-01", tmp_path, lookback_years=5)
    assert "T" in metadata["version"] and "Z" in metadata["version"]
