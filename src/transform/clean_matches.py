"""Cleaning and validation logic for matches, teams, and venues."""

from __future__ import annotations

import pandas as pd


def clean_teams(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["team_id", "team_name", "short_name", "icon_url"])
    out = df.copy()
    out["team_id"] = out["team_id"].astype("int64")
    out["team_name"] = out["team_name"].fillna("").astype(str).str.strip()
    out["short_name"] = out["short_name"].where(out["short_name"].notna(), None)
    out["icon_url"] = out["icon_url"].where(out["icon_url"].notna(), None)
    # Keep latest season name for each team_id
    if "season_seen" in out.columns:
        out = out.sort_values(["team_id", "season_seen"], ascending=[True, False])
    out = out.drop_duplicates(subset=["team_id"], keep="first")
    out = out[["team_id", "team_name", "short_name", "icon_url"]].sort_values("team_id").reset_index(drop=True)
    # Truncate defensively to match VARCHAR limits
    out["team_name"] = out["team_name"].str.slice(0, 100)
    out["short_name"] = out["short_name"].apply(lambda x: str(x).strip()[:50] if x is not None and pd.notna(x) else None)
    out["icon_url"] = out["icon_url"].apply(lambda x: str(x).strip()[:300] if x is not None and pd.notna(x) else None)
    return out


def clean_venues(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=["venue_id", "city", "stadium"])
    out = df.copy()
    out["venue_id"] = out["venue_id"].astype("int64")
    out["city"] = out["city"].apply(lambda x: str(x).strip()[:100] if pd.notna(x) and str(x).strip() else None)
    out["stadium"] = out["stadium"].apply(lambda x: str(x).strip()[:150] if pd.notna(x) and str(x).strip() else None)
    out = out.drop_duplicates(subset=["venue_id"], keep="last").sort_values("venue_id").reset_index(drop=True)
    return out


def clean_matches(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df.copy()
    out = df.copy()
    out["match_id"] = out["match_id"].astype("int64")
    out["season_start_year"] = out["season_start_year"].astype("int64")
    out["matchday"] = pd.to_numeric(out["matchday"], errors="coerce").astype("Int64")
    out["kickoff_utc"] = pd.to_datetime(out["kickoff_utc"], utc=True, errors="coerce")
    out["last_update_utc"] = pd.to_datetime(out["last_update_utc"], utc=True, errors="coerce")

    for col in ["home_team_id", "away_team_id", "home_goals_ht", "away_goals_ht", "home_goals_ft", "away_goals_ft", "attendance", "venue_id"]:
        out[col] = pd.to_numeric(out[col], errors="coerce").astype("Int64")

    # Normalize negative attendance to NULL (bad volunteer input)
    out.loc[out["attendance"].notna() & (out["attendance"] < 0), "attendance"] = pd.NA

    out["is_finished"] = out["is_finished"].fillna(False).astype(bool)

    # Deduplicate by match_id keeping most recently updated row
    out = out.sort_values(["match_id", "last_update_utc"], ascending=[True, False], na_position="last")
    out = out.drop_duplicates(subset=["match_id"], keep="first")

    # Filter out structurally impossible rows where home == away or missing kickoff/teams
    out = out[
        out["home_team_id"].notna()
        & out["away_team_id"].notna()
        & (out["home_team_id"] != out["away_team_id"])
        & out["kickoff_utc"].notna()
        & out["matchday"].notna()
    ].copy()

    # Deduplicate fixture uniqueness constraint (league_shortcut, season_start_year, home_team_id, away_team_id)
    out = out.sort_values(["is_finished", "last_update_utc"], ascending=[False, False], na_position="last")
    out = out.drop_duplicates(
        subset=["league_shortcut", "season_start_year", "home_team_id", "away_team_id"],
        keep="first",
    )

    cols = [
        "match_id",
        "league_shortcut",
        "season_start_year",
        "matchday",
        "kickoff_utc",
        "home_team_id",
        "away_team_id",
        "home_goals_ht",
        "away_goals_ht",
        "home_goals_ft",
        "away_goals_ft",
        "is_finished",
        "attendance",
        "venue_id",
        "last_update_utc",
    ]
    return out[cols].sort_values(["kickoff_utc", "match_id"]).reset_index(drop=True)
