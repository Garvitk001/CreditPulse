"""Tab 2: Early Warnings & Late-Payment Migration."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.data_loader import load_scored_portfolio, load_table
from app.styles import PLOTLY_CONFIG, card_header, get_palette, plotly_banking_layout, render_kpi_strip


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
    p = get_palette()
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
                "Flagged Loans",
                f"{len(flagged_all):,}",
                f"{100.0 * len(flagged_all) / len(scored):.1f}% of test loans",
                "Alerted",
                "amber",
            ),
            (
                "Flagged Default Rate",
                f"{float(any_row['flagged_bad_rate_pct']):.1f}%",
                f"vs {float(any_row['eligible_baseline_bad_rate_pct']):.1f}% overall avg",
                "High Risk",
                "red",
            ),
            (
                "Extra Risk (Lift)",
                f"{float(any_row['risk_lift_vs_eligible']):.2f}x",
                "More likely to default",
                "Validated",
                "green",
            ),
            (
                "Strongest Alert (R2)",
                f"{float(r2_row['flagged_bad_rate_pct']):.1f}%",
                f"Late EMIs ({float(r2_row['risk_lift_vs_eligible']):.2f}x risk)",
                "Top Signal",
                "red",
            ),
            (
                "2+ Alerts Together",
                f"{int((scored['ews_flag_count'] >= 2).sum()):,}",
                "Highest-priority review queue",
                "Urgent",
                "red",
            ),
        ]
    )

    with st.container(border=True):
        h_left, h_right = st.columns([1.4, 1.0])
        with h_left:
            card_header("Early-Warning Red-Flag Rules", "Deterministic risk triggers evaluated across eligible populations")
        with h_right:
            scope_choice = st.selectbox(
                "Dataset Scope",
                ["Test Cohort (46,127 loans — matches queue below)", "All Applications (307,511 loans)"],
                label_visibility="collapsed",
            )
        ews_summary = ews_test if scope_choice.startswith("Test") else ews_full

        rule_names = {
            "R1_BUREAU_OVERDUE_STACK": "R1: External Overdue / Loan Stacking",
            "R2_INST_SLIPPAGE": "R2: Late or Underpaid EMIs",
            "R3_CARD_UTIL_SPIKE": "R3: Sudden Card Usage Spike (>85%)",
            "R4_CARD_ATM_DRAW": "R4: High Card ATM Cash Draws (>30%)",
            "ANY_EWS_RULE": "Any Red Flag Triggered",
        }
        disp_ews = ews_summary.copy()
        disp_ews["rule_code"] = disp_ews["rule_code"].map(lambda c: rule_names.get(c, c))
        disp_ews = disp_ews[
            ["rule_code", "eligible_coverage_pct", "flagged_count", "eligible_baseline_bad_rate_pct", "flagged_bad_rate_pct", "risk_lift_vs_eligible"]
        ].rename(
            columns={
                "rule_code": "Warning Rule",
                "eligible_coverage_pct": "Coverage",
                "flagged_count": "Flagged",
                "eligible_baseline_bad_rate_pct": "Normal Bad",
                "flagged_bad_rate_pct": "Flagged Bad",
                "risk_lift_vs_eligible": "Risk Lift",
            }
        )
        st.dataframe(
            disp_ews,
            width="stretch",
            hide_index=True,
            column_config={
                "Coverage": st.column_config.NumberColumn(format="%.1f%%"),
                "Flagged": st.column_config.NumberColumn(format="%d"),
                "Normal Bad": st.column_config.NumberColumn(format="%.2f%%"),
                "Flagged Bad": st.column_config.NumberColumn(format="%.2f%%"),
                "Risk Lift": st.column_config.ProgressColumn(min_value=0.0, max_value=3.0, format="%.2fx"),
            },
        )

    f1, f2, f3, f4 = st.columns([1.3, 1.1, 1.0, 0.9])
    with f1:
        rule_filter = st.selectbox(
            "Filter by Alert",
            [
                "Any Alert (R1-R4)",
                "R1: External Overdue / Stacking",
                "R2: Late / Short EMIs",
                "R3: Card Spike (>85%)",
                "R4: ATM Cash Withdrawal",
                "2+ Alerts Together",
            ],
        )
    with f2:
        segment_filter = st.selectbox("Customer Type", ["All Customers", "New to Credit (Thin-File)", "Cardholders", "Has Credit File"])
    with f3:
        min_pd = st.slider("Min Risk Score (%)", min_value=0, max_value=40, value=8, step=1)
    with f4:
        max_rows = st.selectbox("Rows Shown", [50, 150, 500], index=1)

    mask = scored["pd_calibrated"] >= (min_pd / 100.0)
    if rule_filter == "Any Alert (R1-R4)":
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

    if segment_filter == "New to Credit (Thin-File)":
        mask &= scored["is_thin_file"] == 1
    elif segment_filter == "Cardholders":
        mask &= scored["has_card_history"] == 1
    elif segment_filter == "Has Credit File":
        mask &= scored["is_thin_file"] == 0

    queue_df = scored.loc[mask].sort_values(["ews_flag_count", "pd_calibrated"], ascending=[False, False]).copy()

    left_q, right_roll = st.columns([1.3, 1.0], gap="medium")

    with left_q:
        with st.container(border=True):
            card_header(f"Flagged Accounts Queue ({len(queue_df):,})", "Sorted by concurrent alerts and predicted default risk")
            if queue_df.empty:
                st.info("No accounts match these filters. Try lowering Min Risk Score.")
            else:
                ledger = queue_df.head(max_rows)[
                    ["SK_ID_CURR", "pd_calibrated", "risk_grade", "triggers", "AMT_CREDIT", "top_reason_1"]
                ].copy()
                ledger["pd_calibrated"] = (ledger["pd_calibrated"] * 100.0).round(1)
                ledger["risk_grade"] = ledger["risk_grade"].astype(str).str[0]
                ledger["top_reason_1"] = ledger["top_reason_1"].astype(str).str.replace(r"\s*\([+-]?[\d.]+\)$", "", regex=True)
                ledger = ledger.rename(
                    columns={
                        "SK_ID_CURR": "Customer ID",
                        "pd_calibrated": "Risk %",
                        "risk_grade": "Grade",
                        "triggers": "Alerts",
                        "AMT_CREDIT": "Loan Amount",
                        "top_reason_1": "Main Risk Reason",
                    }
                )
                st.dataframe(
                    ledger,
                    width="stretch",
                    hide_index=True,
                    height=310,
                    column_config={
                        "Risk %": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.1f%%"),
                        "Loan Amount": st.column_config.NumberColumn(format="%d"),
                    },
                )

                csv_bytes = queue_df[
                    ["SK_ID_CURR", "pd_calibrated", "risk_grade", "triggers", "AMT_CREDIT", "bureau_total_overdue", "cc_util_last_3m_max", "inst_max_dpd_6m", "top_reason_1"]
                ].to_csv(index=False).encode("utf-8")
                st.download_button(
                    label=f"Download Flagged Queue CSV ({len(queue_df):,} rows)",
                    data=csv_bytes,
                    file_name="creditpulse_flagged_queue.csv",
                    mime="text/csv",
                )

    with right_roll:
        with st.container(border=True):
            card_header("How Late Payers Slip Month-to-Month", "At 31-60 days late, only 24.4% recover and 52.5% hit 60+ overdue")
            bucket_order = ["0_Current (0 DPD)", "1_1-30 DPD", "2_31-60 DPD", "3_60+ DPD"]
            clean_labels = ["On Time", "1-30d Late", "31-60d Late", "60+d Late"]
            piv_pct = roll_rates.pivot(index="from_bucket", columns="to_bucket", values="transition_pct").reindex(
                index=bucket_order, columns=bucket_order
            ).fillna(0.0)
            piv_cnt = roll_rates.pivot(index="from_bucket", columns="to_bucket", values="transition_count").reindex(
                index=bucket_order, columns=bucket_order
            ).fillna(0)

            txt = [[f"{piv_pct.iloc[r, c]:.1f}%<br>({int(piv_cnt.iloc[r, c]):,})" for c in range(4)] for r in range(4)]

            fig_rr = go.Figure(
                data=go.Heatmap(
                    z=piv_pct.to_numpy(),
                    x=clean_labels,
                    y=clean_labels,
                    text=txt,
                    texttemplate="%{text}",
                    textfont=dict(size=10),
                    colorscale=[[0.0, p["heat_low"]], [0.45, p["heat_mid"]], [1.0, p["primary"]]],
                    showscale=False,
                )
            )
            plotly_banking_layout(fig_rr, height=345)
            fig_rr.update_xaxes(title_text="Next Month Status")
            fig_rr.update_yaxes(title_text="Current Month Status", autorange="reversed", showgrid=False)
            st.plotly_chart(fig_rr, width="stretch", config=PLOTLY_CONFIG)

    with st.expander("Quick Guide: Simple Meaning of Terms", expanded=False):
        st.markdown(
            "- **Risk Lift:** How many times more likely flagged customers are to default compared to normal.\n"
            "- **Coverage %:** Share of customers who actually have that data (e.g., only 28% hold credit cards).\n"
            "- **DPD (Days Past Due):** Number of days an EMI payment is overdue."
        )
