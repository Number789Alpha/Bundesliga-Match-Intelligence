"""Idempotent upsert helpers and transactional goal replacement for PostgreSQL."""

from __future__ import annotations

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine


def upsert(engine: Engine, df: pd.DataFrame, table: str, key_cols: list[str]) -> int:
    """Load a DataFrame into `table` without creating duplicates using INSERT ... ON CONFLICT."""
    if df.empty:
        return 0
    stage = f"stg_{table}"
    df.to_sql(stage, engine, if_exists="replace", index=False, method="multi", chunksize=2000)

    cols = list(df.columns)
    update_cols = [c for c in cols if c not in key_cols]
    if update_cols:
        action = "DO UPDATE SET " + ", ".join(f"{c} = EXCLUDED.{c}" for c in update_cols)
    else:
        action = "DO NOTHING"

    col_list = ", ".join(cols)
    key_list = ", ".join(key_cols)
    sql = f"""
        INSERT INTO {table} ({col_list})
        SELECT {col_list} FROM {stage}
        ON CONFLICT ({key_list}) {action};
    """
    with engine.begin() as conn:
        conn.execute(text(sql))
        conn.execute(text(f"DROP TABLE IF EXISTS {stage}"))
    return len(df)


def replace_goals_for_matches(engine: Engine, df_goals: pd.DataFrame, match_ids: list[int] | None = None) -> int:
    """Replace goals as a set per match inside one transaction (volunteers may edit goals)."""
    if df_goals.empty and not match_ids:
        return 0
    target_ids = sorted(set(match_ids if match_ids is not None else df_goals["match_id"].astype(int).tolist()))
    stage = "stg_fact_goal"
    with engine.begin() as conn:
        if target_ids:
            # Batch deletes cleanly
            for i in range(0, len(target_ids), 2000):
                batch = target_ids[i : i + 2000]
                conn.execute(
                    text("DELETE FROM fact_goal WHERE match_id = ANY(:mids)"),
                    {"mids": batch},
                )
        if not df_goals.empty:
            df_goals.to_sql(stage, conn, if_exists="replace", index=False, method="multi", chunksize=2000)
            cols = list(df_goals.columns)
            col_list = ", ".join(cols)
            update_cols = [c for c in cols if c != "goal_id"]
            action = "DO UPDATE SET " + ", ".join(f"{c} = EXCLUDED.{c}" for c in update_cols)
            conn.execute(
                text(
                    f"""
                    INSERT INTO fact_goal ({col_list})
                    SELECT {col_list} FROM {stage}
                    ON CONFLICT (goal_id) {action};
                    """
                )
            )
            conn.execute(text(f"DROP TABLE IF EXISTS {stage}"))
    return len(df_goals)


def compute_and_load_table_validation(engine: Engine, df_official: pd.DataFrame) -> pd.DataFrame:
    """Compare rebuilt points from fact_match against official OpenLigaDB tables."""
    if df_official.empty:
        return pd.DataFrame()

    query = """
        WITH team_pts AS (
            SELECT
                league_shortcut,
                season_start_year,
                team_id,
                SUM(points)::INT AS computed_points
            FROM fact_team_match
            GROUP BY league_shortcut, season_start_year, team_id
        )
        SELECT league_shortcut, season_start_year, team_id, computed_points
        FROM team_pts
    """
    with engine.connect() as conn:
        df_comp = pd.read_sql(text(query), conn)

    merged = df_official[["league_shortcut", "season_start_year", "team_id", "official_points"]].merge(
        df_comp,
        on=["league_shortcut", "season_start_year", "team_id"],
        how="left",
    )
    merged["computed_points"] = merged["computed_points"].fillna(0).astype(int)
    merged["official_points"] = merged["official_points"].astype(int)
    merged["points_diff"] = merged["computed_points"] - merged["official_points"]
    merged = merged.drop_duplicates(subset=["league_shortcut", "season_start_year", "team_id"], keep="last")

    upsert(engine, merged, "table_validation", ["league_shortcut", "season_start_year", "team_id"])
    return merged
