"""Page 3: Team Intelligence — Enterprise Full-Width Redesign."""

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
teams_df = opts["teams"]
team_names = teams_df["team_name"].tolist()
default_idx = next((i for i, n in enumerate(team_names) if "Bayern" in n), 0)

with st.sidebar:
    st.markdown("---")
    st.markdown("#### 🛡️ Club Selector")
    team_name = st.selectbox("Primary Club", team_names, index=default_idx, key="ti_team")
    team_id = int(teams_df.loc[teams_df["team_name"] == team_name, "team_id"].iloc[0])

render_header(
    f"Team Intelligence — {team_name}",
    "Comprehensive club scouting profile: 16-year Elo trajectory, venue splits, scoring balance, and recent form.",
    league_label="Club Profile",
    season_label="2010/11 – 2025/26",
)
render_about_page(
    purpose="Evaluate a single club's historical strength, consistency, home/away reliance, and current momentum.",
    what_it_presents="Career KPIs, Elo progression curve, season performance, home vs away splits, last 10 results, and rolling 5-match points.",
    why_it_matters="Separates true multi-season club quality from short-term winning or losing streaks.",
    how_to_interpret="Select any club in the sidebar to refresh every metric and chart live from PostgreSQL.",
)

s = query_df(
    """
    SELECT
        COUNT(*) AS matches,
        SUM(CASE WHEN result = 'W' THEN 1 ELSE 0 END) AS wins,
        SUM(CASE WHEN result = 'D' THEN 1 ELSE 0 END) AS draws,
        SUM(CASE WHEN result = 'L' THEN 1 ELSE 0 END) AS losses,
        SUM(goals_for) AS gf,
        SUM(goals_against) AS ga,
        SUM(points) AS pts,
        AVG(CASE WHEN is_home AND attendance > 0 THEN attendance END) AS avg_att
    FROM fact_team_match WHERE team_id = :tid
    """,
    {"tid": team_id},
).iloc[0]

elo_cur = query_df(
    """
    SELECT e.rating_after FROM elo_rating e
    JOIN fact_match m ON m.match_id = e.match_id
    WHERE e.team_id = :tid ORDER BY m.kickoff_utc DESC, m.match_id DESC LIMIT 1
    """,
    {"tid": team_id},
)
cur_elo = float(elo_cur.iloc[0]["rating_after"]) if not elo_cur.empty else 1500.0
win_pct = 100.0 * int(s["wins"]) / max(int(s["matches"]), 1)

c1, c2, c3, c4, c5 = st.columns(5)
with c1:
    render_kpi("Total Matches", f"{int(s['matches']):,}", f"{int(s['wins'])}W • {int(s['draws'])}D • {int(s['losses'])}L", icon="📋")
with c2:
    render_kpi("Win Percentage", f"{win_pct:.1f}%", f"{int(s['pts']):,} total pts", icon="🏅")
with c3:
    render_kpi("Goals For / Against", f"{int(s['gf']):,} / {int(s['ga']):,}", f"GD {int(s['gf']-s['ga']):+d}", icon="⚽")
with c4:
    render_kpi("Current Elo Rating", f"{cur_elo:.1f}", "Baseline 1500", icon="👑")
with c5:
    att_txt = f"{float(s['avg_att']):,.0f}" if s["avg_att"] is not None else "N/A"
    render_kpi("Avg Home Attendance", att_txt, "Positive records", icon="👥")

elo_df = query_df(
    """
    SELECT m.kickoff_utc, m.season_start_year, m.league_shortcut, e.rating_after
    FROM elo_rating e JOIN fact_match m ON m.match_id = e.match_id
    WHERE e.team_id = :tid ORDER BY m.kickoff_utc, m.match_id
    """,
    {"tid": team_id},
)
if not elo_df.empty:
    render_section("Strength Trajectory (Elo)")
    fig1 = px.line(elo_df, x="kickoff_utc", y="rating_after", labels={"kickoff_utc": "Date", "rating_after": "Elo Rating"})
    fig1.update_traces(line=dict(color=PALETTE["primary"], width=2.6))
    fig1.add_hline(y=1500, line_dash="dash", line_color="#64748B", annotation_text="Baseline 1500")
    st.plotly_chart(style_plotly(fig1, title=f"1. {team_name} — 16-Year Elo Rating Progression"), width="stretch")
    render_viz_explanation(
        f"Chronological Elo strength rating for {team_name} after every finished league match.",
        "elo_rating.rating_after joined to fact_match ordered by kickoff_utc.",
        f"Peak: {elo_df['rating_after'].max():.1f} | Low: {elo_df['rating_after'].min():.1f} | Current: {cur_elo:.1f}.",
        "Captures opponent-adjusted club quality across promotions, relegations, and managerial cycles.",
        "Use multi-season Elo slope to distinguish structural growth from lucky table finishes.",
    )

render_section("Venue Splits & Recent Form")
col1, col2 = st.columns(2)
split_df = query_df(
    """
    SELECT
        CASE WHEN is_home THEN 'Home' ELSE 'Away' END AS venue,
        ROUND(AVG(points)::NUMERIC, 3) AS ppg,
        ROUND(AVG(goals_for)::NUMERIC, 2) AS avg_gf,
        ROUND(AVG(goals_against)::NUMERIC, 2) AS avg_ga
    FROM fact_team_match WHERE team_id = :tid GROUP BY is_home
    """,
    {"tid": team_id},
)
with col1:
    fig2 = go.Figure()
    fig2.add_bar(name="Avg GF", x=split_df["venue"], y=split_df["avg_gf"], marker_color=PALETTE["secondary"])
    fig2.add_bar(name="Avg GA", x=split_df["venue"], y=split_df["avg_ga"], marker_color=PALETTE["primary"])
    fig2.add_bar(name="Points / Game", x=split_df["venue"], y=split_df["ppg"], marker_color=PALETTE["gold"])
    fig2.update_layout(barmode="group")
    st.plotly_chart(style_plotly(fig2, title="2. Home vs Away Performance Split"), width="stretch")
    render_viz_explanation(
        "Average goals scored, conceded, and points per game at home versus away.",
        "GROUP BY is_home on fact_team_match.",
        "Quantifies the club's true home-fortress dependence.",
        "Clubs with sharp away drop-offs face higher risk in title or survival sprints.",
        "Target away-game compactness and transition efficiency in training.",
    )

last10 = query_df(
    """
    SELECT m.kickoff_utc::DATE AS match_date,
           CASE WHEN tm.is_home THEN 'vs ' || opp.team_name ELSE '@ ' || opp.team_name END AS fixture,
           tm.goals_for || '-' || tm.goals_against AS score,
           tm.result, tm.points
    FROM fact_team_match tm
    JOIN fact_match m ON m.match_id = tm.match_id
    JOIN dim_team opp ON opp.team_id = tm.opponent_id
    WHERE tm.team_id = :tid ORDER BY m.kickoff_utc DESC, m.match_id DESC LIMIT 10
    """,
    {"tid": team_id},
).iloc[::-1]
with col2:
    cmap = {"W": PALETTE["secondary"], "D": PALETTE["draw"], "L": PALETTE["primary"]}
    fig3 = go.Figure(
        go.Bar(
            x=last10["match_date"].astype(str), y=last10["points"],
            marker_color=[cmap[r] for r in last10["result"]],
            text=last10["result"] + " (" + last10["score"] + ")", textposition="outside",
            hovertext=last10["fixture"],
        )
    )
    fig3.update_layout(yaxis=dict(title="Points", range=[0, 3.6]), xaxis_title="Match Date")
    st.plotly_chart(style_plotly(fig3, title="3. Last 10 Match Results"), width="stretch")
    render_viz_explanation(
        "Points returned in the club's 10 most recent finished matches.",
        "Top 10 rows from fact_team_match ordered by kickoff_utc DESC.",
        f"{int((last10['result']=='W').sum())}W / {int((last10['result']=='D').sum())}D / {int((last10['result']=='L').sum())}L ({int(last10['points'].sum())}/30 pts).",
        "Offers immediate pre-match form context.",
        "Combine with opponent Elo to distinguish tough fixtures from true slumps.",
    )

render_section("Seasonal Output & Rolling Momentum")
col3, col4 = st.columns(2)
g_df = query_df(
    """
    SELECT season_start_year, SUM(goals_for) AS gf, SUM(goals_against) AS ga, SUM(points) AS pts
    FROM fact_team_match WHERE team_id = :tid GROUP BY season_start_year ORDER BY season_start_year
    """,
    {"tid": team_id},
)
with col3:
    fig4 = go.Figure()
    fig4.add_bar(name="Goals Scored", x=g_df["season_start_year"], y=g_df["gf"], marker_color=PALETTE["secondary"])
    fig4.add_bar(name="Goals Conceded", x=g_df["season_start_year"], y=g_df["ga"], marker_color=PALETTE["primary"])
    fig4.update_layout(barmode="group", xaxis_title="Season Start Year", yaxis_title="Goals")
    st.plotly_chart(style_plotly(fig4, title="4. Goals Scored vs Conceded by Season"), width="stretch")
    render_viz_explanation(
        "Season-by-season attacking vs defensive output.",
        "SUM(goals_for) and SUM(goals_against) grouped by season_start_year.",
        f"Best attack: {int(g_df['gf'].max())} GF; tightest defense: {int(g_df['ga'].min())} GA.",
        "Diagnoses whether seasonal swings stem from offense or defense.",
        "Allocate scouting focus toward the weaker side of the ledger.",
    )

roll_df = query_df(
    """
    SELECT kickoff_utc,
           SUM(points) OVER (PARTITION BY team_id ORDER BY kickoff_utc, match_id ROWS BETWEEN 4 PRECEDING AND CURRENT ROW) AS rolling_5_pts
    FROM fact_team_match WHERE team_id = :tid ORDER BY kickoff_utc, match_id
    """,
    {"tid": team_id},
)
with col4:
    fig5 = px.line(roll_df.tail(120), x="kickoff_utc", y="rolling_5_pts", labels={"kickoff_utc": "Date", "rolling_5_pts": "Points (Last 5)"})
    fig5.update_traces(line=dict(color=PALETTE["gold"], width=2.2))
    fig5.update_layout(yaxis=dict(range=[0, 15.5]))
    st.plotly_chart(style_plotly(fig5, title="5. Rolling 5-Match Form Points (Recent 120)"), width="stretch")
    render_viz_explanation(
        "Moving sum of points over the previous 5 matches (0–15 scale).",
        "Window frame ROWS BETWEEN 4 PRECEDING AND CURRENT ROW.",
        f"Latest 5-match haul: {int(roll_df.iloc[-1]['rolling_5_pts'])} / 15 pts.",
        "Filters out single-match variance to surface true form waves.",
        "Treat sustained dips below 5 pts/5 matches as early warning signals.",
    )

render_insights_panel(
    [
        f"<b>Historical Efficiency:</b> {team_name} averages <b>{float(s['pts'])/max(int(s['matches']),1):.2f} points/game</b> with a <b>{win_pct:.1f}%</b> win rate.",
        f"<b>Current Strength:</b> Latest Elo stands at <b>{cur_elo:.1f}</b> (baseline 1500), with recent 5-match form of <b>{int(roll_df.iloc[-1]['rolling_5_pts'])}/15</b> points.",
    ]
)
render_csv_download(g_df, f"Download {team_name} Season Log CSV", f"team_{team_id}_seasons.csv", "dl_ti")
