"""Tab 1: Executive Portfolio MIS, Calibration, Thin-File Risk & Governance."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.data_loader import load_model_metrics, load_scored_portfolio, load_table, load_warehouse_audit
from app.styles import CRIMSON, GREEN, MUTED, NAVY, SLATE, plotly_banking_layout, render_kpi_strip


def render_tab_mis() -> None:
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
    psi_status = "PASS (<0.10)" if psi_val < 0.10 else "MONITOR"

    render_kpi_strip(
        [
            (
                "Unseen Test Exposure (EAD)",
                f"{total_ead_test / 1e9:.2f}B MU",
                f"{len(scored):,} unseen loans (of {int(wh_int['master_rows']):,} total)",
            ),
            (
                "Observed Default Rate",
                f"{cal_m['actual_bad_rate_pct']:.2f}%",
                f"{int(scored['TARGET'].sum()):,} actual defaults in test set",
            ),
            (
                "Predicted Default Rate (PD)",
                f"{cal_m['mean_pred_pd_pct']:.2f}%",
                f"AUC {cal_m['roc_auc']:.3f} | Gap (KS) {cal_m['ks_stat']*100:.1f}% | Gini {cal_m['gini']:.3f}",
            ),
            (
                "Top-20% Risk Capture",
                f"{champ['top2_decile_capture_pct']:.2f}%",
                f"Riskiest 10% tier = {deciles.loc[deciles['decile'] == 1, 'lift'].iloc[0]:.2f}x avg risk",
            ),
            (
                "Model Drift Check (PSI)",
                f"{psi_val:.5f}",
                f"Status: {psi_status} (Score shift check)",
            ),
        ]
    )

    st.markdown(
        '<div class="cp-note"><strong>Plain-English Summary:</strong> On 46,127 unseen loans, our model predicts an <strong>8.03%</strong> average default rate (matching the actual <strong>8.07%</strong>) and catches <strong>56.34%</strong> of all defaults inside the riskiest 20% of applicants.</div>',
        unsafe_allow_html=True,
    )

    col_left, col_right = st.columns(2, gap="medium")

    # Left: Income Tier x DTI Heatmap with N < 30 suppression indicator
    with col_left:
        st.markdown('<div class="cp-section-title">Portfolio Default Rate Heatmap (Income Tier x Debt-to-Income — Full Book N=307,511)</div>', unsafe_allow_html=True)
        st.caption("Darker red = higher default rate. Cells with fewer than 30 accounts (N < 30) show 'Low N' so tiny samples never mislead.")
        inc_dti = mis_seg[mis_seg["segment_type"] == "Income_x_DTI"].copy()
        inc_order = ["Q1_Low", "Q2_LowerMid", "Q3_UpperMid", "Q4_High"]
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
                    row_txt.append(f"{rate_val:.2f}%<br>(n={int(n_val):,})")
            text_labels.append(row_txt)

        fig_hm = go.Figure(
            data=go.Heatmap(
                z=z_vals,
                x=dti_order,
                y=inc_order,
                text=text_labels,
                texttemplate="%{text}",
                textfont=dict(size=10),
                colorscale=[[0.0, "#F1F5F9"], [0.5, "#CBD5E1"], [1.0, "#B91C1C"]],
                hoverongaps=False,
                colorbar=dict(title="Bad %", thickness=12),
            )
        )
        plotly_banking_layout(fig_hm, "", height=330)
        fig_hm.update_yaxes(showgrid=False, autorange="reversed")
        st.plotly_chart(fig_hm, width="stretch")

    # Right: Decile Lift & Calibration Verification
    with col_right:
        st.markdown('<div class="cp-section-title">Risk Ranking & Prediction Alignment (Holdout Test N=46,127)</div>', unsafe_allow_html=True)
        st.caption("D1 (riskiest 10%) down to D10 (safest 10%). Navy bars = actual defaults; red line = model predicted default probability.")
        fig_dec = go.Figure()
        fig_dec.add_trace(
            go.Bar(
                x=[f"D{d}" for d in deciles["decile"]],
                y=deciles["actual_bad_rate_pct"],
                name="Observed Bad Rate (%)",
                marker_color=NAVY,
                opacity=0.88,
            )
        )
        fig_dec.add_trace(
            go.Scatter(
                x=[f"D{d}" for d in deciles["decile"]],
                y=deciles["mean_pred_pd_pct"],
                name="Calibrated Mean PD (%)",
                mode="lines+markers",
                line=dict(color=CRIMSON, width=2.2),
                marker=dict(size=6, color=CRIMSON),
            )
        )
        plotly_banking_layout(fig_dec, "", height=330)
        fig_dec.update_yaxes(title_text="Default Rate / PD (%)")
        st.plotly_chart(fig_dec, width="stretch")

    col_c1, col_c2 = st.columns(2, gap="medium")

    # Left: Card Utilization & Thin-File Cohort Isolation
    with col_c1:
        st.markdown('<div class="cp-section-title">Card Usage & Thin-File Separation (Full Book N=307,511)</div>', unsafe_allow_html=True)
        st.caption("Borrowers with No Card History (11.0% thin-file default) are kept strictly separate from 0-30% Low Usage (5.6%).")
        cc_seg = mis_seg[mis_seg["segment_type"] == "Card_Utilization_Cohort"].copy()
        bucket_order = [
            "0-30% Util",
            "30-60% Util",
            "60-85% Util",
            ">85% Util",
            "Card History (Inactive >3m / Zero Limit)",
            "No Card History",
        ]
        short_labels = {
            "0-30% Util": "0-30% Util",
            "30-60% Util": "30-60% Util",
            "60-85% Util": "60-85% Util",
            ">85% Util": ">85% Util",
            "Card History (Inactive >3m / Zero Limit)": "Inactive/Zero Lim",
            "No Card History": "No Card History",
        }
        fig_cc = go.Figure()
        for seg_name, bar_color in [("Thick-File", SLATE), ("Thin-File", CRIMSON)]:
            sub = cc_seg[cc_seg["dim_2"] == seg_name].set_index("dim_1").reindex(bucket_order)
            fig_cc.add_trace(
                go.Bar(
                    x=[short_labels[b] for b in bucket_order],
                    y=sub["bad_rate_pct"],
                    name=seg_name,
                    marker_color=bar_color,
                )
            )
        plotly_banking_layout(fig_cc, "", height=320)
        fig_cc.update_layout(barmode="group")
        fig_cc.update_yaxes(title_text="Observed Bad Rate (%)")
        st.plotly_chart(fig_cc, width="stretch")

    # Right: Model Benchmark & Governance Tables
    with col_c2:
        st.markdown('<div class="cp-section-title">Model Benchmark, Segment Parity & Top IV Drivers (Holdout N=46,127)</div>', unsafe_allow_html=True)
        bench_df = pd.DataFrame(
            [
                {
                    "Model": "Challenger: WoE LogReg (Uncalibrated)",
                    "ROC-AUC": chall["uncalibrated_test"]["roc_auc"],
                    "KS": chall["uncalibrated_test"]["ks_stat"],
                    "Gini": chall["uncalibrated_test"]["gini"],
                    "Brier": chall["uncalibrated_test"]["brier_score"],
                    "Mean PD %": chall["uncalibrated_test"]["mean_pred_pd_pct"],
                },
                {
                    "Model": "Challenger: WoE LogReg (Platt Cal)",
                    "ROC-AUC": chall["calibrated_test"]["roc_auc"],
                    "KS": chall["calibrated_test"]["ks_stat"],
                    "Gini": chall["calibrated_test"]["gini"],
                    "Brier": chall["calibrated_test"]["brier_score"],
                    "Mean PD %": chall["calibrated_test"]["mean_pred_pd_pct"],
                },
                {
                    "Model": "Champion: LightGBM (Platt Cal)",
                    "ROC-AUC": cal_m["roc_auc"],
                    "KS": cal_m["ks_stat"],
                    "Gini": cal_m["gini"],
                    "Brier": cal_m["brier_score"],
                    "Mean PD %": cal_m["mean_pred_pd_pct"],
                },
            ]
        )
        st.dataframe(bench_df, width="stretch", hide_index=True)

        tab_seg, tab_psi, tab_iv = st.tabs(["Segment & Fair-Lending Audit", "PSI / CSI Drift", "Top 12 WoE/IV Features"])
        with tab_seg:
            show_seg = seg_audit.rename(
                columns={
                    "segment": "Segment",
                    "n_accounts": "Count",
                    "approval_rate_at_10pct_cutoff": "Appr@10%",
                    "roc_auc": "AUC",
                    "ks_stat": "KS",
                    "mean_pred_pd_pct": "Pred PD%",
                    "actual_bad_rate_pct": "Actual Bad%",
                }
            )[["Segment", "Count", "Appr@10%", "AUC", "KS", "Pred PD%", "Actual Bad%"]]
            st.dataframe(show_seg, width="stretch", hide_index=True)
        with tab_psi:
            st.markdown(
                '<div class="cp-note"><strong>Governance Note:</strong> Score PSI (<code>0.00009</code>) compares stratified Train vs. Holdout splits from the same anonymized period. In monthly Out-of-Time (OOT) production, macroeconomic shifts typically move PSI toward <code>0.05-0.25</code>.</div>',
                unsafe_allow_html=True,
            )
            st.dataframe(psi_df, width="stretch", hide_index=True)
        with tab_iv:
            top_iv = woe_iv.head(12)[["feature", "dtype", "n_bins", "missing_pct_train", "iv", "iv_strength"]].rename(
                columns={
                    "feature": "Feature",
                    "dtype": "Type",
                    "n_bins": "Bins",
                    "missing_pct_train": "Missing %",
                    "iv": "IV",
                    "iv_strength": "Predictive Power",
                }
            )
            st.dataframe(top_iv, width="stretch", hide_index=True)
