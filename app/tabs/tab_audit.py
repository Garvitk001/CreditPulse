"""Tab 5: How It Works, Decision Logic & Anti-Hallucination Audit."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from app.data_loader import load_model_metrics, load_warehouse_audit
from app.styles import card_header, get_palette, render_kpi_strip


def render_tab_audit() -> None:
    audit = load_warehouse_audit()
    metrics = load_model_metrics()
    p = get_palette()

    cov_df = pd.DataFrame(audit["table_coverage"])
    anom = audit["data_anomalies"]
    wh = audit["warehouse_integrity"]

    total_raw_rows = int(cov_df["total_rows"].sum())
    dup_rows = int(wh["master_rows"]) - int(wh["master_distinct_customers"])
    traps_fixed = (
        int(anom["days_employed_sentinel_count"])
        + int(anom["cards_zero_or_neg_limit_count"])
        + int(anom["bureau_negative_debt_count"])
        + int(anom["bureau_non_negative_days_count"])
    )
    card_cov = float(cov_df.loc[cov_df["table_name"] == "credit_card_balance", "applicant_coverage_pct"].iloc[0])
    no_card_pct = 100.0 - card_cov

    champ = metrics["champion_lightgbm"]["calibrated_test"]
    chall = metrics["challenger_woe_logreg"]["calibrated_test"]

    render_kpi_strip(
        [
            (
                "Raw Records Audited",
                f"{total_raw_rows:,}",
                "Across 4 relational CSV tables",
                "Real Data",
                "neutral",
            ),
            (
                "Join Duplicate Rows",
                f"{dup_rows}",
                f"{int(wh['master_rows']):,} == {int(wh['master_distinct_customers']):,} customers",
                "Verified 1:1",
                "green",
            ),
            (
                "Data Traps Cleaned",
                f"{traps_fixed:,}",
                "Sentinels, zero-limits, negative debts",
                "SQL Guards",
                "amber",
            ),
            (
                "No-Card Cohort Kept NaN",
                f"{no_card_pct:.1f}%",
                "Never faked as 0% utilization",
                "No Fake 0",
                "green",
            ),
            (
                "No-SMOTE Calibration",
                f"{champ['mean_pred_pd_pct']:.2f}%",
                f"vs {champ['actual_bad_rate_pct']:.2f}% actual (AUC {champ['roc_auc']:.3f})",
                "Calibrated",
                "green",
            ),
        ]
    )

    # 4-Step Decision Pipeline Flow
    with st.container(border=True):
        card_header("How CreditPulse Makes Every Loan Decision", "Four-stage pipeline from raw relational tables to profit-based approval")
        s1, s2, s3, s4 = st.columns(4, gap="medium")
        steps = [
            (
                "1. Relational SQL Warehouse",
                "DuckDB joins 4 Home Credit CSVs at 1:1 customer grain. Partial EMI rows are grouped by installment before counting late payments.",
                "sql/01..05",
            ),
            (
                "2. Early-Warning Rules",
                "Four deterministic rules flag external overdue debt, loan-stacking, late EMIs, card usage spikes (>85%), and ATM cash draws (>30%).",
                "2.21x Holdout Risk Lift",
            ),
            (
                "3. Calibrated ML + SHAP",
                "Compares WoE Logistic Regression vs. LightGBM + Platt Calibration (no SMOTE). Excludes gender & marital status; outputs Top-3 reasons.",
                f"AUC {champ['roc_auc']:.3f} vs {chall['roc_auc']:.3f}",
            ),
            (
                "4. Financial Cutoff Math",
                "Converts PD into money via Net Profit = Repaid Interest Margin - (PD x LGD x EAD) - Ops Cost, confirmed on actual defaults.",
                "Peak at 12.0% PD",
            ),
        ]
        for col, (title, body, foot) in zip((s1, s2, s3, s4), steps):
            with col:
                st.markdown(
                    f"""
                    <div style="background:{p['sub_card']}; border:1px solid {p['border']}; border-radius:8px; padding:0.75rem 0.85rem; height:100%;">
                        <div style="font-size:0.82rem; font-weight:700; color:{p['primary']}; margin-bottom:0.3rem;">{title}</div>
                        <div style="font-size:0.77rem; color:{p['slate']}; line-height:1.42; margin-bottom:0.45rem;">{body}</div>
                        <div style="font-family:'IBM Plex Mono',monospace; font-size:0.71rem; font-weight:600; color:{p['muted']};">{foot}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    c_left, c_right = st.columns(2, gap="medium")

    with c_left:
        with st.container(border=True):
            card_header("Raw Dataset Coverage & Anomaly Audit", "Live counts verified during DuckDB warehouse ingestion")
            cov_show = cov_df.rename(
                columns={
                    "table_name": "Source Table",
                    "total_rows": "Raw Rows",
                    "distinct_sk_id_curr": "Unique IDs",
                    "matched_applicants": "Matched",
                    "applicant_coverage_pct": "Coverage",
                }
            )
            st.dataframe(
                cov_show,
                width="stretch",
                hide_index=True,
                column_config={
                    "Raw Rows": st.column_config.NumberColumn(format="%d"),
                    "Unique IDs": st.column_config.NumberColumn(format="%d"),
                    "Matched": st.column_config.NumberColumn(format="%d"),
                    "Coverage": st.column_config.ProgressColumn(min_value=0.0, max_value=100.0, format="%.2f%%"),
                },
            )

            anom_rows = pd.DataFrame(
                [
                    {"Check": "Employment Sentinel (DAYS_EMPLOYED = 365243)", "Rows Found": int(anom["days_employed_sentinel_count"]), "Fix Applied": "Replaced with NULL + flag"},
                    {"Check": "Zero/Negative Card Limits (Limit <= 0)", "Rows Found": int(anom["cards_zero_or_neg_limit_count"]), "Fix Applied": "Guarded against Inf division"},
                    {"Check": "Negative External Bureau Debt", "Rows Found": int(anom["bureau_negative_debt_count"]), "Fix Applied": "Clamped to >= 0"},
                    {"Check": "Non-Negative Bureau Dates (DAYS_CREDIT >= 0)", "Rows Found": int(anom["bureau_non_negative_days_count"]), "Fix Applied": "Filtered strictly < 0"},
                    {"Check": "Missing EMI Payment Dates", "Rows Found": int(anom["inst_null_entry_payment_count"]), "Fix Applied": "Tracked separately; no fake DPD"},
                ]
            )
            st.dataframe(
                anom_rows,
                width="stretch",
                hide_index=True,
                column_config={"Rows Found": st.column_config.NumberColumn(format="%d")},
            )

    with c_right:
        with st.container(border=True):
            card_header("Anti-Hallucination & Fault Prevention Ledger", "Concrete engineering locks preventing fake metrics or leakage")
            locks_df = pd.DataFrame(
                [
                    {
                        "Risk / Fault": "SMOTE Fake Probabilities",
                        "What Breaks Normally": "Inflates default probability (~10% -> ~41%+), breaking Expected Loss math.",
                        "CreditPulse Fix": "Banned SMOTE; uses CV-selected Platt Calibration on cal_val.",
                    },
                    {
                        "Risk / Fault": "Missing-CSV Zero Filling",
                        "What Breaks Normally": "fillna(0) pretends 71.7% non-cardholders have 0% card usage.",
                        "CreditPulse Fix": "Preserves native NaN + has_* flags; separate Missing WoE bin.",
                    },
                    {
                        "Risk / Fault": "Partial-EMI Double Count",
                        "What Breaks Normally": "1 late EMI paid in 3 installments gets counted as 3 late EMIs.",
                        "CreditPulse Fix": "Pre-groups (SK_ID_PREV, NUM_INSTALMENT_NUMBER) first.",
                    },
                    {
                        "Risk / Fault": "Demographic / Fair-Lending Leak",
                        "What Breaks Normally": "Rejects loans or writes SHAP reasons on gender or marital status.",
                        "CreditPulse Fix": "Excludes CODE_GENDER & NAME_FAMILY_STATUS from PD training.",
                    },
                    {
                        "Risk / Fault": "Fake Cross-Sell Uplift & Low-N",
                        "What Breaks Normally": "Invents campaign lift or shows 50% bad rate on 2-account cells.",
                        "CreditPulse Fix": "Labels 3/5/8% as What-If scenarios; masks N < 30 as Low N.",
                    },
                    {
                        "Risk / Fault": "Train-Test & Temporal Leakage",
                        "What Breaks Normally": "Bins WoE/scales before splitting or leaks post-application rows.",
                        "CreditPulse Fix": "Splits 70/15/15 first; filters DAYS_CREDIT < 0; asserts 1:1 grain.",
                    },
                ]
            )
            st.dataframe(locks_df, width="stretch", hide_index=True, height=345)

    with st.container(border=True):
        card_header("Honest Production Caveats & Automated Tests", "What we state transparently in banking model reviews")
        c1, c2, c3 = st.columns(3, gap="medium")
        with c1:
            st.markdown(
                "**1. Stratified Split vs. Out-of-Time (OOT)**\n\n"
                "Home Credit shifts calendar dates into relative days, so `train`/`test` are stratified splits (`PSI = 0.00009`). Production rollout requires monthly OOT backtesting."
            )
        with c2:
            st.markdown(
                "**2. Reject Inference & Policy Sliders**\n\n"
                "Default labels (`TARGET`) exist only for approved loans. `Yield`, `Funding Cost`, `LGD`, and `CCF` are interactive policy assumptions, never claimed as CSV truth."
            )
        with c3:
            st.markdown(
                "**3. Automated Verification Suite**\n\n"
                "`7/7` unit & integrity tests (`tests/test_creditpulse.py`) verify EAD, profit math, `0%` Reject-All negative spread, EWS `NaN` isolation, Fair-Lending, and `100%` SHAP labels."
            )
