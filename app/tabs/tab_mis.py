"""Tab 1: Portfolio Overview, Default Patterns & Model Accuracy."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.data_loader import load_model_metrics, load_scored_portfolio, load_table, load_warehouse_audit
from app.styles import PLOTLY_CONFIG, card_header, get_palette, plotly_banking_layout, render_kpi_strip


def render_tab_mis() -> None:
    p = get_palette()
    scored = load_scored_portfolio()
    metrics = load_model_metrics()
    audit = load_warehouse_audit()
    deciles = load_table("decile_lift")
    mis_seg = load_table("mis_segments")
    seg_audit = load_table("segment_fairness_audit")
    psi_df = load_table("psi_csi_monitor")
    woe_iv = load_table("woe_iv_summary")

    champ = metrics["champion_lightgbm"]
    chall = metrics["challenger_woe_logreg"]
    cal_m = champ["calibrated_test"]
    wh_int = audit["warehouse_integrity"]

    total_ead_test = float(scored["AMT_CREDIT"].sum())
    psi_val = float(champ["score_psi"])
    psi_status = "Stable" if psi_val < 0.10 else "Monitor"

    render_kpi_strip(
        [
            (
                "Unseen Loans Tested",
                f"{len(scored):,}",
                f"{total_ead_test / 1e9:.2f}B value (of {int(wh_int['master_rows']):,} total)",
                "15% Holdout",
                "neutral",
            ),
            (
                "Actual Defaults",
                f"{cal_m['actual_bad_rate_pct']:.2f}%",
                f"{int(scored['TARGET'].sum()):,} borrowers defaulted",
                "Observed",
                "amber",
            ),
            (
                "Model Prediction (PD)",
                f"{cal_m['mean_pred_pd_pct']:.2f}%",
                f"AUC {cal_m['roc_auc']:.3f} · KS {cal_m['ks_stat']:.2f}",
                "Calibrated",
                "green",
            ),
            (
                "Top 20% Catch Rate",
                f"{champ['top2_decile_capture_pct']:.1f}%",
                "Defaults caught in riskiest 20%",
                f"{deciles.loc[deciles['decile'] == 1, 'lift'].iloc[0]:.1f}x Top Lift",
                "green",
            ),
            (
                "Score Drift (PSI)",
                psi_status,
                f"PSI {psi_val:.5f} (<0.10 = safe)",
                "Pass",
                "green" if psi_val < 0.10 else "amber",
            ),
        ]
    )

    col_left, col_right = st.columns(2, gap="medium")

    with col_left:
        with st.container(border=True):
            card_header("Where Defaults Concentrate", "Default rate by income group and EMI burden (307,511 loans)")
            inc_dti = mis_seg[mis_seg["segment_type"] == "Income_x_DTI"].copy()
            inc_order = ["Q1_Low", "Q2_LowerMid", "Q3_UpperMid", "Q4_High"]
            inc_labels = ["Low Income", "Lower-Mid", "Upper-Mid", "High Income"]
            dti_order = ["<12%", "12-20%", "20-30%", ">30%", "Missing"]

            piv_rate = inc_dti.pivot(index="dim_1", columns="dim_2", values="bad_rate_pct").reindex(index=inc_order, columns=dti_order)
            piv_n = inc_dti.pivot(index="dim_1", columns="dim_2", values="n_accounts").reindex(index=inc_order, columns=dti_order)
            piv_low = inc_dti.pivot(index="dim_1", columns="dim_2", values="low_sample_flag").reindex(index=inc_order, columns=dti_order)

            z_vals = piv_rate.where(~piv_low.fillna(True), np.nan).to_numpy()
            text_labels = []
            for r_idx in range(len(inc_order)):
                row_txt = []
                for c_idx in range(len(dti_order)):
                    n_val = piv_n.iloc[r_idx, c_idx]
                    rate_val = piv_rate.iloc[r_idx, c_idx]
                    is_low = bool(piv_low.iloc[r_idx, c_idx]) if pd.notna(piv_low.iloc[r_idx, c_idx]) else True
                    if pd.isna(n_val):
                        row_txt.append("N/A")
                    elif is_low:
                        row_txt.append(f"Low N<br>(n={int(n_val)})")
                    else:
                        row_txt.append(f"{rate_val:.1f}%<br>({int(n_val):,})")
                text_labels.append(row_txt)

            fig_hm = go.Figure(
                data=go.Heatmap(
                    z=z_vals,
                    x=dti_order,
                    y=inc_labels,
                    text=text_labels,
                    texttemplate="%{text}",
                    textfont=dict(size=10),
                    colorscale=[[0.0, p["heat_low"]], [0.5, p["heat_mid"]], [1.0, p["heat_high"]]],
                    hoverongaps=False,
                    showscale=False,
                )
            )
            plotly_banking_layout(fig_hm, height=300)
            fig_hm.update_xaxes(title_text="EMI as % of Income (DTI)")
            fig_hm.update_yaxes(showgrid=False, autorange="reversed")
            st.plotly_chart(fig_hm, width="stretch", config=PLOTLY_CONFIG)

    with col_right:
        with st.container(border=True):
            card_header("Does the Model Match Reality?", "D1 (riskiest 10%) to D10 (safest 10%) — predicted vs. actual defaults")
            fig_dec = go.Figure()
            fig_dec.add_trace(
                go.Bar(
                    x=[f"D{d}" for d in deciles["decile"]],
                    y=deciles["actual_bad_rate_pct"],
                    name="Actual Default %",
                    marker_color=p["primary"],
                    marker_cornerradius=4,
                    opacity=0.90,
                )
            )
            fig_dec.add_trace(
                go.Scatter(
                    x=[f"D{d}" for d in deciles["decile"]],
                    y=deciles["mean_pred_pd_pct"],
                    name="Model Predicted %",
                    mode="lines+markers",
                    line=dict(color=p["crimson"], width=2.4),
                    marker=dict(size=7, color=p["crimson"], line=dict(width=1.5, color=p["card"])),
                )
            )
            plotly_banking_layout(fig_dec, height=300)
            fig_dec.update_yaxes(title_text="Default Rate (%)")
            st.plotly_chart(fig_dec, width="stretch", config=PLOTLY_CONFIG)

    col_c1, col_c2 = st.columns(2, gap="medium")

    with col_c1:
        with st.container(border=True):
            card_header("Card Usage & New-to-Credit Risk", "Borrowers without cards (11% default) stay separate from low users (5.6%)")
            cc_seg = mis_seg[mis_seg["segment_type"] == "Card_Utilization_Cohort"].copy()
            bucket_order = [
                "0-30% Util",
                "30-60% Util",
                "60-85% Util",
                ">85% Util",
                "Card History (Inactive >3m / Zero Limit)",
                "No Card History",
            ]
            short_labels = ["0-30%", "30-60%", "60-85%", ">85%", "Inactive", "No Card"]
            fig_cc = go.Figure()
            for seg_name, disp_name, bar_color in [
                ("Thick-File", "Has Credit File", p["secondary"]),
                ("Thin-File", "New to Credit (Thin-File)", p["crimson"]),
            ]:
                sub = cc_seg[cc_seg["dim_2"] == seg_name].set_index("dim_1").reindex(bucket_order)
                fig_cc.add_trace(
                    go.Bar(
                        x=short_labels,
                        y=sub["bad_rate_pct"],
                        name=disp_name,
                        marker_color=bar_color,
                        marker_cornerradius=3,
                    )
                )
            plotly_banking_layout(fig_cc, height=300)
            fig_cc.update_layout(barmode="group")
            fig_cc.update_yaxes(title_text="Default Rate (%)")
            st.plotly_chart(fig_cc, width="stretch", config=PLOTLY_CONFIG)

        with st.expander("Quick Guide: Simple Meaning of Terms", expanded=False):
            st.markdown(
                "- **PD (Default Rate Prediction):** Chance (0–100%) a borrower defaults within 12 months.\n"
                "- **AUC / KS:** How well the model separates risky borrowers from safe ones (higher = better).\n"
                "- **PSI (Drift Check):** Checks if new borrowers differ from training data (`< 0.10` means safe).\n"
                "- **Thin-File:** Borrowers with little or no external credit bureau history."
            )

    with col_c2:
        with st.container(border=True):
            card_header("Model Benchmark & Fairness Audit", "LightGBM vs. baseline scorecard on 46,127 unseen loans")
            bench_df = pd.DataFrame(
                [
                    {
                        "Model": "Baseline LogReg (Raw)",
                        "AUC": chall["uncalibrated_test"]["roc_auc"],
                        "KS": chall["uncalibrated_test"]["ks_stat"],
                        "Error": chall["uncalibrated_test"]["brier_score"],
                        "Avg Pred": chall["uncalibrated_test"]["mean_pred_pd_pct"],
                    },
                    {
                        "Model": "Baseline LogReg (Calibrated)",
                        "AUC": chall["calibrated_test"]["roc_auc"],
                        "KS": chall["calibrated_test"]["ks_stat"],
                        "Error": chall["calibrated_test"]["brier_score"],
                        "Avg Pred": chall["calibrated_test"]["mean_pred_pd_pct"],
                    },
                    {
                        "Model": "Final LightGBM (Calibrated)",
                        "AUC": cal_m["roc_auc"],
                        "KS": cal_m["ks_stat"],
                        "Error": cal_m["brier_score"],
                        "Avg Pred": cal_m["mean_pred_pd_pct"],
                    },
                ]
            )
            st.dataframe(
                bench_df,
                width="stretch",
                hide_index=True,
                column_config={
                    "AUC": st.column_config.NumberColumn(format="%.4f"),
                    "KS": st.column_config.NumberColumn(format="%.4f"),
                    "Error": st.column_config.NumberColumn(format="%.4f"),
                    "Avg Pred": st.column_config.NumberColumn(format="%.2f%%"),
                },
            )

            tab_seg, tab_psi, tab_iv = st.tabs(["Customer Groups", "Drift Check (PSI)", "Top Risk Signals (IV)"])
            with tab_seg:
                show_seg = seg_audit.rename(
                    columns={
                        "segment": "Group",
                        "n_accounts": "Loans",
                        "approval_rate_at_10pct_cutoff": "Appr@10%",
                        "roc_auc": "AUC",
                        "mean_pred_pd_pct": "Pred",
                        "actual_bad_rate_pct": "Actual",
                    }
                )[["Group", "Loans", "Appr@10%", "AUC", "Pred", "Actual"]]
                st.dataframe(
                    show_seg,
                    width="stretch",
                    hide_index=True,
                    height=225,
                    column_config={
                        "Loans": st.column_config.NumberColumn(format="%d"),
                        "Appr@10%": st.column_config.NumberColumn(format="%.1f%%"),
                        "AUC": st.column_config.NumberColumn(format="%.3f"),
                        "Pred": st.column_config.NumberColumn(format="%.2f%%"),
                        "Actual": st.column_config.NumberColumn(format="%.2f%%"),
                    },
                )
            with tab_psi:
                st.dataframe(
                    psi_df.rename(columns={"metric_name": "Signal", "kind": "Type", "psi_csi_value": "Drift", "status": "Status"}),
                    width="stretch",
                    hide_index=True,
                    height=225,
                    column_config={"Drift": st.column_config.NumberColumn(format="%.5f")},
                )
            with tab_iv:
                top_iv = woe_iv.head(10)[["feature", "missing_pct_train", "iv", "iv_strength"]].rename(
                    columns={"feature": "Feature", "missing_pct_train": "Missing", "iv": "IV", "iv_strength": "Strength"}
                )
                st.dataframe(
                    top_iv,
                    width="stretch",
                    hide_index=True,
                    height=225,
                    column_config={
                        "Missing": st.column_config.NumberColumn(format="%.1f%%"),
                        "IV": st.column_config.ProgressColumn(min_value=0.0, max_value=0.7, format="%.3f"),
                    },
                )
