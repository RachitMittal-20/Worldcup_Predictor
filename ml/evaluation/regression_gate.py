"""
CI model-regression gate.

Retrains the model on a small, fixed, fast-to-compute subset (a fixed
lookback window ending at a fixed cutoff) and compares its walk-forward log
loss against a committed baseline. If the new log loss is worse than the
baseline by more than TOLERANCE, the script exits non-zero -- this is the
check wired into .github/workflows/ci.yml to block a merge/deploy that
silently regresses the model (a bad feature change, a data-loading bug, an
accidental leakage fix that "improves" backtest numbers by cheating, etc.).

This is deliberately NOT the same run as the full 17-year backtest in
ml/results/backtest.json -- that one is slow (fits 17 separate models across
15-year rolling windows) and isn't meant to run on every PR. This gate uses
a much smaller, fixed 3-year evaluation window so it finishes in well under
a minute, trading statistical breadth for CI speed. The full backtest is
the one reported in the README and the /validation page; this one only
exists to catch regressions cheaply.

Usage:
    python -m ml.evaluation.regression_gate                 # check against baseline
    python -m ml.evaluation.regression_gate --update-baseline  # (re)write the baseline
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ml.data.ingest import load_or_build
from ml.evaluation.backtest import run_walk_forward_backtest

BASELINE_PATH = Path(__file__).resolve().parent / "ci_baseline.json"

# Fixed CI-subset config. Kept small and fixed so the comparison is
# apples-to-apples run over run; changing these values invalidates the
# committed baseline and requires --update-baseline.
CI_START_YEAR = 2023
CI_END_YEAR = 2026
CI_LOOKBACK_YEARS = 8

TOLERANCE = 0.02  # allow up to a 2% relative degradation before failing


def compute_ci_metrics() -> dict:
    matches = load_or_build()
    result = run_walk_forward_backtest(
        matches,
        start_year=CI_START_YEAR,
        end_year=CI_END_YEAR,
        checkpoint_path=None,  # don't touch the real backtest.json checkpoint
        lookback_years=CI_LOOKBACK_YEARS,
    )
    return {
        "start_year": CI_START_YEAR,
        "end_year": CI_END_YEAR,
        "lookback_years": CI_LOOKBACK_YEARS,
        "n_matches": result["overall"]["n_matches"],
        "dc_log_loss": result["overall"]["dc_log_loss"],
        "dc_brier": result["overall"]["dc_brier"],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--update-baseline", action="store_true")
    args = parser.parse_args()

    print(
        f"Computing CI-subset metrics ({CI_START_YEAR}-{CI_END_YEAR}, "
        f"{CI_LOOKBACK_YEARS}yr lookback)..."
    )
    current = compute_ci_metrics()
    print(json.dumps(current, indent=2))

    if args.update_baseline:
        BASELINE_PATH.write_text(json.dumps(current, indent=2) + "\n")
        print(f"Baseline written to {BASELINE_PATH}")
        return 0

    if not BASELINE_PATH.exists():
        print(
            f"ERROR: no baseline found at {BASELINE_PATH}. Run with --update-baseline first.",
            file=sys.stderr,
        )
        return 1

    baseline = json.loads(BASELINE_PATH.read_text())

    if (baseline["start_year"], baseline["end_year"], baseline["lookback_years"]) != (
        CI_START_YEAR,
        CI_END_YEAR,
        CI_LOOKBACK_YEARS,
    ):
        print(
            "ERROR: baseline was computed with different CI-subset config than "
            "this script currently uses. Re-run with --update-baseline after "
            "confirming the config change is intentional.",
            file=sys.stderr,
        )
        return 1

    baseline_ll = baseline["dc_log_loss"]
    current_ll = current["dc_log_loss"]
    # Log loss: LOWER is better, so a regression is an INCREASE.
    relative_change = (current_ll - baseline_ll) / baseline_ll

    print(f"\nBaseline log loss: {baseline_ll:.4f}")
    print(f"Current  log loss: {current_ll:.4f}")
    print(f"Relative change:   {relative_change:+.2%} (fail if > +{TOLERANCE:.0%})")

    if relative_change > TOLERANCE:
        print(
            f"\nFAIL: log loss regressed by {relative_change:.2%}, "
            f"exceeding the {TOLERANCE:.0%} tolerance.",
            file=sys.stderr,
        )
        return 1

    print("\nPASS: model performance within tolerance of baseline.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
