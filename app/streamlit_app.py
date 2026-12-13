"""CreditPulse — Loan Risk, Early-Warning & Profit Dashboard."""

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
import app.tabs.tab_cutoff as _tab_cutoff
import app.tabs.tab_ews as _tab_ews
import app.tabs.tab_mis as _tab_mis
import app.tabs.tab_scorecard as _tab_scorecard

for _mod in (_styles, _data_loader, _tab_mis, _tab_ews, _tab_cutoff, _tab_scorecard):
    importlib.reload(_mod)


def main() -> None:
    st.set_page_config(
        page_title="CreditPulse | Loan Risk & Profit Dashboard",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    _styles.apply_institutional_theme()

    st.markdown(
        """
        <div class="cp-header">
            <div>
                <span class="cp-brand">CreditPulse</span>
                &nbsp;&nbsp;|&nbsp;&nbsp;
                <span class="cp-subtitle">Loan Risk, Early-Warning &amp; Profit Dashboard</span>
            </div>
            <div class="cp-meta">307,511 Total Applications &middot; 46,127 Unseen Test Loans</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab1, tab2, tab3, tab4 = st.tabs(
        [
            "1. Portfolio Overview",
            "2. Early Warnings",
            "3. Profit & Cutoff",
            "4. Customer Check",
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


if __name__ == "__main__":
    main()
