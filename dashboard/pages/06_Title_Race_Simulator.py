"""Page 6: Title Race & Relegation Simulator — Enterprise Full-Width Redesign."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from dashboard.components.ui import (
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

avail = query_df(
    "SELECT DISTINCT league_shortcut, season_start_year FROM sim_results ORDER BY season_start_year DESC, league_shortcut"
)
if avail.empty:
    st.warning("No Monte Carlo simulation results found in `sim_results`. Run `python -m src.pipeline` first.")
    st.stop()

with st.sidebar:
    st.markdown("---")
    st.markdown("#### 🎲 Simulator Filters")
    lg = st.selectbox("League", avail["league_shortcut"].unique().tolist(), format_func=lambda x: x.upper(), key="sim_lg")
    sy_opts = avail[avail["league_shortcut"] == lg]["season_start_year"].astype(int).unique().tolist()
    sy = st.selectbox("Season", sy_opts, format_func=lambda y: f"{y}/{str(y+1)[-2:]}", key="sim_sy")
    md_df = query_df(
        "SELECT DISTINCT as_of_matchday FROM sim_results WHERE league_shortcut=:lg AND season_start_year=:sy ORDER BY as_of_matchday",
        {"lg": lg, "sy": int(sy)},
    )
    mds = md_df["as_of_matchday"].astype(int).tolist()
    md = st.select_slider("As of Matchday", options=mds, value=mds[-1], key="sim_md")

df_sim = query_df(
    """
    SELECT t.team_name, s.expected_points,
           s.p_title * 100.0 AS p_title_pct,
           s.p_top4 * 100.0 AS p_top4_pct,
           s.p_relegation * 100.0 AS p_rel_pct,
           s.n_sims, s.run_at
    FROM sim_results s JOIN dim_team t ON t.team_id = s.team_id
    WHERE s.league_shortcut = :lg AND s.season_start_year = :sy AND s.as_of_matchday = :md
    ORDER BY s.expected_points DESC
    """,
    {"lg": lg, "sy": int(sy), "md": int(md)},
)

n_sims = int(df_sim.iloc[0]["n_sims"]) if not df_sim.empty else 10000
run_at_txt = str(df_sim.iloc[0]["run_at"])[:19] + " UTC" if not df_sim.empty else ""

render_header(
    "Title Race & Relegation Simulator",
    f"Vectorized NumPy Monte Carlo simulation ({n_sims:,} runs) projecting final standings from remaining fixtures.",
    league_label=lg.upper(),
    season_label=f"{sy}/{str(sy+1)[-2:]} • As of MD {md}",
    last_refresh=run_at_txt,
)
render_about_page(
    purpose="Quantify each club's title, top-4, and relegation probabilities using 10,000 simulated completions of the season.",
    what_it_presents="Expected final points, championship odds, top-4 odds, relegation risk, and probability trajectory across checkpoints.",
    why_it_matters="Transforms remaining fixture strength and current point gaps into coherent, honest probabilities.",
    how_to_interpret="Each probability equals the exact percentage of 10,000 simulated seasons producing that outcome.",
)

top_title = df_sim.loc[df_sim["p_title_pct"].idxmax()]
top_t4 = df_sim.loc[df_sim["p_top4_pct"].idxmax()]
top_rel = df_sim.loc[df_sim["p_rel_pct"].idxmax()]

c1, c2, c3, c4, c5 = st.columns(5)
with c1:
    render_kpi("Title Favourite", f"{float(top_title['p_title_pct']):.1f}%", str(top_title["team_name"]), icon="🏆")
with c2:
    render_kpi("Highest Top-4 Prob", f"{float(top_t4['p_top4_pct']):.1f}%", str(top_t4["team_name"]), icon="⭐")
with c3:
    render_kpi("Highest Relegation", f"{float(top_rel['p_rel_pct']):.1f}%", str(top_rel["team_name"]), icon="⚠️")
with c4:
    render_kpi("Top Expected Pts", f"{float(df_sim['expected_points'].max()):.1f}", "Mean of simulations", icon="📈")
with c5:
    render_kpi("Simulations Run", f"{n_sims:,}", "Vectorized NumPy", icon="🎲")

render_section("Probability Distributions")
col1, col2 = st.columns(2)
with col1:
    t_sub = df_sim[df_sim["p_title_pct"] > 0.1].sort_values("p_title_pct")
    if not t_sub.empty:
        fig1 = px.bar(t_sub, x="p_title_pct", y="team_name", orientation="h",
                      labels={"p_title_pct": "Title Probability (%)", "team_name": "Club"},
                      color="p_title_pct", color_continuous_scale=["#E5B94F", "#D71920"])
        fig1.update_layout(coloraxis_showscale=False)
        st.plotly_chart(style_plotly(fig1, title="1. Title Probability by Club (%)"), width="stretch")
        render_viz_explanation(
            "Share of 10,000 simulated seasons in which each club finishes 1st.",
            "p_title × 100 from sim_results.",
            f"{top_title['team_name']} leads the championship race at {float(top_title['p_title_pct']):.1f}%.",
            "Shows how decisive or open the title race truly is.",
            "Focus strategic and editorial attention on contenders holding meaningful title equity.",
        )

with col2:
    t4_sub = df_sim[df_sim["p_top4_pct"] > 0.5].sort_values("p_top4_pct")
    fig2 = px.bar(t4_sub, x="p_top4_pct", y="team_name", orientation="h",
                  labels={"p_top4_pct": "Top-4 Probability (%)", "team_name": "Club"},
                  color="p_top4_pct", color_continuous_scale=["#1D4ED8", "#20B486"])
    fig2.update_layout(coloraxis_showscale=False)
    st.plotly_chart(style_plotly(fig2, title="2. Top-4 Finish Probability (%)"), width="stretch")
    render_viz_explanation(
        "Probability of ending inside positions 1–4.",
        "p_top4 × 100 from sim_results.",
        f"{int((df_sim['p_top4_pct'] > 20).sum())} clubs hold >20% probability of finishing top 4.",
        "Top-4 qualification drives major Champions League / promotion revenues.",
        "Prioritize squad depth and fixture planning for clubs in the 25–75% band.",
    )

col3, col4 = st.columns(2)
with col3:
    r_sub = df_sim[df_sim["p_rel_pct"] > 0.5].sort_values("p_rel_pct")
    if not r_sub.empty:
        fig3 = px.bar(r_sub, x="p_rel_pct", y="team_name", orientation="h",
                      labels={"p_rel_pct": "Relegation Probability (%)", "team_name": "Club"},
                      color="p_rel_pct", color_continuous_scale=["#E5B94F", "#D71920"])
        fig3.update_layout(coloraxis_showscale=False)
        st.plotly_chart(style_plotly(fig3, height=440, title="3. Relegation Zone Probability (Bottom 3, %)"), width="stretch")
        render_viz_explanation(
            "Probability of finishing in the bottom 3 places.",
            "p_relegation × 100 from sim_results.",
            f"{top_rel['team_name']} carries the highest relegation risk ({float(top_rel['p_rel_pct']):.1f}%).",
            "Quantifies financial downside early enough for clubs to act.",
            "Support winter transfer urgency and survival-point budgeting.",
        )

with col4:
    fig4 = px.bar(df_sim.sort_values("expected_points"), x="expected_points", y="team_name", orientation="h",
                  labels={"expected_points": "Expected Final Points", "team_name": "Club"},
                  color="expected_points", color_continuous_scale=["#334155", "#3B82F6", "#20B486"])
    fig4.update_layout(coloraxis_showscale=False)
    st.plotly_chart(style_plotly(fig4, height=440, title="4. Expected Final Points Across All Clubs"), width="stretch")
    render_viz_explanation(
        "Mean projected final points across 10,000 simulated season completions.",
        "expected_points from sim_results.",
        f"Range: {float(df_sim['expected_points'].min()):.1f} to {float(df_sim['expected_points'].max()):.1f} pts.",
        "Smooths single-week variance into an objective full-season projection.",
        "Benchmark actual points vs expected trajectory during board reviews.",
    )

prog_df = query_df(
    """
    SELECT s.as_of_matchday, t.team_name, s.p_title * 100.0 AS p_title_pct
    FROM sim_results s JOIN dim_team t ON t.team_id = s.team_id
    WHERE s.league_shortcut = :lg AND s.season_start_year = :sy
    ORDER BY s.as_of_matchday
    """,
    {"lg": lg, "sy": int(sy)},
)
contenders = prog_df.groupby("team_name")["p_title_pct"].max().nlargest(5).index.tolist()
fig5 = px.line(prog_df[prog_df["team_name"].isin(contenders)], x="as_of_matchday", y="p_title_pct",
               color="team_name", markers=True,
               labels={"as_of_matchday": "As of Matchday", "p_title_pct": "Title Prob (%)", "team_name": "Club"})
st.plotly_chart(style_plotly(fig5, title="5. Title Probability Evolution Across Matchday Checkpoints"), width="stretch")
render_viz_explanation(
    "Tracks how championship probabilities moved across checkpoints for the top 5 contenders.",
    "Time series of p_title × 100 grouped by as_of_matchday.",
    "Steep inflections mark decisive head-to-head results or unexpected upsets.",
    "Illustrates how uncertainty decays as fewer fixtures remain.",
    "Update stakeholder forecasts after each key checkpoint.",
)

render_insights_panel(
    [
        f"<b>Championship Outlook:</b> {top_title['team_name']} holds <b>{float(top_title['p_title_pct']):.1f}%</b> title probability based on {n_sims:,} vectorized simulations as of MD {md}.",
        f"<b>Survival Watch:</b> {top_rel['team_name']} faces the steepest drop risk at <b>{float(top_rel['p_rel_pct']):.1f}%</b>.",
    ]
)
with st.expander("📥 Full Simulation Table & CSV Export"):
    st.dataframe(df_sim, width="stretch", hide_index=True)
    render_csv_download(df_sim, "Download Simulation CSV", f"sim_{lg}_{sy}_md{md}.csv", "dl_sim")
