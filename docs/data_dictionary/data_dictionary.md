# Database Data Dictionary

All 10 normalized PostgreSQL tables + 1 analytical view (`fact_team_match`) in `capstone`.

| Table | Primary Key | Row Count (Loaded) | Description |
|---|---|---|---|
| `dim_league` | `league_shortcut` | 2 | League dimension (`bl1` tier 1, `bl2` tier 2). |
| `dim_team` | `team_id` | 55 | Club dimension with latest API name, short name, and badge URL. |
| `dim_venue` | `venue_id` | 274 | Stadium dimension (`city`, `stadium`). |
| `fact_match` | `match_id` | 9,792 | All 32 league-seasons × 306 matches (`CHECK home_team_id <> away_team_id`, `UNIQUE (league_shortcut, season_start_year, home_team_id, away_team_id)`). |
| `fact_goal` | `goal_id` | 27,983 | Goal-level events (`minute`, `scorer_id`, `scorer_name`, `score_home_after`, `score_away_after`, `is_penalty`, `is_own_goal`, `is_overtime`). |
| `table_validation` | `(league_shortcut, season_start_year, team_id)` | 576 | Ground-truth comparison of OpenLigaDB official points vs rebuilt points. |
| `elo_rating` | `(team_id, match_id)` | 19,584 | Pre-match (`rating_before`) and post-match (`rating_after`) Elo ratings with `k_factor`. |
| `sim_results` | `(league_shortcut, season_start_year, as_of_matchday, team_id)` | 738 | Vectorized 10,000-sim Monte Carlo projections (`expected_points`, `p_title`, `p_top4`, `p_relegation`). |
| `etl_run_log` | `run_id` | Live | Audit log of every ETL step (`RUNNING`/`SUCCESS`/`FAILED`, timestamps, rows, errors). |
| `dq_results` | `check_id` | Live | Historical log of all 14 automated data-quality checks (`ERROR`/`WARN`, pass/fail, `failed_rows`). |
| `fact_team_match` (view) | — | 19,584 | Two-rows-per-match team perspective view used for unbeaten streaks and rolling form. |
