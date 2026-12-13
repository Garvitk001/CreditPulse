"""Executive FinTech UI design system with Light & Night institutional risk terminal modes."""

from __future__ import annotations

import html
import plotly.graph_objects as go
import streamlit as st

NAVY = "#0B1F3A"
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


def is_night_mode() -> bool:
    return bool(st.session_state.get("cp_night_mode", False))


def get_palette(dark: bool | None = None) -> dict[str, str]:
    """Return theme-aware colors so charts, cards, and text stay crisp in both Light & Night modes."""
    if dark is None:
        dark = is_night_mode()
    if dark:
        return {
            "canvas": "#0B1120",
            "card": "#111827",
            "sub_card": "#182234",
            "border": "#263348",
            "grid": "#1E293B",
            "text": "#F1F5F9",
            "slate": "#CBD5E1",
            "muted": "#94A3B8",
            "primary": "#60A5FA",
            "secondary": "#94A3B8",
            "green": "#4ADE80",
            "amber": "#FBBF24",
            "crimson": "#F87171",
            "heat_low": "#1E293B",
            "heat_mid": "#475569",
            "heat_high": "#DC2626",
            "fill_area": "rgba(96, 165, 250, 0.12)",
            "tab_rail": "#162032",
            "btn_bg": "#1D4ED8",
            "btn_hover": "#2563EB",
            "logo_bg": "#1E3A5F",
        }
    return {
        "canvas": "#F4F6F9",
        "card": "#FFFFFF",
        "sub_card": "#F8FAFC",
        "border": "#E2E8F0",
        "grid": "#F1F5F9",
        "text": "#0F172A",
        "slate": "#334155",
        "muted": "#64748B",
        "primary": "#0B1F3A",
        "secondary": "#334155",
        "green": "#15803D",
        "amber": "#B45309",
        "crimson": "#B91C1C",
        "heat_low": "#F8FAFC",
        "heat_mid": "#CBD5E1",
        "heat_high": "#B91C1C",
        "fill_area": "rgba(11, 31, 58, 0.06)",
        "tab_rail": "#E9EEF5",
        "btn_bg": "#0B1F3A",
        "btn_hover": "#16335C",
        "logo_bg": "#0B1F3A",
    }


def apply_institutional_theme(dark: bool = False) -> None:
    """Apply clean institutional banking CSS supporting Light and Night modes."""
    p = get_palette(dark)
    dark_widget_css = ""
    if dark:
        dark_widget_css = f"""
        label, .stMarkdown, .stMarkdown p, .stMarkdown li, .stCaption, p, span,
        div[data-testid="stWidgetLabel"] label, div[data-testid="stCaptionContainer"] {{
            color: {p['text']} !important;
        }}
        div[data-baseweb="select"] > div,
        div[data-baseweb="input"] > div,
        .stNumberInput input, .stTextInput input {{
            background-color: {p['sub_card']} !important;
            color: {p['text']} !important;
            border-color: {p['border']} !important;
        }}
        ul[data-baseweb="menu"] {{
            background-color: {p['card']} !important;
            color: {p['text']} !important;
            border: 1px solid {p['border']} !important;
        }}
        div[data-testid="stExpander"] {{
            background-color: {p['card']} !important;
            border: 1px solid {p['border']} !important;
            border-radius: 8px !important;
        }}
        """

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500;600;700&family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {{
            font-family: 'IBM Plex Sans', 'Segoe UI', 'Helvetica Neue', Arial, sans-serif;
            color: {p['text']};
        }}
        .stApp {{
            background-color: {p['canvas']};
        }}
        #MainMenu {{ visibility: hidden; }}
        footer {{ visibility: hidden; }}
        header[data-testid="stHeader"] {{
            background: transparent !important;
            height: 2.6rem;
            pointer-events: none;
        }}
        header[data-testid="stHeader"] * {{
            pointer-events: auto;
        }}
        .block-container {{
            padding-top: 0.6rem !important;
            padding-left: 1.5rem !important;
            padding-right: 1.5rem !important;
            padding-bottom: 2.2rem !important;
            max-width: 100% !important;
        }}

        /* Top Masthead aligned from top-left up to right before Streamlit Share bar */
        .cp-masthead {{
            background: {p['card']};
            border: 1px solid {p['border']};
            border-radius: 10px;
            padding: 0.65rem 1.05rem;
            margin-top: 0px;
            margin-bottom: 0.8rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 0.65rem;
        }}
        @media (min-width: 820px) {{
            .cp-masthead {{
                margin-right: 11.5rem;
            }}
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
            background: {p['logo_bg']};
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }}
        .cp-brand {{
            font-size: 1.12rem;
            font-weight: 700;
            letter-spacing: -0.01em;
            color: {p['text']};
            line-height: 1.1;
        }}
        .cp-subtitle {{
            font-size: 0.79rem;
            color: {p['muted']};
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
            background: {p['sub_card']};
            border: 1px solid {p['border']};
            border-radius: 6px;
            padding: 0.28rem 0.65rem;
            font-size: 0.74rem;
            font-weight: 600;
            color: {p['slate']};
            font-variant-numeric: tabular-nums;
        }}

        /* Segmented navigation tabs */
        .stTabs [data-baseweb="tab-list"] {{
            gap: 6px;
            background: {p['tab_rail']};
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
            color: {p['slate']};
            font-size: 0.84rem;
            font-weight: 600;
            border: none;
        }}
        .stTabs [aria-selected="true"] {{
            background-color: {p['card']};
            color: {p['primary']};
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.12);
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
            background: {p['card']};
            border: 1px solid {p['border']};
            border-radius: 10px;
            padding: 0.85rem 1rem;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05);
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
            color: {p['muted']};
        }}
        .cp-kpi-tag {{
            font-size: 0.67rem;
            font-weight: 600;
            padding: 2px 6px;
            border-radius: 4px;
            font-variant-numeric: tabular-nums;
        }}
        .cp-tag-neutral {{ background: {p['sub_card']}; color: {p['slate']}; border: 1px solid {p['border']}; }}
        .cp-tag-green   {{ background: rgba(21, 128, 61, 0.14); color: {p['green']}; }}
        .cp-tag-amber   {{ background: rgba(180, 83, 9, 0.16); color: {p['amber']}; }}
        .cp-tag-red     {{ background: rgba(185, 28, 28, 0.16); color: {p['crimson']}; }}

        .cp-kpi-value {{
            font-family: 'IBM Plex Mono', 'Consolas', monospace;
            font-size: 1.38rem;
            font-weight: 700;
            color: {p['text']};
            font-variant-numeric: tabular-nums;
            line-height: 1.2;
        }}
        .cp-kpi-sub {{
            font-size: 0.74rem;
            color: {p['muted']};
            margin-top: 0.25rem;
            font-variant-numeric: tabular-nums;
        }}

        /* Card containers */
        div[data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: {p['card']};
            border: 1px solid {p['border']} !important;
            border-radius: 10px !important;
            padding: 0.35rem 0.55rem !important;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
        }}

        .cp-card-title {{
            font-size: 0.92rem;
            font-weight: 700;
            color: {p['text']};
            margin-bottom: 0.1rem;
        }}
        .cp-card-sub {{
            font-size: 0.77rem;
            color: {p['muted']};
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
            background: rgba(21, 128, 61, 0.10);
            border-color: rgba(21, 128, 61, 0.35);
            color: {p['green']};
        }}
        .cp-decision-warn {{
            background: rgba(180, 83, 9, 0.10);
            border-color: rgba(180, 83, 9, 0.35);
            color: {p['amber']};
        }}
        .cp-decision-bad {{
            background: rgba(185, 28, 28, 0.10);
            border-color: rgba(185, 28, 28, 0.35);
            color: {p['crimson']};
        }}

        .stButton > button, .stDownloadButton > button {{
            border-radius: 7px;
            border: 1px solid {p['btn_bg']};
            background-color: {p['btn_bg']};
            color: #FFFFFF;
            font-weight: 600;
            font-size: 0.80rem;
            padding: 0.42rem 0.95rem;
        }}
        .stButton > button:hover, .stDownloadButton > button:hover {{
            background-color: {p['btn_hover']};
            border-color: {p['btn_hover']};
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
        .cp-badge-green {{ background: rgba(21, 128, 61, 0.15); color: {p['green']}; }}
        .cp-badge-amber {{ background: rgba(180, 83, 9, 0.16); color: {p['amber']}; }}
        .cp-badge-red   {{ background: rgba(185, 28, 28, 0.16); color: {p['crimson']}; }}
        .cp-badge-slate {{ background: {p['sub_card']}; color: {p['slate']}; border: 1px solid {p['border']}; }}

        {dark_widget_css}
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
    """Apply crisp Light/Night FinTech styling with zero legend overlap."""
    p = get_palette()
    resolved_height = height if height is not None else (title_or_height if isinstance(title_or_height, int) else 300)
    fig.update_layout(
        height=resolved_height,
        margin=dict(l=44, r=16, t=34, b=36),
        paper_bgcolor=p["card"],
        plot_bgcolor=p["card"],
        font=dict(family="IBM Plex Sans, Segoe UI, Helvetica Neue, sans-serif", size=11, color=p["slate"]),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0.0,
            font=dict(size=11, color=p["text"]),
        ),
        xaxis=dict(showgrid=False, linecolor=p["border"], tickfont=dict(size=10, color=p["muted"])),
        yaxis=dict(showgrid=True, gridcolor=p["grid"], linecolor=p["border"], tickfont=dict(size=10, color=p["muted"]), zeroline=False),
        hoverlabel=dict(bgcolor=p["primary"], font_size=11, font_color="#0F172A" if is_night_mode() else "#FFFFFF"),
    )
    return fig
