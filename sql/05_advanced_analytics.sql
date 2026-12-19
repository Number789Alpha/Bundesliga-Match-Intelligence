-- =============================================================================
-- Bundesliga Match Intelligence: Advanced SQL Analytics (Tasks 17–18 + Elo)
-- =============================================================================

-- Q17: Longest unbeaten streak per team across seasons (Gaps and Islands)
WITH ordered AS (
    SELECT
        tm.team_id,
        t.team_name,
        tm.kickoff_utc,
        tm.match_id,
        tm.result,
        ROW_NUMBER() OVER (PARTITION BY tm.team_id ORDER BY tm.kickoff_utc, tm.match_id) AS rn_all,
        ROW_NUMBER() OVER (PARTITION BY tm.team_id, (tm.result <> 'L') ORDER BY tm.kickoff_utc, tm.match_id) AS rn_grp
    FROM fact_team_match tm
    JOIN dim_team t ON t.team_id = tm.team_id
),
streaks AS (
    SELECT
        team_id,
        team_name,
        (rn_all - rn_grp) AS island_id,
        COUNT(*) AS unbeaten_matches,
        MIN(kickoff_utc)::DATE AS streak_start,
        MAX(kickoff_utc)::DATE AS streak_end
    FROM ordered
    WHERE result <> 'L'
    GROUP BY team_id, team_name, (rn_all - rn_grp)
)
SELECT team_name, unbeaten_matches, streak_start, streak_end
FROM (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY team_id ORDER BY unbeaten_matches DESC, streak_start ASC) AS rnk
    FROM streaks
) s
WHERE rnk = 1
ORDER BY unbeaten_matches DESC
LIMIT 15;


-- Q18: Rolling form — points over the last 5 matches per team (Window Frame)
SELECT
    tm.team_id,
    t.team_name,
    tm.league_shortcut,
    tm.season_start_year,
    tm.matchday,
    tm.kickoff_utc,
    tm.points,
    SUM(tm.points) OVER (
        PARTITION BY tm.team_id
        ORDER BY tm.kickoff_utc, tm.match_id
        ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
    ) AS rolling_5_pts
FROM fact_team_match tm
JOIN dim_team t ON t.team_id = tm.team_id
ORDER BY tm.kickoff_utc DESC
LIMIT 50;


-- Extra Elo 1: Top 10 highest Elo ratings ever reached, with date
SELECT
    t.team_name,
    m.league_shortcut,
    m.season_start_year,
    m.kickoff_utc::DATE AS match_date,
    e.rating_after
FROM elo_rating e
JOIN dim_team t ON t.team_id = e.team_id
JOIN fact_match m ON m.match_id = e.match_id
ORDER BY e.rating_after DESC
LIMIT 10;


-- Extra Elo 2: Promoted teams (BL2 -> BL1): first-season BL1 points vs pre-promotion Elo
WITH team_seasons AS (
    SELECT
        tm.team_id,
        t.team_name,
        tm.league_shortcut,
        tm.season_start_year,
        SUM(tm.points) AS season_points,
        LAG(tm.league_shortcut) OVER (PARTITION BY tm.team_id ORDER BY tm.season_start_year) AS prev_league
    FROM fact_team_match tm
    JOIN dim_team t ON t.team_id = tm.team_id
    GROUP BY tm.team_id, t.team_name, tm.league_shortcut, tm.season_start_year
),
promoted AS (
    SELECT * FROM team_seasons
    WHERE league_shortcut = 'bl1' AND prev_league = 'bl2'
),
pre_promo_elo AS (
    SELECT
        p.team_id,
        p.season_start_year,
        e.rating_after AS pre_promo_elo,
        ROW_NUMBER() OVER (PARTITION BY p.team_id, p.season_start_year ORDER BY m.kickoff_utc DESC, m.match_id DESC) AS rn
    FROM promoted p
    JOIN elo_rating e ON e.team_id = p.team_id
    JOIN fact_match m ON m.match_id = e.match_id AND m.season_start_year = p.season_start_year - 1
)
SELECT
    p.team_name,
    p.season_start_year AS bl1_season,
    pe.pre_promo_elo,
    p.season_points AS bl1_first_season_points
FROM promoted p
LEFT JOIN pre_promo_elo pe ON pe.team_id = p.team_id AND pe.season_start_year = p.season_start_year AND pe.rn = 1
ORDER BY p.season_start_year DESC, p.season_points DESC;


-- Extra Elo 3: Elo favourite win rate on test seasons (2019–2025)
WITH match_elos AS (
    SELECT
        m.match_id,
        m.season_start_year,
        m.home_goals_ft,
        m.away_goals_ft,
        eh.rating_before AS elo_home,
        ea.rating_before AS elo_away
    FROM fact_match m
    JOIN elo_rating eh ON eh.match_id = m.match_id AND eh.team_id = m.home_team_id
    JOIN elo_rating ea ON ea.match_id = m.match_id AND ea.team_id = m.away_team_id
    WHERE m.is_finished = TRUE
      AND m.season_start_year BETWEEN 2019 AND 2025
)
SELECT
    COUNT(*) AS test_matches,
    ROUND(100.0 * AVG(
        CASE
            WHEN elo_home >= elo_away AND home_goals_ft > away_goals_ft THEN 1
            WHEN elo_away > elo_home AND away_goals_ft > home_goals_ft THEN 1
            ELSE 0
        END
    ), 2) AS elo_favourite_win_pct
FROM match_elos;
