"""Page 4: Home Advantage Lab — Enterprise Full-Width Redesign."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.ui import (
    PALETTE,
    render_about_page,
    render_header,
    render_insights_panel,
    render_kpi,
    render_section,
    render_viz_explanation,
    style_plotly,
)
from dashboard.database import query_df

render_header(
    "Home Advantage Lab",
    "Empirical home-edge analysis across 16 seasons and the 2020/21 behind-closed-doors natural experiment.",
    league_label="BL1 & BL2",
    season_label="2010/11 – 2025/26",
)
render_about_page(
    purpose="Measure how strongly venue affects match outcomes and compare fan-attended seasons against empty stadiums in 2020/21.",
    what_it_presents="Overall home/draw/away shares, home points edge, 16-season trends, era comparison, attendance correlation, and BL1 vs BL2 split.",
    why_it_matters="Home advantage underpins Elo home bonuses, travel planning, and fair match-outcome expectations.",
    how_to_interpret="Distinguish correlation from causation: larger stadiums often belong to wealthier clubs with stronger squads.",
)

df_all = query_df(
    """
    SELECT
        league_shortcut, season_start_year,
        COUNT(*) AS matches,
        ROUND(100.0 * AVG(CASE WHEN home_goals_ft > away_goals_ft THEN 1 ELSE 0 END), 2) AS home_pct,
        ROUND(100.0 * AVG(CASE WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END), 2) AS draw_pct,
        ROUND(100.0 * AVG(CASE WHEN home_goals_ft < away_goals_ft THEN 1 ELSE 0 END), 2) AS away_pct
    FROM fact_match
    WHERE is_finished = TRUE AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
    GROUP BY league_shortcut, season_start_year
    ORDER BY season_start_year, league_shortcut
    """
)
ov = query_df(
    """
    SELECT
        ROUND(100.0 * AVG(CASE WHEN home_goals_ft > away_goals_ft THEN 1 ELSE 0 END), 2) AS h,
        ROUND(100.0 * AVG(CASE WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END), 2) AS d,
        ROUND(100.0 * AVG(CASE WHEN home_goals_ft < away_goals_ft THEN 1 ELSE 0 END), 2) AS a,
        ROUND(AVG(CASE WHEN home_goals_ft > away_goals_ft THEN 3 WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END)
            - AVG(CASE WHEN away_goals_ft > home_goals_ft THEN 3 WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END), 3) AS pts_adv
    FROM fact_match
    WHERE is_finished = TRUE AND home_goals_ft IS NOT NULL AND away_goals_ft IS NOT NULL
    """
).iloc[0]

c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi("Home Win Rate", f"{float(ov['h']):.1f}%", "All BL1 & BL2 matches", icon="🏠")
with c2:
    render_kpi("Draw Rate", f"{float(ov['d']):.1f}%", "Points shared", icon="🤝")
with c3:
    render_kpi("Away Win Rate", f"{float(ov['a']):.1f}%", "Visitor victories", icon="✈️")
with c4:
    render_kpi("Home Points Advantage", f"{float(ov['pts_adv']):+.3f}", "Pts/match over away", icon="⚖️")

bl_trend = df_all.groupby("season_start_year", as_index=False).agg(home_pct=("home_pct", "mean"), away_pct=("away_pct", "mean"))
low_yr = bl_trend.loc[bl_trend["home_pct"].idxmin()]

render_section("Historical Home Advantage & 2020/21 Natural Experiment")
col1, col2 = st.columns(2)
with col1:
    fig1 = px.line(bl_trend, x="season_start_year", y="home_pct", markers=True,
                   labels={"season_start_year": "Season Start Year", "home_pct": "Home Win Rate (%)"})
    fig1.update_traces(line=dict(color=PALETTE["secondary"], width=3), marker=dict(size=8))
    fig1.add_vrect(x0=2019.6, x1=2020.4, fillcolor=PALETTE["primary"], opacity=0.18, line_width=0, annotation_text="2020/21 COVID")
    st.plotly_chart(style_plotly(fig1, title="1. Home Win Rate Across 16 Seasons (2020/21 Highlighted)"), width="stretch")
    render_viz_explanation(
        "Mean seasonal home win % from 2010/11 through 2025/26.",
        "AVG(home_win_pct) grouped by season_start_year.",
        f"Lowest home win rate occurred in {int(low_yr['season_start_year'])}/{int(low_yr['season_start_year'])+1} ({float(low_yr['home_pct']):.1f}%).",
        "Illustrates how home-field advantage shifts over time.",
        "Monitor rolling multi-season home advantage instead of using static constants.",
    )

with col2:
    fig2 = go.Figure()
    fig2.add_bar(name="Home Win %", x=bl_trend["season_start_year"], y=bl_trend["home_pct"], marker_color=PALETTE["secondary"])
    fig2.add_bar(name="Away Win %", x=bl_trend["season_start_year"], y=bl_trend["away_pct"], marker_color=PALETTE["blue"])
    fig2.update_layout(barmode="group", xaxis_title="Season Start Year", yaxis_title="Win Rate (%)")
    st.plotly_chart(style_plotly(fig2, title="2. Home vs Away Win Rate Comparison"), width="stretch")
    render_viz_explanation(
        "Grouped bar comparison of home vs away win percentages by season.",
        "Conditional outcome averages from fact_match.",
        "The historical home-minus-away gap narrows meaningfully during empty-stadium play.",
        "Quantifies hosting advantage across both Bundesliga tiers.",
        "Calibrate match predictions with season-aware home advantage.",
    )

era_df = query_df(
    """
    SELECT
        CASE
            WHEN season_start_year IN (2018, 2019) THEN 'Before (2018–2019)'
            WHEN season_start_year = 2020 THEN 'Closed Doors (2020/21)'
            WHEN season_start_year IN (2021, 2022) THEN 'After (2021–2022)'
        END AS era,
        ROUND(100.0 * AVG(CASE WHEN home_goals_ft > away_goals_ft THEN 1 ELSE 0 END), 2) AS home_pct,
        ROUND(100.0 * AVG(CASE WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END), 2) AS draw_pct,
        ROUND(100.0 * AVG(CASE WHEN home_goals_ft < away_goals_ft THEN 1 ELSE 0 END), 2) AS away_pct
    FROM fact_match
    WHERE is_finished = TRUE AND season_start_year BETWEEN 2018 AND 2022
      AND (season_start_year <> 2020 OR attendance IS NULL OR attendance = 0)
    GROUP BY 1 ORDER BY 1
    """
)
col3, col4 = st.columns(2)
with col3:
    fig3 = go.Figure()
    fig3.add_bar(name="Home Win %", x=era_df["era"], y=era_df["home_pct"], marker_color=PALETTE["secondary"])
    fig3.add_bar(name="Draw %", x=era_df["era"], y=era_df["draw_pct"], marker_color=PALETTE["draw"])
    fig3.add_bar(name="Away Win %", x=era_df["era"], y=era_df["away_pct"], marker_color=PALETTE["blue"])
    fig3.update_layout(barmode="group", yaxis_title="Share (%)")
    st.plotly_chart(style_plotly(fig3, title="3. 2020/21 Behind-Closed-Doors vs Surrounding Eras"), width="stretch")
    render_viz_explanation(
        "Outcome distribution comparing 2020/21 (0/NULL attendance) to the two seasons before and after.",
        "Filtered era grouping on fact_match.",
        "Highlights the sharp shift toward away wins during closed-door matches.",
        "Provides natural-experiment evidence on crowd presence — not standalone proof of sole causation.",
        "Flag pandemic seasons explicitly in long-horizon model training.",
    )

scat_df = query_df(
    """
    SELECT v.stadium, AVG(m.attendance) AS avg_att,
           AVG(CASE WHEN m.home_goals_ft > m.away_goals_ft THEN 3 WHEN m.home_goals_ft = m.away_goals_ft THEN 1 ELSE 0 END) AS avg_home_pts,
           COUNT(*) AS n_matches
    FROM fact_match m JOIN dim_venue v ON v.venue_id = m.venue_id
    WHERE m.is_finished = TRUE AND m.attendance > 0
    GROUP BY v.stadium HAVING COUNT(*) >= 10
    """
)
corr_val = scat_df["avg_att"].corr(scat_df["avg_home_pts"]) if not scat_df.empty else 0.0
with col4:
    fig4 = px.scatter(scat_df, x="avg_att", y="avg_home_pts", size="n_matches", hover_name="stadium",
                      labels={"avg_att": "Avg Attendance", "avg_home_pts": "Avg Home Pts / Match"},
                      color="avg_home_pts", color_continuous_scale="Viridis")
    fig4.update_layout(coloraxis_showscale=False)
    st.plotly_chart(style_plotly(fig4, title=f"4. Attendance vs Home Points (r = {corr_val:.3f})"), width="stretch")
    render_viz_explanation(
        "Venue-level scatter plot of average reported attendance vs home points per match (min 10 matches).",
        "Join of fact_match and dim_venue where attendance > 0.",
        f"Pearson r = {corr_val:.3f}. Wealthier clubs operate larger stadiums, confounding raw crowd size.",
        "Reminding executives that correlation ≠ causation avoids flawed stadium-size assumptions.",
        "Control for Elo rating when isolating pure crowd-noise impact.",
    )

render_insights_panel(
    [
        f"<b>Baseline Edge:</b> Across 16 seasons, home teams earn <b>{float(ov['pts_adv']):+.3f}</b> extra points per match compared to visitors.",
        f"<b>Lowest Home Win Rate:</b> Recorded in <b>{int(low_yr['season_start_year'])}/{int(low_yr['season_start_year'])+1}</b> at <b>{float(low_yr['home_pct']):.1f}%</b>.",
        f"<b>Correlation Caution:</b> Stadium attendance vs home points shows <b>r = {corr_val:.3f}</b>, which reflects squad strength as well as crowd size.",
    ]
)
