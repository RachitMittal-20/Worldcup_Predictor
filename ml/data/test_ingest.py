import pandas as pd
import pytest

from ml.data.ingest import TEAM_ALIASES, _assign_tier, _normalize_team, load_results


@pytest.fixture(scope="module")
def matches() -> pd.DataFrame:
    return load_results()


def test_team_aliases_applied(matches: pd.DataFrame) -> None:
    all_teams = set(matches["home_team"]) | set(matches["away_team"])
    for old_name in TEAM_ALIASES:
        assert old_name not in all_teams, f"unmapped alias leaked through: {old_name}"


def test_no_null_scores(matches: pd.DataFrame) -> None:
    assert matches["home_score"].isna().sum() == 0
    assert matches["away_score"].isna().sum() == 0


def test_scores_nonnegative(matches: pd.DataFrame) -> None:
    assert (matches["home_score"] >= 0).all()
    assert (matches["away_score"] >= 0).all()


def test_dates_sorted(matches: pd.DataFrame) -> None:
    dates = matches["date"]
    assert dates.is_monotonic_increasing


def test_row_count_in_expected_range(matches: pd.DataFrame) -> None:
    # Sanity bound, not a hardcoded exact count -- the source dataset grows
    # over time as new matches are played.
    assert 40_000 <= len(matches) <= 100_000


def test_no_team_plays_itself(matches: pd.DataFrame) -> None:
    assert (matches["home_team"] != matches["away_team"]).all()


def test_normalize_team_maps_known_alias() -> None:
    assert _normalize_team("West Germany") == "Germany"
    assert _normalize_team("Czechoslovakia") == "Czechia"


def test_normalize_team_passes_through_unknown() -> None:
    assert _normalize_team("Brazil") == "Brazil"


def test_assign_tier_qualifier_not_misclassified_as_world_cup() -> None:
    assert _assign_tier("FIFA World Cup qualification") == "qualifier"
    assert _assign_tier("FIFA World Cup") == "world_cup"


def test_assign_tier_friendly() -> None:
    assert _assign_tier("Friendly") == "friendly"


def test_tier_weight_present_for_all_tiers(matches: pd.DataFrame) -> None:
    assert matches["tier_weight"].isna().sum() == 0
