"""
Ingestion and cleaning for international football match data.

Source: martj42/international_results (GitHub), a community-maintained CSV of
international match results from 1872 to present (~48k matches). Also pulls
the companion shootouts.csv for penalty-shootout outcomes.

Design notes:
- Team names are normalized against historical political changes (e.g. West
  Germany -> Germany) via an explicit, auditable alias table rather than
  fuzzy matching, so every rename is a deliberate, reviewable decision.
- Tournament tier is assigned so the Elo engine (ml/models/elo.py) can weight
  a World Cup final very differently from a bilateral friendly.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd
import requests

RAW_URLS = {
    "results": "https://raw.githubusercontent.com/martj42/international_results/master/results.csv",
    "shootouts": "https://raw.githubusercontent.com/martj42/international_results/master/shootouts.csv",
    "goalscorers": "https://raw.githubusercontent.com/martj42/international_results/master/goalscorers.csv",
}

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"

# Explicit, auditable team-name normalization. Only add an entry here when a
# historical rename genuinely represents the same footballing entity across
# time -- do NOT use this to merge distinct teams (e.g. USSR and Russia are
# kept separate; Russia is treated as a successor state, not identical).
TEAM_ALIASES: dict[str, str] = {
    "West Germany": "Germany",
    "German DR": "Germany",  # East Germany merged into Germany post-1990
    "Yugoslavia": "Serbia",
    "Serbia and Montenegro": "Serbia",
    "Czechoslovakia": "Czechia",
    "Zaire": "DR Congo",
    "Burma": "Myanmar",
    "Dahomey": "Benin",
    "Upper Volta": "Burkina Faso",
    "Netherlands Antilles": "Curacao",
    "Swaziland": "Eswatini",
}

# Coarse tournament tiers used to scale Elo K-factor and Dixon-Coles sample
# weighting. Anything not matched falls into "other".
TIER_KEYWORDS = {
    "world_cup": ["FIFA World Cup"],
    "continental": [
        "UEFA Euro",
        "Copa América",
        "African Cup of Nations",
        "AFC Asian Cup",
        "CONCACAF Championship",
        "Gold Cup",
        "Oceania Nations Cup",
    ],
    "qualifier": ["qualification", "Qualifier", "Qualifying"],
    "friendly": ["Friendly"],
}

TIER_WEIGHT = {
    "world_cup": 1.0,
    "continental": 0.85,
    "qualifier": 0.7,
    "other": 0.6,
    "friendly": 0.4,
}


def _download(name: str, url: str, force: bool = False) -> Path:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()
    dest = RAW_DIR / f"{name}_{today}.csv"
    if dest.exists() and not force:
        return dest

    existing = sorted(RAW_DIR.glob(f"{name}_*.csv"))
    if existing and not force:
        most_recent = existing[-1]
        fetched_date = most_recent.stem.split("_")[-1]
        if fetched_date == today:
            return most_recent

    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    dest.write_bytes(resp.content)
    return dest


def download_all(force: bool = False) -> dict[str, Path]:
    return {name: _download(name, url, force=force) for name, url in RAW_URLS.items()}


def _normalize_team(name: str) -> str:
    if not isinstance(name, str):
        return name
    return TEAM_ALIASES.get(name.strip(), name.strip())


def _assign_tier(tournament: str) -> str:
    """Classify a tournament string into a coarse tier.

    Order matters: many World Cup / continental *qualifiers* contain the
    parent tournament's name as a substring (e.g. "FIFA World Cup
    qualification" contains "FIFA World Cup"), so qualifier and friendly
    are checked first to avoid misclassifying ~8.7k qualifiers as finals.
    """
    if not isinstance(tournament, str):
        return "other"
    lowered = tournament.lower()

    for tier in ("qualifier", "friendly"):
        if any(kw.lower() in lowered for kw in TIER_KEYWORDS[tier]):
            return tier

    for tier in ("world_cup", "continental"):
        if any(kw.lower() in lowered for kw in TIER_KEYWORDS[tier]):
            return tier

    return "other"


def load_results(path: Path | None = None) -> pd.DataFrame:
    """Load and clean the core results dataset.

    Returns a DataFrame with columns:
        date, home_team, away_team, home_score, away_score, tournament,
        city, country, is_neutral, tier, tier_weight
    """
    if path is None:
        paths = download_all()
        path = paths["results"]

    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])

    df["home_team"] = df["home_team"].map(_normalize_team)
    df["away_team"] = df["away_team"].map(_normalize_team)

    # Drop matches where a team plays itself post-normalization (renames
    # occasionally collapse "Team A" vs "Team A (old name)" -- these are
    # data errors, not real fixtures).
    df = df[df["home_team"] != df["away_team"]].copy()

    df = df.dropna(subset=["home_score", "away_score"])
    df["home_score"] = df["home_score"].astype(int)
    df["away_score"] = df["away_score"].astype(int)

    df["is_neutral"] = df["neutral"].astype(bool)

    df["tier"] = df["tournament"].map(_assign_tier)
    df["tier_weight"] = df["tier"].map(TIER_WEIGHT)

    df = df.sort_values("date").reset_index(drop=True)

    return df[
        [
            "date",
            "home_team",
            "away_team",
            "home_score",
            "away_score",
            "tournament",
            "city",
            "country",
            "is_neutral",
            "tier",
            "tier_weight",
        ]
    ]


def save_processed(df: pd.DataFrame) -> Path:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    dest = PROCESSED_DIR / "matches.parquet"
    df.to_parquet(dest, index=False)
    return dest


def load_or_build(force_download: bool = False) -> pd.DataFrame:
    """Convenience entrypoint: load cached processed data, or build it."""
    cached = PROCESSED_DIR / "matches.parquet"
    if cached.exists() and not force_download:
        return pd.read_parquet(cached)
    df = load_results()
    save_processed(df)
    return df


if __name__ == "__main__":
    matches = load_or_build(force_download=True)
    print(
        f"Loaded {len(matches):,} matches, {matches['date'].min().date()} to {matches['date'].max().date()}"
    )
    print(matches["tier"].value_counts())
