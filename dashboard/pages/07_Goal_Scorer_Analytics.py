"""Page 7: Goal & Scorer Analytics — Enterprise Full-Width Redesign."""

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
from dashboard.database import get_filter_options, query_df

opts = get_filter_options()
with st.sidebar:
    st.markdown("---")
    st.markdown("#### ⚽ Goal Filters")
    lg_choice = st.selectbox("League", ["All", "bl1", "bl2"], format_func=lambda x: x.upper(), key="gs_lg")
    sy_choice = st.selectbox("Season", ["All"] + [str(s) for s in opts["seasons"]], key="gs_sy")

w_lg = "" if lg_choice == "All" else "AND m.league_shortcut = :lg"
w_sy = "" if sy_choice == "All" else "AND m.season_start_year = :sy"
params: dict = {}
if lg_choice != "All":
    params["lg"] = lg_choice
if sy_choice != "All":
    params["sy"] = int(sy_choice)

render_header(
    "Goal & Scorer Analytics",
    "Goal timing distributions, top scorers, penalty reliance, matchday spikes, and halftime comebacks.",
    league_label=lg_choice.upper(),
    season_label=sy_choice,
)
render_about_page(
    purpose="Understand when, how, and by whom Bundesliga goals are scored.",
    what_it_presents="Goal KPIs, top 10 scorers, 15-minute timing buckets, goal-type donut, matchday spikes, and HT comeback trends.",
    why_it_matters="Supports attacking recruitment, late-game fitness strategy, and editorial storytelling.",
    how_to_interpret="Goal-level metrics rely on volunteer-entered fact_goal events (3.76% historical mismatch rate documented in Data Pipeline & Monitoring).",
)

kpi = query_df(
    f"""
    SELECT COUNT(*) AS total_goals,
           SUM(CASE WHEN g.is_penalty THEN 1 ELSE 0 END) AS pens,
           SUM(CASE WHEN g.is_own_goal THEN 1 ELSE 0 END) AS own_g
    FROM fact_goal g JOIN fact_match m ON m.match_id = g.match_id
    WHERE 1=1 {w_lg} {w_sy}
    """,
    params,
).iloc[0]
m_cnt = query_df(f"SELECT COUNT(*) AS n FROM fact_match m WHERE m.is_finished = TRUE {w_lg} {w_sy}", params).iloc[0]["n"]
top_sc = query_df(
    f"""
    SELECT g.scorer_name, COUNT(*) AS goals, SUM(CASE WHEN g.is_penalty THEN 1 ELSE 0 END) AS pens
    FROM fact_goal g JOIN fact_match m ON m.match_id = g.match_id
    WHERE g.is_own_goal = FALSE AND g.scorer_name IS NOT NULL AND TRIM(g.scorer_name) <> ''
      {w_lg} {w_sy}
    GROUP BY g.scorer_name ORDER BY goals DESC LIMIT 10
    """,
    params,
)
bucket_df = query_df(
    f"""
    SELECT
        CASE
            WHEN g.minute IS NULL THEN 'Unknown'
            WHEN g.minute <= 15 THEN '01-15'
            WHEN g.minute <= 30 THEN '16-30'
            WHEN g.minute <= 45 THEN '31-45+'
            WHEN g.minute <= 60 THEN '46-60'
            WHEN g.minute <= 75 THEN '61-75'
            WHEN g.minute <= 90 THEN '76-90+'
            ELSE '90+ Extra'
        END AS bucket,
        COUNT(*) AS goals
    FROM fact_goal g JOIN fact_match m ON m.match_id = g.match_id
    WHERE 1=1 {w_lg} {w_sy}
    GROUP BY 1 ORDER BY 1
    """,
    params,
)

tot_g = int(kpi["total_goals"] or 0)
pens = int(kpi["pens"] or 0)
pen_pct = 100.0 * pens / max(tot_g, 1)
best_bucket = bucket_df.loc[bucket_df["goals"].idxmax(), "bucket"] if not bucket_df.empty else "N/A"
top_name = str(top_sc.iloc[0]["scorer_name"]) if not top_sc.empty else "N/A"
top_g = int(top_sc.iloc[0]["goals"]) if not top_sc.empty else 0

c1, c2, c3, c4, c5 = st.columns(5)
with c1:
    render_kpi("Total Goal Events", f"{tot_g:,}", "Recorded in fact_goal", icon="⚽")
with c2:
    render_kpi("Avg Goals / Match", f"{tot_g/max(int(m_cnt),1):.2f}", f"{int(m_cnt):,} matches", icon="📈")
with c3:
    render_kpi("Top Scorer", top_name[:18], f"{top_g} goals", icon="👟")
with c4:
    render_kpi("Penalty Share", f"{pen_pct:.1f}%", f"{pens:,} penalties", icon="🥅")
with c5:
    render_kpi("Peak Scoring Period", str(best_bucket), "15-min interval", icon="⏱️")

render_section("Scorers & Timing Patterns")
col1, col2 = st.columns(2)
with col1:
    if not top_sc.empty:
        fig1 = px.bar(top_sc.sort_values("goals"), x="goals", y="scorer_name", orientation="h",
                      labels={"goals": "Goals", "scorer_name": "Player"},
                      color="goals", color_continuous_scale=["#1D4ED8", "#D71920"])
        fig1.update_layout(coloraxis_showscale=False)
        st.plotly_chart(style_plotly(fig1, title="1. Top 10 Goal Scorers (Excl. Own Goals)"), width="stretch")
        render_viz_explanation(
            "Leading scorers by recorded non-own-goal strikes.",
            "COUNT(*) on fact_goal WHERE is_own_goal = FALSE.",
            f"{top_name} leads with {top_g} recorded goals.",
            "Identifies elite finishers; minor spelling variants exist in volunteer logs.",
            "Separate penalty vs non-penalty tallies when scouting strikers.",
        )

with col2:
    b_plot = bucket_df[bucket_df["bucket"] != "Unknown"]
    fig2 = px.bar(b_plot, x="bucket", y="goals", labels={"bucket": "Match Minute Bucket", "goals": "Goals"},
                  color="goals", color_continuous_scale=["#20B486", "#E5B94F", "#D71920"])
    fig2.update_layout(coloraxis_showscale=False)
    st.plotly_chart(style_plotly(fig2, title="2. Goals by 15-Minute Interval"), width="stretch")
    render_viz_explanation(
        "Goal frequency across 15-minute intervals plus stoppage time.",
        "CASE bucketization on fact_goal.minute.",
        f"Peak scoring occurs in the {best_bucket} interval.",
        "Reflects late-game fatigue, chasing tactics, and stoppage-time volume.",
        "Target conditioning and concentration during high-risk conceding windows.",
    )

col3, col4 = st.columns(2)
with col3:
    non_pen = max(0, tot_g - pens - int(kpi["own_g"] or 0))
    fig3 = go.Figure(go.Pie(labels=["Open Play", "Penalty", "Own Goal"], values=[non_pen, pens, int(kpi["own_g"] or 0)],
                            hole=0.58, marker=dict(colors=[PALETTE["blue"], PALETTE["gold"], PALETTE["primary"]])))
    st.plotly_chart(style_plotly(fig3, title="3. Penalty vs Non-Penalty vs Own Goal Share"), width="stretch")
    render_viz_explanation(
        "Composition of recorded goals by goal type.",
        "Conditional counts on is_penalty and is_own_goal.",
        f"Penalties represent {pen_pct:.1f}% of all recorded goals.",
        "Distinguishes sustainable attacking output from penalty variance.",
        "Use non-penalty goal rates for fair striker comparisons.",
    )

with col4:
    md_df = query_df(
        f"""
        SELECT m.matchday, SUM(m.home_goals_ft + m.away_goals_ft) AS goals
        FROM fact_match m WHERE m.is_finished = TRUE {w_lg} {w_sy}
        GROUP BY m.matchday ORDER BY m.matchday
        """,
        params,
    )
    fig4 = px.bar(md_df, x="matchday", y="goals", labels={"matchday": "Matchday", "goals": "Total Goals"})
    fig4.update_traces(marker_color=PALETTE["secondary"])
    st.plotly_chart(style_plotly(fig4, title="4. Goals by Matchday"), width="stretch")
    render_viz_explanation(
        "Aggregate goals scored across matchdays 1 through 34.",
        "SUM(home_goals_ft + away_goals_ft) grouped by matchday.",
        "Closing rounds typically show elevated scoring as matches open up.",
        "Informs broadcast expectations and end-of-season goal models.",
        "Allow wider variance bands on Matchdays 32–34.",
    )

cb_df = query_df(
    f"""
    SELECT m.season_start_year,
           COUNT(*) FILTER (WHERE m.home_goals_ht <> m.away_goals_ht) AS ht_leads,
           COUNT(*) FILTER (
               WHERE (m.home_goals_ht < m.away_goals_ht AND m.home_goals_ft > m.away_goals_ft)
                  OR (m.away_goals_ht < m.home_goals_ht AND m.away_goals_ft > m.home_goals_ft)
           ) AS ht_comeback_wins
    FROM fact_match m
    WHERE m.is_finished = TRUE AND m.home_goals_ht IS NOT NULL AND m.away_goals_ht IS NOT NULL {w_lg}
    GROUP BY m.season_start_year ORDER BY m.season_start_year
    """,
    {k_: v_ for k_, v_ in params.items() if k_ == "lg"},
)
if not cb_df.empty:
    cb_df["comeback_pct"] = 100.0 * cb_df["ht_comeback_wins"] / cb_df["ht_leads"].replace(0, 1)
    fig5 = px.bar(cb_df, x="season_start_year", y="ht_comeback_wins",
                  labels={"season_start_year": "Season Start Year", "ht_comeback_wins": "HT Comeback Wins"})
    fig5.update_traces(marker_color=PALETTE["purple"])
    st.plotly_chart(style_plotly(fig5, title="5. Halftime Trailing Teams That Won (Comebacks per Season)"), width="stretch")
    render_viz_explanation(
        "Matches per season where the side trailing at halftime reversed the deficit to win.",
        "Comparison of halftime vs full-time scores in fact_match.",
        f"Average HT comeback win rate: {cb_df['comeback_pct'].mean():.1f}%.",
        "Captures tactical flexibility, squad depth, and mental resilience.",
        "Track club comeback frequency when evaluating in-game management.",
    )

render_insights_panel(
    [
        f"<b>Scoring Distribution:</b> Peak activity occurs during <b>{best_bucket}</b>; penalties make up <b>{pen_pct:.1f}%</b> of total goals.",
        f"<b>Top Finisher:</b> <b>{top_name}</b> leads the selected scope with <b>{top_g}</b> recorded non-own-goal strikes.",
    ]
)
render_csv_download(top_sc, "Download Top Scorers CSV", "top_scorers.csv", "dl_sc")
