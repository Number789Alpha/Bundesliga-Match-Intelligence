"""Configuration and constants for the Bundesliga Match Intelligence platform."""

from pathlib import Path
import os
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

RAW_DIR = PROJECT_ROOT / "data" / "raw"
RAW_TABLES_DIR = RAW_DIR / "tables"
RAW_TEAMS_DIR = RAW_DIR / "teams"
RAW_GOALGETTERS_DIR = RAW_DIR / "goalgetters"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
SQL_DIR = PROJECT_ROOT / "sql"
DOCS_DIR = PROJECT_ROOT / "docs"

BASE_URL = "https://api.openligadb.de"
LEAGUES = ["bl1", "bl2"]
SEASONS = list(range(2010, 2026))  # 2010/11 through 2025/26 (16 seasons)
LEAGUE_META = {
    "bl1": {"league_name": "1. Bundesliga", "tier": 1},
    "bl2": {"league_name": "2. Bundesliga", "tier": 2},
}

COMPLETE_SEASON_MATCHES = 306  # 18 teams * 17 * 2
RATE_LIMIT_SECONDS = 1.0
MAX_RETRIES = 3

TRAIN_SEASONS = list(range(2010, 2019))  # 2010–2018
TEST_SEASONS = list(range(2019, 2026))   # 2019–2025

DEFAULT_DATABASE_URL = "postgresql+psycopg2://analyst:change_me@localhost:5432/capstone"
DATABASE_URL = os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)
