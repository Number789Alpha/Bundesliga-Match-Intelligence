"""Page 5: Match Intelligence & Predictor — Enterprise Full-Width Redesign."""

from __future__ import annotations

import numpy as np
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
from dashboard.database import get_filter_options, get_model_metadata, query_df
from src.models.predictions import match_outcome_probs, scoreline_matrix

opts = get_filter_options()
teams_df = opts["teams"]
team_names = teams_df["team_name"].tolist()
meta = get_model_metadata()
home_bonus = float(meta.get("best_home_bonus", 55.0))
avg_hg = float(meta.get("backtest", {}).get("avg_home_goals_train", 1.57))
avg_ag = float(meta.get("backtest", {}).get("avg_away_goals_train", 1.23))

with st.sidebar:
    st.markdown("---")
    st.markdown("#### 🎯 Fixture Selector")
    idx_h = next((i for i, n in enumerate(team_names) if "Bayern" in n), 0)
    idx_a = next((i for i, n in enumerate(team_names) if "Dortmund" in n), min(1, len(team_names) - 1))
    home_name = st.selectbox("Home Team", team_names, index=idx_h, key="mp_h")
    away_name = st.selectbox("Away Team", team_names, index=idx_a, key="mp_a")

if home_name == away_name:
    st.warning("Please select two distinct clubs to generate a fixture forecast.")
    st.stop()

home_id = int(teams_df.loc[teams_df["team_name"] == home_name, "team_id"].iloc[0])
away_id = int(teams_df.loc[teams_df["team_name"] == away_name, "team_id"].iloc[0])

def _latest_elo(tid: int) -> float:
    df = query_df(
        """
        SELECT e.rating_after FROM elo_rating e
        JOIN fact_match m ON m.match_id = e.match_id
        WHERE e.team_id = :tid ORDER BY m.kickoff_utc DESC, m.match_id DESC LIMIT 1
        """,
        {"tid": tid},
    )
    return float(df.iloc[0]["rating_after"]) if not df.empty else 1500.0

elo_h, elo_a = _latest_elo(home_id), _latest_elo(away_id)
probs = match_outcome_probs(elo_h, elo_a, home_bonus=home_bonus, avg_home_goals=avg_hg, avg_away_goals=avg_ag)
mat = scoreline_matrix(probs["lambda_home"], probs["lambda_away"], max_goals=6)
best_idx = np.unravel_index(np.argmax(mat), mat.shape)

render_header(
    "Match Intelligence & Predictor",
    f"Elo-Poisson probabilistic forecast: {home_name} (H) vs {away_name} (A). Statistical estimates only — not guaranteed results.",
    league_label="Model Estimate",
    season_label=f"Home Bonus +{home_bonus:.0f} Elo",
)
render_about_page(
    purpose="Preview any hypothetical or upcoming Bundesliga fixture with calibrated outcome probabilities and exact scoreline distributions.",
    what_it_presents="1X2 probabilities, expected goals (λ), effective Elo edge, 7×7 scoreline heatmap, and historical head-to-head record.",
    why_it_matters="Provides an objective, bias-free baseline before overlaying squad news, injuries, and tactical context.",
    how_to_interpret="All probabilities come from our out-of-sample validated Elo-Poisson model fitted strictly on 2010–2018 matches.",
)

c1, c2, c3, c4, c5 = st.columns(5)
with c1:
    render_kpi(f"{home_name[:18]} Win", f"{probs['p_home']*100:.1f}%", f"xG λ = {probs['lambda_home']:.2f}", icon="🏠")
with c2:
    render_kpi("Draw", f"{probs['p_draw']*100:.1f}%", "Equal final score", icon="🤝")
with c3:
    render_kpi(f"{away_name[:18]} Win", f"{probs['p_away']*100:.1f}%", f"xG λ = {probs['lambda_away']:.2f}", icon="✈️")
with c4:
    render_kpi("Effective Elo Diff", f"{(elo_h + home_bonus - elo_a):+.1f}", f"{elo_h:.0f} (+{home_bonus:.0f}) vs {elo_a:.0f}", icon="⚖️")
with c5:
    render_kpi("Top Exact Score", f"{best_idx[0]} – {best_idx[1]}", f"{mat[best_idx]*100:.1f}% probability", icon="🎯")

render_section("Probabilistic Match Forecast")
col1, col2 = st.columns([1, 1.3])
with col1:
    fig1 = go.Figure(
        go.Bar(
            x=[f"{home_name} Win", "Draw", f"{away_name} Win"],
            y=[probs["p_home"] * 100, probs["p_draw"] * 100, probs["p_away"] * 100],
            marker_color=[PALETTE["secondary"], PALETTE["draw"], PALETTE["blue"]],
            text=[f"{probs['p_home']*100:.1f}%", f"{probs['p_draw']*100:.1f}%", f"{probs['p_away']*100:.1f}%"],
            textposition="outside",
        )
    )
    fig1.update_layout(yaxis=dict(title="Probability (%)", range=[0, 100]))
    st.plotly_chart(style_plotly(fig1, height=430, title="1. 1X2 Outcome Probability Distribution"), width="stretch")
    render_viz_explanation(
        "Predicted probabilities for Home Win, Draw, and Away Win.",
        "Summed from the Poisson scoreline matrix over H>A, H=A, H<A.",
        f"Most likely single outcome carries {max(probs['p_home'], probs['p_draw'], probs['p_away'])*100:.1f}% probability.",
        "Avoids overconfident binary calls by displaying full outcome uncertainty.",
        "Use as a neutral prior alongside live lineup and injury reports.",
    )

with col2:
    fig2 = go.Figure(
        go.Heatmap(
            z=mat * 100,
            x=[str(i) for i in range(mat.shape[1])],
            y=[str(i) for i in range(mat.shape[0])],
            colorscale=[[0, "#0F172A"], [0.4, "#1E40AF"], [0.75, "#E5B94F"], [1, "#D71920"]],
            text=np.round(mat * 100, 1),
            texttemplate="%{text}%",
            hovertemplate=f"{home_name}: %{{y}}<br>{away_name}: %{{x}}<br>Prob: %{{z:.2f}}%<extra></extra>",
        )
    )
    fig2.update_layout(xaxis_title=f"{away_name} Goals (Away)", yaxis_title=f"{home_name} Goals (Home)")
    st.plotly_chart(style_plotly(fig2, height=430, title="2. Exact Scoreline Probability Heatmap (%)"), width="stretch")
    render_viz_explanation(
        "Joint probability matrix for exact scorelines from 0–0 to 6–6.",
        "Independent Poisson pmf outer product normalized over 0..6 goals.",
        f"Modal scoreline: {best_idx[0]}–{best_idx[1]} ({mat[best_idx]*100:.1f}%).",
        "Reveals both expected scoring tempo and tail-risk blowout likelihood.",
        "Evaluate clean-sheet and high-scoring odds alongside the headline 1X2 split.",
    )

h2h = query_df(
    """
    SELECT
        SUM(CASE WHEN (home_team_id = :h AND home_goals_ft > away_goals_ft) OR (away_team_id = :h AND away_goals_ft > home_goals_ft) THEN 1 ELSE 0 END) AS hw,
        SUM(CASE WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END) AS dr,
        SUM(CASE WHEN (home_team_id = :a AND home_goals_ft > away_goals_ft) OR (away_team_id = :a AND away_goals_ft > home_goals_ft) THEN 1 ELSE 0 END) AS aw,
        COUNT(*) AS total
    FROM fact_match
    WHERE is_finished = TRUE AND ((home_team_id = :h AND away_team_id = :a) OR (home_team_id = :a AND away_team_id = :h))
    """,
    {"h": home_id, "a": away_id},
)
if not h2h.empty and int(h2h.iloc[0]["total"] or 0) > 0:
    hr = h2h.iloc[0]
    fig3 = go.Figure(go.Bar(x=[f"{home_name} Wins", "Draws", f"{away_name} Wins"], y=[int(hr["hw"]), int(hr["dr"]), int(hr["aw"])], marker_color=[PALETTE["secondary"], PALETTE["draw"], PALETTE["blue"]]))
    fig3.update_layout(yaxis_title="Matches")
    st.plotly_chart(style_plotly(fig3, height=320, title=f"3. Historical Head-to-Head Record ({int(hr['total'])} Meetings)"), width="stretch")
    render_viz_explanation(
        f"All historical BL1/BL2 meetings between {home_name} and {away_name} (2010–2025).",
        "Bidirectional filter on fact_match.",
        f"{home_name}: {int(hr['hw'])}W | Draws: {int(hr['dr'])} | {away_name}: {int(hr['aw'])}W.",
        "Adds rivalry context alongside the current-strength Elo projection.",
        "Weight current Elo more heavily than dated H2H results after squad rebuilds.",
    )

render_insights_panel(
    [
        f"<b>Expected Edge:</b> Factoring in the +{home_bonus:.0f} home bonus, {home_name} holds an effective Elo difference of <b>{(elo_h + home_bonus - elo_a):+.1f}</b>.",
        "<b>Model Disclaimer:</b> Predictions reflect historical match results only and do not account for injuries, suspensions, or in-week fatigue.",
    ]
)
