"""Vectorized NumPy Monte Carlo season simulator (10,000 sims, no Python sim loop)."""

from __future__ import annotations

from datetime import datetime, timezone
import numpy as np
import pandas as pd

from src.models.predictions import elo_to_lambdas


def simulate_season_snapshot(
    season_matches: pd.DataFrame,
    ratings_as_of: dict[int, float],
    league_shortcut: str,
    season_start_year: int,
    as_of_matchday: int,
    n_sims: int = 10_000,
    home_bonus: float = 65.0,
    avg_home_goals: float = 1.62,
    avg_away_goals: float = 1.25,
    seed: int = 42,
) -> pd.DataFrame:
    """Simulate all remaining fixtures after `as_of_matchday` in a single vectorized NumPy pass."""
    rng = np.random.default_rng(seed + season_start_year * 100 + as_of_matchday)
    df = season_matches[
        (season_matches["league_shortcut"] == league_shortcut)
        & (season_matches["season_start_year"] == season_start_year)
    ].copy()

    teams = sorted(set(df["home_team_id"].astype(int)).union(set(df["away_team_id"].astype(int))))
    if not teams:
        return pd.DataFrame()

    t_idx = {tid: i for i, tid in enumerate(teams)}
    n_teams = len(teams)

    played = df[
        (df["matchday"] <= as_of_matchday)
        & df["is_finished"].fillna(False).astype(bool)
        & df["home_goals_ft"].notna()
        & df["away_goals_ft"].notna()
    ]
    remaining = df[
        (df["matchday"] > as_of_matchday)
        | (~df["is_finished"].fillna(False).astype(bool))
        | df["home_goals_ft"].isna()
    ]

    base_pts = np.zeros(n_teams, dtype=np.int32)
    base_gf = np.zeros(n_teams, dtype=np.int32)
    base_ga = np.zeros(n_teams, dtype=np.int32)

    for row in played.itertuples(index=False):
        hi = t_idx[int(row.home_team_id)]
        ai = t_idx[int(row.away_team_id)]
        hg = int(row.home_goals_ft)
        ag = int(row.away_goals_ft)
        base_gf[hi] += hg
        base_ga[hi] += ag
        base_gf[ai] += ag
        base_ga[ai] += hg
        if hg > ag:
            base_pts[hi] += 3
        elif hg == ag:
            base_pts[hi] += 1
            base_pts[ai] += 1
        else:
            base_pts[ai] += 3

    pts = np.broadcast_to(base_pts[:, None], (n_teams, n_sims)).copy()
    gf = np.broadcast_to(base_gf[:, None], (n_teams, n_sims)).copy()
    ga = np.broadcast_to(base_ga[:, None], (n_teams, n_sims)).copy()

    # Vectorized simulation over remaining fixtures (loop only over fixtures, never over n_sims!)
    for row in remaining.itertuples(index=False):
        hid = int(row.home_team_id)
        aid = int(row.away_team_id)
        hi = t_idx[hid]
        ai = t_idx[aid]
        r_h = ratings_as_of.get(hid, 1500.0)
        r_a = ratings_as_of.get(aid, 1500.0)
        lam_h, lam_a = elo_to_lambdas(
            r_h, r_a, home_bonus=home_bonus, avg_home_goals=avg_home_goals, avg_away_goals=avg_away_goals
        )
        hg = rng.poisson(lam_h, size=n_sims)
        ag = rng.poisson(lam_a, size=n_sims)

        gf[hi] += hg
        ga[hi] += ag
        gf[ai] += ag
        ga[ai] += hg

        home_win = hg > ag
        draw = hg == ag
        away_win = hg < ag
        pts[hi] += 3 * home_win + draw
        pts[ai] += 3 * away_win + draw

    # Composite tiebreaker score: points + goal_diff/1000 + goals_for/1_000_000
    gd = gf - ga
    score = pts.astype(np.float64) + gd * 1e-3 + gf * 1e-6 + rng.uniform(0, 1e-9, size=(n_teams, n_sims))

    # Rank descending along team axis for every simulation in parallel
    order = np.argsort(-score, axis=0)
    ranks = np.empty_like(order)
    ranks[order, np.arange(n_sims)[None, :]] = np.arange(1, n_teams + 1)[:, None]

    now_utc = datetime.now(timezone.utc)
    expected_pts = pts.mean(axis=1)
    p_title = (ranks == 1).mean(axis=1)
    p_top4 = (ranks <= 4).mean(axis=1)
    p_rel = (ranks >= n_teams - 2).mean(axis=1)

    return pd.DataFrame(
        {
            "league_shortcut": league_shortcut,
            "season_start_year": int(season_start_year),
            "as_of_matchday": int(as_of_matchday),
            "team_id": teams,
            "expected_points": np.round(expected_pts, 1),
            "p_title": np.round(p_title, 4),
            "p_top4": np.round(p_top4, 4),
            "p_relegation": np.round(p_rel, 4),
            "n_sims": int(n_sims),
            "run_at": now_utc,
        }
    )
