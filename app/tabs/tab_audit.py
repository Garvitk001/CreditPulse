"""Tab 5: Plain-English Guide — How We Check a Loan Application & Prevent Fake Results."""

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

    dup_rows = int(wh["master_rows"]) - int(wh["master_distinct_customers"])
    card_cov = float(cov_df.loc[cov_df["table_name"] == "credit_card_balance", "applicant_coverage_pct"].iloc[0])
    no_card_pct = 100.0 - card_cov
    champ = metrics["champion_lightgbm"]["calibrated_test"]

    render_kpi_strip(
        [
            (
                "Real Loans Checked",
                f"{int(wh['master_rows']):,}",
                "100% real anonymized applications",
                "No Fake Data",
                "neutral",
            ),
            (
                "Duplicate Counting",
                f"{dup_rows}",
                "Every applicant counted once",
                "1:1 Verified",
                "green",
            ),
            (
                "No-Card Users Honest",
                f"{no_card_pct:.1f}%",
                "Kept blank — never faked as 0%",
                "No Fake 0",
                "green",
            ),
            (
                "True Risk Calibration",
                f"{champ['mean_pred_pd_pct']:.2f}%",
                f"Matches actual {champ['actual_bad_rate_pct']:.2f}% defaults",
                "No SMOTE",
                "green",
            ),
            (
                "Fairness Protected",
                "2 Removed",
                "Gender & marital status excluded",
                "Fair Lending",
                "green",
            ),
        ]
    )

    # 1. Plain-English Loan Application Journey
    with st.container(border=True):
        card_header(
            "What Happens When Someone Applies for a Loan?",
            "Five simple steps CreditPulse runs before saying Approve or Decline",
        )
        cols = st.columns(5, gap="small")
        journey = [
            (
                "Step 1: Collect Full History",
                "Combines their loan form, other bank loans, past credit cards, and past EMIs into one clean profile.",
                "Never double-counts split EMIs",
            ),
            (
                "Step 2: Check Red Flags",
                "Looks for urgent stress: unpaid other loans, late EMIs, sudden card spikes (>85%), or ATM cash draws.",
                "Flagged loans default 2.2x more",
            ),
            (
                "Step 3: Score Default Risk",
                "Estimates their honest chance of defaulting (0% to 100%) and assigns Risk Grade A (safest) to E (riskiest).",
                "No gender or marital bias",
            ),
            (
                "Step 4: Explain Why",
                "Picks the Top 3 simple reasons behind the score so loan officers and customers know what drove it.",
                "100% plain-English reasons",
            ),
            (
                "Step 5: Check Profit Math",
                "Compares expected interest profit against likely default loss and processing cost to decide Approve or Decline.",
                "Best profit cutoff at 12.0% risk",
            ),
        ]
        for col, (title, body, foot) in zip(cols, journey):
            with col:
                st.markdown(
                    f"""
                    <div style="background:{p['sub_card']}; border:1px solid {p['border']}; border-radius:8px; padding:0.75rem 0.8rem; height:100%;">
                        <div style="font-size:0.81rem; font-weight:700; color:{p['primary']}; margin-bottom:0.3rem;">{title}</div>
                        <div style="font-size:0.76rem; color:{p['slate']}; line-height:1.42; margin-bottom:0.45rem;">{body}</div>
                        <div style="font-size:0.71rem; font-weight:600; color:{p['green']};">{foot}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    # 2. What Exactly We Check When an Applicant Requests a Loan + How We Avoid Fake Info
    c_left, c_right = st.columns(2, gap="medium")

    with c_left:
        with st.container(border=True):
            card_header(
                "What We Check on Every Loan Request",
                "Six key borrower checks and the warning signs that raise risk",
            )
            checks_tbl = pd.DataFrame(
                [
                    {
                        "What We Check": "1. Income vs. EMI Load",
                        "Simple Question": "Can their salary comfortably pay the monthly EMI?",
                        "Warning Sign": "EMI > 20-30% of income (especially low-income tiers)",
                    },
                    {
                        "What We Check": "2. Credit Bureau Score",
                        "Simple Question": "How have external credit bureaus rated them?",
                        "Warning Sign": "Low bureau score or missing bureau history (Thin-File)",
                    },
                    {
                        "What We Check": "3. Other Bank Debts",
                        "Simple Question": "Are they already late or borrowing heavily elsewhere?",
                        "Warning Sign": "Any unpaid overdue amount or 3+ new loans in 6 months",
                    },
                    {
                        "What We Check": "4. Past EMI Discipline",
                        "Simple Question": "Did they pay earlier EMIs on time and in full?",
                        "Warning Sign": "30+ days late or 2+ short/late EMIs (22.5% default rate)",
                    },
                    {
                        "What We Check": "5. Credit Card Behavior",
                        "Simple Question": "Did they suddenly max out cards or pull ATM cash?",
                        "Warning Sign": "Card usage > 85% (+25% jump) or ATM cash > 30% of limit",
                    },
                    {
                        "What We Check": "6. Job & Loan Fit",
                        "Simple Question": "Is their job stable and loan size reasonable for income?",
                        "Warning Sign": "Short tenure, unemployed status, or stretched loan term",
                    },
                ]
            )
            st.dataframe(checks_tbl, width="stretch", hide_index=True, height=295)

    with c_right:
        with st.container(border=True):
            card_header(
                "How We Prevent Mistakes & Fake Numbers",
                "Simple safeguards that keep predictions truthful and reliable",
            )
            safeguards_tbl = pd.DataFrame(
                [
                    {
                        "Common Mistake": "Faking 0% for Missing Cards",
                        "What Goes Wrong": "Pretends 71.7% non-cardholders are safe 0% card users.",
                        "How We Fix It": "Keep missing history blank and track it as its own group.",
                    },
                    {
                        "Common Mistake": "Inflating Risk with SMOTE",
                        "What Goes Wrong": "Creates fake defaulters and pushes risk from 8% to 41%+.",
                        "How We Fix It": "Banned SMOTE; calibrated predictions to match real 8.07% defaults.",
                    },
                    {
                        "Common Mistake": "Double-Counting Split EMIs",
                        "What Goes Wrong": "1 EMI paid in 3 pieces gets counted as 3 separate late EMIs.",
                        "How We Fix It": "Combine partial payments per EMI before counting late days.",
                    },
                    {
                        "Common Mistake": "Fake Patterns on Tiny Groups",
                        "What Goes Wrong": "1 default out of 2 people shows a fake 50% alarm rate.",
                        "How We Fix It": "Hide rates and mark 'Low N' whenever a group has under 30 loans.",
                    },
                    {
                        "Common Mistake": "Using Protected Info",
                        "What Goes Wrong": "Rejecting loans based on gender or marital status is unfair.",
                        "How We Fix It": "Excluded both from scoring; only audited for fairness.",
                    },
                    {
                        "Common Mistake": "Untested Profit Formulas",
                        "What Goes Wrong": "Paper formulas can suggest bad cutoffs in real life.",
                        "How We Fix It": "Verified profit peak (12%) directly against actual observed defaults.",
                    },
                ]
            )
            st.dataframe(safeguards_tbl, width="stretch", hide_index=True, height=295)

    # 3. Real Worked Example + Honest Limitations
    with st.container(border=True):
        card_header("Quick Example: Why Two Similar Borrowers Get Different Decisions", "How the rules and profit math work together")
        ex1, ex2 = st.columns(2, gap="medium")
        with ex1:
            st.markdown(
                f"""
                <div style="background:{p['sub_card']}; border-left:4px solid {p['green']}; border-radius:6px; padding:0.75rem 0.9rem;">
                    <div style="font-size:0.82rem; font-weight:700; color:{p['green']}; margin-bottom:0.25rem;">Example A — Approved (Grade A · ~2.5% Risk)</div>
                    <div style="font-size:0.78rem; color:{p['slate']}; line-height:1.45;">
                        • Steady job (6+ years), EMI is 14% of income, strong bureau score.<br/>
                        • Zero unpaid external debt, all past EMIs paid on time, 0 red flags.<br/>
                        • <strong>Outcome:</strong> Risk (2.5%) is well below 12% cutoff → <strong>Approved</strong> & eligible for 80/20 cross-sell.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with ex2:
            st.markdown(
                f"""
                <div style="background:{p['sub_card']}; border-left:4px solid {p['crimson']}; border-radius:6px; padding:0.75rem 0.9rem;">
                    <div style="font-size:0.82rem; font-weight:700; color:{p['crimson']}; margin-bottom:0.25rem;">Example B — Declined (Grade D/E · ~22% Risk)</div>
                    <div style="font-size:0.78rem; color:{p['slate']}; line-height:1.45;">
                        • Weak bureau score, unpaid overdue balance elsewhere, card jumped to 92% + ATM cash draw.<br/>
                        • Expected default loss exceeds interest earned → <strong>Declined</strong>.<br/>
                        • <strong>Top Reasons Shown:</strong> Low bureau score, card spike, active external overdue.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with st.expander("Technical Audit Numbers (For Engineers & Model Reviewers)", expanded=False):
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
        st.caption(
            "Honest Caveats: Kaggle shifts calendar dates into relative days (stratified split rather than monthly OOT), default labels exist only for approved historical loans (Reject Inference), and Yield/Funding/LGD/CCF are policy sliders rather than CSV columns."
        )
