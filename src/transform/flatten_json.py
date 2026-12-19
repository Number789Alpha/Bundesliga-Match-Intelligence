"""Flatten raw OpenLigaDB JSON files into relational pandas DataFrames."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import (
    LEAGUES,
    LEAGUE_META,
    RAW_DIR,
    RAW_GOALGETTERS_DIR,
    RAW_TABLES_DIR,
    RAW_TEAMS_DIR,
    SEASONS,
)


def extract_scores(match_results: list[dict[str, Any]] | None) -> tuple[int | None, int | None, int | None, int | None]:
    """Extract (home_ht, away_ht, home_ft, away_ft) using resultTypeID and resultName.

    OpenLigaDB result types:
      - resultTypeID == 1 / 'Halbzeitergebnis' -> halftime
      - resultTypeID == 2 / 'Endergebnis'      -> full-time (90 min)
    Never assumes the first entry is the final score.
    """
    home_ht = away_ht = home_ft = away_ft = None
    if not match_results:
        return home_ht, away_ht, home_ft, away_ft

    for r in match_results:
        rtype_id = r.get("resultTypeID")
        rname = (r.get("resultName") or "").lower()
        p1 = r.get("pointsTeam1")
        p2 = r.get("pointsTeam2")
        if rtype_id == 1 or "halbzeit" in rname:
            home_ht = int(p1) if p1 is not None else None
            away_ht = int(p2) if p2 is not None else None
        elif rtype_id == 2 or "endergebnis" in rname:
            home_ft = int(p1) if p1 is not None else None
            away_ft = int(p2) if p2 is not None else None

    return home_ht, away_ht, home_ft, away_ft


def flatten_matches_payload(
    matches: list[dict[str, Any]], league: str, season: int
) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    """Flatten one league-season match JSON list into match, goal, team, and venue rows."""
    match_rows: list[dict] = []
    goal_rows: list[dict] = []
    team_rows: list[dict] = []
    venue_rows: list[dict] = []

    for m in matches:
        match_id = m.get("matchID")
        if match_id is None:
            continue

        group = m.get("group") or {}
        team1 = m.get("team1") or {}
        team2 = m.get("team2") or {}
        location = m.get("location") or {}

        t1_id = team1.get("teamId")
        t2_id = team2.get("teamId")
        if t1_id is not None:
            team_rows.append(
                {
                    "team_id": int(t1_id),
                    "team_name": team1.get("teamName") or f"Team {t1_id}",
                    "short_name": team1.get("shortName"),
                    "icon_url": team1.get("teamIconUrl"),
                    "season_seen": season,
                }
            )
        if t2_id is not None:
            team_rows.append(
                {
                    "team_id": int(t2_id),
                    "team_name": team2.get("teamName") or f"Team {t2_id}",
                    "short_name": team2.get("shortName"),
                    "icon_url": team2.get("teamIconUrl"),
                    "season_seen": season,
                }
            )

        venue_id = location.get("locationID")
        if venue_id is not None:
            venue_rows.append(
                {
                    "venue_id": int(venue_id),
                    "city": location.get("locationCity"),
                    "stadium": location.get("locationStadium"),
                }
            )

        home_ht, away_ht, home_ft, away_ft = extract_scores(m.get("matchResults"))

        match_rows.append(
            {
                "match_id": int(match_id),
                "league_shortcut": league,
                "season_start_year": int(season),
                "matchday": int(group["groupOrderID"]) if group.get("groupOrderID") is not None else None,
                "kickoff_utc": m.get("matchDateTimeUTC") or m.get("matchDateTime"),
                "home_team_id": int(t1_id) if t1_id is not None else None,
                "away_team_id": int(t2_id) if t2_id is not None else None,
                "home_goals_ht": home_ht,
                "away_goals_ht": away_ht,
                "home_goals_ft": home_ft,
                "away_goals_ft": away_ft,
                "is_finished": bool(m.get("matchIsFinished", False)),
                "attendance": int(m["numberOfViewers"]) if m.get("numberOfViewers") is not None else None,
                "venue_id": int(venue_id) if venue_id is not None else None,
                "last_update_utc": m.get("lastUpdateDateTime"),
            }
        )

        for g in m.get("goals") or []:
            gid = g.get("goalID")
            if gid is None:
                continue
            goal_rows.append(
                {
                    "goal_id": int(gid),
                    "match_id": int(match_id),
                    "minute": int(g["matchMinute"]) if g.get("matchMinute") is not None else None,
                    "scorer_id": int(g["goalGetterID"]) if g.get("goalGetterID") is not None else None,
                    "scorer_name": (g.get("goalGetterName") or "").strip() or None,
                    "score_home_after": int(g["scoreTeam1"]) if g.get("scoreTeam1") is not None else 0,
                    "score_away_after": int(g["scoreTeam2"]) if g.get("scoreTeam2") is not None else 0,
                    "is_penalty": bool(g.get("isPenalty", False)),
                    "is_own_goal": bool(g.get("isOwnGoal", False)),
                    "is_overtime": bool(g.get("isOvertime", False)),
                }
            )

    return match_rows, goal_rows, team_rows, venue_rows


def build_dim_league() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"league_shortcut": k, "league_name": v["league_name"], "tier": v["tier"]}
            for k, v in LEAGUE_META.items()
        ]
    )


def load_all_raw_matches(
    raw_dir: Path = RAW_DIR,
    leagues: list[str] | None = None,
    seasons: list[int] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Read cached raw match JSON files and flatten into raw DataFrames."""
    leagues = leagues or LEAGUES
    seasons = seasons or SEASONS

    all_matches: list[dict] = []
    all_goals: list[dict] = []
    all_teams: list[dict] = []
    all_venues: list[dict] = []

    for league in leagues:
        for season in seasons:
            fp = raw_dir / f"{league}_{season}.json"
            if not fp.exists():
                continue
            payload = json.loads(fp.read_text(encoding="utf-8"))
            if not isinstance(payload, list):
                continue
            m_rows, g_rows, t_rows, v_rows = flatten_matches_payload(payload, league, season)
            all_matches.extend(m_rows)
            all_goals.extend(g_rows)
            all_teams.extend(t_rows)
            all_venues.extend(v_rows)

    # Supplement teams from getavailableteams
    for league in leagues:
        for season in seasons:
            tfp = RAW_TEAMS_DIR / f"{league}_{season}_teams.json"
            if not tfp.exists():
                continue
            payload = json.loads(tfp.read_text(encoding="utf-8"))
            if not isinstance(payload, list):
                continue
            for t in payload:
                tid = t.get("teamId")
                if tid is not None:
                    all_teams.append(
                        {
                            "team_id": int(tid),
                            "team_name": t.get("teamName") or f"Team {tid}",
                            "short_name": t.get("shortName"),
                            "icon_url": t.get("teamIconUrl"),
                            "season_seen": season,
                        }
                    )

    return (
        pd.DataFrame(all_matches),
        pd.DataFrame(all_goals),
        pd.DataFrame(all_teams),
        pd.DataFrame(all_venues),
    )


def load_all_official_tables(
    raw_tables_dir: Path = RAW_TABLES_DIR,
    leagues: list[str] | None = None,
    seasons: list[int] | None = None,
) -> pd.DataFrame:
    leagues = leagues or LEAGUES
    seasons = seasons or SEASONS
    rows: list[dict] = []
    for league in leagues:
        for season in seasons:
            fp = raw_tables_dir / f"{league}_{season}_table.json"
            if not fp.exists():
                continue
            payload = json.loads(fp.read_text(encoding="utf-8"))
            if not isinstance(payload, list):
                continue
            for t in payload:
                tid = t.get("teamInfoId") or t.get("teamId")
                if tid is None:
                    continue
                rows.append(
                    {
                        "league_shortcut": league,
                        "season_start_year": int(season),
                        "team_id": int(tid),
                        "team_name": t.get("teamName"),
                        "matches": int(t.get("matches", 0)),
                        "won": int(t.get("won", 0)),
                        "draw": int(t.get("draw", 0)),
                        "lost": int(t.get("lost", 0)),
                        "goals_for": int(t.get("goals", 0)),
                        "goals_against": int(t.get("opponentGoals", 0)),
                        "goal_diff": int(t.get("goalDiff", 0)),
                        "official_points": int(t.get("points", 0)),
                    }
                )
    return pd.DataFrame(rows)


def load_all_goalgetters(
    raw_gg_dir: Path = RAW_GOALGETTERS_DIR,
    leagues: list[str] | None = None,
    seasons: list[int] | None = None,
) -> pd.DataFrame:
    leagues = leagues or LEAGUES
    seasons = seasons or SEASONS
    rows: list[dict] = []
    for league in leagues:
        for season in seasons:
            fp = raw_gg_dir / f"{league}_{season}_goalgetters.json"
            if not fp.exists():
                continue
            payload = json.loads(fp.read_text(encoding="utf-8"))
            if not isinstance(payload, list):
                continue
            for g in payload:
                gid = g.get("goalGetterId")
                if gid is None:
                    continue
                rows.append(
                    {
                        "league_shortcut": league,
                        "season_start_year": int(season),
                        "scorer_id": int(gid),
                        "scorer_name": (g.get("goalGetterName") or "").strip(),
                        "goal_count": int(g.get("goalCount", 0)),
                    }
                )
    return pd.DataFrame(rows)
