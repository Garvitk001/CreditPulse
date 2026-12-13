"""Tab 3: Approval Cutoff & Portfolio Profit Simulator."""

from __future__ import annotations

import importlib

import plotly.graph_objects as go
import streamlit as st

from app.data_loader import load_scored_portfolio
from app.styles import PLOTLY_CONFIG, card_header, get_palette, plotly_banking_layout, render_kpi_strip
import src.economics.simulator as _sim

importlib.reload(_sim)
compute_contract_ead = _sim.compute_contract_ead
evaluate_cutoff = _sim.evaluate_cutoff
simulate_cutoff_curve = _sim.simulate_cutoff_curve


def render_tab_cutoff() -> None:
    p = get_palette()
    scored = load_scored_portfolio()

    with st.container(border=True):
        card_header("Policy Controls", "Choose a stress-test preset or tune risk cutoff and unit economics")
        p_col, e_col = st.columns([1.2, 1.0])
        with p_col:
            scenario = st.selectbox(
                "Policy Scenario Preset",
                [
                    "Standard Policy (18% Yield, 8% Funding, 70% LGD)",
                    "Recession Stress (18% Yield, 10% Funding, 85% LGD)",
                    "Growth Mode (22% Yield, 7% Funding, 60% LGD)",
                    "Loss-Making Rate (10% Yield, 14% Funding -> Reject All)",
                    "Custom Sliders",
                ],
            )
        with e_col:
            ead_mode_label = st.selectbox(
                "Loan Exposure Basis",
                [
                    "Contract-Aware (Loans = 100%, Credit Lines = CCF%)",
                    "Uniform Principal (All = 100% of Credit)",
                ],
            )

        preset_defaults = {
            "Standard Policy (18% Yield, 8% Funding, 70% LGD)": (12.0, 18.0, 8.0, 70.0, 1500, 65),
            "Recession Stress (18% Yield, 10% Funding, 85% LGD)": (7.5, 18.0, 10.0, 85.0, 1500, 75),
            "Growth Mode (22% Yield, 7% Funding, 60% LGD)": (19.0, 22.0, 7.0, 60.0, 1500, 60),
            "Loss-Making Rate (10% Yield, 14% Funding -> Reject All)": (0.0, 10.0, 14.0, 70.0, 1500, 65),
        }
        def_cut, def_yld, def_cof, def_lgd, def_ops, def_ccf = preset_defaults.get(
            scenario, (12.0, 18.0, 8.0, 70.0, 1500, 65)
        )

        c1, c2, c3, c4, c5, c6 = st.columns(6)
        with c1:
            pd_cutoff_pct = st.slider("Max Risk Allowed (%)", min_value=0.0, max_value=35.0, value=def_cut, step=0.5, key=f"cut_{scenario}")
        with c2:
            yield_pct = st.slider("Interest Earned (%)", min_value=10.0, max_value=28.0, value=def_yld, step=0.5, key=f"yld_{scenario}")
        with c3:
            cof_pct = st.slider("Funding Cost (%)", min_value=4.0, max_value=14.0, value=def_cof, step=0.5, key=f"cof_{scenario}")
        with c4:
            lgd_pct = st.slider("Loss If Defaulted (%)", min_value=30.0, max_value=90.0, value=def_lgd, step=1.0, key=f"lgd_{scenario}")
        with c5:
            ops_cost = st.number_input("Processing Cost", min_value=0, max_value=10000, value=def_ops, step=250, key=f"ops_{scenario}")
        with c6:
            ccf_pct = st.slider("Credit Line Usage (%)", min_value=20, max_value=100, value=def_ccf, step=5, key=f"ccf_{scenario}")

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

    is_near_opt = abs(optimal["cutoff"] * 100.0 - pd_cutoff_pct) <= 0.5
    profit_tone = "green" if current["net_expected_profit"] > 0 else ("neutral" if current["net_expected_profit"] == 0 else "red")
    render_kpi_strip(
        [
            (
                "Approved Loans",
                f"{current['approval_rate_pct']:.1f}%",
                f"{current['approved_count']:,} of {len(scored):,} approved",
                "Volume",
                "neutral",
            ),
            (
                "Approved Default Rate",
                f"{current['approved_bad_rate_pct']:.2f}%",
                f"Down from {100.0 * scored['TARGET'].mean():.2f}% unfiltered",
                "Quality",
                "green" if current["approved_bad_rate_pct"] <= 5.5 else "amber",
            ),
            (
                "Approved Loan Value",
                f"{current['total_ead'] / 1e9:.2f}B",
                "Total exposure at risk",
                "Contract-Aware" if ead_mode == "contract_aware" else "Uniform",
                "neutral",
            ),
            (
                "Expected Loss",
                f"{current['expected_loss'] / 1e6:,.1f}M",
                f"Actual defaults loss: {current['realized_loss_proxy'] / 1e6:,.1f}M",
                "Provision",
                "amber",
            ),
            (
                "Net Expected Profit",
                f"{current['net_expected_profit'] / 1e6:,.1f}M",
                f"Actual backtest: {current['realized_net_profit']/1e6:,.1f}M",
                "At Peak" if is_near_opt else f"Peak {optimal['cutoff']*100:.1f}%",
                profit_tone,
            ),
        ]
    )

    col_left, col_right = st.columns([1.2, 1.0], gap="medium")

    with col_left:
        with st.container(border=True):
            card_header(
                "Net Profit Across Risk Cutoffs",
                f"Best Cutoff: {optimal['cutoff']*100:.1f}% (green) · Break-Even: {optimal['breakeven_pd']*100:.1f}% (amber) · Selected: {pd_cutoff_pct:.1f}% (red)",
            )
            fig_prof = go.Figure()
            fig_prof.add_trace(
                go.Scatter(
                    x=curve_df["cutoff"] * 100.0,
                    y=curve_df["net_expected_profit"] / 1e6,
                    mode="lines",
                    name="Model Expected Profit (M)",
                    line=dict(color=p["primary"], width=2.6),
                    fill="tozeroy",
                    fillcolor=p["fill_area"],
                )
            )
            fig_prof.add_trace(
                go.Scatter(
                    x=curve_df["cutoff"] * 100.0,
                    y=curve_df["realized_net_profit"] / 1e6,
                    mode="lines",
                    name="Actual Backtest Profit (M)",
                    line=dict(color=p["green"], width=2.2, dash="dot"),
                )
            )
            fig_prof.add_vline(x=optimal["cutoff"] * 100.0, line_dash="dash", line_color=p["green"])
            fig_prof.add_vline(x=optimal["breakeven_pd"] * 100.0, line_dash="dot", line_color=p["amber"])
            fig_prof.add_vline(x=pd_cutoff_pct, line_dash="solid", line_color=p["crimson"])
            plotly_banking_layout(fig_prof, height=320)
            fig_prof.update_xaxes(title_text="Max Risk Allowed (%)")
            fig_prof.update_yaxes(title_text="Net Profit (Million)")
            st.plotly_chart(fig_prof, width="stretch", config=PLOTLY_CONFIG)

    with col_right:
        with st.container(border=True):
            card_header("Approval Volume vs. Default Rate", "Higher cutoff approves more loans (navy) but raises defaults (red)")
            fig_tr = go.Figure()
            fig_tr.add_trace(
                go.Scatter(
                    x=curve_df["cutoff"] * 100.0,
                    y=curve_df["approval_rate_pct"],
                    name="Approved %",
                    line=dict(color=p["primary"], width=2.4),
                )
            )
            fig_tr.add_trace(
                go.Scatter(
                    x=curve_df["cutoff"] * 100.0,
                    y=curve_df["approved_bad_rate_pct"],
                    name="Approved Default %",
                    line=dict(color=p["crimson"], width=2.4),
                    yaxis="y2",
                )
            )
            fig_tr.add_vline(x=pd_cutoff_pct, line_dash="solid", line_color=p["secondary"], opacity=0.7)
            plotly_banking_layout(fig_tr, height=320)
            fig_tr.update_layout(
                yaxis=dict(title="Approved %", showgrid=True, gridcolor=p["grid"]),
                yaxis2=dict(title="Approved Default %", overlaying="y", side="right", showgrid=False),
            )
            fig_tr.update_xaxes(title_text="Max Risk Allowed (%)")
            st.plotly_chart(fig_tr, width="stretch", config=PLOTLY_CONFIG)

    with st.container(border=True):
        card_header("Approval Summary by Risk Grade", "Grade A (safest) to Grade E (riskiest) at selected cutoff")
        grade_df = scored[["risk_grade", "pd_calibrated", "TARGET"]].copy()
        grade_df["ead"] = ead_vec
        grade_df["expected_loss"] = grade_df["pd_calibrated"] * (lgd_pct / 100.0) * grade_df["ead"]
        grade_df["decision"] = grade_df["pd_calibrated"].map(
            lambda p: "APPROVE" if p <= (pd_cutoff_pct / 100.0) else "DECLINE"
        )
        grade_summary = (
            grade_df.groupby(["risk_grade", "decision"], observed=False)
            .agg(
                Loans=("pd_calibrated", "count"),
                Mean_PD=("pd_calibrated", lambda s: round(100.0 * s.mean(), 2)),
                Actual_Bad=("TARGET", lambda s: round(100.0 * s.mean(), 2)),
                Loan_Value_M=("ead", lambda s: round(s.sum() / 1e6, 1)),
                Expected_Loss_M=("expected_loss", lambda s: round(s.sum() / 1e6, 1)),
            )
            .reset_index()
            .rename(
                columns={
                    "risk_grade": "Risk Grade",
                    "decision": "Decision",
                    "Mean_PD": "Predicted Risk",
                    "Actual_Bad": "Actual Default",
                    "Loan_Value_M": "Loan Value (M)",
                    "Expected_Loss_M": "Expected Loss (M)",
                }
            )
        )
        st.dataframe(
            grade_summary,
            width="stretch",
            hide_index=True,
            column_config={
                "Loans": st.column_config.NumberColumn(format="%d"),
                "Predicted Risk": st.column_config.ProgressColumn(min_value=0.0, max_value=40.0, format="%.2f%%"),
                "Actual Default": st.column_config.NumberColumn(format="%.2f%%"),
                "Loan Value (M)": st.column_config.NumberColumn(format="%.1f"),
                "Expected Loss (M)": st.column_config.NumberColumn(format="%.1f"),
            },
        )

    with st.expander("Quick Guide: How Profit Math Works", expanded=False):
        st.markdown(
            "- **Net Profit:** `(Interest Earned - Funding Cost) on Repaid Loans` minus `Loss on Defaulted Loans` minus `Processing Cost`.\n"
            "- **Break-Even Limit:** Beyond this risk level, default losses exceed interest profit—so approving lowers total profit.\n"
            "- **Model vs. Actual Lines:** Dotted green line uses real observed defaults (`TARGET`), confirming the profit peak is genuine."
        )
