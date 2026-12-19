# Bundesliga Match Intelligence Platform

**Live Dashboard:** [https://bundesliga-match-intelligence-dashboard.streamlit.app/](https://bundesliga-match-intelligence-dashboard.streamlit.app/)  
**Repository:** [https://github.com/Number789Alpha/Bundesliga-Match-Intelligence](https://github.com/Number789Alpha/Bundesliga-Match-Intelligence)

An end-to-end sports intelligence and data engineering platform analyzing **16 seasons (2010/11–2025/26)** of **1. Bundesliga (`bl1`)** and **2. Bundesliga (`bl2`)** using real match, goal, table, and venue data from OpenLigaDB, stored in **PostgreSQL**, modeled with a **leak-free Elo-Poisson** rating engine and a **vectorized 10,000-run Monte Carlo simulator**, and delivered through a **10-page enterprise Streamlit + Plotly dashboard**.

---

## Live Deployment

- **Streamlit Community Cloud:** [https://bundesliga-match-intelligence-dashboard.streamlit.app/](https://bundesliga-match-intelligence-dashboard.streamlit.app/)
- **Cloud Database:** Neon Serverless PostgreSQL (`production` branch)
- **Dashboard Architecture:** Reads exclusively from PostgreSQL via `@st.cache_data` — never calls external APIs at runtime.

---

## Business Questions Answered

1. **Historical Club Strength:** How strong is every Bundesliga club across 16 seasons (Elo & cumulative points)?
2. **Time Machine Standings:** What was the exact league table at any matchday of any season?
3. **Home Advantage & 2020/21:** How much advantage does playing at home provide, and what happened during behind-closed-doors play in 2020/21?
4. **Match Forecasting:** What are the calibrated Home Win / Draw / Away Win and exact scoreline probabilities for any matchup?
5. **Title & Relegation Races:** Given current points and remaining fixtures, what are each club's title, top-4, and relegation probabilities?
6. **Goal & Comeback Patterns:** When are goals scored (15-minute buckets), how common are penalties, and what are the biggest historical comebacks?
7. **Attendance & Performance:** How do stadium crowd sizes relate to home points (and why correlation ≠ causation)?
8. **Data Integrity:** Do rebuilt match standings reconcile with official OpenLigaDB tables, and where do exceptions occur?

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Language & Analytics** | Python 3.11, Pandas, NumPy, SciPy |
| **Ingestion** | `requests` (polite 1s rate limit, retries, JSON caching) |
| **Database** | PostgreSQL 16 (`postgis/postgis:16-3.4` locally / Neon in cloud), SQLAlchemy 2.0, `psycopg2-binary` |
| **Data Quality & Testing** | 14 SQL-backed DQ rules (`dq_results`), 13 Pytest unit & integration tests |
| **Modeling** | Chronological Elo rating model, Poisson scoreline matrix, multi-class Brier score, vectorized NumPy Monte Carlo |
| **Dashboard** | Streamlit (`st.navigation`, `layout="wide"`, `@st.cache_data`), Plotly |

---

## Data Source & Extraction

- **Primary API:** [OpenLigaDB](https://api.openligadb.de/) ([GitHub Samples](https://github.com/OpenLigaDB/OpenLigaDB-Samples))
- **Scope:** `bl1` & `bl2` × seasons `2010`–`2025` (**32** league-seasons, **128** API requests across 4 endpoint groups):
  - `getmatchdata/{league}/{season}` — **9,792** finished matches (`32 × 306`) and **27,983** goal events
  - `getbltable/{league}/{season}` — **576** official team-season table rows
  - `getavailableteams/{league}/{season}` — **55** unique clubs
  - `getgoalgetters/{league}/{season}` — **8,605** seasonal scorer rows
- **Raw Layer:** Cached under `data/raw/` (git-ignored) with full metadata in `data/raw/inventory.csv`.
- **Processed Layer:** Cleaned relational CSVs stored in `data/processed/` (`leagues.csv`, `teams.csv`, `venues.csv`, `matches.csv`, `goals.csv`, `official_tables.csv`, `goalgetters.csv`).

---

## Database Schema & ETL Pipeline

### Normalized PostgreSQL Schema (`sql/01_schema.sql`)
- **Dimensions:** `dim_league` (`2` rows), `dim_team` (`55` rows), `dim_venue` (`274` rows)
- **Facts & Marts:** `fact_match` (`9,792` rows, `CHECK home_team_id <> away_team_id`, fixture `UNIQUE` constraint), `fact_goal` (`27,983` rows), `table_validation` (`576` rows), `elo_rating` (`19,584` rows), `sim_results` (`738` rows)
- **Operational Tables & View:** `etl_run_log`, `dq_results`, and `fact_team_match` (two-rows-per-match view)

### One-Command Idempotent Pipeline (`src/pipeline.py`)
```bash
python -m src.pipeline --mode full          # Full extract (uses cache), transform, upsert, DQ, Elo, Monte Carlo
python -m src.pipeline --mode incremental   # Re-fetches recent seasons and refreshes marts
python -m src.pipeline --mode full --skip-extract  # Rebuilds database from cached raw files only
```
- **Idempotency:** `INSERT ... ON CONFLICT` upserts (`src/load/upsert.py`) plus transactional per-match goal replacement.
- **Data Quality Gate (`src/quality/dq_rules.py`):** **14** automated checks logged to `dq_results` (**12/14** passed, **0** `ERROR`-severity failures). Two transparent `WARN` findings:
  1. `bl2 2010` official table (`18` rows) returns `official_points = 0` from OpenLigaDB (`558/576` other team-seasons match with `points_diff = 0`).
  2. `368 / 9,792` matches (`3.76%`) have missing volunteer-entered goal events in `fact_goal`.

---

## SQL Analytics (`sql/`)

All **18** analytical queries are implemented and validated across:
- `sql/03_analysis_queries.sql` — Standings rebuild, home/draw/away shares, 2020/21 closed-doors comparison, goals/match, 15-min goal buckets, HT trailing comebacks, 2+ goal comebacks, >85' late drama, top 10 scorers, penalty share, stadium attendance correlation, highest-scoring matchday (`bl2 2020 MD 32` with `46` goals).
- `sql/04_validation_queries.sql` — Official vs computed points audit and goal-count reconciliation.
- `sql/05_advanced_analytics.sql` — Gaps-and-islands longest unbeaten streaks (FC Bayern München: **53** matches, `2012-11-03`–`2014-03-29`), 5-match rolling form window functions, BL2→BL1 promotion Elo analysis, top 10 Elo ratings ever (peak **1980.98**), Elo favourite win %, and `EXPLAIN ANALYZE` before/after covering indexes (**18.891 ms** → **17.193 ms**).

---

## Predictive Modeling & Simulation

### Leak-Free Elo-Poisson Model (`src/models/elo.py`, `src/models/predictions.py`)
- **Train Split:** `2010–2018` (`K = 16.0`, `home_bonus = 55.0` fitted strictly on training data)
- **Test Split:** `2019–2025` (**4,284** held-out matches — zero future leakage, verified by pytest)
- **Results:**
  - **Multi-class Brier Score:** **`0.62384`** vs Naive Baseline **`0.65057`** (**`+4.11%` improvement**)
  - **1X2 Accuracy:** **`46.85%`** vs Baseline **`43.37%`**
  - **Elo Favourite Win Rate:** **`48.37%`**

### Vectorized Monte Carlo Simulator (`src/models/simulation.py`)
- Runs **10,000** full-season completions in vectorized NumPy (no Python simulation loop) using Poisson goal distributions derived from pre-match Elo ratings, storing `expected_points`, `p_title`, `p_top4`, and `p_relegation` in `sim_results`.

---

## 10-Page Enterprise Streamlit Dashboard (`dashboard/`)

1. **Executive Overview** — 10 KPI cards, scoring/outcome trends, club dominance, competitiveness, Elo leaders, CSV export.
2. **League Table & Time Machine** — Matchday slider, comparison matchday delta, searchable clubs, 5-match form, GD diverging bars.
3. **Team Intelligence** — 16-year Elo curve, home vs away splits, last 10 matches, GF/GA by season, rolling 5-match points.
4. **Home Advantage Lab** — 2020/21 closed-doors comparison, home vs away gap, attendance vs home points scatter (`r`).
5. **Match Predictor** — 1X2 probabilities, 7×7 scoreline heatmap, historical H2H, explicit model disclaimer.
6. **Title Race Simulator** — Title, Top-4, Relegation, Expected Points, and checkpoint evolution curves.
7. **Goal & Scorer Analytics** — Top 10 scorers, 15-min intervals, penalty share donut, matchday goals, HT comebacks.
8. **Stadium & Attendance** — Coverage transparency, top 10 stadiums, BL1 vs BL2 crowd comparison.
9. **Model Performance** — Reliability calibration curve, Brier vs baseline, Elo favourite win rate, top 10 Elo ever.
10. **Data Health & Pipeline Monitoring** — Live 9-node pipeline flow diagram, 10 pipeline KPIs, DQ breakdown, season completeness, and tabbed `etl_run_log`, `dq_results`, `table_validation`, `inventory.csv`, and warehouse row-count tables.

---

## Local Setup & Execution

```bash
# 1. Clone repository
git clone https://github.com/Number789Alpha/Bundesliga-Match-Intelligence.git
cd Bundesliga-Match-Intelligence

# 2. Start local PostgreSQL 16
docker compose up -d

# 3. Configure environment
cp .env.example .env

# 4. Install Python 3.11 dependencies
pip install -r requirements.txt

# 5. Run full ETL + DQ + Elo + Monte Carlo pipeline
python -m src.pipeline --mode full

# 6. Run test suite (13 tests)
python -m pytest -v

# 7. Launch Streamlit dashboard
streamlit run dashboard/app.py
```

---

## Project Structure & Documentation

```text
├── .streamlit/config.toml        # Dark theme & Streamlit server config
├── dashboard/                    # 10-page Streamlit app, components, assets, DB layer
├── data/processed/               # Cleaned analytical CSVs & model metadata
├── docs/
│   ├── data_dictionary/          # Table & column definitions
│   ├── er_diagram/               # Mermaid ER diagram
│   └── project_report/           # Final analytical & validation report
├── sql/                          # Schema, indexes, 18 analytical & validation queries
├── src/                          # Extract, transform, load, quality, models, pipeline
├── tests/                        # 13 pytest unit & integration tests
├── docker-compose.yml            # Local PostgreSQL 16 + PostGIS container
└── requirements.txt              # Python dependencies
```

- [ER Diagram](docs/er_diagram/er_diagram.md)
- [Data Dictionary](docs/data_dictionary/data_dictionary.md)
- [Final Project Report](docs/project_report/final_report.md)
