# Bundesliga Match Intelligence Platform

End-to-end sports analytics and data engineering platform across **16 seasons (2010/11–2025/26)** of **1. & 2. Bundesliga** powered by OpenLigaDB, PostgreSQL 16, SQL analytics, a leak-free Elo-Poisson model, vectorized NumPy Monte Carlo simulations (10,000 runs), and a **10-page dark-theme Streamlit dashboard**.

## Key Features
- **128 real cached API datasets** (`bl1` & `bl2`, `2010–2025`) with `data/raw/inventory.csv`.
- **Normalized PostgreSQL schema** (10 tables + `fact_team_match` view + covering indexes).
- **One-command idempotent ETL pipeline** (`python -m src.pipeline --mode full|incremental`) with `etl_run_log`, `dq_results` (14 rules), and an ERROR-level DQ gate.
- **18 SQL analysis tasks** in `sql/03_analysis_queries.sql`, `sql/04_validation_queries.sql`, and `sql/05_advanced_analytics.sql`.
- **Leak-free Elo-Poisson model** (train `2010–2018`, test `2019–2025`): Brier **`0.62384`** vs baseline **`0.65057`** (`+4.11%`).
- **Vectorized Monte Carlo simulator** (10,000 simulations in NumPy — zero Python sim loop).
- **10-page enterprise Streamlit dashboard** (SQL-only, `@st.cache_data`, dark theme, *About This Page* + dynamic *About This Visualization* below every chart).
- **13 passing Pytest tests** (`python -m pytest -v`).

## Quick Start (Local)
```bash
# 1. Start PostgreSQL 16
docker compose up -d

# 2. Configure environment
cp .env.example .env

# 3. Install dependencies (Python 3.11)
pip install -r requirements.txt

# 4. Run full ETL + DQ + Elo + Monte Carlo pipeline
python -m src.pipeline --mode full

# 5. Run tests
python -m pytest -v

# 6. Launch dashboard
streamlit run dashboard/app.py
```

## Project Structure
```text
bundesliga-match-intelligence/
├── data/
│   ├── raw/                  # Git-ignored cached JSON + inventory.csv (128/128)
│   └── processed/            # Clean CSVs + elo_model_meta.json
├── src/
│   ├── extract/              # Polite cached OpenLigaDB client & runners
│   ├── transform/            # Score extraction, JSON flattening, cleaning
│   ├── load/                 # PostgreSQL engine, schema init, idempotent upserts
│   ├── quality/              # 14 DQ rules & ERROR gate
│   ├── models/               # Elo, Poisson backtest, vectorized Monte Carlo
│   └── pipeline.py           # One-command orchestrator
├── sql/
│   ├── 01_schema.sql
│   ├── 02_indexes.sql
│   ├── 03_analysis_queries.sql
│   ├── 04_validation_queries.sql
│   └── 05_advanced_analytics.sql
├── dashboard/
│   ├── app.py
│   ├── database.py
│   ├── components/ui.py
│   └── pages/                # 10 analytical pages
├── tests/                    # 13 passing pytest unit & integration tests
└── docs/                     # ER diagram, data dictionary, final report
```

## Documentation
- [ER Diagram](docs/er_diagram/er_diagram.md)
- [Data Dictionary](docs/data_dictionary/data_dictionary.md)
- [Final Project Report](docs/project_report/final_report.md)
