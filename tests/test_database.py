"""Integration tests checking PostgreSQL schema, hand-calculated SQL, and idempotency."""

from __future__ import annotations

import pytest
from sqlalchemy import text

from src.load.database import get_engine, test_connection as check_pg_connection


def _pg_ready() -> bool:
    try:
        return check_pg_connection(get_engine())
    except Exception:
        return False


@pytest.mark.skipif(not _pg_ready(), reason="PostgreSQL not reachable")
def test_database_has_no_duplicate_matches_and_valid_teams():
    engine = get_engine()
    with engine.connect() as conn:
        dups = conn.execute(
            text("SELECT COUNT(*) FROM (SELECT match_id FROM fact_match GROUP BY match_id HAVING COUNT(*) > 1) t")
        ).scalar()
        same_team = conn.execute(
            text("SELECT COUNT(*) FROM fact_match WHERE home_team_id = away_team_id")
        ).scalar()
    assert dups == 0
    assert same_team == 0


@pytest.mark.skipif(not _pg_ready(), reason="PostgreSQL not reachable")
def test_hand_calculated_bayern_2024_points_match_sql():
    """Verify live SQL matches OpenLigaDB official BL1 2024/25 champion (Bayern: 82 pts, 25W/7D/2L)."""
    engine = get_engine()
    with engine.connect() as conn:
        row = conn.execute(
            text(
                """
                SELECT SUM(tm.points)::INT AS pts,
                       SUM(CASE WHEN tm.result='W' THEN 1 ELSE 0 END)::INT AS w,
                       SUM(CASE WHEN tm.result='D' THEN 1 ELSE 0 END)::INT AS d,
                       SUM(CASE WHEN tm.result='L' THEN 1 ELSE 0 END)::INT AS l
                FROM fact_team_match tm
                JOIN dim_team t ON t.team_id = tm.team_id
                WHERE tm.league_shortcut = 'bl1'
                  AND tm.season_start_year = 2024
                  AND t.team_name LIKE '%Bayern%'
                """
            )
        ).fetchone()
    assert row is not None
    # Hand calculation: 25 * 3 + 7 * 1 + 2 * 0 = 82
    assert row.pts == 25 * 3 + 7 * 1
    assert row.w == 25 and row.d == 7 and row.l == 2
