"""Database schema initialization using sql/01_schema.sql and sql/02_indexes.sql."""

from __future__ import annotations

from sqlalchemy.engine import Engine

from src.config import SQL_DIR
from src.load.database import execute_sql_file


def init_schema(engine: Engine, include_indexes: bool = True) -> None:
    execute_sql_file(engine, SQL_DIR / "01_schema.sql")
    if include_indexes:
        execute_sql_file(engine, SQL_DIR / "02_indexes.sql")
