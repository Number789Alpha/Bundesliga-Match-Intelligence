"""Enterprise dark-theme design system, KPI cards, pipeline nodes, and chart helpers."""

from __future__ import annotations

import base64
from pathlib import Path
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"

PALETTE = {
    "bg": "#080D19",           # Deep navy primary background
    "sidebar": "#111827",      # Dark charcoal secondary background
    "card": "#172235",         # Slightly lighter navy card surface
    "card_alt": "#131D2E",
    "border": "#263349",
    "text": "#F8FAFC",         # White main text
    "muted": "#94A3B8",        # Muted slate secondary text
    "primary": "#D71920",      # Bundesliga crimson red
    "secondary": "#20B486",    # Pitch green
    "gold": "#E5B94F",         # Highlight gold
    "blue": "#3B82F6",         # Royal blue (away)
    "draw": "#64748B",         # Neutral slate (draw)
    "purple": "#A855F7",
}

ENTERPRISE_CSS = """
<style>
    /* Global full-width deep navy canvas with custom stadium network background + light contrast scrim */
    .stApp {
        background-color: #080D19;
        __BG_IMAGE_RULE__
        color: #F8FAFC;
    }
    .stApp h1, .stApp h2, .stApp h3, .stApp h4,
    .stApp p, .stApp li, .stApp label,
    [data-testid="stMarkdownContainer"] {
        color: #F8FAFC;
    }
    [data-testid="stCaptionContainer"], .stCaption {
        color: #CBD5E1 !important;
    }
    [data-testid="stTabs"] button[role="tab"] {
        background: rgba(17, 24, 39, 0.85);
        border: 1px solid #263349;
        border-radius: 8px 8px 0 0;
        color: #CBD5E1;
        padding: 0.45rem 0.85rem;
    }
    [data-testid="stTabs"] button[aria-selected="true"] {
        background: rgba(23, 34, 53, 0.96);
        border-bottom: 2px solid #20B486 !important;
        color: #F8FAFC !important;
        font-weight: 600;
    }
    [data-testid="stExpander"] {
        background: rgba(17, 24, 39, 0.88) !important;
        border: 1px solid #263349 !important;
        border-radius: 10px !important;
        backdrop-filter: blur(8px);
    }

    /* Full browser width with safe top clearance below Streamlit header bar */
    .block-container,
    [data-testid="stAppViewBlockContainer"],
    .main .block-container {
        max-width: 100% !important;
        width: 100% !important;
        padding-top: 3.75rem !important;
        padding-left: 1.85rem !important;
        padding-right: 1.85rem !important;
        padding-bottom: 2.5rem !important;
    }

    /* Ensure Streamlit header bar never overlaps or clips content */
    header[data-testid="stHeader"] {
        background-color: rgba(8, 13, 25, 0.85) !important;
        backdrop-filter: blur(8px);
        border-bottom: 1px solid rgba(38, 51, 73, 0.6);
        z-index: 999 !important;
    }

    @media (max-width: 1024px) {
        .block-container, .main .block-container {
            padding-top: 3.5rem !important;
            padding-left: 1rem !important;
            padding-right: 1rem !important;
        }
    }

    /* Dark charcoal enterprise sidebar styling */
    [data-testid="stSidebar"] {
        background-color: #111827 !important;
        border-right: 1px solid #263349 !important;
        min-width: 280px !important;
    }
    [data-testid="stSidebarContent"] {
        padding-top: 0.75rem !important;
    }
    [data-testid="stSidebarNav"] {
        padding-top: 0.35rem !important;
        padding-bottom: 0.5rem !important;
    }
    [data-testid="stSidebar"] [data-testid="stSidebarNav"] a {
        border-radius: 8px;
        padding: 0.48rem 0.75rem;
        margin: 0.12rem 0.4rem;
        color: #CBD5E1 !important;
        font-size: 0.87rem;
        font-weight: 500;
        border-left: 3px solid transparent;
        transition: background-color 0.15s ease, color 0.15s ease, border-color 0.15s ease;
        white-space: normal !important;
        line-height: 1.25;
    }
    [data-testid="stSidebar"] [data-testid="stSidebarNav"] a:hover {
        background-color: rgba(255, 255, 255, 0.06) !important;
        color: #F8FAFC !important;
    }
    [data-testid="stSidebar"] [data-testid="stSidebarNav"] a[aria-current="page"] {
        background: linear-gradient(90deg, rgba(215, 25, 32, 0.24), rgba(215, 25, 32, 0.05)) !important;
        border-left: 3px solid #D71920 !important;
        color: #F8FAFC !important;
        font-weight: 600 !important;
    }
    [data-testid="stSidebar"] [data-testid="stSidebarNav"] span[data-testid="stIconMaterial"] {
        font-size: 1.05rem !important;
    }
    [data-testid="stSidebar"] [data-testid="stSidebarNavSeparator"],
    [data-testid="stSidebar"] [data-testid="stNavSectionHeader"] {
        color: #94A3B8 !important;
        font-size: 0.69rem !important;
        letter-spacing: 0.09em !important;
        font-weight: 700 !important;
        text-transform: uppercase !important;
        margin-top: 0.65rem !important;
        padding-top: 0.5rem !important;
        border-top: 1px solid rgba(38, 51, 73, 0.75) !important;
    }

    /* Top header / hero banner */
    .bi-hero {
        background: linear-gradient(135deg, rgba(23, 34, 53, 0.90) 0%, rgba(17, 24, 39, 0.90) 58%, rgba(32, 180, 134, 0.16) 100%);
        border: 1px solid rgba(56, 189, 248, 0.22);
        border-left: 4px solid #20B486;
        border-radius: 12px;
        padding: 1.25rem 1.5rem;
        margin-top: 0.25rem;
        margin-bottom: 1.1rem;
        box-shadow: 0 8px 28px rgba(0, 0, 0, 0.42);
        backdrop-filter: blur(10px);
        overflow: visible;
    }
    .bi-hero-top {
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        justify-content: space-between;
        gap: 0.5rem;
        margin-bottom: 0.45rem;
    }
    .bi-hero h1 {
        margin: 0;
        font-size: 1.65rem;
        font-weight: 700;
        color: #F8FAFC;
        letter-spacing: -0.02em;
    }
    .bi-hero p {
        margin: 0.25rem 0 0 0;
        color: #94A3B8;
        font-size: 0.92rem;
    }

    /* Badges */
    .bi-badge {
        display: inline-flex;
        align-items: center;
        gap: 0.3rem;
        padding: 0.2rem 0.65rem;
        border-radius: 999px;
        font-size: 0.73rem;
        font-weight: 600;
        background: rgba(215, 25, 32, 0.16);
        color: #FCA5A5;
        border: 1px solid rgba(215, 25, 32, 0.38);
        margin-right: 0.35rem;
    }
    .bi-badge-green {
        background: rgba(32, 180, 134, 0.14);
        color: #6EE7B7;
        border: 1px solid rgba(32, 180, 134, 0.38);
    }
    .bi-badge-gold {
        background: rgba(229, 185, 79, 0.14);
        color: #FCD34D;
        border: 1px solid rgba(229, 185, 79, 0.38);
    }
    .bi-badge-slate {
        background: rgba(148, 163, 184, 0.12);
        color: #CBD5E1;
        border: 1px solid rgba(148, 163, 184, 0.28);
    }

    /* Enterprise KPI cards */
    .bi-kpi {
        background: rgba(17, 24, 39, 0.88);
        border: 1px solid rgba(148, 163, 184, 0.22);
        border-radius: 10px;
        padding: 0.9rem 1.05rem;
        margin-bottom: 0.65rem;
        box-shadow: 0 6px 18px rgba(0, 0, 0, 0.34);
        backdrop-filter: blur(8px);
        min-height: 98px;
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    .bi-kpi-top {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.4rem;
    }
    .bi-kpi-label {
        font-size: 0.72rem;
        color: #94A3B8;
        text-transform: uppercase;
        letter-spacing: 0.055em;
        font-weight: 600;
    }
    .bi-kpi-icon {
        font-size: 0.95rem;
        opacity: 0.9;
    }
    .bi-kpi-value {
        font-size: 1.48rem;
        font-weight: 700;
        color: #F8FAFC;
        line-height: 1.2;
        margin-top: 0.22rem;
    }
    .bi-kpi-sub {
        font-size: 0.75rem;
        color: #94A3B8;
        margin-top: 0.2rem;
    }
    .bi-kpi-delta-up { color: #20B486; font-weight: 600; }
    .bi-kpi-delta-down { color: #F87171; font-weight: 600; }
    .bi-kpi-delta-flat { color: #E5B94F; font-weight: 600; }

    /* About This Page banner */
    .bi-about {
        background: rgba(17, 24, 39, 0.88);
        border: 1px solid rgba(148, 163, 184, 0.22);
        border-radius: 10px;
        padding: 0.85rem 1.15rem;
        margin-bottom: 1.05rem;
        font-size: 0.86rem;
        color: #E2E8F0;
        line-height: 1.5;
        backdrop-filter: blur(8px);
    }
    .bi-about h4 {
        margin: 0 0 0.35rem 0;
        color: #E5B94F;
        font-size: 0.86rem;
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }

    /* About This Visualization card */
    .bi-explain {
        background: rgba(17, 24, 39, 0.90);
        border-left: 3px solid #20B486;
        border-top: 1px solid rgba(148, 163, 184, 0.22);
        border-right: 1px solid rgba(148, 163, 184, 0.22);
        border-bottom: 1px solid rgba(148, 163, 184, 0.22);
        border-radius: 0 8px 8px 0;
        padding: 0.78rem 1rem;
        margin: 0.15rem 0 1.25rem 0;
        font-size: 0.84rem;
        color: #E2E8F0;
        line-height: 1.48;
        backdrop-filter: blur(8px);
    }
    .bi-explain strong {
        color: #F8FAFC;
        font-size: 0.85rem;
    }

    /* Dedicated Insights & Business Interpretation panel */
    .bi-insights {
        background: linear-gradient(135deg, rgba(32, 180, 134, 0.09), #172235 65%);
        border: 1px solid rgba(32, 180, 134, 0.35);
        border-radius: 10px;
        padding: 1rem 1.25rem;
        margin: 0.85rem 0 1.25rem 0;
        color: #E2E8F0;
        font-size: 0.88rem;
        line-height: 1.55;
    }
    .bi-insights h4 {
        margin: 0 0 0.45rem 0;
        color: #6EE7B7;
        font-size: 0.92rem;
        letter-spacing: 0.02em;
    }
    .bi-insights ul {
        margin: 0.25rem 0 0 1.15rem;
        padding: 0;
    }

    /* Visual pipeline architecture cards */
    .bi-pipe-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
        gap: 0.6rem;
        margin: 0.6rem 0 1.15rem 0;
    }
    .bi-pipe-node {
        background: #172235;
        border: 1px solid #263349;
        border-radius: 10px;
        padding: 0.72rem 0.8rem;
        text-align: center;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.2);
    }
    .bi-pipe-step {
        font-size: 0.66rem;
        color: #94A3B8;
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }
    .bi-pipe-name {
        font-size: 0.84rem;
        font-weight: 700;
        color: #F8FAFC;
        margin: 0.2rem 0;
    }
    .bi-pipe-stat {
        font-size: 0.72rem;
        font-weight: 600;
        padding: 0.14rem 0.45rem;
        border-radius: 999px;
        display: inline-block;
        margin-top: 0.15rem;
    }
    .bi-pipe-ok { background: rgba(32, 180, 134, 0.16); color: #6EE7B7; border: 1px solid rgba(32, 180, 134, 0.4); }
    .bi-pipe-warn { background: rgba(229, 185, 79, 0.16); color: #FCD34D; border: 1px solid rgba(229, 185, 79, 0.4); }
    .bi-pipe-fail { background: rgba(215, 25, 32, 0.18); color: #FCA5A5; border: 1px solid rgba(215, 25, 32, 0.45); }
    .bi-pipe-idle { background: rgba(148, 163, 184, 0.14); color: #CBD5E1; border: 1px solid rgba(148, 163, 184, 0.35); }
    .bi-pipe-detail {
        font-size: 0.7rem;
        color: #94A3B8;
        margin-top: 0.25rem;
    }

    /* Section divider headings */
    .bi-section {
        font-size: 1.05rem;
        font-weight: 700;
        color: #F8FAFC;
        border-bottom: 1px solid #263349;
        padding-bottom: 0.3rem;
        margin: 1.1rem 0 0.7rem 0;
    }

    /* Sidebar brand block */
    .bi-brand {
        background: linear-gradient(135deg, #172235, #111827);
        border: 1px solid #263349;
        border-left: 3px solid #D71920;
        border-radius: 10px;
        padding: 0.75rem 0.9rem;
        margin-bottom: 0.75rem;
    }
    .bi-brand-title {
        font-size: 0.98rem;
        font-weight: 700;
        color: #F8FAFC;
        margin: 0;
    }
    .bi-brand-sub {
        font-size: 0.74rem;
        color: #94A3B8;
        margin: 0.15rem 0 0 0;
    }

    /* Make dataframe containers crisp */
    [data-testid="stDataFrame"] {
        border: 1px solid #263349;
        border-radius: 8px;
        overflow: hidden;
    }
</style>
"""


@st.cache_data(show_spinner=False)
def _load_bg_base64() -> str:
    img_path = ASSETS_DIR / "bg_theme.jpg"
    if not img_path.exists():
        return ""
    return base64.b64encode(img_path.read_bytes()).decode("ascii")


def inject_css() -> None:
    b64 = _load_bg_base64()
    if b64:
        bg_rule = (
            "background-image: linear-gradient(180deg, rgba(8, 13, 25, 0.74) 0%, "
            "rgba(8, 13, 25, 0.78) 55%, rgba(8, 13, 25, 0.84) 100%), "
            f'url("data:image/jpeg;base64,{b64}");\n'
            "        background-size: cover;\n"
            "        background-position: center center;\n"
            "        background-attachment: fixed;\n"
            "        background-repeat: no-repeat;"
        )
    else:
        bg_rule = (
            "background-image: radial-gradient(ellipse 80% 50% at 50% -10%, "
            "rgba(32, 180, 134, 0.10), transparent 60%);"
        )
    st.markdown(ENTERPRISE_CSS.replace("__BG_IMAGE_RULE__", bg_rule), unsafe_allow_html=True)


def render_sidebar_brand(
    db_ok: bool,
    last_refresh: str = "",
    league_summary: str = "BL1 & BL2",
    season_summary: str = "2010/11 – 2025/26",
) -> None:
    with st.sidebar:
        status_dot = "🟢" if db_ok else "🔴"
        status_txt = "PostgreSQL Connected" if db_ok else "Database Offline"
        refresh_html = (
            f'<div class="bi-brand-sub" style="margin-top:0.18rem;">Last Refresh: <b style="color:#E2E8F0;">{last_refresh}</b></div>'
            if last_refresh
            else ""
        )
        st.markdown(
            f"""
            <div class="bi-brand">
                <div class="bi-brand-title">⚽ Bundesliga Match Intelligence</div>
                <div class="bi-brand-sub" style="letter-spacing:0.06em;text-transform:uppercase;font-size:0.66rem;color:#E5B94F;font-weight:700;margin-top:0.2rem;">Sports Intelligence Platform</div>
                <div class="bi-brand-sub" style="margin-top:0.5rem;">{status_dot} <b style="color:#E2E8F0;">{status_txt}</b></div>
                <div class="bi-brand-sub" style="margin-top:0.18rem;">Leagues: <b style="color:#E2E8F0;">{league_summary}</b></div>
                <div class="bi-brand-sub" style="margin-top:0.18rem;">Seasons: <b style="color:#E2E8F0;">{season_summary}</b></div>
                {refresh_html}
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_header(
    title: str,
    subtitle: str,
    league_label: str = "",
    season_label: str = "",
    last_refresh: str = "",
    db_ok: bool = True,
) -> None:
    badges = ""
    if league_label:
        badges += f'<span class="bi-badge">{league_label}</span>'
    if season_label:
        badges += f'<span class="bi-badge bi-badge-gold">{season_label}</span>'
    badges += (
        '<span class="bi-badge bi-badge-green">PostgreSQL Live</span>'
        if db_ok
        else '<span class="bi-badge">DB Offline</span>'
    )
    right = (
        f'<span class="bi-badge bi-badge-slate">Last Refresh: {last_refresh}</span>'
        if last_refresh
        else ""
    )
    st.markdown(
        f"""
        <div class="bi-hero">
            <div class="bi-hero-top">
                <div>{badges}</div>
                <div>{right}</div>
            </div>
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi(
    label: str,
    value: str,
    sub: str = "",
    icon: str = "",
    delta_text: str = "",
    delta_type: str = "flat",
) -> None:
    delta_cls = {"up": "bi-kpi-delta-up", "down": "bi-kpi-delta-down"}.get(delta_type, "bi-kpi-delta-flat")
    delta_html = f'<span class="{delta_cls}">{delta_text}</span> ' if delta_text else ""
    sub_html = f'<div class="bi-kpi-sub">{delta_html}{sub}</div>' if (sub or delta_text) else ""
    icon_html = f'<span class="bi-kpi-icon">{icon}</span>' if icon else ""
    st.markdown(
        f"""
        <div class="bi-kpi">
            <div>
                <div class="bi-kpi-top">
                    <div class="bi-kpi-label">{label}</div>
                    {icon_html}
                </div>
                <div class="bi-kpi-value">{value}</div>
            </div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section(title: str) -> None:
    st.markdown(f'<div class="bi-section">{title}</div>', unsafe_allow_html=True)


def render_about_page(purpose: str, what_it_presents: str, why_it_matters: str, how_to_interpret: str) -> None:
    st.markdown(
        f"""
        <div class="bi-about">
            <h4>About This Page</h4>
            <b>Purpose:</b> {purpose} &nbsp;|&nbsp;
            <b>What It Presents:</b> {what_it_presents}<br/>
            <b>Why It Matters:</b> {why_it_matters} &nbsp;|&nbsp;
            <b>How to Interpret:</b> {how_to_interpret}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_viz_explanation(
    showing: str,
    calculation: str,
    observation: str,
    why_matters: str,
    decision: str,
) -> None:
    st.markdown(
        f"""
        <div class="bi-explain">
            <strong>About This Visualization</strong><br/>
            <b>1. Shows:</b> {showing}<br/>
            <b>2. Data &amp; SQL:</b> {calculation}<br/>
            <b>3. Key observation:</b> {observation}<br/>
            <b>4. Why it matters:</b> {why_matters}<br/>
            <b>5. Decision / action:</b> {decision}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_insights_panel(bullets: list[str], title: str = "Insights & Business Interpretation") -> None:
    items = "".join(f"<li>{b}</li>" for b in bullets)
    st.markdown(
        f"""
        <div class="bi-insights">
            <h4>💡 {title}</h4>
            <ul>{items}</ul>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_csv_download(df: pd.DataFrame, label: str, file_name: str, key: str) -> None:
    if df is not None and not df.empty:
        st.download_button(
            label=f"⬇️ {label}",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name=file_name,
            mime="text/csv",
            key=key,
        )


def style_plotly(fig: go.Figure, height: int = 380, title: str | None = None) -> go.Figure:
    layout = dict(
        template="plotly_dark",
        paper_bgcolor=PALETTE["card"],
        plot_bgcolor=PALETTE["card"],
        height=height,
        autosize=True,
        margin=dict(l=52, r=24, t=54 if title else 28, b=48),
        font=dict(family="Inter, Segoe UI, sans-serif", color="#E2E8F0", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, font=dict(size=11)),
        xaxis=dict(gridcolor="rgba(148,163,184,0.12)", zerolinecolor="#334155"),
        yaxis=dict(gridcolor="rgba(148,163,184,0.12)", zerolinecolor="#334155"),
        hoverlabel=dict(bgcolor="#080D19", bordercolor="#D71920", font=dict(color="#F8FAFC")),
    )
    if title:
        layout["title"] = dict(text=title, font=dict(size=14, color="#F8FAFC"), x=0.015)
    fig.update_layout(**layout)
    return fig
