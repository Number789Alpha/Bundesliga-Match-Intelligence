"""Page 8: Stadium & Attendance Analytics — Enterprise Full-Width Redesign."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.ui import (
    PALETTE,
    render_about_page,
    render_csv_download,
    render_header,
    render_insights_panel,
    render_kpi,
    render_section,
    render_viz_explanation,
    style_plotly,
)
from dashboard.database import query_df

render_header(
    "Stadium & Attendance Analytics",
    "Venue attendance rankings, historical crowd trends, league-tier comparisons, and data-coverage transparency.",
    league_label="BL1 & BL2",
    season_label="2010/11 – 2025/26",
)
render_about_page(
    purpose="Evaluate stadium demand and compare reported crowd sizes against home-field performance.",
    what_it_presents="Average/max attendance KPIs, reporting coverage %, top 10 stadiums, seasonal trends, and BL1 vs BL2 comparison.",
    why_it_matters="Supports venue benchmarking, commercial analysis, and honest interpretation of home advantage.",
    how_to_interpret="Only matches with positive recorded attendance (attendance > 0) are averaged; missing values are volunteer gaps in OpenLigaDB.",
)

ov = query_df(
    """
    SELECT
        COUNT(*) FILTER (WHERE attendance > 0) AS n_recorded,
        COUNT(*) AS n_total,
        AVG(CASE WHEN attendance > 0 THEN attendance END) AS avg_att,
        MAX(attendance) AS max_att
    FROM fact_match WHERE is_finished = TRUE
    """
).iloc[0]

top_v = query_df(
    """
    SELECT v.stadium, v.city, COUNT(*) AS matches,
           ROUND(AVG(m.attendance)::NUMERIC, 0) AS avg_att,
           ROUND(AVG(CASE WHEN m.home_goals_ft > m.away_goals_ft THEN 3 WHEN m.home_goals_ft = m.away_goals_ft THEN 1 ELSE 0 END), 3) AS home_pts
    FROM fact_match m JOIN dim_venue v ON v.venue_id = m.venue_id
    WHERE m.is_finished = TRUE AND m.attendance > 0
    GROUP BY v.stadium, v.city HAVING COUNT(*) >= 5
    ORDER BY avg_att DESC LIMIT 10
    """
)

cov_pct = 100.0 * int(ov["n_recorded"]) / max(int(ov["n_total"]), 1)
c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi("Average Attendance", f"{float(ov['avg_att'] or 0):,.0f}", "Matches > 0 recorded", icon="👥")
with c2:
    render_kpi("Highest Recorded Crowd", f"{int(ov['max_att'] or 0):,}", "Single fixture peak", icon="🏟️")
with c3:
    render_kpi("Data Coverage", f"{cov_pct:.1f}%", f"{int(ov['n_recorded']):,} / {int(ov['n_total']):,} matches", icon="📊")
with c4:
    render_kpi("Top Venue", str(top_v.iloc[0]["stadium"])[:20] if not top_v.empty else "N/A", f"{float(top_v.iloc[0]['avg_att']):,.0f} avg" if not top_v.empty else "", icon="🥇")

render_section("Stadium Rankings & Attendance Trends")
col1, col2 = st.columns(2)
with col1:
    if not top_v.empty:
        fig1 = px.bar(top_v.sort_values("avg_att"), x="avg_att", y="stadium", orientation="h",
                      labels={"avg_att": "Average Attendance", "stadium": "Stadium"},
                      color="avg_att", color_continuous_scale=["#1D4ED8", "#20B486"])
        fig1.update_layout(coloraxis_showscale=False)
        st.plotly_chart(style_plotly(fig1, title="1. Top 10 Stadiums by Average Attendance"), width="stretch")
        render_viz_explanation(
            "Highest-attended venues (minimum 5 recorded matches).",
            "AVG(attendance) joining fact_match and dim_venue WHERE attendance > 0.",
            f"{top_v.iloc[0]['stadium']} leads at {float(top_v.iloc[0]['avg_att']):,.0f} fans/match.",
            "Reflects stadium capacity and regional supporter demand.",
            "Use for commercial benchmarking and hospitality capacity planning.",
        )

with col2:
    trend_df = query_df(
        """
        SELECT UPPER(league_shortcut) AS league, season_start_year, ROUND(AVG(attendance)::NUMERIC, 0) AS avg_att
        FROM fact_match WHERE is_finished = TRUE AND attendance > 0
        GROUP BY league_shortcut, season_start_year ORDER BY season_start_year
        """
    )
    if not trend_df.empty:
        fig2 = px.line(trend_df, x="season_start_year", y="avg_att", color="league", markers=True,
                       labels={"season_start_year": "Season Start Year", "avg_att": "Avg Attendance", "league": "League"})
        st.plotly_chart(style_plotly(fig2, title="2. Attendance Trends by Season & League"), width="stretch")
        render_viz_explanation(
            "Mean reported crowd size per season split by BL1 and BL2.",
            "AVG(attendance) WHERE attendance > 0 grouped by league and season.",
            "Clearly highlights the commercial tier gap between BL1 and BL2.",
            "Tracks crowd recovery and demand stability over time.",
            "Verify missing-attendance coverage before quoting year-over-year changes.",
        )

lg_att = query_df(
    """
    SELECT UPPER(league_shortcut) AS league, ROUND(AVG(attendance)::NUMERIC, 0) AS avg_att, COUNT(*) AS matches
    FROM fact_match WHERE is_finished = TRUE AND attendance > 0
    GROUP BY league_shortcut ORDER BY league
    """
)
if not lg_att.empty:
    fig3 = go.Figure(go.Bar(x=lg_att["league"], y=lg_att["avg_att"], marker_color=[PALETTE["primary"], PALETTE["blue"]],
                            text=[f"{int(v):,}" for v in lg_att["avg_att"]], textposition="outside"))
    fig3.update_layout(yaxis_title="Average Attendance")
    st.plotly_chart(style_plotly(fig3, height=340, title="3. Average Attendance by League Tier"), width="stretch")
    render_viz_explanation(
        "Direct tier-level comparison of average crowd size.",
        "AVG(attendance) WHERE attendance > 0 grouped by league_shortcut.",
        "BL1 consistently outdraws BL2 across reported fixtures.",
        "Illustrates the commercial jump clubs gain upon promotion.",
        "Incorporate matchday revenue uplift into promotion budgeting.",
    )

render_insights_panel(
    [
        f"<b>Reporting Transparency:</b> Attendance is populated for <b>{cov_pct:.1f}%</b> of finished matches ({int(ov['n_recorded']):,} of {int(ov['n_total']):,}). Missing records are preserved as NULL, never fabricated.",
        f"<b>Top Draw:</b> <b>{top_v.iloc[0]['stadium']}</b> averages <b>{float(top_v.iloc[0]['avg_att']):,.0f}</b> spectators." if not top_v.empty else "No venue records available.",
    ]
)
render_csv_download(top_v, "Download Top Stadiums CSV", "top_stadiums_attendance.csv", "dl_st")
