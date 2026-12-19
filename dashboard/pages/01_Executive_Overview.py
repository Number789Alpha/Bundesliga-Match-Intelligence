"""Page 1: Executive Overview — Enterprise Full-Width Redesign."""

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
    st.markdown("#### 🎛️ Overview Filters")
    league_opts = {"All Leagues (BL1 & BL2)": "all", "1. Bundesliga (BL1)": "bl1", "2. Bundesliga (BL2)": "bl2"}
    league_label = st.selectbox("League", list(league_opts.keys()), index=1, key="ov_lg")
    league = league_opts[league_label]
    season_opts = ["All Seasons"] + [f"{s}/{str(s+1)[-2:]}" for s in opts["seasons"]]
    season_sel = st.selectbox("Season Focus", season_opts, index=0, key="ov_sy")
    if st.button("Reset Filters", width="stretch", key="ov_reset"):
        st.rerun()

where_lg = "" if league == "all" else "AND m.league_shortcut = :lg"
where_lg_tm = "" if league == "all" else "AND tm.league_shortcut = :lg"
where_sy = ""
where_sy_tm = ""
params: dict = {}
if league != "all":
    params["lg"] = league
if season_sel != "All Seasons":
    sy_val = int(season_sel.split("/")[0])
    params["sy"] = sy_val
    where_sy = "AND m.season_start_year = :sy"
    where_sy_tm = "AND tm.season_start_year = :sy"

last_refresh = str(opts["last_run"]["finished_at"])[:19] + " UTC" if opts["last_run"] else ""
render_header(
    "Bundesliga Match Intelligence",
    "Football Performance & Predictive Analytics — Executive summary across 16 seasons (2010/11–2025/26).",
    league_label=league_label,
    season_label=season_sel,
    last_refresh=last_refresh,
)
render_about_page(
    purpose="Provide management with a single-screen command center of Bundesliga competitiveness, scoring output, home advantage, and club strength.",
    what_it_presents="10 SQL-derived KPIs, 7 full-width/two-column interactive charts, CSV exports, and dynamic executive insights.",
    why_it_matters="Surfaces macro trends in scoring entertainment, club dominance, and fan engagement directly from validated PostgreSQL records.",
    how_to_interpret="Slice by League or Season in the sidebar to update every KPI and visualization; hover charts for exact values.",
)

kpi_df = query_df(
    f"""
    SELECT
        COUNT(*) AS matches,
        COALESCE(SUM(m.home_goals_ft + m.away_goals_ft), 0) AS total_goals,
        COALESCE(AVG(m.home_goals_ft + m.away_goals_ft), 0) AS avg_goals,
        COUNT(DISTINCT m.home_team_id) AS teams,
        100.0 * COALESCE(AVG(CASE WHEN m.home_goals_ft > m.away_goals_ft THEN 1 ELSE 0 END), 0) AS home_pct,
        100.0 * COALESCE(AVG(CASE WHEN m.home_goals_ft = m.away_goals_ft THEN 1 ELSE 0 END), 0) AS draw_pct,
        100.0 * COALESCE(AVG(CASE WHEN m.home_goals_ft < m.away_goals_ft THEN 1 ELSE 0 END), 0) AS away_pct,
        AVG(CASE WHEN m.attendance > 0 THEN m.attendance END) AS avg_att
    FROM fact_match m
    WHERE m.is_finished = TRUE AND m.home_goals_ft IS NOT NULL AND m.away_goals_ft IS NOT NULL
      {where_lg} {where_sy}
    """,
    params,
)
k = kpi_df.iloc[0]

top_scorer_club = query_df(
    f"""
    SELECT t.team_name, SUM(tm.goals_for)::INT AS gf
    FROM fact_team_match tm
    JOIN dim_team t ON t.team_id = tm.team_id
    WHERE 1=1 {where_lg_tm} {where_sy_tm}
    GROUP BY t.team_name
    ORDER BY gf DESC
    LIMIT 1
    """,
    params,
)
top_elo_club = query_df(
    f"""
    WITH ranked_elo AS (
        SELECT t.team_name, e.rating_after,
               ROW_NUMBER() OVER (PARTITION BY e.team_id ORDER BY m.kickoff_utc DESC, m.match_id DESC) AS rn
        FROM elo_rating e
        JOIN fact_match m ON m.match_id = e.match_id
        JOIN dim_team t ON t.team_id = e.team_id
        WHERE 1=1 {where_lg} {where_sy}
    )
    SELECT team_name, rating_after
    FROM ranked_elo
    WHERE rn = 1
    ORDER BY rating_after DESC
    LIMIT 1
    """,
    params,
)

hs_name = str(top_scorer_club.iloc[0]["team_name"]) if not top_scorer_club.empty else "N/A"
hs_goals = int(top_scorer_club.iloc[0]["gf"]) if not top_scorer_club.empty else 0
he_name = str(top_elo_club.iloc[0]["team_name"]) if not top_elo_club.empty else "N/A"
he_val = float(top_elo_club.iloc[0]["rating_after"]) if not top_elo_club.empty else 0.0

# 10 KPI cards in two balanced 5-column rows
r1 = st.columns(5)
with r1[0]:
    render_kpi("Total Matches", f"{int(k['matches']):,}", "Finished fixtures", icon="📋")
with r1[1]:
    render_kpi("Total Goals", f"{int(k['total_goals']):,}", "FT scored", icon="⚽")
with r1[2]:
    render_kpi("Avg Goals / Match", f"{float(k['avg_goals']):.2f}", "Scoring pace", icon="📈")
with r1[3]:
    render_kpi("Total Teams", f"{int(k['teams']):,}", "Unique clubs", icon="🛡️")
with r1[4]:
    att_str = f"{float(k['avg_att']):,.0f}" if k["avg_att"] is not None else "N/A"
    render_kpi("Avg Attendance", att_str, "Positive records", icon="👥")

r2 = st.columns(5)
with r2[0]:
    render_kpi("Home Win Rate", f"{float(k['home_pct']):.1f}%", "Host victory share", icon="🏠")
with r2[1]:
    render_kpi("Draw Rate", f"{float(k['draw_pct']):.1f}%", "Points shared", icon="🤝")
with r2[2]:
    render_kpi("Away Win Rate", f"{float(k['away_pct']):.1f}%", "Visitor victory share", icon="✈️")
with r2[3]:
    render_kpi("Highest Scoring Club", f"{hs_goals:,} GF", hs_name, icon="🔥")
with r2[4]:
    render_kpi("Top Elo Club", f"{he_val:.1f}", he_name, icon="👑")

season_df = query_df(
    f"""
    SELECT
        m.season_start_year,
        COUNT(*) AS matches,
        SUM(m.home_goals_ft + m.away_goals_ft) AS total_goals,
        ROUND(AVG(m.home_goals_ft + m.away_goals_ft)::NUMERIC, 3) AS avg_goals,
        ROUND(100.0 * AVG(CASE WHEN m.home_goals_ft > m.away_goals_ft THEN 1 ELSE 0 END), 2) AS home_pct,
        ROUND(100.0 * AVG(CASE WHEN m.home_goals_ft = m.away_goals_ft THEN 1 ELSE 0 END), 2) AS draw_pct,
        ROUND(100.0 * AVG(CASE WHEN m.home_goals_ft < m.away_goals_ft THEN 1 ELSE 0 END), 2) AS away_pct,
        ROUND(AVG(CASE WHEN m.attendance > 0 THEN m.attendance END)::NUMERIC, 0) AS avg_att
    FROM fact_match m
    WHERE m.is_finished = TRUE AND m.home_goals_ft IS NOT NULL AND m.away_goals_ft IS NOT NULL
      {where_lg}
    GROUP BY m.season_start_year
    ORDER BY m.season_start_year
    """,
    {k_: v_ for k_, v_ in params.items() if k_ == "lg"},
)

comp_df = query_df(
    f"""
    WITH season_pts AS (
        SELECT season_start_year, team_id, SUM(points) AS pts
        FROM fact_team_match tm
        WHERE 1=1 {where_lg_tm}
        GROUP BY season_start_year, team_id
    )
    SELECT
        season_start_year,
        MAX(pts) - MIN(pts) AS pt_spread,
        ROUND(STDDEV(pts)::NUMERIC, 2) AS pt_stddev,
        MAX(pts) AS champion_pts
    FROM season_pts
    GROUP BY season_start_year
    ORDER BY season_start_year
    """,
    {k_: v_ for k_, v_ in params.items() if k_ == "lg"},
)

if not season_df.empty:
    render_section("Season Scoring & Outcome Trends")
    c1, c2 = st.columns(2)
    with c1:
        fig1 = px.line(
            season_df, x="season_start_year", y="total_goals", markers=True,
            labels={"season_start_year": "Season Start Year", "total_goals": "Total Goals"},
        )
        fig1.update_traces(line=dict(color=PALETTE["primary"], width=3), marker=dict(size=7, color=PALETTE["gold"]))
        st.plotly_chart(style_plotly(fig1, title="1. Total Goals Scored Across Seasons"), width="stretch")
        pk = season_df.loc[season_df["total_goals"].idxmax()]
        render_viz_explanation(
            "Aggregate full-time goals scored in every season.",
            "SUM(home_goals_ft + away_goals_ft) from finished fact_match rows.",
            f"Peak scoring: {int(pk['season_start_year'])}/{int(pk['season_start_year'])+1} with {int(pk['total_goals']):,} goals ({float(pk['avg_goals']):.2f}/match).",
            "Measures long-term attacking tempo and broadcast entertainment value.",
            "Benchmark club attacking KPIs against era-specific scoring averages.",
        )

    with c2:
        fig2 = go.Figure()
        fig2.add_bar(name="Home Win %", x=season_df["season_start_year"], y=season_df["home_pct"], marker_color=PALETTE["secondary"])
        fig2.add_bar(name="Draw %", x=season_df["season_start_year"], y=season_df["draw_pct"], marker_color=PALETTE["draw"])
        fig2.add_bar(name="Away Win %", x=season_df["season_start_year"], y=season_df["away_pct"], marker_color=PALETTE["blue"])
        fig2.update_layout(barmode="stack", yaxis=dict(range=[0, 100], title="Outcome Share (%)"), xaxis_title="Season Start Year")
        st.plotly_chart(style_plotly(fig2, title="2. Home vs Draw vs Away Outcome Distribution (%)"), width="stretch")
        lh = season_df.loc[season_df["home_pct"].idxmin()]
        render_viz_explanation(
            "100% stacked outcome breakdown across every season.",
            "Conditional averages comparing home_goals_ft vs away_goals_ft.",
            f"Lowest home win rate: {float(lh['home_pct']):.1f}% in {int(lh['season_start_year'])}/{int(lh['season_start_year'])+1}.",
            "Reveals stability or erosion of traditional home-field advantage.",
            "Re-estimate home-advantage bonuses periodically inside predictive models.",
        )

    render_section("Club Dominance & Scoring Balance")
    c3, c4 = st.columns(2)
    top_df = query_df(
        f"""
        SELECT t.team_name,
               SUM(tm.points)::INT AS points,
               SUM(tm.goals_for)::INT AS gf,
               SUM(tm.goals_against)::INT AS ga
        FROM fact_team_match tm
        JOIN dim_team t ON t.team_id = tm.team_id
        WHERE 1=1 {where_lg_tm} {where_sy_tm}
        GROUP BY t.team_name
        ORDER BY points DESC
        LIMIT 10
        """,
        params,
    )
    with c3:
        fig3 = px.bar(
            top_df.sort_values("points"), x="points", y="team_name", orientation="h",
            labels={"points": "Total Points", "team_name": "Club"},
            color="points", color_continuous_scale=["#1D4ED8", "#D71920"],
        )
        fig3.update_layout(coloraxis_showscale=False)
        st.plotly_chart(style_plotly(fig3, height=410, title="3. Top 10 Clubs by Cumulative Points"), width="stretch")
        if not top_df.empty:
            render_viz_explanation(
                "Top 10 clubs ranked by total points inside the selected scope.",
                "SUM(points) on fact_team_match joined to dim_team.",
                f"{top_df.iloc[0]['team_name']} leads with {int(top_df.iloc[0]['points']):,} points.",
                "Highlights sustained sporting dominance across seasons.",
                "Pair cumulative points with Elo ratings to adjust for seasons played.",
            )

    with c4:
        fig4 = go.Figure()
        s_gf = top_df.sort_values("gf", ascending=False)
        fig4.add_bar(name="Goals Scored", x=s_gf["team_name"], y=s_gf["gf"], marker_color=PALETTE["secondary"])
        fig4.add_bar(name="Goals Conceded", x=s_gf["team_name"], y=s_gf["ga"], marker_color=PALETTE["primary"])
        fig4.update_layout(barmode="group", yaxis_title="Goals", xaxis_tickangle=-25)
        st.plotly_chart(style_plotly(fig4, height=410, title="4. Goals Scored vs Conceded (Top 10 Clubs)"), width="stretch")
        render_viz_explanation(
            "Attacking output versus defensive goals conceded for the top 10 clubs.",
            "SUM(goals_for) and SUM(goals_against) on fact_team_match.",
            "Top-table separation is consistently driven by both high scoring and low goals conceded.",
            "Clarifies whether leading clubs win via attacking volume or defensive control.",
            "Use GF/GA imbalance to set seasonal recruitment priorities.",
        )

    render_section("Attendance, Competitiveness & Current Elo Leaders")
    c5, c6 = st.columns(2)
    with c5:
        att_df = season_df[season_df["avg_att"].notna()].copy()
        if not att_df.empty:
            fig5 = px.area(
                att_df, x="season_start_year", y="avg_att", markers=True,
                labels={"season_start_year": "Season Start Year", "avg_att": "Avg Attendance"},
            )
            fig5.update_traces(line=dict(color=PALETTE["secondary"], width=2.5), fillcolor="rgba(32,180,134,0.16)")
            st.plotly_chart(style_plotly(fig5, title="5. Average Stadium Attendance Trend"), width="stretch")
            render_viz_explanation(
                "Mean reported crowd size across matches with positive recorded attendance.",
                "AVG(attendance) WHERE attendance > 0 grouped by season_start_year.",
                "Captures commercial demand and the 2020/21 disruption transparently.",
                "Links stadium engagement trends to broader league revenue health.",
                "Cross-check missing volunteer entries in Data Pipeline & Monitoring.",
            )
        else:
            st.info("No positive attendance records available for this selection.")

    with c6:
        if not comp_df.empty:
            fig6 = px.line(
                comp_df, x="season_start_year", y="pt_stddev", markers=True,
                labels={"season_start_year": "Season Start Year", "pt_stddev": "Points Std Dev"},
            )
            fig6.update_traces(line=dict(color=PALETTE["gold"], width=3), marker=dict(size=7))
            st.plotly_chart(style_plotly(fig6, title="6. League Competitiveness (Final Points Std Dev)"), width="stretch")
            most_comp = comp_df.loc[comp_df["pt_stddev"].idxmin()]
            render_viz_explanation(
                "Standard deviation of final team points per season (lower = tighter, more competitive league).",
                "STDDEV(season_points) computed from fact_team_match.",
                f"Tightest parity: {int(most_comp['season_start_year'])}/{int(most_comp['season_start_year'])+1} (σ = {float(most_comp['pt_stddev']):.1f} pts).",
                "Tracks whether the gap between superclubs and relegation battlers is widening.",
                "Monitor parity when evaluating broadcast appeal and revenue-sharing debates.",
            )

    elo_leaders = query_df(
        f"""
        WITH ranked AS (
            SELECT t.team_name, e.rating_after, m.season_start_year, m.kickoff_utc::DATE AS as_of,
                   ROW_NUMBER() OVER (PARTITION BY e.team_id ORDER BY m.kickoff_utc DESC, m.match_id DESC) AS rn
            FROM elo_rating e
            JOIN fact_match m ON m.match_id = e.match_id
            JOIN dim_team t ON t.team_id = e.team_id
            WHERE 1=1 {where_lg} {where_sy}
        )
        SELECT team_name, rating_after, season_start_year, as_of
        FROM ranked WHERE rn = 1
        ORDER BY rating_after DESC LIMIT 10
        """,
        params,
    )
    if not elo_leaders.empty:
        fig7 = px.bar(
            elo_leaders.sort_values("rating_after"), x="rating_after", y="team_name", orientation="h",
            labels={"rating_after": "Latest Elo Rating", "team_name": "Club"},
            color="rating_after", color_continuous_scale=["#20B486", "#E5B94F", "#D71920"],
        )
        fig7.update_layout(coloraxis_showscale=False, xaxis=dict(range=[max(1300, float(elo_leaders["rating_after"].min()) - 40), float(elo_leaders["rating_after"].max()) + 30]))
        st.plotly_chart(style_plotly(fig7, height=390, title="7. Top 10 Clubs by Latest Elo Rating"), width="stretch")
        render_viz_explanation(
            "Current/end-of-scope Elo strength ratings for the top 10 clubs.",
            "Latest elo_rating.rating_after per team ordered by kickoff_utc DESC.",
            f"{elo_leaders.iloc[0]['team_name']} tops the strength chart at {float(elo_leaders.iloc[0]['rating_after']):.1f} Elo.",
            "Adjusts raw table standing for opponent quality, venue, and goal margin.",
            "Use Elo rankings alongside league points to spot over- and under-performing squads.",
        )

    render_insights_panel(
        [
            f"<b>Scoring Pace:</b> Across {int(k['matches']):,} matches in the current filter, {int(k['total_goals']):,} goals were scored ({float(k['avg_goals']):.2f} per match).",
            f"<b>Home Edge:</b> Hosts win <b>{float(k['home_pct']):.1f}%</b> vs <b>{float(k['away_pct']):.1f}%</b> for visitors ({float(k['draw_pct']):.1f}% draws).",
            f"<b>Club Benchmark:</b> <b>{hs_name}</b> leads attacking output ({hs_goals:,} GF), while <b>{he_name}</b> holds the peak Elo ({he_val:.1f}).",
        ],
        title="Executive Insights",
    )

    with st.expander("📥 Export Filtered Season Summary"):
        st.dataframe(season_df, width="stretch", hide_index=True)
        render_csv_download(season_df, "Download Season Summary CSV", "bundesliga_season_summary.csv", "dl_ov_season")
