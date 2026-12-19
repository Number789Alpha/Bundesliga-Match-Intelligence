"""SQL-only cached data access layer for the Bundesliga Match Intelligence dashboard.

Reads exclusively from PostgreSQL and local pipeline inventory metadata.
NEVER calls the OpenLigaDB API directly.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")


def _get_database_url() -> str:
    url = ""
    try:
        if "DATABASE_URL" in st.secrets:
            url = str(st.secrets["DATABASE_URL"]).strip()
    except Exception:
        pass
    if not url:
        url = os.getenv(
            "DATABASE_URL",
            "postgresql+psycopg2://analyst:change_me@localhost:5432/capstone",
        ).strip()
    if url.startswith("postgres://"):
        url = "postgresql+psycopg2://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


@st.cache_resource(show_spinner=False)
def get_db_engine() -> Engine:
    return create_engine(_get_database_url(), pool_pre_ping=True, future=True)


@st.cache_data(ttl=300, show_spinner=False)
def query_df(sql: str, params: dict | None = None) -> pd.DataFrame:
    engine = get_db_engine()
    with engine.connect() as conn:
        return pd.read_sql(text(sql), conn, params=params or {})


@st.cache_data(ttl=120, show_spinner=False)
def check_db_health() -> tuple[bool, str]:
    try:
        engine = get_db_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, "Connected"
    except Exception as exc:
        return False, str(exc)


@st.cache_data(ttl=300, show_spinner=False)
def get_filter_options() -> dict:
    leagues = query_df("SELECT league_shortcut, league_name FROM dim_league ORDER BY tier")
    seasons = query_df(
        "SELECT DISTINCT season_start_year FROM fact_match ORDER BY season_start_year DESC"
    )
    teams = query_df("SELECT team_id, team_name FROM dim_team ORDER BY team_name")
    last_run = query_df(
        """
        SELECT pipeline_step, started_at, finished_at, status
        FROM etl_run_log
        WHERE status = 'SUCCESS'
        ORDER BY finished_at DESC NULLS LAST
        LIMIT 1
        """
    )
    return {
        "leagues": leagues,
        "seasons": seasons["season_start_year"].astype(int).tolist() if not seasons.empty else [],
        "teams": teams,
        "last_run": last_run.iloc[0].to_dict() if not last_run.empty else None,
    }


@st.cache_data(ttl=300, show_spinner=False)
def get_model_metadata() -> dict:
    meta_path = PROJECT_ROOT / "data" / "processed" / "elo_model_meta.json"
    if meta_path.exists():
        return json.loads(meta_path.read_text(encoding="utf-8"))
    return {}


@st.cache_data(ttl=300, show_spinner=False)
def get_raw_inventory() -> pd.DataFrame:
    inv_path = PROJECT_ROOT / "data" / "raw" / "inventory.csv"
    if inv_path.exists():
        return pd.read_csv(inv_path)
    return pd.DataFrame()
