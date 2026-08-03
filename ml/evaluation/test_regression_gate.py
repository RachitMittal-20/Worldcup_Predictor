import json

import pytest

from ml.evaluation import regression_gate as gate


def test_ci_baseline_file_exists_and_has_expected_shape():
    assert gate.BASELINE_PATH.exists(), (
        "ci_baseline.json is missing -- run "
        "`python -m ml.evaluation.regression_gate --update-baseline` and commit it."
    )
    baseline = json.loads(gate.BASELINE_PATH.read_text())
    for key in ("start_year", "end_year", "lookback_years", "n_matches", "dc_log_loss", "dc_brier"):
        assert key in baseline


def test_baseline_config_matches_script_constants():
    """If someone changes CI_START_YEAR etc. without regenerating the
    baseline, the gate should refuse to compare (not silently pass)."""
    baseline = json.loads(gate.BASELINE_PATH.read_text())
    assert baseline["start_year"] == gate.CI_START_YEAR
    assert baseline["end_year"] == gate.CI_END_YEAR
    assert baseline["lookback_years"] == gate.CI_LOOKBACK_YEARS


@pytest.mark.parametrize(
    "current_ll,baseline_ll,should_pass",
    [
        (0.85, 0.85, True),  # identical
        (0.84, 0.85, True),  # improved
        (0.86, 0.85, True),  # within 2% tolerance (~1.18%)
        (0.90, 0.85, False),  # ~5.9% worse -- fails
    ],
)
def test_tolerance_threshold_logic(current_ll, baseline_ll, should_pass):
    relative_change = (current_ll - baseline_ll) / baseline_ll
    passed = relative_change <= gate.TOLERANCE
    assert passed == should_pass
