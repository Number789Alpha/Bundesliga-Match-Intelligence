"""Unit tests for data cleaning, deduplication, and invalid record filtering."""

from __future__ import annotations

import pandas as pd

from src.transform.clean_goals import clean_goals
from src.transform.clean_matches import clean_matches


def test_clean_matches_deduplicates_and_drops_same_team():
    df = pd.DataFrame(
        [
            {
                "match_id": 1,
                "league_shortcut": "bl1",
                "season_start_year": 2024,
                "matchday": 1,
                "kickoff_utc": "2024-08-23T18:30:00Z",
                "home_team_id": 10,
                "away_team_id": 20,
                "home_goals_ht": 0,
                "away_goals_ht": 0,
                "home_goals_ft": 1,
                "away_goals_ft": 0,
                "is_finished": True,
                "attendance": -50,  # invalid negative attendance -> NULL
                "venue_id": 5,
                "last_update_utc": "2024-08-24T10:00:00Z",
            },
            {
                "match_id": 1,  # duplicate match_id
                "league_shortcut": "bl1",
                "season_start_year": 2024,
                "matchday": 1,
                "kickoff_utc": "2024-08-23T18:30:00Z",
                "home_team_id": 10,
                "away_team_id": 20,
                "home_goals_ht": 0,
                "away_goals_ht": 0,
                "home_goals_ft": 2,
                "away_goals_ft": 0,
                "is_finished": True,
                "attendance": 40000,
                "venue_id": 5,
                "last_update_utc": "2024-08-25T10:00:00Z",  # newer
            },
            {
                "match_id": 2,  # invalid home == away
                "league_shortcut": "bl1",
                "season_start_year": 2024,
                "matchday": 1,
                "kickoff_utc": "2024-08-23T18:30:00Z",
                "home_team_id": 10,
                "away_team_id": 10,
                "home_goals_ht": 0,
                "away_goals_ht": 0,
                "home_goals_ft": 0,
                "away_goals_ft": 0,
                "is_finished": True,
                "attendance": 1000,
                "venue_id": 5,
                "last_update_utc": "2024-08-24T10:00:00Z",
            },
        ]
    )
    cleaned = clean_matches(df)
    assert len(cleaned) == 1
    assert int(cleaned.iloc[0]["home_goals_ft"]) == 2
    assert int(cleaned.iloc[0]["attendance"]) == 40000


def test_clean_goals_filters_orphan_matches_and_duplicates():
    df = pd.DataFrame(
        [
            {"goal_id": 1, "match_id": 10, "minute": 12, "scorer_id": 5, "scorer_name": " A ", "score_home_after": 1, "score_away_after": 0, "is_penalty": False, "is_own_goal": False, "is_overtime": False},
            {"goal_id": 1, "match_id": 10, "minute": 12, "scorer_id": 5, "scorer_name": "A", "score_home_after": 1, "score_away_after": 0, "is_penalty": True, "is_own_goal": False, "is_overtime": False},
            {"goal_id": 2, "match_id": 999, "minute": 55, "scorer_id": 6, "scorer_name": "B", "score_home_after": 1, "score_away_after": 1, "is_penalty": False, "is_own_goal": False, "is_overtime": False},
        ]
    )
    out = clean_goals(df, valid_match_ids={10})
    assert len(out) == 1
    assert bool(out.iloc[0]["is_penalty"]) is True
