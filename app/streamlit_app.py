"""CreditPulse — Retail Credit Underwriting, Behavioral Risk & Portfolio Economics Workbench."""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.styles import apply_institutional_theme
from app.tabs.tab_cutoff import render_tab_cutoff
from app.tabs.tab_ews import render_tab_ews
from app.tabs.tab_mis import render_tab_mis
from app.tabs.tab_scorecard import render_tab_scorecard


def main() -> None:
    st.set_page_config(
        page_title="CreditPulse | Retail Credit Risk Workbench",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    apply_institutional_theme()

    st.markdown(
        """
        <div class="cp-header">
            <div>
                <span class="cp-brand">CreditPulse</span>
                &nbsp;&nbsp;|&nbsp;&nbsp;
                <span class="cp-subtitle">Retail Credit Underwriting, Behavioral Risk &amp; Portfolio Economics Workbench</span>
            </div>
            <div class="cp-meta">DuckDB 4-Table Warehouse &middot; Calibrated LightGBM vs WoE LogReg &middot; Holdout Test N=46,127</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "1. Executive Portfolio MIS",
            "2. Early-Warning & Roll-Rates",
            "3. Cutoff & Profit Simulator",
            "4. Scorecard & 80/20 Cross-Sell",
        ]
    )

    with tab1:
        render_tab_mis()
    with tab2:
        render_tab_ews()
    with tab3:
        render_tab_cutoff()
    with tab4:
        render_tab_scorecard()


if __name__ == "__main__":
    main()
