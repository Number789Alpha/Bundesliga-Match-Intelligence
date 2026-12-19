# Bundesliga Match Intelligence — Final Project Report

## 1. Executive Summary
This platform delivers an end-to-end, real-data-driven sports analytics warehouse and interactive 10-page Streamlit application covering **16 seasons (2010/11–2025/26)** of **1. Bundesliga (`bl1`)** and **2. Bundesliga (`bl2`)** sourced directly from the OpenLigaDB API.

## 2. Dataset & Completeness
- **Source:** OpenLigaDB (`https://api.openligadb.de/`)
- **Raw files extracted:** **128 / 128 (`SUCCESS`)** cached under `data/raw/` with full inventory in `data/raw/inventory.csv`.
  - 32 match files (`getmatchdata/{league}/{season}`): **306/306 finished matches** in all 32 league-seasons (**9,792** matches total).
  - 32 official league tables (`getbltable/{league}/{season}`): **576** team-season rows.
  - 32 team rosters (`getavailableteams/{league}/{season}`): `bl2 2012` returned 19 teams (API quirk logged transparently).
  - 32 goalgetter lists (`getgoalgetters/{league}/{season}`): **8,605** entries.
- **Processed CSVs:** `data/processed/` (`leagues.csv`, `teams.csv`, `venues.csv`, `matches.csv`, `goals.csv`, `official_tables.csv`, `goalgetters.csv`).

## 3. Data Quality & Validation Results
- **14 automated rules** logged in `dq_results`.
- **12 / 14 passed**, **0 `ERROR`-severity failures**.
- Two documented `WARN` exceptions:
  1. `official_vs_computed_points_diff_zero` (18 rows): All 18 occur in **`bl2 2010`**, where OpenLigaDB's `getbltable/bl2/2010` returns `official_points = 0` for every team. The other **558 / 576** team-seasons match exactly (`points_diff = 0`).
  2. `goal_rows_match_ft_total` (368 / 9,792 matches, **3.76%**): Volunteer-entered missing goal events in historical OpenLigaDB match logs.

## 4. Key SQL Analytical Highlights
- **Longest unbeaten streaks (Q17, Gaps & Islands):**
  - FC Bayern München: **53 matches** (`2012-11-03` to `2014-03-29`)
  - Bayer 04 Leverkusen: **35 matches** (`2023-08-19` to `2024-08-23`)
  - Borussia Dortmund: **31 matches** (`2011-09-24` to `2012-09-15`)
- **Highest-scoring matchday in dataset (Q14):** `bl2 2020 MD 32` (**46 goals**).
- **Highest Elo ever recorded:** FC Bayern München (**1980.98** on `2026-04-25`).
- **Query optimization (`EXPLAIN ANALYZE` on Rolling 5-Match Form, Q18):**
  - Before covering indexes: **18.891 ms** (`Planning: 0.203 ms`)
  - After covering indexes: **17.193 ms** (`Planning: 0.236 ms`)

## 5. Elo-Poisson Model Backtest (Leak-Free)
- **Train period:** 2010–2018 (grid search strictly on training data)
- **Test period:** 2019–2025 (**4,284** held-out matches)
- **Fitted parameters:** `K = 16.0`, `home_bonus = 55.0`
- **Multi-class Brier score:** **`0.62384`** vs Naive Baseline **`0.65057`** (**`+4.11%` improvement**)
- **Accuracy:** **`46.85%`** vs Baseline **`43.37%`**
- **Elo favourite win rate:** **`48.37%`**

## 6. Testing & Verification
- **Pytest:** **13 / 13 passed** in `1.98s` (including strict future-match non-leakage test and hand-calculated SQL check verifying Bayern 2024/25 = 82 points: 25W × 3 + 7D × 1).
