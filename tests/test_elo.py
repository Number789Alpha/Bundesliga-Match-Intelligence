"""Unit tests for Elo rating updates and strict NO-DATA-LEAKAGE proof."""

from __future__ import annotations

import pandas as pd

from src.models.elo import EloParams, compute_elo_history, goal_diff_multiplier


def test_goal_diff_multiplier_monotonic():
    assert goal_diff_multiplier(1) == 1.0
    assert goal_diff_multiplier(2) == 1.5
    assert goal_diff_multiplier(4) > goal_diff_multiplier(2)


def test_elo_no_data_leakage_future_match_cannot_change_past_rating():
    base_matches = pd.DataFrame(
        [
            {"match_id": 1, "league_shortcut": "bl1", "season_start_year": 2024, "kickoff_utc": "2024-08-23T18:30:00Z", "home_team_id": 1, "away_team_id": 2, "home_goals_ft": 2, "away_goals_ft": 1, "is_finished": True},
            {"match_id": 2, "league_shortcut": "bl1", "season_start_year": 2024, "kickoff_utc": "2024-08-30T18:30:00Z", "home_team_id": 2, "away_team_id": 1, "home_goals_ft": 0, "away_goals_ft": 3, "is_finished": True},
        ]
    )
    altered_future = base_matches.copy()
    altered_future.loc[altered_future["match_id"] == 2, ["home_goals_ft", "away_goals_ft"]] = [5, 0]

    params = EloParams(k_factor=24.0, home_bonus=65.0)
    e1, _ = compute_elo_history(base_matches, params)
    e2, _ = compute_elo_history(altered_future, params)

    # Match 1 ratings BEFORE and AFTER must be IDENTICAL even when Match 2 flips completely
    m1_a = e1[e1["match_id"] == 1][["team_id", "rating_before", "rating_after"]].reset_index(drop=True)
    m1_b = e2[e2["match_id"] == 1][["team_id", "rating_before", "rating_after"]].reset_index(drop=True)
    pd.testing.assert_frame_equal(m1_a, m1_b)

    # Match 2 rating_before must ALSO be identical
    m2_a = e1[e1["match_id"] == 2][["team_id", "rating_before"]].reset_index(drop=True)
    m2_b = e2[e2["match_id"] == 2][["team_id", "rating_before"]].reset_index(drop=True)
    pd.testing.assert_frame_equal(m2_a, m2_b)
