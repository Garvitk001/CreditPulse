"""Tab 2: Behavioral Early-Warning Queue & Historical 4x4 DPD Roll-Rate Matrix."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.data_loader import load_scored_portfolio, load_table
from app.styles import BORDER, CRIMSON, NAVY, SLATE, plotly_banking_layout, render_kpi_strip


def _build_trigger_label(df: pd.DataFrame) -> pd.Series:
    parts = []
    for col, code in [
        ("ews_r1_bureau_stress", "R1"),
        ("ews_r2_inst_slippage", "R2"),
        ("ews_r3_card_util_spike", "R3"),
        ("ews_r4_card_atm_draw", "R4"),
    ]:
        parts.append(df[col].map(lambda v, c=code: c if v == 1 else ""))
    joined = pd.concat(parts, axis=1).apply(lambda r: ", ".join([x for x in r if x]), axis=1)
    return joined.replace("", "None")


def render_tab_ews() -> None:
    scored = load_scored_portfolio().copy()
    ews_test = load_table("ews_rule_summary_test")
    ews_full = load_table("ews_rule_summary")
    roll_rates = load_table("roll_rates")

    scored["triggers"] = _build_trigger_label(scored)
    flagged_all = scored[scored["ews_any_flag"] == 1]

    any_row = ews_test[ews_test["rule_code"] == "ANY_EWS_RULE"].iloc[0]
    r2_row = ews_test[ews_test["rule_code"] == "R2_INST_SLIPPAGE"].iloc[0]

    render_kpi_strip(
        [
            (
                "Flagged Test Accounts",
                f"{len(flagged_all):,}",
                f"{100.0 * len(flagged_all) / len(scored):.2f}% of holdout book (N={len(scored):,})",
            ),
            (
                "Flagged Observed Bad Rate",
                f"{float(any_row['flagged_bad_rate_pct']):.2f}%",
                f"vs {float(any_row['eligible_baseline_bad_rate_pct']):.2f}% holdout baseline",
            ),
            (
                "Holdout EWS Risk Lift",
                f"{float(any_row['risk_lift_vs_eligible']):.2f}x",
                "Consistent across all 4 distress rules (Holdout)",
            ),
            (
                "Highest-Lift Rule (R2)",
                f"{float(r2_row['flagged_bad_rate_pct']):.2f}%",
                f"{float(r2_row['risk_lift_vs_eligible']):.2f}x lift on prior EMI borrowers (Holdout)",
            ),
            (
                "Multi-Rule Escalations",
                f"{int((scored['ews_flag_count'] >= 2).sum()):,}",
                "Holdout accounts triggering 2+ distress flags",
            ),
        ]
    )

    st.markdown(
        '<div class="cp-note"><strong>Plain-English Summary:</strong> Deterministic red-flag rules spot distressed borrowers early (high card usage jumps, ATM cash withdrawals, overdue external loans, or repeated late EMIs) at <strong>2.21x</strong> normal portfolio default risk.</div>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="cp-section-title">Early-Warning Rule Performance & Eligible Population Coverage</div>', unsafe_allow_html=True)
    scope_choice = st.radio(
        "Rule Summary Scope",
        ["Holdout Test Split (N=46,127 — matches Alert Queue below)", "Full Feature Warehouse (N=307,511)"],
        horizontal=True,
    )
    ews_summary = ews_test if scope_choice.startswith("Holdout") else ews_full
    disp_ews = ews_summary.rename(
        columns={
            "rule_code": "Rule Code",
            "description": "Definition",
            "eligible_count": "Eligible N",
            "eligible_coverage_pct": "Coverage %",
            "flagged_count": "Flagged N",
            "flagged_pct_of_eligible": "Hit Rate %",
            "eligible_baseline_bad_rate_pct": "Baseline Bad %",
            "flagged_bad_rate_pct": "Flagged Bad %",
            "risk_lift_vs_eligible": "Risk Lift",
        }
    )
    st.dataframe(disp_ews, width="stretch", hide_index=True)

    # Filter bar
    f1, f2, f3, f4 = st.columns([1.4, 1.1, 1.0, 1.0])
    with f1:
        rule_filter = st.selectbox(
            "Filter by Rule Trigger",
            [
                "Any EWS Rule (R1-R4)",
                "R1: Bureau Overdue / Stacking",
                "R2: Installment Slippage",
                "R3: Card Utilization Spike",
                "R4: Card ATM Cash Drawdown",
                "2+ Concurrent Rules",
            ],
        )
    with f2:
        segment_filter = st.selectbox("Customer Segment", ["All Segments", "Thin-File (NTC)", "Has Card History", "Thick-File"])
    with f3:
        min_pd = st.slider("Min Calibrated PD (%)", min_value=0, max_value=40, value=8, step=1)
    with f4:
        max_rows = st.selectbox("Queue Display Limit", [50, 150, 500], index=1)

    mask = scored["pd_calibrated"] >= (min_pd / 100.0)
    if rule_filter == "Any EWS Rule (R1-R4)":
        mask &= scored["ews_any_flag"] == 1
    elif rule_filter.startswith("R1"):
        mask &= scored["ews_r1_bureau_stress"] == 1
    elif rule_filter.startswith("R2"):
        mask &= scored["ews_r2_inst_slippage"] == 1
    elif rule_filter.startswith("R3"):
        mask &= scored["ews_r3_card_util_spike"] == 1
    elif rule_filter.startswith("R4"):
        mask &= scored["ews_r4_card_atm_draw"] == 1
    else:
        mask &= scored["ews_flag_count"] >= 2

    if segment_filter == "Thin-File (NTC)":
        mask &= scored["is_thin_file"] == 1
    elif segment_filter == "Has Card History":
        mask &= scored["has_card_history"] == 1
    elif segment_filter == "Thick-File":
        mask &= scored["is_thin_file"] == 0

    queue_df = scored.loc[mask].sort_values(["ews_flag_count", "pd_calibrated"], ascending=[False, False]).copy()

    left_q, right_roll = st.columns([1.35, 1.0], gap="medium")

    with left_q:
        st.markdown(f'<div class="cp-section-title">Risk Ops Alert Queue ({len(queue_df):,} Matching Accounts)</div>', unsafe_allow_html=True)
        if queue_df.empty:
            st.info("No accounts match the active filter combination. Lower Min PD or broaden the rule filter.")
        else:
            ledger = queue_df.head(max_rows)[
                [
                    "SK_ID_CURR",
                    "pd_calibrated",
                    "risk_grade",
                    "triggers",
                    "AMT_CREDIT",
                    "bureau_total_overdue",
                    "cc_util_last_3m_max",
                    "inst_max_dpd_6m",
                    "top_reason_1",
                ]
            ].copy()
            ledger["pd_calibrated"] = (ledger["pd_calibrated"] * 100.0).round(2)
            ledger["cc_util_last_3m_max"] = (ledger["cc_util_last_3m_max"] * 100.0).round(1)
            ledger["risk_grade"] = ledger["risk_grade"].astype(str).str[0]
            ledger = ledger.rename(
                columns={
                    "SK_ID_CURR": "Customer ID",
                    "pd_calibrated": "Cal PD %",
                    "risk_grade": "Grade",
                    "triggers": "Rules",
                    "AMT_CREDIT": "Exposure (MU)",
                    "bureau_total_overdue": "Bureau Overdue",
                    "cc_util_last_3m_max": "Card Util %",
                    "inst_max_dpd_6m": "Max DPD 6m",
                    "top_reason_1": "Primary SHAP Driver",
                }
            )
            st.dataframe(ledger, width="stretch", hide_index=True, height=340)

            csv_bytes = queue_df[
                [
                    "SK_ID_CURR",
                    "pd_calibrated",
                    "risk_grade",
                    "triggers",
                    "AMT_CREDIT",
                    "bureau_total_overdue",
                    "cc_util_last_3m_max",
                    "inst_max_dpd_6m",
                    "top_reason_1",
                    "top_reason_2",
                ]
            ].to_csv(index=False).encode("utf-8")
            st.download_button(
                label=f"Export Filtered Alert Queue CSV ({len(queue_df):,} rows)",
                data=csv_bytes,
                file_name="creditpulse_ews_alert_queue.csv",
                mime="text/csv",
            )

    with right_roll:
        st.markdown('<div class="cp-section-title">4x4 Late-Payment Migration Matrix (DPD Roll-Rate)</div>', unsafe_allow_html=True)
        st.caption("Month (t) -> Month (t+1) transitions across 3.74M card snapshots: shows how many borrowers recover vs. roll into 60+ days overdue.")
        bucket_order = ["0_Current (0 DPD)", "1_1-30 DPD", "2_31-60 DPD", "3_60+ DPD"]
        clean_labels = ["Current (0)", "1-30 DPD", "31-60 DPD", "60+ DPD"]
        piv_pct = roll_rates.pivot(index="from_bucket", columns="to_bucket", values="transition_pct").reindex(
            index=bucket_order, columns=bucket_order
        ).fillna(0.0)
        piv_cnt = roll_rates.pivot(index="from_bucket", columns="to_bucket", values="transition_count").reindex(
            index=bucket_order, columns=bucket_order
        ).fillna(0)

        txt = []
        for r in range(4):
            row_t = []
            for c in range(4):
                row_t.append(f"{piv_pct.iloc[r, c]:.2f}%<br>({int(piv_cnt.iloc[r, c]):,})")
            txt.append(row_t)

        fig_rr = go.Figure(
            data=go.Heatmap(
                z=piv_pct.to_numpy(),
                x=clean_labels,
                y=clean_labels,
                text=txt,
                texttemplate="%{text}",
                textfont=dict(size=10),
                colorscale=[[0.0, "#F8FAFC"], [0.45, "#CBD5E1"], [1.0, NAVY]],
                showscale=False,
            )
        )
        plotly_banking_layout(fig_rr, "", height=350)
        fig_rr.update_xaxes(title_text="Next Month Bucket (t+1)")
        fig_rr.update_yaxes(title_text="Prior Month Bucket (t)", autorange="reversed", showgrid=False)
        st.plotly_chart(fig_rr, width="stretch")
        st.markdown(
            '<div class="cp-note">Collections Insight: Cure rate drops from <strong>58.86%</strong> at 1-30 DPD to <strong>24.43%</strong> at 31-60 DPD, where <strong>52.45%</strong> roll forward into 60+ DPD.</div>',
            unsafe_allow_html=True,
        )
