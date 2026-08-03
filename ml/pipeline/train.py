"""
Reproducible training CLI.

Usage:
    python -m ml.pipeline.train --cutoff 2026-08-01 --output ml/artifacts

Fits Elo + Dixon-Coles on all matches strictly before --cutoff, evaluates on
a small holdout immediately after the cutoff (if available) purely as a
sanity check (NOT a substitute for the walk-forward backtest in
ml/evaluation/backtest.py, which is the real validation), and writes a
versioned artifact. Version = <git short SHA>-<UTC timestamp>, so every
served prediction can be traced back to the exact code and data cutoff that
produced it -- this is what api/app/services/model.py loads at startup, and
what the CI model-regression gate compares against.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import pickle
import subprocess
from pathlib import Path

import pandas as pd

from ml.data.ingest import load_or_build
from ml.evaluation.backtest import _actual_outcome, _dc_probs, brier_score, log_loss
from ml.models.dixon_coles import fit_dixon_coles
from ml.models.elo import EloEngine

DEFAULT_LOOKBACK_YEARS = 15


def _git_sha() -> str:
    try:
        return (
            subprocess.check_output(
                ["git", "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL
            )
            .decode()
            .strip()
        )
    except Exception:
        return "nogit"


def train(cutoff: str, output_dir: Path, lookback_years: int = DEFAULT_LOOKBACK_YEARS) -> dict:
    cutoff_ts = pd.Timestamp(cutoff)
    matches = load_or_build()

    elo_train = matches[matches["date"] < cutoff_ts].reset_index(drop=True)
    window_start = cutoff_ts - pd.DateOffset(years=lookback_years)
    dc_train = elo_train[elo_train["date"] >= window_start].reset_index(drop=True)

    assert dc_train["date"].max() < cutoff_ts, "leakage: training data extends past cutoff"

    elo = EloEngine().fit(elo_train)
    elo_lookup = {t: elo.current_rating(t) for t in elo.histories}

    model = fit_dixon_coles(
        dc_train, reference_date=cutoff_ts, elo_lookup=elo_lookup, use_elo_covariate=False
    )

    holdout = matches[
        (matches["date"] >= cutoff_ts) & (matches["date"] < cutoff_ts + pd.DateOffset(days=90))
    ].reset_index(drop=True)

    holdout_metrics = {}
    if len(holdout) > 0:
        probs = _dc_probs(model, holdout)
        actuals = [_actual_outcome(r.home_score, r.away_score) for r in holdout.itertuples()]
        holdout_metrics = {
            "n": len(holdout),
            "log_loss": log_loss(probs, actuals),
            "brier": brier_score(probs, actuals),
        }

    version = f"{_git_sha()}-{dt.datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}"

    output_dir.mkdir(parents=True, exist_ok=True)
    artifact_path = output_dir / f"model_{version}.pkl"
    with open(artifact_path, "wb") as f:
        pickle.dump(
            {
                "model": model,
                "elo_ratings": elo.ratings_table().to_dict(orient="records"),
                "version": version,
                "train_cutoff": str(cutoff_ts),
                "lookback_years": lookback_years,
                "n_train_matches": len(dc_train),
                "holdout_metrics": holdout_metrics,
            },
            f,
        )

    latest_path = output_dir / "latest.pkl"
    with open(latest_path, "wb") as f:
        pickle.dump(
            {
                "model": model,
                "elo_ratings": elo.ratings_table().to_dict(orient="records"),
                "version": version,
                "train_cutoff": str(cutoff_ts),
                "lookback_years": lookback_years,
                "n_train_matches": len(dc_train),
                "holdout_metrics": holdout_metrics,
            },
            f,
        )

    metadata = {
        "version": version,
        "train_cutoff": str(cutoff_ts),
        "n_train_matches": len(dc_train),
        "n_teams": len(model.teams),
        "rho": model.rho,
        "home_advantage": model.home_advantage,
        "holdout_metrics": holdout_metrics,
    }
    with open(output_dir / f"model_{version}.json", "w") as f:
        json.dump(metadata, f, indent=2)

    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Train the Dixon-Coles + Elo model and save a versioned artifact."
    )
    parser.add_argument(
        "--cutoff",
        required=True,
        help="Train on all matches strictly before this date (YYYY-MM-DD).",
    )
    parser.add_argument(
        "--output", default="ml/artifacts", help="Output directory for the artifact."
    )
    parser.add_argument("--lookback-years", type=int, default=DEFAULT_LOOKBACK_YEARS)
    args = parser.parse_args()

    metadata = train(args.cutoff, Path(args.output), args.lookback_years)
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
