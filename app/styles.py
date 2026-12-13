"""Institutional banking CSS, typography, KPI strip, and Plotly styling helpers."""

from __future__ import annotations

import html
import plotly.graph_objects as go
import streamlit as st

NAVY = "#0F2942"
SLATE = "#334155"
MUTED = "#64748B"
BORDER = "#CBD5E1"
GRID = "#EEF2F6"
BG_CANVAS = "#F7F8FA"
BG_CARD = "#FFFFFF"
GREEN = "#15803D"
AMBER = "#B45309"
CRIMSON = "#B91C1C"


def apply_institutional_theme() -> None:
    """Inject restrained institutional banking CSS with zero AI-template styling."""
    st.markdown(
        f"""
        <style>
        html, body, [class*="css"] {{
            font-family: "Inter", "IBM Plex Sans", "Segoe UI", system-ui, sans-serif;
            color: #0F172A;
        }}
        .stApp {{
            background-color: {BG_CANVAS};
        }}
        .block-container {{
            padding-top: 3.1rem;
            padding-bottom: 2.0rem;
            max-width: 1380px;
        }}
        /* Institutional header bar */
        .cp-header {{
            display: flex;
            justify-content: space-between;
            align-items: baseline;
            border-bottom: 2px solid {NAVY};
            padding-bottom: 0.65rem;
            margin-bottom: 0.9rem;
        }}
        .cp-brand {{
            font-size: 1.25rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            color: {NAVY};
            text-transform: uppercase;
        }}
        .cp-subtitle {{
            font-size: 0.85rem;
            color: {SLATE};
            font-weight: 500;
        }}
        .cp-meta {{
            font-family: "IBM Plex Mono", "Consolas", monospace;
            font-size: 0.75rem;
            color: {MUTED};
            font-variant-numeric: tabular-nums;
        }}
        /* Flat rectangular tab bar */
        .stTabs [data-baseweb="tab-list"] {{
            gap: 0px;
            border-bottom: 1px solid {BORDER};
            background-color: transparent;
        }}
        .stTabs [data-baseweb="tab"] {{
            height: 40px;
            padding: 0 18px;
            border-radius: 0px;
            background-color: transparent;
            color: {SLATE};
            font-size: 0.84rem;
            font-weight: 600;
            letter-spacing: 0.01em;
            border-bottom: 2px solid transparent;
        }}
        .stTabs [aria-selected="true"] {{
            background-color: {BG_CARD};
            color: {NAVY};
            border-top: 1px solid {BORDER};
            border-left: 1px solid {BORDER};
            border-right: 1px solid {BORDER};
            border-bottom: 2px solid {NAVY};
        }}
        /* 5-cell hairline KPI ledger strip */
        .cp-kpi-grid {{
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            border: 1px solid {BORDER};
            background-color: {BG_CARD};
            margin-bottom: 1rem;
        }}
        .cp-kpi-cell {{
            padding: 0.75rem 0.95rem;
            border-right: 1px solid #E2E8F0;
        }}
        .cp-kpi-cell:last-child {{
            border-right: none;
        }}
        .cp-kpi-label {{
            font-size: 0.71rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: {MUTED};
            margin-bottom: 0.25rem;
        }}
        .cp-kpi-value {{
            font-family: "IBM Plex Mono", "Consolas", monospace;
            font-size: 1.25rem;
            font-weight: 700;
            color: {NAVY};
            font-variant-numeric: tabular-nums;
        }}
        .cp-kpi-sub {{
            font-size: 0.73rem;
            color: {SLATE};
            margin-top: 0.15rem;
            font-variant-numeric: tabular-nums;
        }}
        /* Section headers & cards */
        .cp-section-title {{
            font-size: 0.82rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: {NAVY};
            border-bottom: 1px solid #E2E8F0;
            padding-bottom: 0.35rem;
            margin-top: 0.4rem;
            margin-bottom: 0.75rem;
        }}
        .cp-panel {{
            background-color: {BG_CARD};
            border: 1px solid {BORDER};
            padding: 0.85rem 1rem;
            margin-bottom: 0.85rem;
        }}
        .cp-note {{
            background-color: #F8FAFC;
            border-left: 3px solid {NAVY};
            border-top: 1px solid #E2E8F0;
            border-right: 1px solid #E2E8F0;
            border-bottom: 1px solid #E2E8F0;
            padding: 0.55rem 0.85rem;
            font-size: 0.80rem;
            color: {SLATE};
            margin-bottom: 0.75rem;
        }}
        /* Rectangular buttons & inputs */
        .stButton > button, .stDownloadButton > button {{
            border-radius: 3px;
            border: 1px solid {NAVY};
            background-color: {BG_CARD};
            color: {NAVY};
            font-weight: 600;
            font-size: 0.80rem;
            padding: 0.35rem 0.85rem;
        }}
        .stButton > button:hover, .stDownloadButton > button:hover {{
            background-color: {NAVY};
            color: #FFFFFF;
            border-color: {NAVY};
        }}
        /* Status badges */
        .cp-badge {{
            display: inline-block;
            padding: 2px 7px;
            border-radius: 3px;
            font-family: "IBM Plex Mono", "Consolas", monospace;
            font-size: 0.74rem;
            font-weight: 600;
            font-variant-numeric: tabular-nums;
        }}
        .cp-badge-green {{ background: #F0FDF4; color: {GREEN}; border: 1px solid #BBF7D0; }}
        .cp-badge-amber {{ background: #FFFBEB; color: {AMBER}; border: 1px solid #FDE68A; }}
        .cp-badge-red   {{ background: #FEF2F2; color: {CRIMSON}; border: 1px solid #FECACA; }}
        .cp-badge-slate {{ background: #F1F5F9; color: {SLATE}; border: 1px solid {BORDER}; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_strip(items: list[tuple[str, str, str]]) -> None:
    """Render a flat 5-column institutional KPI strip."""
    cells = []
    for label, value, sub in items:
        cells.append(
            f'<div class="cp-kpi-cell">'
            f'<div class="cp-kpi-label">{html.escape(label)}</div>'
            f'<div class="cp-kpi-value">{html.escape(value)}</div>'
            f'<div class="cp-kpi-sub">{html.escape(sub)}</div>'
            f"</div>"
        )
    st.markdown(f'<div class="cp-kpi-grid">{"".join(cells)}</div>', unsafe_allow_html=True)


def badge_html(text: str, tone: str = "slate") -> str:
    """Return compact rectangular status badge HTML."""
    tone_cls = {
        "green": "cp-badge-green",
        "amber": "cp-badge-amber",
        "red": "cp-badge-red",
    }.get(tone, "cp-badge-slate")
    return f'<span class="cp-badge {tone_cls}">{html.escape(text)}</span>'


def grade_tone(risk_grade: str) -> str:
    """Map Risk Grade A-E to restrained status color."""
    if risk_grade.startswith("A") or risk_grade.startswith("B"):
        return "green"
    if risk_grade.startswith("C"):
        return "amber"
    return "red"


def plotly_banking_layout(fig: go.Figure, title: str = "", height: int = 340) -> go.Figure:
    """Apply uniform institutional styling with zero legend-vs-title overlap."""
    has_title = bool(title)
    fig.update_layout(
        title=dict(text=title, font=dict(size=12, color=NAVY, family="Inter, sans-serif"), x=0.0, xanchor="left")
        if has_title
        else None,
        height=height,
        margin=dict(l=48, r=20, t=54 if has_title else 34, b=42),
        paper_bgcolor=BG_CARD,
        plot_bgcolor=BG_CARD,
        font=dict(family="Inter, IBM Plex Sans, sans-serif", size=11, color="#1E293B"),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.01,
            xanchor="left",
            x=0.0,
            font=dict(size=10),
        ),
        xaxis=dict(showgrid=False, linecolor=BORDER, tickfont=dict(size=10)),
        yaxis=dict(showgrid=True, gridcolor=GRID, linecolor=BORDER, tickfont=dict(size=10)),
    )
    return fig
