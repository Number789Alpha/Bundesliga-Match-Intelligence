"""Enterprise 10-page entry point for the Bundesliga Match Intelligence Platform.

Uses native grouped `st.navigation` with Material icons, visible multipage sidebar,
full-width dark-navy layout, and live PostgreSQL connectivity status.
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import streamlit as st

st.set_page_config(
    page_title="Bundesliga Match Intelligence",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded",
)

from dashboard.components.ui import inject_css, render_sidebar_brand
from dashboard.database import check_db_health, get_filter_options

inject_css()

db_ok, db_msg = check_db_health()
last_refresh = ""
season_range = "2010/11 – 2025/26"
if db_ok:
    try:
        opts = get_filter_options()
        if opts.get("last_run") and opts["last_run"].get("finished_at"):
            last_refresh = str(opts["last_run"]["finished_at"])[:19] + " UTC"
        if opts.get("seasons"):
            mn = min(opts["seasons"])
            mx = max(opts["seasons"])
            season_range = f"{mn}/{str(mn+1)[-2:]} – {mx}/{str(mx+1)[-2:]}"
    except Exception:
        db_ok = False

nav_groups = {
    "OVERVIEW": [
        st.Page(
            "pages/01_Executive_Overview.py",
            title="Executive Overview",
            icon=":material/dashboard:",
            default=True,
        ),
    ],
    "PERFORMANCE ANALYTICS": [
        st.Page(
            "pages/02_League_Table.py",
            title="League Table & Time Machine",
            icon=":material/leaderboard:",
        ),
        st.Page(
            "pages/03_Team_Intelligence.py",
            title="Team Intelligence",
            icon=":material/shield:",
        ),
        st.Page(
            "pages/04_Home_Advantage_Lab.py",
            title="Home Advantage Lab",
            icon=":material/stadium:",
        ),
        st.Page(
            "pages/07_Goal_Scorer_Analytics.py",
            title="Goal & Scorer Analytics",
            icon=":material/sports_soccer:",
        ),
        st.Page(
            "pages/08_Stadium_Attendance.py",
            title="Stadium & Attendance",
            icon=":material/groups:",
        ),
    ],
    "PREDICTIVE INTELLIGENCE": [
        st.Page(
            "pages/05_Match_Predictor.py",
            title="Match Predictor",
            icon=":material/target:",
        ),
        st.Page(
            "pages/06_Title_Race_Simulator.py",
            title="Title Race Simulator",
            icon=":material/casino:",
        ),
        st.Page(
            "pages/09_Model_Performance.py",
            title="Model Performance",
            icon=":material/analytics:",
        ),
    ],
    "DATA ENGINEERING": [
        st.Page(
            "pages/10_Data_Health.py",
            title="Data Health & Pipeline",
            icon=":material/monitoring:",
        ),
    ],
}

pg = st.navigation(nav_groups, position="sidebar", expanded=True)

render_sidebar_brand(
    db_ok=db_ok,
    last_refresh=last_refresh,
    league_summary="BL1 & BL2",
    season_summary=season_range,
)

if not db_ok:
    st.error(f"Could not connect to PostgreSQL: {db_msg}")
    st.info(
        "Ensure PostgreSQL is running (`docker compose up -d`) and `.env` / Streamlit secrets contain a valid `DATABASE_URL`."
    )
    st.stop()

pg.run()
