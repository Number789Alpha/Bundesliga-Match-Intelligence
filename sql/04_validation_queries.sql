-- =============================================================================
-- Bundesliga Match Intelligence: Validation SQL Queries (Tasks 15–16)
-- =============================================================================

-- Q15: Compare computed standings against official standings (points_diff <> 0)
SELECT
    tv.league_shortcut,
    tv.season_start_year,
    t.team_name,
    tv.official_points,
    tv.computed_points,
    tv.points_diff
FROM table_validation tv
JOIN dim_team t ON t.team_id = tv.team_id
WHERE tv.points_diff <> 0
ORDER BY ABS(tv.points_diff) DESC, tv.league_shortcut, tv.season_start_year, t.team_name;


-- Q16: Check whether fact_goal row count per match equals home_goals_ft + away_goals_ft
WITH goal_counts AS (
    SELECT match_id, COUNT(*)::INT AS n_goal_rows
    FROM fact_goal
    GROUP BY match_id
)
SELECT
    COUNT(*) AS total_finished_matches,
    SUM(CASE WHEN COALESCE(gc.n_goal_rows, 0) <> (m.home_goals_ft + m.away_goals_ft) THEN 1 ELSE 0 END) AS mismatched_matches,
    ROUND(
        100.0 * SUM(CASE WHEN COALESCE(gc.n_goal_rows, 0) <> (m.home_goals_ft + m.away_goals_ft) THEN 1 ELSE 0 END) / COUNT(*),
        2
    ) AS mismatch_pct
FROM fact_match m
LEFT JOIN goal_counts gc ON gc.match_id = m.match_id
WHERE m.is_finished = TRUE
  AND m.home_goals_ft IS NOT NULL
  AND m.away_goals_ft IS NOT NULL;
