import pandas as pd
import pytest

from ml.models.elo import INITIAL_RATING, EloEngine, win_probability_from_elo_diff


def _match(date, home, away, hs, aw, neutral=False, tier="friendly"):
    return {
        "date": pd.Timestamp(date),
        "home_team": home,
        "away_team": away,
        "home_score": hs,
        "away_score": aw,
        "is_neutral": neutral,
        "tier": tier,
    }


@pytest.fixture
def toy_matches() -> pd.DataFrame:
    rows = [
        _match("2020-01-01", "A", "B", 2, 0, tier="friendly"),
        _match("2020-06-01", "A", "C", 1, 1, tier="qualifier"),
        _match("2021-01-01", "B", "C", 3, 0, neutral=True, tier="world_cup"),
        _match("2021-06-01", "A", "B", 0, 1, tier="continental"),
    ]
    return pd.DataFrame(rows)


def test_new_team_gets_initial_rating():
    engine = EloEngine()
    assert engine.current_rating("Nowhereland") == INITIAL_RATING


def test_winning_team_gains_rating(toy_matches):
    engine = EloEngine().fit(toy_matches)
    # A beat B 2-0 as underdog-neutral start; both start at 1500, so A should
    # end above 1500 after winning its first match.
    assert engine.rating_at("A", pd.Timestamp("2020-01-02")) > INITIAL_RATING
    assert engine.rating_at("B", pd.Timestamp("2020-01-02")) < INITIAL_RATING


def test_beating_stronger_team_gains_more_than_beating_weaker_team():
    # Build two scenarios: underdog beats a boosted team vs beats an equal team.
    engine = EloEngine()
    strong_setup = pd.DataFrame(
        [
            _match("2019-01-01", "Strong", "Filler1", 5, 0, tier="world_cup"),
            _match("2019-02-01", "Strong", "Filler2", 5, 0, tier="world_cup"),
        ]
    )
    engine.fit(strong_setup)
    assert engine.current_rating("Strong") > INITIAL_RATING

    upset = pd.DataFrame([_match("2019-03-01", "Underdog", "Strong", 1, 0, tier="world_cup")])
    engine.histories.setdefault("Underdog", engine._history("Underdog"))
    engine.fit(upset)
    underdog_gain_vs_strong = engine.current_rating("Underdog") - INITIAL_RATING

    engine2 = EloEngine()
    even = pd.DataFrame([_match("2019-03-01", "Underdog2", "Even", 1, 0, tier="world_cup")])
    engine2.fit(even)
    underdog_gain_vs_even = engine2.current_rating("Underdog2") - INITIAL_RATING

    assert underdog_gain_vs_strong > underdog_gain_vs_even


def test_rating_at_never_uses_future_matches(toy_matches):
    engine = EloEngine().fit(toy_matches)
    rating_before_any_match = engine.rating_at("A", pd.Timestamp("2019-12-31"))
    assert rating_before_any_match == INITIAL_RATING

    rating_mid_history = engine.rating_at("A", pd.Timestamp("2020-03-01"))
    rating_final = engine.rating_at("A", pd.Timestamp("2099-01-01"))
    # The mid-history rating must differ from (and predate) the final rating,
    # proving rating_at is not just returning the end-state value.
    assert rating_mid_history != rating_final


def test_home_advantage_applied_for_non_neutral(toy_matches):
    engine = EloEngine(home_advantage=100.0)
    matches = pd.DataFrame([_match("2020-01-01", "Home", "Away", 1, 1, neutral=False)])
    engine.fit(matches)
    # A draw against an effectively-boosted opponent (home advantage means
    # the model expected the home team to win) should REDUCE the home team's
    # rating even though the match itself was a draw.
    assert engine.current_rating("Home") < INITIAL_RATING
    assert engine.current_rating("Away") > INITIAL_RATING


def test_home_advantage_not_applied_for_neutral():
    engine = EloEngine(home_advantage=100.0)
    matches = pd.DataFrame([_match("2020-01-01", "Home", "Away", 1, 1, neutral=True)])
    engine.fit(matches)
    # Neutral-venue draw between equally-rated teams: ratings should be
    # essentially unchanged (both still expected 50/50).
    assert abs(engine.current_rating("Home") - INITIAL_RATING) < 1e-6
    assert abs(engine.current_rating("Away") - INITIAL_RATING) < 1e-6


def test_world_cup_moves_rating_more_than_friendly():
    engine_wc = EloEngine()
    engine_wc.fit(pd.DataFrame([_match("2020-01-01", "A", "B", 3, 0, tier="world_cup")]))

    engine_fr = EloEngine()
    engine_fr.fit(pd.DataFrame([_match("2020-01-01", "A", "B", 3, 0, tier="friendly")]))

    wc_gain = engine_wc.current_rating("A") - INITIAL_RATING
    fr_gain = engine_fr.current_rating("A") - INITIAL_RATING
    assert wc_gain > fr_gain


def test_ratings_table_sorted_descending(toy_matches):
    engine = EloEngine().fit(toy_matches)
    table = engine.ratings_table()
    assert list(table["elo"]) == sorted(table["elo"], reverse=True)


def test_win_probability_symmetric():
    p = win_probability_from_elo_diff(200)
    q = win_probability_from_elo_diff(-200)
    assert abs(p + q - 1.0) < 1e-9
    assert p > 0.5
