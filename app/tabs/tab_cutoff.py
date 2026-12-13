"""Tab 3: Approval Cutoff, Expected Loss & Unit-Economics Profit Simulator."""

from __future__ import annotations

import importlib

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.data_loader import load_scored_portfolio
from app.styles import AMBER, CRIMSON, GREEN, MUTED, NAVY, SLATE, plotly_banking_layout, render_kpi_strip
import src.economics.simulator as _sim

importlib.reload(_sim)
compute_contract_ead = _sim.compute_contract_ead
evaluate_cutoff = _sim.evaluate_cutoff
simulate_cutoff_curve = _sim.simulate_cutoff_curve


def render_tab_cutoff() -> None:
    scored = load_scored_portfolio()

    st.markdown(
        '<div class="cp-note"><strong>Data vs. Policy Separation:</strong> Default probabilities (PD), loan sizes (<code>AMT_CREDIT</code>), and actual defaults come from the holdout test set (n = 46,127). Pick a scenario preset below or tune Yield, Funding Cost, Loss Given Default (LGD), Ops Cost, and Revolving CCF manually.</div>',
        unsafe_allow_html=True,
    )

    scenario = st.radio(
        "Policy Stress-Test Preset",
        [
            "Base Policy (18% Yield | 8% CoF | 70% LGD)",
            "Recession Stress (18% Yield | 10% CoF | 85% LGD)",
            "Aggressive Growth (22% Yield | 7% CoF | 60% LGD)",
            "Negative Spread Stress (10% Yield | 14% CoF -> Reject All)",
            "Custom Sliders",
        ],
        horizontal=True,
    )

    preset_defaults = {
        "Base Policy (18% Yield | 8% CoF | 70% LGD)": (12.0, 18.0, 8.0, 70.0, 1500, 65),
        "Recession Stress (18% Yield | 10% CoF | 85% LGD)": (7.5, 18.0, 10.0, 85.0, 1500, 75),
        "Aggressive Growth (22% Yield | 7% CoF | 60% LGD)": (19.0, 22.0, 7.0, 60.0, 1500, 60),
        "Negative Spread Stress (10% Yield | 14% CoF -> Reject All)": (0.0, 10.0, 14.0, 70.0, 1500, 65),
    }
    def_cut, def_yld, def_cof, def_lgd, def_ops, def_ccf = preset_defaults.get(
        scenario, (12.0, 18.0, 8.0, 70.0, 1500, 65)
    )

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    with c1:
        pd_cutoff_pct = st.slider("PD Approval Cutoff (%)", min_value=0.0, max_value=35.0, value=def_cut, step=0.5, key=f"cut_{scenario}")
    with c2:
        yield_pct = st.slider("Interest Yield (%)", min_value=10.0, max_value=28.0, value=def_yld, step=0.5, key=f"yld_{scenario}")
    with c3:
        cof_pct = st.slider("Cost of Funds (%)", min_value=4.0, max_value=14.0, value=def_cof, step=0.5, key=f"cof_{scenario}")
    with c4:
        lgd_pct = st.slider("Loss If Defaulted / LGD (%)", min_value=30.0, max_value=90.0, value=def_lgd, step=1.0, key=f"lgd_{scenario}")
    with c5:
        ops_cost = st.number_input("Acquisition/Ops Cost (MU)", min_value=0, max_value=10000, value=def_ops, step=250, key=f"ops_{scenario}")
    with c6:
        ccf_pct = st.slider("Revolving CCF (%)", min_value=20, max_value=100, value=def_ccf, step=5, key=f"ccf_{scenario}")

    ead_mode_label = st.radio(
        "EAD Calculation Basis",
        ["Contract-Aware (Cash Loans = Full Principal, Revolving = CCF x Limit)", "Flat Principal (EAD = AMT_CREDIT)"],
        horizontal=True,
    )
    ead_mode = "contract_aware" if ead_mode_label.startswith("Contract-Aware") else "flat_principal"
    ccf = ccf_pct / 100.0

    curve_df, optimal = simulate_cutoff_curve(
        scored,
        pd_col="pd_calibrated",
        yield_pct=yield_pct,
        cof_pct=cof_pct,
        lgd_pct=lgd_pct,
        ops_cost=float(ops_cost),
        ccf=ccf,
        ead_mode=ead_mode,
    )

    ead_vec = compute_contract_ead(scored, ccf=ccf, ead_mode=ead_mode)
    current = evaluate_cutoff(
        pd_scores=scored["pd_calibrated"].to_numpy(dtype=float),
        y_true=scored["TARGET"].to_numpy(dtype=float),
        ead=ead_vec,
        cutoff=pd_cutoff_pct / 100.0,
        yield_pct=yield_pct,
        cof_pct=cof_pct,
        lgd_pct=lgd_pct,
        ops_cost=float(ops_cost),
    )

    render_kpi_strip(
        [
            (
                "Approval Rate",
                f"{current['approval_rate_pct']:.2f}%",
                f"{current['approved_count']:,} / {len(scored):,} approved",
            ),
            (
                "Approved Bad Rate",
                f"{current['approved_bad_rate_pct']:.2f}%",
                f"vs {100.0 * scored['TARGET'].mean():.2f}% unfiltered book",
            ),
            (
                "Approved EAD",
                f"{current['total_ead'] / 1e9:.2f}B MU",
                f"Mode: {'Contract-Aware' if ead_mode == 'contract_aware' else 'Flat Principal'}",
            ),
            (
                "Expected Loss (EL)",
                f"{current['expected_loss'] / 1e6:,.1f}M MU",
                f"Realized Loss Proxy: {current['realized_loss_proxy'] / 1e6:,.1f}M MU",
            ),
            (
                "Net Expected Profit",
                f"{current['net_expected_profit'] / 1e6:,.1f}M MU",
                f"Realized Backtest: {current['realized_net_profit']/1e6:,.1f}M | Peak: {optimal['cutoff']*100:.1f}%",
            ),
        ]
    )

    col_left, col_right = st.columns([1.25, 1.0], gap="medium")

    with col_left:
        st.markdown('<div class="cp-section-title">Net Portfolio Profit Curve Across PD Cutoffs</div>', unsafe_allow_html=True)
        st.caption("Solid navy = model estimate; dotted green = actual defaults backtest. Approving past Break-Even PD destroys net profit.")
        fig_prof = go.Figure()
        fig_prof.add_trace(
            go.Scatter(
                x=curve_df["cutoff"] * 100.0,
                y=curve_df["net_expected_profit"] / 1e6,
                mode="lines",
                name="Model-Expected Profit (M MU)",
                line=dict(color=NAVY, width=2.5),
            )
        )
        fig_prof.add_trace(
            go.Scatter(
                x=curve_df["cutoff"] * 100.0,
                y=curve_df["realized_net_profit"] / 1e6,
                mode="lines",
                name="Realized Backtest Profit (Observed TARGET)",
                line=dict(color=GREEN, width=2.0, dash="dot"),
            )
        )
        fig_prof.add_vline(
            x=optimal["cutoff"] * 100.0,
            line_dash="dash",
            line_color=GREEN,
            annotation_text=f"Optimal Peak ({optimal['cutoff']*100:.1f}%)",
            annotation_position="top left",
        )
        fig_prof.add_vline(
            x=optimal["breakeven_pd"] * 100.0,
            line_dash="dot",
            line_color=AMBER,
            annotation_text=f"Break-Even ({optimal['breakeven_pd']*100:.1f}%)",
            annotation_position="bottom right",
        )
        fig_prof.add_vline(
            x=pd_cutoff_pct,
            line_dash="solid",
            line_color=CRIMSON,
            annotation_text=f"Selected ({pd_cutoff_pct:.1f}%)",
            annotation_position="top right",
        )
        plotly_banking_layout(fig_prof, "", height=345)
        fig_prof.update_xaxes(title_text="PD Approval Cutoff (%)")
        fig_prof.update_yaxes(title_text="Net Expected Profit (Million MU)")
        st.plotly_chart(fig_prof, width="stretch")

    with col_right:
        st.markdown('<div class="cp-section-title">Growth vs. Credit Quality Trade-Off</div>', unsafe_allow_html=True)
        st.caption("Higher cutoff approves more borrowers (navy) but raises the default rate among approved loans (red).")
        fig_tr = go.Figure()
        fig_tr.add_trace(
            go.Scatter(
                x=curve_df["cutoff"] * 100.0,
                y=curve_df["approval_rate_pct"],
                name="Approval Rate (%)",
                line=dict(color=NAVY, width=2.2),
            )
        )
        fig_tr.add_trace(
            go.Scatter(
                x=curve_df["cutoff"] * 100.0,
                y=curve_df["approved_bad_rate_pct"],
                name="Approved Bad Rate (%)",
                line=dict(color=CRIMSON, width=2.2),
                yaxis="y2",
            )
        )
        fig_tr.add_vline(x=pd_cutoff_pct, line_dash="solid", line_color=SLATE, opacity=0.7)
        plotly_banking_layout(fig_tr, "", height=345)
        fig_tr.update_layout(
            yaxis=dict(title="Approval Rate (%)", showgrid=True, gridcolor="#EEF2F6"),
            yaxis2=dict(title="Approved Bad Rate (%)", overlaying="y", side="right", showgrid=False),
        )
        fig_tr.update_xaxes(title_text="PD Approval Cutoff (%)")
        st.plotly_chart(fig_tr, width="stretch")

    # Risk Grade Decision Breakdown at Selected Cutoff
    st.markdown('<div class="cp-section-title">Risk Grade Exposure & Expected Loss Breakdown at Selected Cutoff</div>', unsafe_allow_html=True)
    grade_df = scored[["risk_grade", "pd_calibrated", "TARGET"]].copy()
    grade_df["ead"] = ead_vec
    grade_df["expected_loss"] = grade_df["pd_calibrated"] * (lgd_pct / 100.0) * grade_df["ead"]
    grade_df["decision"] = grade_df["pd_calibrated"].map(
        lambda p: "APPROVE" if p <= (pd_cutoff_pct / 100.0) else "DECLINE"
    )
    grade_summary = (
        grade_df.groupby(["risk_grade", "decision"], observed=False)
        .agg(
            Accounts=("pd_calibrated", "count"),
            Mean_PD_Pct=("pd_calibrated", lambda s: round(100.0 * s.mean(), 2)),
            Actual_Bad_Pct=("TARGET", lambda s: round(100.0 * s.mean(), 2)),
            Total_EAD_M=("ead", lambda s: round(s.sum() / 1e6, 2)),
            Expected_Loss_M=("expected_loss", lambda s: round(s.sum() / 1e6, 2)),
        )
        .reset_index()
        .rename(
            columns={
                "risk_grade": "Risk Grade",
                "decision": "Cutoff Decision",
                "Mean_PD_Pct": "Mean PD %",
                "Actual_Bad_Pct": "Actual Bad %",
                "Total_EAD_M": "Total EAD (M MU)",
                "Expected_Loss_M": "Expected Loss (M MU)",
            }
        )
    )
    st.dataframe(grade_summary, width="stretch", hide_index=True)
