"""Unit tests for vectorized Monte Carlo season simulator."""

from __future__ import annotations

import pandas as pd

from src.models.simulation import simulate_season_snapshot


def test_monte_carlo_probabilities_sum_and_bounds():
    matches = pd.DataFrame(
        [
            {"league_shortcut": "bl1", "season_start_year": 2024, "matchday": 1, "home_team_id": 1, "away_team_id": 2, "home_goals_ft": 3, "away_goals_ft": 0, "is_finished": True},
            {"league_shortcut": "bl1", "season_start_year": 2024, "matchday": 1, "home_team_id": 3, "away_team_id": 4, "home_goals_ft": 1, "away_goals_ft": 1, "is_finished": True},
            {"league_shortcut": "bl1", "season_start_year": 2024, "matchday": 2, "home_team_id": 2, "away_team_id": 1, "home_goals_ft": None, "away_goals_ft": None, "is_finished": False},
            {"league_shortcut": "bl1", "season_start_year": 2024, "matchday": 2, "home_team_id": 4, "away_team_id": 3, "home_goals_ft": None, "away_goals_ft": None, "is_finished": False},
        ]
    )
    ratings = {1: 1700.0, 2: 1450.0, 3: 1500.0, 4: 1500.0}
    sim = simulate_season_snapshot(matches, ratings, "bl1", 2024, as_of_matchday=1, n_sims=5000, seed=7)
    assert len(sim) == 4
    assert abs(sim["p_title"].sum() - 1.0) < 0.005
    assert (sim["expected_points"] >= 0).all()
    assert sim.loc[sim["team_id"] == 1, "p_title"].iloc[0] > sim.loc[sim["team_id"] == 2, "p_title"].iloc[0]
