-- =============================================================================
-- Bundesliga Match Intelligence: Performance Indexes
-- Note: idx_fact_match_rolling_form is specifically benchmarked in Query 18
--       (EXPLAIN ANALYZE before vs. after indexing).
-- =============================================================================

CREATE INDEX IF NOT EXISTS idx_fact_match_league_season
    ON fact_match (league_shortcut, season_start_year, matchday);

CREATE INDEX IF NOT EXISTS idx_fact_match_kickoff
    ON fact_match (kickoff_utc);

CREATE INDEX IF NOT EXISTS idx_fact_match_home_team
    ON fact_match (home_team_id, kickoff_utc);

CREATE INDEX IF NOT EXISTS idx_fact_match_away_team
    ON fact_match (away_team_id, kickoff_utc);

CREATE INDEX IF NOT EXISTS idx_fact_match_venue
    ON fact_match (venue_id)
    WHERE venue_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_fact_goal_match
    ON fact_goal (match_id);

CREATE INDEX IF NOT EXISTS idx_fact_goal_scorer
    ON fact_goal (scorer_id, scorer_name);

CREATE INDEX IF NOT EXISTS idx_elo_rating_match
    ON elo_rating (match_id);

CREATE INDEX IF NOT EXISTS idx_dq_results_run
    ON dq_results (run_id, checked_at DESC);

CREATE INDEX IF NOT EXISTS idx_etl_run_log_started
    ON etl_run_log (started_at DESC);

-- Composite covering-style indexes targeting rolling form (Query 14 / 18)
CREATE INDEX IF NOT EXISTS idx_fact_match_home_finished_kickoff
    ON fact_match (home_team_id, kickoff_utc, match_id)
    INCLUDE (home_goals_ft, away_goals_ft, league_shortcut, season_start_year)
    WHERE is_finished = TRUE;

CREATE INDEX IF NOT EXISTS idx_fact_match_away_finished_kickoff
    ON fact_match (away_team_id, kickoff_utc, match_id)
    INCLUDE (home_goals_ft, away_goals_ft, league_shortcut, season_start_year)
    WHERE is_finished = TRUE;
