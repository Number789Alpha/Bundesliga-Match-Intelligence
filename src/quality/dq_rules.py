"""Data quality rules (>= 12 rules) stored in dq_results."""

from __future__ import annotations

from dataclasses import dataclass
from sqlalchemy import text
from sqlalchemy.engine import Engine


@dataclass
class DQRule:
    rule_name: str
    table_name: str
    severity: str  # 'ERROR' or 'WARN'
    sql: str       # Must return a single integer: failed_rows count


DQ_RULES: list[DQRule] = [
    DQRule(
        rule_name="complete_season_has_306_matches",
        table_name="fact_match",
        severity="WARN",
        sql="""
            SELECT COUNT(*)::INT
            FROM (
                SELECT league_shortcut, season_start_year
                FROM fact_match
                WHERE season_start_year < 2025
                GROUP BY league_shortcut, season_start_year
                HAVING COUNT(*) <> 306 OR COUNT(*) FILTER (WHERE is_finished) <> 306
            ) t;
        """,
    ),
    DQRule(
        rule_name="every_team_plays_34_matches_complete_season",
        table_name="fact_match",
        severity="WARN",
        sql="""
            SELECT COUNT(*)::INT
            FROM (
                SELECT league_shortcut, season_start_year, team_id
                FROM fact_team_match
                WHERE season_start_year < 2025
                GROUP BY league_shortcut, season_start_year, team_id
                HAVING COUNT(*) <> 34
            ) t;
        """,
    ),
    DQRule(
        rule_name="home_team_not_equal_away_team",
        table_name="fact_match",
        severity="ERROR",
        sql="""
            SELECT COUNT(*)::INT
            FROM fact_match
            WHERE home_team_id = away_team_id;
        """,
    ),
    DQRule(
        rule_name="no_negative_scores",
        table_name="fact_match",
        severity="ERROR",
        sql="""
            SELECT COUNT(*)::INT
            FROM fact_match
            WHERE home_goals_ft < 0 OR away_goals_ft < 0
               OR home_goals_ht < 0 OR away_goals_ht < 0;
        """,
    ),
    DQRule(
        rule_name="kickoff_within_season_window",
        table_name="fact_match",
        severity="WARN",
        sql="""
            SELECT COUNT(*)::INT
            FROM fact_match
            WHERE EXTRACT(YEAR FROM kickoff_utc) < season_start_year
               OR EXTRACT(YEAR FROM kickoff_utc) > season_start_year + 1;
        """,
    ),
    DQRule(
        rule_name="goal_match_fk_valid",
        table_name="fact_goal",
        severity="ERROR",
        sql="""
            SELECT COUNT(*)::INT
            FROM fact_goal g
            LEFT JOIN fact_match m ON m.match_id = g.match_id
            WHERE m.match_id IS NULL;
        """,
    ),
    DQRule(
        rule_name="no_duplicate_match_ids",
        table_name="fact_match",
        severity="ERROR",
        sql="""
            SELECT COUNT(*)::INT
            FROM (
                SELECT match_id FROM fact_match GROUP BY match_id HAVING COUNT(*) > 1
            ) t;
        """,
    ),
    DQRule(
        rule_name="no_duplicate_goal_ids",
        table_name="fact_goal",
        severity="ERROR",
        sql="""
            SELECT COUNT(*)::INT
            FROM (
                SELECT goal_id FROM fact_goal GROUP BY goal_id HAVING COUNT(*) > 1
            ) t;
        """,
    ),
    DQRule(
        rule_name="finished_matches_have_ft_scores",
        table_name="fact_match",
        severity="ERROR",
        sql="""
            SELECT COUNT(*)::INT
            FROM fact_match
            WHERE is_finished = TRUE
              AND (home_goals_ft IS NULL OR away_goals_ft IS NULL);
        """,
    ),
    DQRule(
        rule_name="official_vs_computed_points_diff_zero",
        table_name="table_validation",
        severity="WARN",
        sql="""
            SELECT COUNT(*)::INT
            FROM table_validation
            WHERE points_diff <> 0;
        """,
    ),
    DQRule(
        rule_name="goal_rows_match_ft_total",
        table_name="fact_goal",
        severity="WARN",
        sql="""
            SELECT COUNT(*)::INT
            FROM fact_match m
            LEFT JOIN (
                SELECT match_id, COUNT(*)::INT AS n_goals
                FROM fact_goal
                GROUP BY match_id
            ) g ON g.match_id = m.match_id
            WHERE m.is_finished = TRUE
              AND m.home_goals_ft IS NOT NULL
              AND m.away_goals_ft IS NOT NULL
              AND COALESCE(g.n_goals, 0) <> (m.home_goals_ft + m.away_goals_ft);
        """,
    ),
    DQRule(
        rule_name="elo_ratings_not_null_and_in_range",
        table_name="elo_rating",
        severity="ERROR",
        sql="""
            SELECT COUNT(*)::INT
            FROM elo_rating
            WHERE rating_before IS NULL
               OR rating_after IS NULL
               OR rating_before < 1000 OR rating_before > 2200
               OR rating_after  < 1000 OR rating_after  > 2200;
        """,
    ),
    DQRule(
        rule_name="sim_title_prob_sums_to_one",
        table_name="sim_results",
        severity="ERROR",
        sql="""
            SELECT COUNT(*)::INT
            FROM (
                SELECT league_shortcut, season_start_year, as_of_matchday
                FROM sim_results
                GROUP BY league_shortcut, season_start_year, as_of_matchday
                HAVING ABS(SUM(p_title) - 1.0) > 0.005
            ) t;
        """,
    ),
    DQRule(
        rule_name="attendance_non_negative",
        table_name="fact_match",
        severity="ERROR",
        sql="""
            SELECT COUNT(*)::INT
            FROM fact_match
            WHERE attendance IS NOT NULL AND attendance < 0;
        """,
    ),
]


def run_dq_checks(
    engine: Engine,
    run_id: int | None = None,
    include_mart_rules: bool = True,
) -> list[dict]:
    """Execute DQ rules, log each result to dq_results, and return results list."""
    mart_tables = {"elo_rating", "sim_results"}
    rules = [r for r in DQ_RULES if include_mart_rules or r.table_name not in mart_tables]

    results: list[dict] = []
    with engine.begin() as conn:
        for rule in rules:
            failed_rows = int(conn.execute(text(rule.sql)).scalar() or 0)
            passed = failed_rows == 0
            conn.execute(
                text(
                    """
                    INSERT INTO dq_results (run_id, rule_name, table_name, severity, passed, failed_rows)
                    VALUES (:run_id, :rule_name, :table_name, :severity, :passed, :failed_rows)
                    """
                ),
                {
                    "run_id": run_id,
                    "rule_name": rule.rule_name,
                    "table_name": rule.table_name,
                    "severity": rule.severity,
                    "passed": passed,
                    "failed_rows": failed_rows,
                },
            )
            results.append(
                {
                    "rule_name": rule.rule_name,
                    "table_name": rule.table_name,
                    "severity": rule.severity,
                    "passed": passed,
                    "failed_rows": failed_rows,
                }
            )
    return results
