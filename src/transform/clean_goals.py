"""Cleaning and deduplication logic for goal-level records."""

from __future__ import annotations

import pandas as pd


def clean_goals(df: pd.DataFrame, valid_match_ids: set[int] | None = None) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(
            columns=[
                "goal_id",
                "match_id",
                "minute",
                "scorer_id",
                "scorer_name",
                "score_home_after",
                "score_away_after",
                "is_penalty",
                "is_own_goal",
                "is_overtime",
            ]
        )
    out = df.copy()
    out["goal_id"] = pd.to_numeric(out["goal_id"], errors="coerce")
    out["match_id"] = pd.to_numeric(out["match_id"], errors="coerce")
    out = out[out["goal_id"].notna() & out["match_id"].notna()].copy()
    out["goal_id"] = out["goal_id"].astype("int64")
    out["match_id"] = out["match_id"].astype("int64")

    if valid_match_ids is not None:
        out = out[out["match_id"].isin(valid_match_ids)].copy()

    out["minute"] = pd.to_numeric(out["minute"], errors="coerce").astype("Int64")
    out["scorer_id"] = pd.to_numeric(out["scorer_id"], errors="coerce").astype("Int64")
    out["scorer_name"] = out["scorer_name"].apply(
        lambda x: str(x).strip()[:100] if pd.notna(x) and str(x).strip() else None
    )
    out["score_home_after"] = pd.to_numeric(out["score_home_after"], errors="coerce").fillna(0).astype("int64")
    out["score_away_after"] = pd.to_numeric(out["score_away_after"], errors="coerce").fillna(0).astype("int64")
    out["is_penalty"] = out["is_penalty"].fillna(False).astype(bool)
    out["is_own_goal"] = out["is_own_goal"].fillna(False).astype(bool)
    out["is_overtime"] = out["is_overtime"].fillna(False).astype(bool)

    out = out.drop_duplicates(subset=["goal_id"], keep="last")
    out = out.sort_values(["match_id", "score_home_after", "score_away_after", "goal_id"]).reset_index(drop=True)
    return out
