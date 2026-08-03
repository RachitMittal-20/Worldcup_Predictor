"""Loads the trained model artifact into memory at API startup.

Fails loudly (raises) if no artifact is present -- the API should never
silently serve without a model. ARTIFACT_PATH is env-overridable so a
container can mount a freshly trained artifact without a code change.
"""

from __future__ import annotations

import os
import pickle
from pathlib import Path
from typing import Any

ARTIFACT_PATH = Path(os.environ.get("ARTIFACT_PATH", "ml/artifacts/latest.pkl"))


class ModelNotLoadedError(RuntimeError):
    pass


class ModelService:
    def __init__(self, artifact_path: Path = ARTIFACT_PATH):
        self.artifact_path = artifact_path
        self._artifact: dict[str, Any] | None = None

    def load(self) -> None:
        if not self.artifact_path.exists():
            raise ModelNotLoadedError(
                f"No model artifact found at {self.artifact_path}. "
                f"Run `python -m ml.pipeline.train --cutoff <date>` first."
            )
        with open(self.artifact_path, "rb") as f:
            self._artifact = pickle.load(f)

    @property
    def loaded(self) -> bool:
        return self._artifact is not None

    def _require_loaded(self) -> dict[str, Any]:
        if self._artifact is None:
            raise ModelNotLoadedError("Model artifact not loaded. Call .load() first.")
        return self._artifact

    @property
    def version(self) -> str:
        return self._require_loaded()["version"]

    @property
    def model(self):
        return self._require_loaded()["model"]

    @property
    def elo_ratings(self) -> list[dict]:
        return self._require_loaded()["elo_ratings"]

    def elo_for(self, team: str) -> float:
        for row in self.elo_ratings:
            if row["team"] == team:
                return row["elo"]
        return 1500.0

    def metadata(self) -> dict:
        artifact = self._require_loaded()
        return {
            "version": artifact["version"],
            "train_cutoff": artifact["train_cutoff"],
            "n_train_matches": artifact["n_train_matches"],
            "n_teams": len(artifact["model"].teams),
            "rho": artifact["model"].rho,
            "home_advantage": artifact["model"].home_advantage,
        }


model_service = ModelService()
