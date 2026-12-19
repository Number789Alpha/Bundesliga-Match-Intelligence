"""SQLAlchemy engine creation and SQL file execution helpers."""

from __future__ import annotations

from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from src.config import DATABASE_URL


def get_engine(database_url: str | None = None) -> Engine:
    url = database_url or DATABASE_URL
    return create_engine(url, pool_pre_ping=True, future=True)


def execute_sql_file(engine: Engine, sql_path: Path) -> None:
    """Execute a SQL script file inside a transaction."""
    sql_text = sql_path.read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.execute(text(sql_text))


def test_connection(engine: Engine) -> bool:
    with engine.connect() as conn:
        val = conn.execute(text("SELECT 1")).scalar()
        return val == 1
