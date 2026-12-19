"""Transform all cached raw JSON files into cleaned CSV datasets under data/processed/."""

from __future__ import annotations

import pandas as pd

from src.config import PROCESSED_DIR
from src.transform.clean_goals import clean_goals
from src.transform.clean_matches import clean_matches, clean_teams, clean_venues
from src.transform.flatten_json import (
    build_dim_league,
    load_all_goalgetters,
    load_all_official_tables,
    load_all_raw_matches,
)


def run_transform() -> dict[str, pd.DataFrame]:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    df_leagues = build_dim_league()
    raw_matches, raw_goals, raw_teams, raw_venues = load_all_raw_matches()
    df_tables = load_all_official_tables()
    df_goalgetters = load_all_goalgetters()

    df_teams = clean_teams(raw_teams)
    df_venues = clean_venues(raw_venues)
    df_matches = clean_matches(raw_matches)
    valid_match_ids = set(df_matches["match_id"].tolist()) if not df_matches.empty else set()
    df_goals = clean_goals(raw_goals, valid_match_ids=valid_match_ids)

    df_leagues.to_csv(PROCESSED_DIR / "leagues.csv", index=False, encoding="utf-8")
    df_teams.to_csv(PROCESSED_DIR / "teams.csv", index=False, encoding="utf-8")
    df_venues.to_csv(PROCESSED_DIR / "venues.csv", index=False, encoding="utf-8")
    df_matches.to_csv(PROCESSED_DIR / "matches.csv", index=False, encoding="utf-8")
    df_goals.to_csv(PROCESSED_DIR / "goals.csv", index=False, encoding="utf-8")
    df_tables.to_csv(PROCESSED_DIR / "official_tables.csv", index=False, encoding="utf-8")
    df_goalgetters.to_csv(PROCESSED_DIR / "goalgetters.csv", index=False, encoding="utf-8")

    print(
        f"[transform] leagues={len(df_leagues)}, teams={len(df_teams)}, venues={len(df_venues)}, "
        f"matches={len(df_matches)}, goals={len(df_goals)}, official_tables={len(df_tables)}, "
        f"goalgetters={len(df_goalgetters)}"
    )
    return {
        "leagues": df_leagues,
        "teams": df_teams,
        "venues": df_venues,
        "matches": df_matches,
        "goals": df_goals,
        "official_tables": df_tables,
        "goalgetters": df_goalgetters,
    }


if __name__ == "__main__":
    run_transform()
