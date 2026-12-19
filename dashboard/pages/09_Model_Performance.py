"""Page 9: Model Performance & Backtesting — Enterprise Full-Width Redesign."""

from __future__ import annotations

import pandas as pd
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
from dashboard.database import get_model_metadata, query_df

meta = get_model_metadata()
bt = meta.get("backtest", {})

render_header(
    "Model Performance & Backtesting",
    "Honest out-of-sample evaluation of the Elo-Poisson model on 2019–2025 (fitted strictly on 2010–2018).",
    league_label="Train 2010–2018",
    season_label="Test 2019–2025",
)
render_about_page(
    purpose="Validate whether our Elo-Poisson model genuinely improves upon a naive historical-rate baseline with zero data leakage.",
    what_it_presents="Multi-class Brier score, accuracy, Elo favourite win rate, reliability calibration curve, and peak historical Elo leaderboard.",
    why_it_matters="Only honest out-of-sample backtests prove a predictive model is worth trusting.",
    how_to_interpret="Lower Brier score is better. Points hugging the diagonal on the calibration chart mean predicted probabilities match reality.",
)

c1, c2, c3, c4, c5 = st.columns(5)
with c1:
    render_kpi("Elo-Poisson Brier", f"{bt.get('elo_brier', 0):.5f}", "Lower = better", icon="🎯")
with c2:
    render_kpi("Naive Baseline Brier", f"{bt.get('baseline_brier', 0):.5f}", "Historical H/D/A", icon="📏")
with c3:
    render_kpi("Brier Improvement", f"{bt.get('brier_improvement_pct', 0):+.2f}%", "Out-of-sample", icon="🚀", delta_type="up")
with c4:
    render_kpi("Elo Favourite Win %", f"{bt.get('elo_fav_win_rate', 0)*100:.1f}%", f"{bt.get('n_test_matches', 0):,} test matches", icon="👑")
with c5:
    render_kpi("Fitted Parameters", f"K = {meta.get('best_k_factor', 0)}", f"Home bonus +{meta.get('best_home_bonus', 0)}", icon="⚙️")

render_section("Calibration & Baseline Comparison")
col1, col2 = st.columns(2)
with col1:
    cal_rows = bt.get("calibration", [])
    if cal_rows:
        cal_df = pd.DataFrame(cal_rows)
        fig1 = go.Figure()
        fig1.add_scatter(x=[0, 1], y=[0, 1], mode="lines", name="Perfect Calibration", line=dict(dash="dash", color="#64748B"))
        fig1.add_scatter(
            x=cal_df["predicted_home_prob"], y=cal_df["actual_home_rate"],
            mode="lines+markers", name="Elo-Poisson Model",
            line=dict(color=PALETTE["secondary"], width=3), marker=dict(size=9, color=PALETTE["gold"]),
            text=cal_df["bucket"] + " (n=" + cal_df["n_matches"].astype(str) + ")",
        )
        fig1.update_layout(xaxis_title="Predicted Home Win Prob", yaxis_title="Actual Home Win Rate", xaxis=dict(range=[0, 1]), yaxis=dict(range=[0, 1]))
        st.plotly_chart(style_plotly(fig1, title="1. Reliability / Calibration Curve (2019–2025)"), width="stretch")
        render_viz_explanation(
            "Predicted home-win probability buckets vs observed home-win frequencies.",
            "Out-of-sample predictions strictly using pre-kickoff rating_before values.",
            "Strong monotonic tracking along the 45° diagonal validates probability honesty.",
            "Reliable probabilities are essential for Monte Carlo season simulations.",
            "Consider Dixon-Coles low-score correlation adjustments for further calibration gains.",
        )

with col2:
    fig2 = go.Figure(
        go.Bar(
            x=["Elo-Poisson Brier", "Naive Baseline Brier"],
            y=[bt.get("elo_brier", 0), bt.get("baseline_brier", 0)],
            marker_color=[PALETTE["secondary"], PALETTE["draw"]],
            text=[f"{bt.get('elo_brier',0):.5f}", f"{bt.get('baseline_brier',0):.5f}"],
            textposition="outside",
        )
    )
    fig2.update_layout(yaxis_title="Multi-Class Brier Score (Lower is Better)")
    st.plotly_chart(style_plotly(fig2, title="2. Model vs Naive Baseline (Brier Score)"), width="stretch")
    render_viz_explanation(
        "Direct comparison of multi-class Brier error on 4,284 held-out matches.",
        "Mean sum((p_c - y_c)^2) over {Home, Draw, Away}.",
        f"Elo-Poisson cuts Brier error by {bt.get('brier_improvement_pct', 0):.2f}% vs baseline.",
        "Confirms real predictive signal without overfitting test seasons.",
        "Keep Elo-Poisson as the transparent benchmark for future ML experiments.",
    )

fav_df = query_df(
    """
    WITH match_elos AS (
        SELECT m.season_start_year, m.home_goals_ft, m.away_goals_ft,
               eh.rating_before AS elo_home, ea.rating_before AS elo_away
        FROM fact_match m
        JOIN elo_rating eh ON eh.match_id = m.match_id AND eh.team_id = m.home_team_id
        JOIN elo_rating ea ON ea.match_id = m.match_id AND ea.team_id = m.away_team_id
        WHERE m.is_finished = TRUE AND m.season_start_year BETWEEN 2019 AND 2025
    )
    SELECT season_start_year, COUNT(*) AS matches,
           ROUND(100.0 * AVG(CASE
               WHEN elo_home >= elo_away AND home_goals_ft > away_goals_ft THEN 1
               WHEN elo_away > elo_home AND away_goals_ft > home_goals_ft THEN 1
               ELSE 0 END), 2) AS fav_win_pct
    FROM match_elos GROUP BY season_start_year ORDER BY season_start_year
    """
)
if not fav_df.empty:
    fig3 = px.line(fav_df, x="season_start_year", y="fav_win_pct", markers=True,
                   labels={"season_start_year": "Test Season", "fav_win_pct": "Elo Favourite Win Rate (%)"})
    fig3.update_traces(line=dict(color=PALETTE["gold"], width=3), marker=dict(size=8))
    st.plotly_chart(style_plotly(fig3, title="3. Elo Favourite Win Rate by Test Season (2019–2025)"), width="stretch")
    render_viz_explanation(
        "Share of matches won by the club with the higher pre-match Elo in each test season.",
        "SQL join of fact_match with pre-match elo_rating.rating_before.",
        f"Range across test seasons: {fav_df['fav_win_pct'].min():.1f}% to {fav_df['fav_win_pct'].max():.1f}%.",
        "Tests stability across pandemic and post-pandemic seasons.",
        "Watch sudden dips as signals of rapid roster turnover.",
    )

render_section("Top 10 Highest Elo Ratings Ever Recorded")
top_elo = query_df(
    """
    SELECT t.team_name AS "Club", UPPER(m.league_shortcut) AS "League",
           m.season_start_year AS "Season", m.kickoff_utc::DATE AS "Date", e.rating_after AS "Elo Rating"
    FROM elo_rating e
    JOIN dim_team t ON t.team_id = e.team_id
    JOIN fact_match m ON m.match_id = e.match_id
    ORDER BY e.rating_after DESC LIMIT 10
    """
)
st.dataframe(top_elo, width="stretch", hide_index=True)

render_insights_panel(
    [
        f"<b>Honest Edge:</b> Model achieves <b>{bt.get('elo_accuracy',0)*100:.2f}%</b> 1X2 accuracy (vs <b>{bt.get('baseline_accuracy',0)*100:.2f}%</b> baseline) and <b>{bt.get('brier_improvement_pct',0):+.2f}%</b> Brier gain.",
        "<b>Key Limitations:</b> No player/injury features, independent Poisson slightly underestimates low-score draws, and one global home bonus is shared across eras.",
    ]
)
