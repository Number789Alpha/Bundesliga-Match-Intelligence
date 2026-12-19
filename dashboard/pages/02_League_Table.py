"""Page 2: League Table & Time Machine — Enterprise Full-Width Redesign."""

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
    st.markdown("#### 🏆 Time Machine Filters")
    league = st.selectbox("League", ["bl1", "bl2"], format_func=lambda x: "1. Bundesliga (BL1)" if x == "bl1" else "2. Bundesliga (BL2)", key="lt_lg")
    season = st.selectbox("Season", opts["seasons"], format_func=lambda y: f"{y}/{str(y+1)[-2:]}", key="lt_sy")
    max_md_df = query_df(
        "SELECT COALESCE(MAX(matchday), 34)::INT AS max_md FROM fact_match WHERE league_shortcut = :lg AND season_start_year = :sy AND is_finished = TRUE",
        {"lg": league, "sy": int(season)},
    )
    max_md = int(max_md_df.iloc[0]["max_md"]) if not max_md_df.empty else 34
    matchday = st.slider("As of Matchday", min_value=1, max_value=max(1, max_md), value=max(1, max_md), key="lt_md")
    compare_md = st.slider("Compare Against Matchday", min_value=1, max_value=max(1, max_md), value=max(1, min(17, max_md)), key="lt_cmp_md")
    search_team = st.text_input("Search Club", "", placeholder="e.g. Bayern, Dortmund...", key="lt_search")

render_header(
    "League Table & Time Machine",
    "Historical standings replay as of any matchday with form, goal difference, and side-by-side matchday comparison.",
    league_label=league.upper(),
    season_label=f"{season}/{str(season+1)[-2:]} • MD {matchday}",
)
render_about_page(
    purpose="Replay exact Bundesliga standings as of any matchday and compare table movement against an earlier checkpoint.",
    what_it_presents="Searchable standings table with 5-match form, position delta vs comparison matchday, points/GD bars, and cumulative race curve.",
    why_it_matters="Shows how title battles, European qualification, and relegation races evolved across the season.",
    how_to_interpret="Slide 'As of Matchday' to travel in time; positive deltas (+N) indicate clubs that climbed since the comparison round.",
)

tbl_df = query_df(
    """
    WITH agg AS (
        SELECT
            t.team_id, t.team_name,
            COUNT(*) AS played,
            SUM(CASE WHEN tm.result = 'W' THEN 1 ELSE 0 END) AS wins,
            SUM(CASE WHEN tm.result = 'D' THEN 1 ELSE 0 END) AS draws,
            SUM(CASE WHEN tm.result = 'L' THEN 1 ELSE 0 END) AS losses,
            SUM(tm.goals_for) AS gf,
            SUM(tm.goals_against) AS ga,
            SUM(tm.goals_for - tm.goals_against) AS gd,
            SUM(tm.points) AS pts
        FROM fact_team_match tm
        JOIN dim_team t ON t.team_id = tm.team_id
        WHERE tm.league_shortcut = :lg AND tm.season_start_year = :sy AND tm.matchday <= :md
        GROUP BY t.team_id, t.team_name
    ),
    form AS (
        SELECT team_id,
               STRING_AGG(result, '' ORDER BY kickoff_utc DESC, match_id DESC) AS last_5
        FROM (
            SELECT team_id, result, kickoff_utc, match_id,
                   ROW_NUMBER() OVER (PARTITION BY team_id ORDER BY kickoff_utc DESC, match_id DESC) AS rn
            FROM fact_team_match
            WHERE league_shortcut = :lg AND season_start_year = :sy AND matchday <= :md
        ) x
        WHERE rn <= 5
        GROUP BY team_id
    )
    SELECT
        ROW_NUMBER() OVER (ORDER BY a.pts DESC, a.gd DESC, a.gf DESC, a.team_name ASC)::INT AS pos,
        a.team_id, a.team_name, a.played, a.wins, a.draws, a.losses, a.gf, a.ga, a.gd, a.pts,
        COALESCE(f.last_5, '') AS form_l5
    FROM agg a
    LEFT JOIN form f ON f.team_id = a.team_id
    ORDER BY pos
    """,
    {"lg": league, "sy": int(season), "md": int(matchday)},
)

prev_df = query_df(
    """
    WITH agg AS (
        SELECT team_id,
               SUM(points) AS pts,
               SUM(goals_for - goals_against) AS gd,
               SUM(goals_for) AS gf
        FROM fact_team_match
        WHERE league_shortcut = :lg AND season_start_year = :sy AND matchday <= :cmd
        GROUP BY team_id
    )
    SELECT ROW_NUMBER() OVER (ORDER BY pts DESC, gd DESC, gf DESC)::INT AS prev_pos, team_id, pts AS prev_pts
    FROM agg
    """,
    {"lg": league, "sy": int(season), "cmd": int(compare_md)},
)

if not tbl_df.empty:
    merged = tbl_df.merge(prev_df, on="team_id", how="left")
    merged["move_vs_cmp"] = (merged["prev_pos"] - merged["pos"]).fillna(0).astype(int)
    display_df = merged[["pos", "team_name", "played", "wins", "draws", "losses", "gf", "ga", "gd", "pts", "move_vs_cmp", "form_l5"]].copy()
    display_df.columns = ["Pos", "Club", "P", "W", "D", "L", "GF", "GA", "GD", "Pts", f"Δ vs MD{compare_md}", "Last 5"]

    if search_team.strip():
        display_df = display_df[display_df["Club"].str.contains(search_team.strip(), case=False, na=False)]

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi("Leader", tbl_df.iloc[0]["team_name"], f"{int(tbl_df.iloc[0]['pts'])} pts (GD {int(tbl_df.iloc[0]['gd']):+d})", icon="🥇")
    with k2:
        gap = int(tbl_df.iloc[0]["pts"]) - int(tbl_df.iloc[1]["pts"]) if len(tbl_df) > 1 else 0
        render_kpi("Title Gap (1st vs 2nd)", f"{gap} pts", f"Through MD {matchday}", icon="📏")
    with k3:
        best_gd = tbl_df.loc[tbl_df["gd"].idxmax()]
        render_kpi("Best Goal Difference", f"{int(best_gd['gd']):+d}", str(best_gd["team_name"]), icon="⚡")
    with k4:
        bottom = tbl_df.iloc[-1]
        render_kpi("18th Place", bottom["team_name"], f"{int(bottom['pts'])} pts", icon="⚠️")

    render_section(f"Standings Through Matchday {matchday}")

    def _color_gd(val):
        if isinstance(val, (int, float)):
            if val > 0:
                return "color: #20B486; font-weight: 600;"
            if val < 0:
                return "color: #F87171; font-weight: 600;"
        return ""

    styled = display_df.style.map(_color_gd, subset=["GD", f"Δ vs MD{compare_md}"])
    st.dataframe(styled, width="stretch", hide_index=True, height=540)
    render_csv_download(display_df, "Export Standings CSV", f"{league}_{season}_md{matchday}_table.csv", "dl_lt")

    c1, c2 = st.columns(2)
    with c1:
        fig1 = px.bar(
            tbl_df.sort_values("pts"), x="pts", y="team_name", orientation="h",
            labels={"pts": "Points", "team_name": "Club"},
            color="pts", color_continuous_scale=["#334155", "#20B486"],
        )
        fig1.update_layout(coloraxis_showscale=False)
        st.plotly_chart(style_plotly(fig1, height=450, title=f"1. Points Ranking (Through MD {matchday})"), width="stretch")
        render_viz_explanation(
            "Horizontal ranking of all clubs by points accumulated through the selected matchday.",
            "SUM(points) on fact_team_match filtered to matchday <= selected.",
            f"{tbl_df.iloc[0]['team_name']} leads ({int(tbl_df.iloc[0]['pts'])} pts); {tbl_df.iloc[-1]['team_name']} trails ({int(tbl_df.iloc[-1]['pts'])} pts).",
            "Visualizes spacing between title contenders, European spots, and relegation zone.",
            "Evaluate realistic seasonal point targets based on remaining fixtures.",
        )

    with c2:
        s_gd = tbl_df.sort_values("gd")
        colors = [PALETTE["secondary"] if g >= 0 else PALETTE["primary"] for g in s_gd["gd"]]
        fig2 = go.Figure(go.Bar(x=s_gd["gd"], y=s_gd["team_name"], orientation="h", marker_color=colors))
        fig2.update_layout(xaxis_title="Goal Difference", yaxis_title="")
        st.plotly_chart(style_plotly(fig2, height=450, title=f"2. Goal Difference Diverging Bar (MD {matchday})"), width="stretch")
        render_viz_explanation(
            "Positive (pitch green) vs negative (crimson) goal difference across all 18 clubs.",
            "SUM(goals_for - goals_against) through selected matchday.",
            f"Range spans from {int(tbl_df['gd'].min()):+d} to {int(tbl_df['gd'].max()):+d}.",
            "Goal difference often reveals true club strength earlier than raw points.",
            "Flag clubs whose table rank exceeds their GD rank as regression risks.",
        )

    prog_df = query_df(
        """
        WITH cum AS (
            SELECT t.team_name, tm.matchday,
                   SUM(tm.points) OVER (PARTITION BY t.team_name ORDER BY tm.matchday, tm.kickoff_utc) AS cum_pts
            FROM fact_team_match tm
            JOIN dim_team t ON t.team_id = tm.team_id
            WHERE tm.league_shortcut = :lg AND tm.season_start_year = :sy AND tm.matchday <= :md
        )
        SELECT team_name, matchday, MAX(cum_pts) AS cum_pts
        FROM cum GROUP BY team_name, matchday ORDER BY matchday
        """,
        {"lg": league, "sy": int(season), "md": int(matchday)},
    )
    top6 = tbl_df.head(6)["team_name"].tolist()
    c3, c4 = st.columns(2)
    with c3:
        fig3 = px.line(prog_df[prog_df["team_name"].isin(top6)], x="matchday", y="cum_pts", color="team_name",
                       labels={"matchday": "Matchday", "cum_pts": "Cumulative Points", "team_name": "Club"})
        st.plotly_chart(style_plotly(fig3, height=420, title="3. Cumulative Points Progression (Top 6)"), width="stretch")
        render_viz_explanation(
            "Week-by-week cumulative points for the top 6 clubs.",
            "Running SUM(points) window partitioned by team_name.",
            "Diverging slopes highlight winning runs and mid-season slumps.",
            "Shows momentum heading into the next matchday.",
            "Pair with Title Race Simulator odds to measure remaining volatility.",
        )

    with c4:
        s_wdl = tbl_df.sort_values("pos", ascending=False)
        fig4 = go.Figure()
        fig4.add_bar(name="Wins", y=s_wdl["team_name"], x=s_wdl["wins"], orientation="h", marker_color=PALETTE["secondary"])
        fig4.add_bar(name="Draws", y=s_wdl["team_name"], x=s_wdl["draws"], orientation="h", marker_color=PALETTE["draw"])
        fig4.add_bar(name="Losses", y=s_wdl["team_name"], x=s_wdl["losses"], orientation="h", marker_color=PALETTE["primary"])
        fig4.update_layout(barmode="stack", xaxis_title="Matches")
        st.plotly_chart(style_plotly(fig4, height=420, title="4. Win / Draw / Loss Distribution"), width="stretch")
        render_viz_explanation(
            "Stacked breakdown of wins, draws, and losses for each club.",
            "Conditional result counts on fact_team_match.",
            "Win-heavy teams outperform draw-heavy clubs with identical loss counts.",
            "Under 3 points for a win, converting draws yields outsized table gains.",
            "Focus tactical adjustments on breaking deadlocks for high-draw clubs.",
        )

    biggest_climb = merged.loc[merged["move_vs_cmp"].idxmax()]
    render_insights_panel(
        [
            f"<b>Standings Leader:</b> {tbl_df.iloc[0]['team_name']} tops {league.upper()} {season}/{str(season+1)[-2:]} at MD {matchday} with {int(tbl_df.iloc[0]['pts'])} points.",
            f"<b>Biggest Climber vs MD {compare_md}:</b> {biggest_climb['team_name']} moved {int(biggest_climb['move_vs_cmp']):+d} places.",
        ]
    )
