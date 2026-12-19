"""Chronological Elo rating model with home advantage, GD multiplier, and leak-free fitting."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class EloParams:
    k_factor: float = 24.0
    home_bonus: float = 65.0
    base_rating: float = 1500.0
    rating_scale: float = 400.0


def expected_score(rating_a: float, rating_b: float, scale: float = 400.0) -> float:
    """Standard Elo expected score for team A against team B."""
    return 1.0 / (1.0 + 10.0 ** ((rating_b - rating_a) / scale))


def goal_diff_multiplier(goal_diff: int) -> float:
    """Logarithmic/tiered goal-difference multiplier (FiveThirtyEight / World Football Elo style)."""
    ad = abs(int(goal_diff))
    if ad <= 1:
        return 1.0
    if ad == 2:
        return 1.5
    return (11.0 + ad) / 8.0


def compute_elo_history(
    matches: pd.DataFrame,
    params: EloParams | None = None,
) -> tuple[pd.DataFrame, dict[int, float]]:
    """Compute Elo ratings strictly in chronological kickoff order.

    Returns:
        elo_rows_df: DataFrame matching `elo_rating` schema (team_id, match_id, rating_before, rating_after, k_factor)
                     with extra diagnostic columns stripped only on DB load.
        current_ratings: dict mapping team_id -> latest Elo rating.

    Leakage guarantee:
        A match's `rating_before` values are read strictly BEFORE updating with that match's result.
        Promoted/new teams initialize at the current league average (or 1500 if no teams exist yet).
    """
    params = params or EloParams()
    df = matches.copy()
    df = df[
        df["is_finished"].fillna(False).astype(bool)
        & df["home_goals_ft"].notna()
        & df["away_goals_ft"].notna()
    ].copy()
    df["kickoff_utc"] = pd.to_datetime(df["kickoff_utc"], utc=True)
    df = df.sort_values(["kickoff_utc", "match_id"]).reset_index(drop=True)

    ratings: dict[int, float] = {}
    league_teams: dict[str, set[int]] = {}
    records: list[dict] = []

    for row in df.itertuples(index=False):
        mid = int(row.match_id)
        lg = str(row.league_shortcut)
        hid = int(row.home_team_id)
        aid = int(row.away_team_id)
        hg = int(row.home_goals_ft)
        ag = int(row.away_goals_ft)

        lg_set = league_teams.setdefault(lg, set())

        def _init_rating(tid: int) -> float:
            if tid in ratings:
                return ratings[tid]
            if lg_set:
                avg = float(np.mean([ratings[t] for t in lg_set]))
            else:
                avg = params.base_rating
            ratings[tid] = avg
            return avg

        r_home_before = _init_rating(hid)
        r_away_before = _init_rating(aid)
        lg_set.add(hid)
        lg_set.add(aid)

        e_home = expected_score(r_home_before + params.home_bonus, r_away_before, params.rating_scale)
        if hg > ag:
            s_home = 1.0
        elif hg == ag:
            s_home = 0.5
        else:
            s_home = 0.0

        mult = goal_diff_multiplier(hg - ag)
        delta = params.k_factor * mult * (s_home - e_home)

        r_home_after = r_home_before + delta
        r_away_after = r_away_before - delta

        ratings[hid] = r_home_after
        ratings[aid] = r_away_after

        records.append(
            {
                "team_id": hid,
                "match_id": mid,
                "rating_before": round(r_home_before, 2),
                "rating_after": round(r_home_after, 2),
                "k_factor": round(params.k_factor, 2),
                "is_home": True,
                "league_shortcut": lg,
                "season_start_year": int(row.season_start_year),
                "kickoff_utc": row.kickoff_utc,
            }
        )
        records.append(
            {
                "team_id": aid,
                "match_id": mid,
                "rating_before": round(r_away_before, 2),
                "rating_after": round(r_away_after, 2),
                "k_factor": round(params.k_factor, 2),
                "is_home": False,
                "league_shortcut": lg,
                "season_start_year": int(row.season_start_year),
                "kickoff_utc": row.kickoff_utc,
            }
        )

    return pd.DataFrame(records), ratings


def fit_elo_params_on_train(
    matches: pd.DataFrame,
    train_seasons: list[int],
    k_grid: list[float] | None = None,
    home_bonus_grid: list[float] | None = None,
) -> tuple[EloParams, pd.DataFrame]:
    """Grid-search K and home_bonus strictly on training seasons using log-loss on expected score."""
    k_grid = k_grid or [16.0, 20.0, 24.0, 30.0, 36.0]
    home_bonus_grid = home_bonus_grid or [40.0, 55.0, 70.0, 85.0, 100.0]

    train_df = matches[
        matches["season_start_year"].isin(train_seasons)
        & matches["is_finished"].fillna(False).astype(bool)
        & matches["home_goals_ft"].notna()
        & matches["away_goals_ft"].notna()
    ].copy()
    train_df["kickoff_utc"] = pd.to_datetime(train_df["kickoff_utc"], utc=True)
    train_df = train_df.sort_values(["kickoff_utc", "match_id"]).reset_index(drop=True)

    best_loss = float("inf")
    best_params = EloParams()
    results = []

    for k in k_grid:
        for hb in home_bonus_grid:
            params = EloParams(k_factor=k, home_bonus=hb)
            ratings: dict[int, float] = {}
            league_teams: dict[str, set[int]] = {}
            loss_sum = 0.0
            n = 0
            for row in train_df.itertuples(index=False):
                lg = str(row.league_shortcut)
                hid, aid = int(row.home_team_id), int(row.away_team_id)
                hg, ag = int(row.home_goals_ft), int(row.away_goals_ft)
                lg_set = league_teams.setdefault(lg, set())
                if hid not in ratings:
                    ratings[hid] = float(np.mean([ratings[t] for t in lg_set])) if lg_set else 1500.0
                if aid not in ratings:
                    ratings[aid] = float(np.mean([ratings[t] for t in lg_set])) if lg_set else 1500.0
                lg_set.add(hid)
                lg_set.add(aid)

                e_home = expected_score(ratings[hid] + hb, ratings[aid], 400.0)
                s_home = 1.0 if hg > ag else (0.5 if hg == ag else 0.0)
                e_clip = min(max(e_home, 1e-6), 1 - 1e-6)
                # Squared error (Brier-like on expected score)
                loss_sum += (s_home - e_clip) ** 2
                n += 1

                delta = k * goal_diff_multiplier(hg - ag) * (s_home - e_home)
                ratings[hid] += delta
                ratings[aid] -= delta

            mse = loss_sum / max(n, 1)
            results.append({"k_factor": k, "home_bonus": hb, "train_brier_es": round(mse, 6)})
            if mse < best_loss:
                best_loss = mse
                best_params = params

    return best_params, pd.DataFrame(results).sort_values("train_brier_es").reset_index(drop=True)
