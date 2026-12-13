"""CreditPulse — Retail Loan Risk, Early-Warning & Profit Workbench."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import streamlit as st

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import app.data_loader as _data_loader
import app.styles as _styles
import app.tabs.tab_audit as _tab_audit
import app.tabs.tab_cutoff as _tab_cutoff
import app.tabs.tab_ews as _tab_ews
import app.tabs.tab_mis as _tab_mis
import app.tabs.tab_scorecard as _tab_scorecard

for _mod in (_styles, _data_loader, _tab_mis, _tab_ews, _tab_cutoff, _tab_scorecard, _tab_audit):
    importlib.reload(_mod)

LOGO_SVG = """
<svg width="18" height="18" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
  <path d="M3 13H7L10 5L14 19L17 11H21" stroke="#FFFFFF" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
</svg>
"""


def main() -> None:
    st.set_page_config(
        page_title="CreditPulse | Loan Risk & Profit Workbench",
        layout="wide",
        initial_sidebar_state="collapsed",
    )

    # Top utility row for Night Mode switch
    _, toggle_col = st.columns([6.0, 1.0])
    with toggle_col:
        dark_mode = st.toggle("Night Mode", value=False, key="cp_night_mode")

    _styles.apply_institutional_theme(dark=dark_mode)

    st.markdown(
        f"""
        <div class="cp-masthead">
            <div class="cp-brand-wrap">
                <div class="cp-logo-box">{LOGO_SVG}</div>
                <div>
                    <div class="cp-brand">CreditPulse</div>
                    <div class="cp-subtitle">Retail Credit Risk, Early-Warning &amp; Profit Decision Engine</div>
                </div>
            </div>
            <div class="cp-meta-pills">
                <span class="cp-meta-pill">307,511 Total Applications</span>
                <span class="cp-meta-pill">46,127 Unseen Test Loans</span>
                <span class="cp-meta-pill">8.07% Base Default Rate</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab1, tab2, tab3, tab4, tab5 = st.tabs(
        [
            "Portfolio Overview",
            "Early Warnings",
            "Profit & Cutoff",
            "Customer Check",
            "How It Works & Audit",
        ]
    )

    with tab1:
        _tab_mis.render_tab_mis()
    with tab2:
        _tab_ews.render_tab_ews()
    with tab3:
        _tab_cutoff.render_tab_cutoff()
    with tab4:
        _tab_scorecard.render_tab_scorecard()
    with tab5:
        _tab_audit.render_tab_audit()


if __name__ == "__main__":
    main()
