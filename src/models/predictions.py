"""Match probability model (Poisson from Elo), scoreline matrix, Brier score, and calibration."""

from __future__ import annotations

import math
import numpy as np
import pandas as pd
from scipy.stats import poisson


def elo_to_lambdas(
    rating_home: float,
    rating_away: float,
    home_bonus: float = 65.0,
    avg_home_goals: float = 1.62,
    avg_away_goals: float = 1.25,
    sensitivity: float = 0.0022,
) -> tuple[float, float]:
    """Convert Elo rating difference into expected Poisson goals (lambda_home, lambda_away)."""
    elo_diff = (rating_home + home_bonus) - rating_away
    # Clamp exponent for numerical stability
    adj = float(np.clip(sensitivity * elo_diff, -1.5, 1.5))
    lam_home = float(np.clip(avg_home_goals * math.exp(adj * 0.5), 0.25, 4.5))
    lam_away = float(np.clip(avg_away_goals * math.exp(-adj * 0.5), 0.20, 4.0))
    return lam_home, lam_away


def scoreline_matrix(lam_home: float, lam_away: float, max_goals: int = 7) -> np.ndarray:
    """Return (max_goals+1, max_goals+1) matrix where entry [h, a] = P(H=h, A=a)."""
    g = np.arange(0, max_goals + 1)
    p_h = poisson.pmf(g, lam_home)
    p_a = poisson.pmf(g, lam_away)
    mat = np.outer(p_h, p_a)
    mat /= mat.sum()
    return mat


def match_outcome_probs(
    rating_home: float,
    rating_away: float,
    home_bonus: float = 65.0,
    avg_home_goals: float = 1.62,
    avg_away_goals: float = 1.25,
    sensitivity: float = 0.0022,
    max_goals: int = 8,
) -> dict[str, float]:
    """Convert Elo ratings into calibrated (p_home, p_draw, p_away) probabilities."""
    lam_h, lam_a = elo_to_lambdas(
        rating_home, rating_away, home_bonus, avg_home_goals, avg_away_goals, sensitivity
    )
    mat = scoreline_matrix(lam_h, lam_a, max_goals=max_goals)
    p_home = float(np.tril(mat, -1).sum())
    p_draw = float(np.trace(mat))
    p_away = float(np.triu(mat, 1).sum())
    total = p_home + p_draw + p_away
    return {
        "p_home": p_home / total,
        "p_draw": p_draw / total,
        "p_away": p_away / total,
        "lambda_home": lam_h,
        "lambda_away": lam_a,
    }


def multiclass_brier_score(probs: np.ndarray, outcomes: np.ndarray) -> float:
    """Multi-class Brier score: mean over matches of sum((p_c - y_c)^2) for c in {H, D, A}."""
    n = len(outcomes)
    if n == 0:
        return float("nan")
    y_onehot = np.zeros((n, 3), dtype=float)
    y_onehot[np.arange(n), outcomes.astype(int)] = 1.0
    return float(np.mean(np.sum((probs - y_onehot) ** 2, axis=1)))


def evaluate_backtest(
    matches: pd.DataFrame,
    elo_history: pd.DataFrame,
    train_seasons: list[int],
    test_seasons: list[int],
    home_bonus: float = 65.0,
) -> dict:
    """Evaluate Elo-Poisson model vs naive historical-rate baseline on test seasons."""
    finished = matches[
        matches["is_finished"].fillna(False).astype(bool)
        & matches["home_goals_ft"].notna()
        & matches["away_goals_ft"].notna()
    ].copy()

    train_m = finished[finished["season_start_year"].isin(train_seasons)]
    avg_hg = float(train_m["home_goals_ft"].mean()) if len(train_m) else 1.62
    avg_ag = float(train_m["away_goals_ft"].mean()) if len(train_m) else 1.25

    train_outcomes = np.where(
        train_m["home_goals_ft"] > train_m["away_goals_ft"],
        0,
        np.where(train_m["home_goals_ft"] == train_m["away_goals_ft"], 1, 2),
    )
    base_rates = np.array(
        [
            float(np.mean(train_outcomes == 0)),
            float(np.mean(train_outcomes == 1)),
            float(np.mean(train_outcomes == 2)),
        ]
    )

    home_elo = elo_history[elo_history["is_home"]][["match_id", "rating_before"]].rename(
        columns={"rating_before": "elo_home"}
    )
    away_elo = elo_history[~elo_history["is_home"]][["match_id", "rating_before"]].rename(
        columns={"rating_before": "elo_away"}
    )

    test_m = finished[finished["season_start_year"].isin(test_seasons)].merge(
        home_elo, on="match_id", how="inner"
    ).merge(away_elo, on="match_id", how="inner")

    if test_m.empty:
        return {"error": "No test matches available"}

    probs_list = []
    outcomes = []
    fav_correct = []
    for row in test_m.itertuples(index=False):
        pr = match_outcome_probs(
            float(row.elo_home),
            float(row.elo_away),
            home_bonus=home_bonus,
            avg_home_goals=avg_hg,
            avg_away_goals=avg_ag,
        )
        probs_list.append([pr["p_home"], pr["p_draw"], pr["p_away"]])
        hg, ag = int(row.home_goals_ft), int(row.away_goals_ft)
        actual = 0 if hg > ag else (1 if hg == ag else 2)
        outcomes.append(actual)
        fav = 0 if (row.elo_home + home_bonus) >= row.elo_away else 2
        fav_correct.append(int(actual == fav))

    probs = np.array(probs_list)
    outcomes_arr = np.array(outcomes)
    baseline_probs = np.tile(base_rates, (len(outcomes_arr), 1))

    elo_brier = multiclass_brier_score(probs, outcomes_arr)
    base_brier = multiclass_brier_score(baseline_probs, outcomes_arr)
    pred_class = np.argmax(probs, axis=1)
    elo_acc = float(np.mean(pred_class == outcomes_arr))
    base_acc = float(np.mean(0 == outcomes_arr))  # naive always predicts home win
    fav_win_rate = float(np.mean(fav_correct))

    # Calibration buckets for home-win probability
    bins = np.linspace(0.0, 1.0, 11)
    cal_rows = []
    y_home = (outcomes_arr == 0).astype(float)
    p_home = probs[:, 0]
    for i in range(len(bins) - 1):
        mask = (p_home >= bins[i]) & (p_home < bins[i + 1] if i < len(bins) - 2 else p_home <= bins[i + 1])
        if mask.sum() > 0:
            cal_rows.append(
                {
                    "bucket": f"{int(bins[i]*100)}–{int(bins[i+1]*100)}%",
                    "n_matches": int(mask.sum()),
                    "predicted_home_prob": round(float(p_home[mask].mean()), 4),
                    "actual_home_rate": round(float(y_home[mask].mean()), 4),
                }
            )

    return {
        "n_test_matches": int(len(test_m)),
        "elo_brier": round(elo_brier, 5),
        "baseline_brier": round(base_brier, 5),
        "brier_improvement_pct": round((base_brier - elo_brier) / base_brier * 100, 2),
        "elo_accuracy": round(elo_acc, 4),
        "baseline_accuracy": round(base_acc, 4),
        "elo_fav_win_rate": round(fav_win_rate, 4),
        "avg_home_goals_train": round(avg_hg, 4),
        "avg_away_goals_train": round(avg_ag, 4),
        "baseline_rates": {
            "home": round(float(base_rates[0]), 4),
            "draw": round(float(base_rates[1]), 4),
            "away": round(float(base_rates[2]), 4),
        },
        "calibration": cal_rows,
    }
