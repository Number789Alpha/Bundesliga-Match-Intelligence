"""One-command end-to-end pipeline: python -m src.pipeline --mode [full|incremental].

Runs in order:
  1. schema init
  2. extract (cached raw JSON; incremental re-fetches unfinished/recent seasons)
  3. transform (flatten JSON -> clean DataFrames & processed CSVs)
  4. load (idempotent upserts + transactional goal replacement)
  5. validate_table (compare computed vs official points)
  6. core DQ checks (halts mart refresh if any ERROR rule fails)
  7. update_elo (fit strictly on 2010-2018, score chronologically)
  8. run_simulations (vectorized 10,000-sim snapshots for recent seasons)
  9. full DQ checks (including Elo and sim probability rules)
"""

from __future__ import annotations

import argparse
import json
import traceback
from datetime import datetime, timezone

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from src.config import LEAGUES, PROCESSED_DIR, SEASONS, TEST_SEASONS, TRAIN_SEASONS
from src.extract.fetch_goalgetters import fetch_all_goalgetters
from src.extract.fetch_matches import fetch_all_matches
from src.extract.fetch_tables import fetch_all_tables
from src.extract.fetch_teams import fetch_all_teams
from src.extract.openligadb_api import OpenLigaDBClient
from src.extract.run_extract import run_extraction
from src.load.database import get_engine, test_connection
from src.load.schema import init_schema
from src.load.upsert import compute_and_load_table_validation, replace_goals_for_matches, upsert
from src.models.elo import EloParams, compute_elo_history, fit_elo_params_on_train
from src.models.predictions import evaluate_backtest
from src.models.simulation import simulate_season_snapshot
from src.quality.dq_rules import run_dq_checks
from src.quality.validation import has_blocking_errors
from src.transform.run_transform import run_transform


def _log_start(engine: Engine, step: str, watermark: str | None = None) -> int:
    with engine.begin() as conn:
        run_id = conn.execute(
            text(
                """
                INSERT INTO etl_run_log (pipeline_step, status, watermark)
                VALUES (:step, 'RUNNING', :wm)
                RETURNING run_id
                """
            ),
            {"step": step, "wm": watermark},
        ).scalar_one()
    return int(run_id)


def _log_finish(
    engine: Engine,
    run_id: int,
    status: str,
    rows_extracted: int = 0,
    rows_loaded: int = 0,
    error_message: str | None = None,
) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE etl_run_log
                SET finished_at = now(),
                    status = :status,
                    rows_extracted = :re,
                    rows_loaded = :rl,
                    error_message = :err
                WHERE run_id = :rid
                """
            ),
            {
                "rid": run_id,
                "status": status,
                "re": int(rows_extracted),
                "rl": int(rows_loaded),
                "err": error_message,
            },
        )


def run_step(engine: Engine, step_name: str, fn, watermark: str | None = None):
    rid = _log_start(engine, step_name, watermark=watermark)
    try:
        result = fn(rid)
        if isinstance(result, tuple) and len(result) == 3:
            payload, r_ext, r_load = result
        else:
            payload, r_ext, r_load = result, 0, 0
        _log_finish(engine, rid, "SUCCESS", rows_extracted=r_ext, rows_loaded=r_load)
        print(f"[pipeline] {step_name}: SUCCESS (extracted={r_ext}, loaded={r_load})")
        return payload, rid
    except Exception as exc:
        err = f"{exc}\n{traceback.format_exc()}"
        _log_finish(engine, rid, "FAILED", error_message=err[:4000])
        print(f"[pipeline] {step_name}: FAILED -> {exc}")
        raise


def run_pipeline(mode: str = "full", skip_extract: bool = False, n_sims: int = 10_000) -> dict:
    engine = get_engine()
    if not test_connection(engine):
        raise RuntimeError("Cannot connect to PostgreSQL database.")

    init_schema(engine, include_indexes=True)
    summary: dict = {"mode": mode, "started_at": datetime.now(timezone.utc).isoformat()}

    # 1. Extract
    if not skip_extract:
        def _extract(_rid):
            if mode == "incremental":
                client = OpenLigaDBClient()
                # Re-fetch only current/most recent season (or unfinished seasons)
                rows = []
                rows.extend(fetch_all_matches(client=client, seasons=[2024, 2025], force=True))
                rows.extend(fetch_all_tables(client=client, seasons=[2024, 2025], force=True))
                rows.extend(fetch_all_teams(client=client, seasons=[2024, 2025], force=True))
                rows.extend(fetch_all_goalgetters(client=client, seasons=[2024, 2025], force=True))
                return rows, len(rows), len(rows)
            df_inv = run_extraction(force=False)
            return df_inv, len(df_inv), len(df_inv)

        run_step(engine, f"extract_{mode}", _extract, watermark=mode)

    # 2. Transform
    transformed, _ = run_step(
        engine,
        "transform",
        lambda _rid: (
            (d := run_transform()),
            len(d["matches"]) + len(d["goals"]),
            len(d["matches"]) + len(d["goals"]),
        ),
    )

    # 3. Load dimensions & facts (idempotent)
    def _load(_rid):
        n_lg = upsert(engine, transformed["leagues"], "dim_league", ["league_shortcut"])
        n_tm = upsert(engine, transformed["teams"], "dim_team", ["team_id"])
        n_vn = upsert(engine, transformed["venues"], "dim_venue", ["venue_id"])
        n_mt = upsert(engine, transformed["matches"], "fact_match", ["match_id"])
        mids = transformed["matches"]["match_id"].astype(int).tolist()
        n_gl = replace_goals_for_matches(engine, transformed["goals"], match_ids=mids)
        total = n_lg + n_tm + n_vn + n_mt + n_gl
        return {"leagues": n_lg, "teams": n_tm, "venues": n_vn, "matches": n_mt, "goals": n_gl}, total, total

    load_counts, _ = run_step(engine, "load_core_tables", _load)
    summary["loaded"] = load_counts

    # 4. Validate official league tables
    def _validate_tbl(_rid):
        val = compute_and_load_table_validation(engine, transformed["official_tables"])
        return val, len(transformed["official_tables"]), len(val)

    val_df, _ = run_step(engine, "validate_official_tables", _validate_tbl)
    summary["validation_discrepancies"] = int((val_df["points_diff"] != 0).sum()) if not val_df.empty else 0

    # 5. Core DQ gate before refreshing analytical marts
    dq_core, _ = run_step(
        engine,
        "dq_checks_core",
        lambda rid: ((r := run_dq_checks(engine, run_id=rid, include_mart_rules=False)), len(r), len(r)),
    )
    blockers = has_blocking_errors(dq_core)
    if blockers:
        raise RuntimeError(f"Core DQ gate failed with ERROR rules: {blockers}")

    # 6. Elo model (fit strictly on 2010-2018, apply across all matches chronologically)
    def _elo(_rid):
        df_matches = transformed["matches"]
        best_params, grid_df = fit_elo_params_on_train(df_matches, TRAIN_SEASONS)
        elo_df, current_ratings = compute_elo_history(df_matches, best_params)
        backtest = evaluate_backtest(
            df_matches, elo_df, TRAIN_SEASONS, TEST_SEASONS, home_bonus=best_params.home_bonus
        )
        # Save model artifacts for dashboard transparency
        model_meta = {
            "best_k_factor": best_params.k_factor,
            "best_home_bonus": best_params.home_bonus,
            "train_seasons": TRAIN_SEASONS,
            "test_seasons": TEST_SEASONS,
            "backtest": backtest,
            "grid_top5": grid_df.head(5).to_dict(orient="records"),
        }
        (PROCESSED_DIR / "elo_model_meta.json").write_text(json.dumps(model_meta, indent=2), encoding="utf-8")

        db_elo = elo_df[["team_id", "match_id", "rating_before", "rating_after", "k_factor"]].copy()
        n = upsert(engine, db_elo, "elo_rating", ["team_id", "match_id"])
        return (elo_df, best_params, backtest), len(db_elo), n

    (elo_df, best_params, backtest), _ = run_step(engine, "update_elo_ratings", _elo)
    summary["elo_params"] = {"k_factor": best_params.k_factor, "home_bonus": best_params.home_bonus}
    summary["backtest"] = backtest

    # 7. Monte Carlo season simulations (vectorized NumPy, 10,000 sims)
    def _simulate(_rid):
        df_matches = transformed["matches"]
        sim_frames = []
        avg_hg = backtest.get("avg_home_goals_train", 1.62)
        avg_ag = backtest.get("avg_away_goals_train", 1.25)

        # Simulate key matchday checkpoints for 2023, 2024, and 2025 (both leagues)
        sim_targets = [
            ("bl1", 2023, [10, 17, 24, 28, 30, 32, 33]),
            ("bl1", 2024, [10, 17, 24, 28, 30, 32, 33]),
            ("bl1", 2025, [5, 10, 15, 17, 20, 24, 28, 30, 32, 33]),
            ("bl2", 2024, [10, 17, 24, 28, 30, 32, 33]),
            ("bl2", 2025, [5, 10, 15, 17, 20, 24, 28, 30, 32, 33]),
        ]
        for lg, sy, mds in sim_targets:
            season_m = df_matches[
                (df_matches["league_shortcut"] == lg) & (df_matches["season_start_year"] == sy)
            ]
            if season_m.empty:
                continue
            max_fin_md = int(
                season_m.loc[season_m["is_finished"], "matchday"].max()
                if season_m["is_finished"].any()
                else 0
            )
            valid_mds = sorted(set([m for m in mds if m <= max_fin_md]))
            if max_fin_md > 0 and max_fin_md not in valid_mds and max_fin_md < 34:
                valid_mds.append(max_fin_md)
            if not valid_mds and max_fin_md > 0:
                valid_mds = [max_fin_md]

            for md in valid_mds:
                prior_ids = set(
                    season_m.loc[(season_m["matchday"] <= md) & season_m["is_finished"], "match_id"].tolist()
                )
                # Build ratings strictly as of end of matchday md
                prior_cutoff = season_m.loc[season_m["match_id"].isin(prior_ids), "kickoff_utc"].max()
                elo_sub = elo_df[elo_df["kickoff_utc"] <= prior_cutoff].sort_values("kickoff_utc")
                ratings_map = elo_sub.groupby("team_id")["rating_after"].last().to_dict()
                sf = simulate_season_snapshot(
                    df_matches,
                    ratings_map,
                    league_shortcut=lg,
                    season_start_year=sy,
                    as_of_matchday=md,
                    n_sims=n_sims,
                    home_bonus=best_params.home_bonus,
                    avg_home_goals=avg_hg,
                    avg_away_goals=avg_ag,
                )
                if not sf.empty:
                    sim_frames.append(sf)

        if not sim_frames:
            return pd.DataFrame(), 0, 0
        all_sims = pd.concat(sim_frames, ignore_index=True)
        n = upsert(
            engine,
            all_sims,
            "sim_results",
            ["league_shortcut", "season_start_year", "as_of_matchday", "team_id"],
        )
        return all_sims, len(all_sims), n

    sim_df, _ = run_step(engine, "run_monte_carlo_simulations", _simulate)
    summary["sim_rows"] = len(sim_df)

    # 8. Final full DQ checks (including marts)
    dq_all, _ = run_step(
        engine,
        "dq_checks_full",
        lambda rid: ((r := run_dq_checks(engine, run_id=rid, include_mart_rules=True)), len(r), len(r)),
    )
    summary["dq_passed"] = sum(1 for r in dq_all if r["passed"])
    summary["dq_total"] = len(dq_all)
    summary["finished_at"] = datetime.now(timezone.utc).isoformat()
    print(f"\n[pipeline] COMPLETE: DQ {summary['dq_passed']}/{summary['dq_total']} passed.")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run Bundesliga Match Intelligence ETL pipeline.")
    parser.add_argument("--mode", choices=["full", "incremental"], default="full")
    parser.add_argument("--skip-extract", action="store_true", help="Rebuild from cached raw JSON only.")
    parser.add_argument("--n-sims", type=int, default=10_000)
    args = parser.parse_args()
    run_pipeline(mode=args.mode, skip_extract=args.skip_extract, n_sims=args.n_sims)
