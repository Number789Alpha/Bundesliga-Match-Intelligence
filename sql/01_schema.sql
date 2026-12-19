-- =============================================================================
-- Bundesliga Match Intelligence: Normalized PostgreSQL Schema
-- Source spec: Project 2 - Bundesliga Match Intelligence PDF (pages 3-10)
-- =============================================================================

CREATE TABLE IF NOT EXISTS dim_league (
    league_shortcut VARCHAR(10)  PRIMARY KEY,
    league_name     VARCHAR(100) NOT NULL,
    tier            SMALLINT     NOT NULL CHECK (tier IN (1, 2))
);

CREATE TABLE IF NOT EXISTS dim_team (
    team_id    INT          PRIMARY KEY,
    team_name  VARCHAR(100) NOT NULL,
    short_name VARCHAR(50),
    icon_url   VARCHAR(300)
);

CREATE TABLE IF NOT EXISTS dim_venue (
    venue_id INT          PRIMARY KEY,
    city     VARCHAR(100),
    stadium  VARCHAR(150)
);

CREATE TABLE IF NOT EXISTS fact_match (
    match_id          INT         PRIMARY KEY,
    league_shortcut   VARCHAR(10) NOT NULL REFERENCES dim_league(league_shortcut),
    season_start_year SMALLINT    NOT NULL,
    matchday          SMALLINT    NOT NULL CHECK (matchday BETWEEN 1 AND 34),
    kickoff_utc       TIMESTAMPTZ NOT NULL,
    home_team_id      INT         NOT NULL REFERENCES dim_team(team_id),
    away_team_id      INT         NOT NULL REFERENCES dim_team(team_id),
    home_goals_ht     SMALLINT    CHECK (home_goals_ht IS NULL OR home_goals_ht >= 0),
    away_goals_ht     SMALLINT    CHECK (away_goals_ht IS NULL OR away_goals_ht >= 0),
    home_goals_ft     SMALLINT    CHECK (home_goals_ft IS NULL OR home_goals_ft >= 0),
    away_goals_ft     SMALLINT    CHECK (away_goals_ft IS NULL OR away_goals_ft >= 0),
    is_finished       BOOLEAN     NOT NULL,
    attendance        INT         CHECK (attendance IS NULL OR attendance >= 0),
    venue_id          INT         REFERENCES dim_venue(venue_id),
    last_update_utc   TIMESTAMPTZ,
    CONSTRAINT chk_different_teams CHECK (home_team_id <> away_team_id),
    CONSTRAINT uq_fixture UNIQUE (league_shortcut, season_start_year, home_team_id, away_team_id)
);

CREATE TABLE IF NOT EXISTS fact_goal (
    goal_id          INT          PRIMARY KEY,
    match_id         INT          NOT NULL REFERENCES fact_match(match_id) ON DELETE CASCADE,
    minute           SMALLINT,
    scorer_id        INT,
    scorer_name      VARCHAR(100),
    score_home_after SMALLINT     NOT NULL CHECK (score_home_after >= 0),
    score_away_after SMALLINT     NOT NULL CHECK (score_away_after >= 0),
    is_penalty       BOOLEAN      NOT NULL,
    is_own_goal      BOOLEAN      NOT NULL,
    is_overtime      BOOLEAN      NOT NULL
);

CREATE TABLE IF NOT EXISTS table_validation (
    league_shortcut   VARCHAR(10) NOT NULL REFERENCES dim_league(league_shortcut),
    season_start_year SMALLINT    NOT NULL,
    team_id           INT         NOT NULL REFERENCES dim_team(team_id),
    official_points   INT         NOT NULL,
    computed_points   INT         NOT NULL,
    points_diff       INT         NOT NULL,
    PRIMARY KEY (league_shortcut, season_start_year, team_id)
);

CREATE TABLE IF NOT EXISTS elo_rating (
    team_id       INT          NOT NULL REFERENCES dim_team(team_id),
    match_id      INT          NOT NULL REFERENCES fact_match(match_id) ON DELETE CASCADE,
    rating_before NUMERIC(8,2) NOT NULL,
    rating_after  NUMERIC(8,2) NOT NULL,
    k_factor      NUMERIC(6,2) NOT NULL,
    PRIMARY KEY (team_id, match_id)
);

CREATE TABLE IF NOT EXISTS sim_results (
    league_shortcut   VARCHAR(10)  NOT NULL REFERENCES dim_league(league_shortcut),
    season_start_year SMALLINT     NOT NULL,
    as_of_matchday    SMALLINT     NOT NULL,
    team_id           INT          NOT NULL REFERENCES dim_team(team_id),
    expected_points   NUMERIC(5,1) NOT NULL,
    p_title           NUMERIC(5,4) NOT NULL,
    p_top4            NUMERIC(5,4) NOT NULL,
    p_relegation      NUMERIC(5,4) NOT NULL,
    n_sims            INT          NOT NULL,
    run_at            TIMESTAMPTZ  NOT NULL,
    PRIMARY KEY (league_shortcut, season_start_year, as_of_matchday, team_id)
);

-- Shared Pipeline Tables (PDF page 10)
CREATE TABLE IF NOT EXISTS etl_run_log (
    run_id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    pipeline_step  VARCHAR(100) NOT NULL,
    started_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
    finished_at    TIMESTAMPTZ,
    status         VARCHAR(20)  NOT NULL CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED')),
    rows_extracted INT,
    rows_loaded    INT,
    watermark      TEXT,
    error_message  TEXT
);

CREATE TABLE IF NOT EXISTS dq_results (
    check_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id      BIGINT       REFERENCES etl_run_log(run_id),
    rule_name   VARCHAR(150) NOT NULL,
    table_name  VARCHAR(100) NOT NULL,
    severity    VARCHAR(10)  NOT NULL CHECK (severity IN ('ERROR', 'WARN')),
    passed      BOOLEAN      NOT NULL,
    failed_rows INT          NOT NULL DEFAULT 0,
    checked_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- Helper view: two rows per match (team perspective) used for streaks & rolling form
CREATE OR REPLACE VIEW fact_team_match AS
SELECT
    m.match_id,
    m.league_shortcut,
    m.season_start_year,
    m.matchday,
    m.kickoff_utc,
    m.home_team_id AS team_id,
    m.away_team_id AS opponent_id,
    TRUE           AS is_home,
    m.home_goals_ft AS goals_for,
    m.away_goals_ft AS goals_against,
    m.home_goals_ht AS goals_for_ht,
    m.away_goals_ht AS goals_against_ht,
    CASE
        WHEN m.home_goals_ft > m.away_goals_ft THEN 3
        WHEN m.home_goals_ft = m.away_goals_ft THEN 1
        ELSE 0
    END AS points,
    CASE
        WHEN m.home_goals_ft > m.away_goals_ft THEN 'W'
        WHEN m.home_goals_ft = m.away_goals_ft THEN 'D'
        ELSE 'L'
    END AS result,
    m.attendance,
    m.venue_id,
    m.is_finished
FROM fact_match m
WHERE m.is_finished = TRUE
  AND m.home_goals_ft IS NOT NULL
  AND m.away_goals_ft IS NOT NULL

UNION ALL

SELECT
    m.match_id,
    m.league_shortcut,
    m.season_start_year,
    m.matchday,
    m.kickoff_utc,
    m.away_team_id AS team_id,
    m.home_team_id AS opponent_id,
    FALSE          AS is_home,
    m.away_goals_ft AS goals_for,
    m.home_goals_ft AS goals_against,
    m.away_goals_ht AS goals_for_ht,
    m.home_goals_ht AS goals_against_ht,
    CASE
        WHEN m.away_goals_ft > m.home_goals_ft THEN 3
        WHEN m.away_goals_ft = m.home_goals_ft THEN 1
        ELSE 0
    END AS points,
    CASE
        WHEN m.away_goals_ft > m.home_goals_ft THEN 'W'
        WHEN m.away_goals_ft = m.home_goals_ft THEN 'D'
        ELSE 'L'
    END AS result,
    m.attendance,
    m.venue_id,
    m.is_finished
FROM fact_match m
WHERE m.is_finished = TRUE
  AND m.home_goals_ft IS NOT NULL
  AND m.away_goals_ft IS NOT NULL;
