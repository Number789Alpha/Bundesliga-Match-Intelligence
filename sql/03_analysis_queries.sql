-- =============================================================================
-- Bundesliga Match Intelligence: Core SQL Analysis Queries (Tasks 1–10)
-- =============================================================================

-- Q1: Rebuild final league table of every season from fact_match only
--     (3 pts win, 1 pt draw). Rank by points, goal diff, goals scored. List champion.
WITH standings AS (
    SELECT
        tm.league_shortcut,
        tm.season_start_year,
        tm.team_id,
        t.team_name,
        COUNT(*) AS matches_played,
        SUM(CASE WHEN tm.result = 'W' THEN 1 ELSE 0 END) AS wins,
        SUM(CASE WHEN tm.result = 'D' THEN 1 ELSE 0 END) AS draws,
        SUM(CASE WHEN tm.result = 'L' THEN 1 ELSE 0 END) AS losses,
        SUM(tm.goals_for) AS goals_for,
        SUM(tm.goals_against) AS goals_against,
        SUM(tm.goals_for - tm.goals_against) AS goal_diff,
        SUM(tm.points) AS points
    FROM fact_team_match tm
    JOIN dim_team t ON t.team_id = tm.team_id
    GROUP BY tm.league_shortcut, tm.season_start_year, tm.team_id, t.team_name
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY league_shortcut, season_start_year
            ORDER BY points DESC, goal_diff DESC, goals_for DESC, team_name ASC
        ) AS position
    FROM standings
)
SELECT league_shortcut, season_start_year, position, team_name,
       matches_played, wins, draws, losses, goals_for, goals_against, goal_diff, points
FROM ranked
ORDER BY league_shortcut, season_start_year, position;

-- Champions only (position = 1):
-- SELECT league_shortcut, season_start_year, team_name, points, goal_diff
-- FROM ranked WHERE position = 1 ORDER BY league_shortcut, season_start_year;


-- Q2 & Q3: Home win %, draw %, and away win % per season; lowest home win rate season
SELECT
    league_shortcut,
    season_start_year,
    COUNT(*) AS matches,
    ROUND(100.0 * SUM(CASE WHEN home_goals_ft > away_goals_ft THEN 1 ELSE 0 END) / COUNT(*), 2) AS home_win_pct,
    ROUND(100.0 * SUM(CASE WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END) / COUNT(*), 2) AS draw_pct,
    ROUND(100.0 * SUM(CASE WHEN home_goals_ft < away_goals_ft THEN 1 ELSE 0 END) / COUNT(*), 2) AS away_win_pct
FROM fact_match
WHERE is_finished = TRUE AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
GROUP BY league_shortcut, season_start_year
ORDER BY home_win_pct ASC;


-- Q4: Compare home win rate in 2020/21 (behind closed doors: attendance 0 or NULL)
--     with the seasons immediately before (2018-2019) and after (2021-2022)
SELECT
    CASE
        WHEN season_start_year IN (2018, 2019) THEN 'Before (2018/19–2019/20)'
        WHEN season_start_year = 2020 THEN 'Behind Closed Doors (2020/21)'
        WHEN season_start_year IN (2021, 2022) THEN 'After (2021/22–2022/23)'
        ELSE 'Other Seasons'
    END AS era,
    COUNT(*) AS matches,
    ROUND(100.0 * AVG(CASE WHEN home_goals_ft > away_goals_ft THEN 1 ELSE 0 END), 2) AS home_win_pct,
    ROUND(100.0 * AVG(CASE WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END), 2) AS draw_pct,
    ROUND(100.0 * AVG(CASE WHEN home_goals_ft < away_goals_ft THEN 1 ELSE 0 END), 2) AS away_win_pct,
    ROUND(AVG(CASE WHEN home_goals_ft > away_goals_ft THEN 3 WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END), 3) AS avg_home_pts
FROM fact_match
WHERE is_finished = TRUE AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
  AND (season_start_year <> 2020 OR attendance IS NULL OR attendance = 0)
GROUP BY 1
ORDER BY 1;


-- Q5: Goals per match per season
SELECT
    league_shortcut,
    season_start_year,
    COUNT(*) AS matches,
    SUM(home_goals_ft + away_goals_ft) AS total_goals,
    ROUND(AVG(home_goals_ft + away_goals_ft)::NUMERIC, 3) AS goals_per_match
FROM fact_match
WHERE is_finished = TRUE AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
GROUP BY league_shortcut, season_start_year
ORDER BY league_shortcut, season_start_year;


-- Q6: Goals by 15-minute bucket (CASE on minute)
SELECT
    CASE
        WHEN minute IS NULL THEN 'Unknown'
        WHEN minute <= 15 THEN '01-15'
        WHEN minute <= 30 THEN '16-30'
        WHEN minute <= 45 THEN '31-45+'
        WHEN minute <= 60 THEN '46-60'
        WHEN minute <= 75 THEN '61-75'
        WHEN minute <= 90 THEN '76-90+'
        ELSE '90+ Extra'
    END AS minute_bucket,
    COUNT(*) AS goals,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_pct
FROM fact_goal
GROUP BY 1
ORDER BY 1;


-- Q7 & Q8: Halftime trailing comebacks + probability of winning when leading at halftime
SELECT
    COUNT(*) FILTER (
        WHERE (home_goals_ht < away_goals_ht AND home_goals_ft > away_goals_ft)
           OR (away_goals_ht < home_goals_ht AND away_goals_ft > home_goals_ft)
    ) AS ht_trailing_wins,
    COUNT(*) FILTER (WHERE home_goals_ht <> away_goals_ht) AS total_ht_leads,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE (home_goals_ht > away_goals_ht AND home_goals_ft > away_goals_ft)
               OR (away_goals_ht > home_goals_ht AND away_goals_ft > home_goals_ft)
        ) / NULLIF(COUNT(*) FILTER (WHERE home_goals_ht <> away_goals_ht), 0),
        2
    ) AS pct_leading_ht_wins
FROM fact_match
WHERE is_finished = TRUE
  AND home_goals_ht IS NOT NULL AND away_goals_ht IS NOT NULL
  AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL;


-- Q9: Biggest comeback: team trailing by 2+ goals at some point that won
WITH goal_states AS (
    SELECT
        g.match_id,
        g.score_home_after,
        g.score_away_after,
        (g.score_home_after - g.score_away_after) AS home_diff
    FROM fact_goal g
),
match_extremes AS (
    SELECT
        m.match_id,
        m.league_shortcut,
        m.season_start_year,
        th.team_name AS home_team,
        ta.team_name AS away_team,
        m.home_goals_ft,
        m.away_goals_ft,
        MIN(gs.home_diff) AS min_home_diff,
        MAX(gs.home_diff) AS max_home_diff
    FROM fact_match m
    JOIN goal_states gs ON gs.match_id = m.match_id
    JOIN dim_team th ON th.team_id = m.home_team_id
    JOIN dim_team ta ON ta.team_id = m.away_team_id
    WHERE m.is_finished = TRUE
    GROUP BY m.match_id, m.league_shortcut, m.season_start_year,
             th.team_name, ta.team_name, m.home_goals_ft, m.away_goals_ft
)
SELECT
    match_id, league_shortcut, season_start_year,
    home_team, away_team, home_goals_ft, away_goals_ft,
    CASE
        WHEN home_goals_ft > away_goals_ft THEN ABS(min_home_diff)
        ELSE ABS(max_home_diff)
    END AS max_deficit_overcome
FROM match_extremes
WHERE (home_goals_ft > away_goals_ft AND min_home_diff <= -2)
   OR (away_goals_ft > home_goals_ft AND max_home_diff >= 2)
ORDER BY max_deficit_overcome DESC, season_start_year DESC
LIMIT 20;


-- Q10: Late drama: goals after minute 85 that changed the match result
WITH ordered_goals AS (
    SELECT
        g.goal_id,
        g.match_id,
        g.minute,
        g.scorer_name,
        g.score_home_after,
        g.score_away_after,
        LAG(g.score_home_after, 1, 0) OVER (PARTITION BY g.match_id ORDER BY g.score_home_after, g.score_away_after, g.goal_id) AS prev_home,
        LAG(g.score_away_after, 1, 0) OVER (PARTITION BY g.match_id ORDER BY g.score_home_after, g.score_away_after, g.goal_id) AS prev_away
    FROM fact_goal g
)
SELECT
    og.match_id,
    m.league_shortcut,
    m.season_start_year,
    og.minute,
    og.scorer_name,
    og.prev_home || '-' || og.prev_away AS score_before,
    og.score_home_after || '-' || og.score_away_after AS score_after
FROM ordered_goals og
JOIN fact_match m ON m.match_id = og.match_id
WHERE og.minute > 85
  AND SIGN(og.score_home_after - og.score_away_after) <> SIGN(og.prev_home - og.prev_away)
ORDER BY m.season_start_year DESC, og.minute DESC
LIMIT 50;


-- Q11: Top 10 goal scorers per season (excluding own goals)
WITH scorer_totals AS (
    SELECT
        m.league_shortcut,
        m.season_start_year,
        COALESCE(NULLIF(TRIM(g.scorer_name), ''), 'Unknown') AS scorer_name,
        COUNT(*) AS goals,
        SUM(CASE WHEN g.is_penalty THEN 1 ELSE 0 END) AS penalties,
        ROW_NUMBER() OVER (
            PARTITION BY m.league_shortcut, m.season_start_year
            ORDER BY COUNT(*) DESC, SUM(CASE WHEN g.is_penalty THEN 1 ELSE 0 END) ASC
        ) AS rnk
    FROM fact_goal g
    JOIN fact_match m ON m.match_id = g.match_id
    WHERE g.is_own_goal = FALSE AND g.scorer_name IS NOT NULL AND TRIM(g.scorer_name) <> ''
    GROUP BY m.league_shortcut, m.season_start_year, COALESCE(NULLIF(TRIM(g.scorer_name), ''), 'Unknown')
)
SELECT league_shortcut, season_start_year, rnk, scorer_name, goals, penalties
FROM scorer_totals
WHERE rnk <= 10
ORDER BY league_shortcut, season_start_year, rnk;


-- Q12: Penalty goal share overall and by league
SELECT
    m.league_shortcut,
    COUNT(*) AS total_goals,
    SUM(CASE WHEN g.is_penalty THEN 1 ELSE 0 END) AS penalty_goals,
    ROUND(100.0 * SUM(CASE WHEN g.is_penalty THEN 1 ELSE 0 END) / COUNT(*), 2) AS penalty_pct,
    ROUND(100.0 * SUM(CASE WHEN g.is_own_goal THEN 1 ELSE 0 END) / COUNT(*), 2) AS own_goal_pct
FROM fact_goal g
JOIN fact_match m ON m.match_id = g.match_id
GROUP BY m.league_shortcut;


-- Q13: Average attendance per stadium and correlation between attendance and home points
SELECT
    v.stadium,
    v.city,
    COUNT(*) AS matches_with_attendance,
    ROUND(AVG(m.attendance)::NUMERIC, 0) AS avg_attendance,
    ROUND(AVG(CASE WHEN m.home_goals_ft > m.away_goals_ft THEN 3 WHEN m.home_goals_ft = m.away_goals_ft THEN 1 ELSE 0 END), 3) AS avg_home_pts
FROM fact_match m
JOIN dim_venue v ON v.venue_id = m.venue_id
WHERE m.is_finished = TRUE AND m.attendance IS NOT NULL AND m.attendance > 0
GROUP BY v.stadium, v.city
HAVING COUNT(*) >= 10
ORDER BY avg_attendance DESC
LIMIT 15;

-- Correlation coefficient between attendance and home points:
SELECT
    ROUND(CORR(m.attendance, CASE WHEN m.home_goals_ft > m.away_goals_ft THEN 3 WHEN m.home_goals_ft = m.away_goals_ft THEN 1 ELSE 0 END)::NUMERIC, 4) AS corr_attendance_home_pts
FROM fact_match m
WHERE m.is_finished = TRUE AND m.attendance IS NOT NULL AND m.attendance > 0;


-- Q14: Matchday with the highest number of goals in history
SELECT
    league_shortcut,
    season_start_year,
    matchday,
    COUNT(*) AS matches,
    SUM(home_goals_ft + away_goals_ft) AS total_goals
FROM fact_match
WHERE is_finished = TRUE AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
GROUP BY league_shortcut, season_start_year, matchday
ORDER BY total_goals DESC
LIMIT 10;
