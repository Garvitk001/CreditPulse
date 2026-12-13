"""Executive FinTech UI design system: elevated cards, restrained palette, clean typography."""

from __future__ import annotations

import html
import plotly.graph_objects as go
import streamlit as st

NAVY = "#0B1F3A"
ACCENT = "#1E40AF"
SLATE = "#334155"
MUTED = "#64748B"
BORDER = "#E2E8F0"
GRID = "#F1F5F9"
BG_CANVAS = "#F4F6F9"
BG_CARD = "#FFFFFF"
GREEN = "#15803D"
AMBER = "#B45309"
CRIMSON = "#B91C1C"

PLOTLY_CONFIG = {"displayModeBar": False, "responsive": True}


def apply_institutional_theme() -> None:
    """Apply clean, modern FinTech SaaS CSS (Stripe/Mercury/RazorpayX style, zero AI tropes)."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500;600;700&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {{
            font-family: 'IBM Plex Sans', 'Segoe UI', 'Helvetica Neue', Arial, sans-serif;
            color: #0F172A;
        }}
        .stApp {{
            background-color: {BG_CANVAS};
        }}
        /* Hide default Streamlit chrome clutter while keeping layout clean */
        #MainMenu {{ visibility: hidden; }}
        footer {{ visibility: hidden; }}
        header[data-testid="stHeader"] {{
            background: rgba(244, 246, 249, 0.85);
            backdrop-filter: blur(6px);
        }}
        .block-container {{
            padding-top: 2.8rem;
            padding-bottom: 2.5rem;
            max-width: 1340px;
        }}

        /* Masthead */
        .cp-masthead {{
            background: {BG_CARD};
            border: 1px solid {BORDER};
            border-radius: 10px;
            padding: 0.9rem 1.25rem;
            margin-bottom: 0.95rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 0.75rem;
        }}
        .cp-brand-wrap {{
            display: flex;
            align-items: center;
            gap: 0.75rem;
        }}
        .cp-logo-box {{
            width: 34px;
            height: 34px;
            border-radius: 8px;
            background: {NAVY};
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }}
        .cp-brand {{
            font-size: 1.12rem;
            font-weight: 700;
            letter-spacing: -0.01em;
            color: {NAVY};
            line-height: 1.1;
        }}
        .cp-subtitle {{
            font-size: 0.79rem;
            color: {MUTED};
            font-weight: 500;
            margin-top: 2px;
        }}
        .cp-meta-pills {{
            display: flex;
            flex-wrap: wrap;
            gap: 0.45rem;
            align-items: center;
        }}
        .cp-meta-pill {{
            background: #F8FAFC;
            border: 1px solid {BORDER};
            border-radius: 6px;
            padding: 0.28rem 0.65rem;
            font-size: 0.74rem;
            font-weight: 600;
            color: {SLATE};
            font-variant-numeric: tabular-nums;
        }}

        /* Clean segmented navigation tabs */
        .stTabs [data-baseweb="tab-list"] {{
            gap: 6px;
            background: #E9EEF5;
            padding: 4px;
            border-radius: 9px;
            border-bottom: none;
            margin-bottom: 0.85rem;
        }}
        .stTabs [data-baseweb="tab"] {{
            height: 36px;
            padding: 0 16px;
            border-radius: 6px;
            background: transparent;
            color: {SLATE};
            font-size: 0.84rem;
            font-weight: 600;
            border: none;
        }}
        .stTabs [aria-selected="true"] {{
            background-color: {BG_CARD};
            color: {NAVY};
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
            border: none;
        }}
        .stTabs [data-baseweb="tab-highlight"] {{
            display: none;
        }}

        /* Elevated 5-Card KPI Strip */
        .cp-kpi-grid {{
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 0.8rem;
            margin-bottom: 1.05rem;
        }}
        @media (max-width: 1000px) {{
            .cp-kpi-grid {{
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }}
        }}
        .cp-kpi-card {{
            background: {BG_CARD};
            border: 1px solid {BORDER};
            border-radius: 10px;
            padding: 0.85rem 1rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }}
        .cp-kpi-top {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 0.35rem;
        }}
        .cp-kpi-label {{
            font-size: 0.74rem;
            font-weight: 600;
            color: {MUTED};
        }}
        .cp-kpi-tag {{
            font-size: 0.67rem;
            font-weight: 600;
            padding: 2px 6px;
            border-radius: 4px;
            font-variant-numeric: tabular-nums;
        }}
        .cp-tag-neutral {{ background: #F1F5F9; color: {SLATE}; }}
        .cp-tag-green   {{ background: #DCFCE7; color: {GREEN}; }}
        .cp-tag-amber   {{ background: #FEF3C7; color: {AMBER}; }}
        .cp-tag-red     {{ background: #FEE2E2; color: {CRIMSON}; }}

        .cp-kpi-value {{
            font-family: 'IBM Plex Mono', 'Consolas', monospace;
            font-size: 1.38rem;
            font-weight: 700;
            color: {NAVY};
            font-variant-numeric: tabular-nums;
            line-height: 1.2;
        }}
        .cp-kpi-sub {{
            font-size: 0.74rem;
            color: {SLATE};
            margin-top: 0.25rem;
            font-variant-numeric: tabular-nums;
        }}

        /* Card containers for Streamlit border=True */
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: {BG_CARD};
            border: 1px solid {BORDER} !important;
            border-radius: 10px !important;
            padding: 0.35rem 0.55rem !important;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }}

        /* Typography inside cards */
        .cp-card-title {{
            font-size: 0.92rem;
            font-weight: 700;
            color: {NAVY};
            margin-bottom: 0.1rem;
        }}
        .cp-card-sub {{
            font-size: 0.77rem;
            color: {MUTED};
            margin-bottom: 0.45rem;
        }}

        /* Decision banner */
        .cp-decision-banner {{
            border-radius: 8px;
            padding: 0.75rem 0.95rem;
            margin-bottom: 0.75rem;
            border: 1px solid;
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}
        .cp-decision-ok {{
            background: #F0FDF4;
            border-color: #BBF7D0;
            color: {GREEN};
        }}
        .cp-decision-warn {{
            background: #FFFBEB;
            border-color: #FDE68A;
            color: {AMBER};
        }}
        .cp-decision-bad {{
            background: #FEF2F2;
            border-color: #FECACA;
            color: {CRIMSON};
        }}

        /* Buttons */
        .stButton > button, .stDownloadButton > button {{
            border-radius: 7px;
            border: 1px solid {NAVY};
            background-color: {NAVY};
            color: #FFFFFF;
            font-weight: 600;
            font-size: 0.80rem;
            padding: 0.42rem 0.95rem;
        }}
        .stButton > button:hover, .stDownloadButton > button:hover {{
            background-color: #16335C;
            border-color: #16335C;
            color: #FFFFFF;
        }}

        .cp-badge {{
            display: inline-block;
            padding: 2px 8px;
            border-radius: 5px;
            font-size: 0.73rem;
            font-weight: 600;
            font-variant-numeric: tabular-nums;
        }}
        .cp-badge-green {{ background: #DCFCE7; color: {GREEN}; }}
        .cp-badge-amber {{ background: #FEF3C7; color: {AMBER}; }}
        .cp-badge-red   {{ background: #FEE2E2; color: {CRIMSON}; }}
        .cp-badge-slate {{ background: #F1F5F9; color: {SLATE}; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_strip(items: list[tuple[str, str, str, str, str]]) -> None:
    """Render 5 elevated KPI cards: (label, value, subtext, badge_text, badge_tone)."""
    cards = []
    for label, value, sub, tag_txt, tag_tone in items:
        tag_cls = {
            "green": "cp-tag-green",
            "amber": "cp-tag-amber",
            "red": "cp-tag-red",
        }.get(tag_tone, "cp-tag-neutral")
        tag_html = f'<span class="cp-kpi-tag {tag_cls}">{html.escape(tag_txt)}</span>' if tag_txt else ""
        cards.append(
            f'<div class="cp-kpi-card">'
            f'<div class="cp-kpi-top"><span class="cp-kpi-label">{html.escape(label)}</span>{tag_html}</div>'
            f'<div class="cp-kpi-value">{html.escape(value)}</div>'
            f'<div class="cp-kpi-sub">{html.escape(sub)}</div>'
            f"</div>"
        )
    st.markdown(f'<div class="cp-kpi-grid">{"".join(cards)}</div>', unsafe_allow_html=True)


def card_header(title: str, subtitle: str = "") -> None:
    """Render clean card title and 1-line plain-English subtitle."""
    sub_html = f'<div class="cp-card-sub">{html.escape(subtitle)}</div>' if subtitle else ""
    st.markdown(f'<div class="cp-card-title">{html.escape(title)}</div>{sub_html}', unsafe_allow_html=True)


def badge_html(text: str, tone: str = "slate") -> str:
    """Return compact rectangular status badge HTML."""
    tone_cls = {
        "green": "cp-badge-green",
        "amber": "cp-badge-amber",
        "red": "cp-badge-red",
    }.get(tone, "cp-badge-slate")
    return f'<span class="cp-badge {tone_cls}">{html.escape(text)}</span>'


def grade_tone(risk_grade: str) -> str:
    """Map Risk Grade A-E to status color."""
    if risk_grade.startswith("A") or risk_grade.startswith("B"):
        return "green"
    if risk_grade.startswith("C"):
        return "amber"
    return "red"


def plotly_banking_layout(fig: go.Figure, title_or_height: int | str = 300, height: int | None = None) -> go.Figure:
    """Apply crisp FinTech styling with clean grids and zero legend overlap."""
    resolved_height = height if height is not None else (title_or_height if isinstance(title_or_height, int) else 300)
    fig.update_layout(
        height=resolved_height,
        margin=dict(l=44, r=16, t=34, b=36),
        paper_bgcolor=BG_CARD,
        plot_bgcolor=BG_CARD,
        font=dict(family="IBM Plex Sans, Segoe UI, Helvetica Neue, sans-serif", size=11, color="#334155"),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0.0,
            font=dict(size=11),
        ),
        xaxis=dict(showgrid=False, linecolor=BORDER, tickfont=dict(size=10)),
        yaxis=dict(showgrid=True, gridcolor=GRID, linecolor=BORDER, tickfont=dict(size=10), zeroline=False),
        hoverlabel=dict(bgcolor=NAVY, font_size=11, font_color="#FFFFFF"),
    )
    return fig
