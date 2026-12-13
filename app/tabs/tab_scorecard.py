"""Tab 4: Customer Check, Scenario Stress-Tester & Cross-Sell Campaign."""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.data_loader import load_scored_portfolio
from app.styles import CRIMSON, GREEN, MUTED, NAVY, SLATE, badge_html, grade_tone, plotly_banking_layout

ROOT_DIR = Path(__file__).resolve().parents[2]
BUNDLE_PATH = ROOT_DIR / "data" / "processed" / "champion_bundle.pkl"


def _clean_reason_text(reason: str) -> str:
    return re.sub(r"\s*\([+-]?[\d.]+\)$", "", str(reason))


def _customer_triggers(row: dict | pd.Series) -> str:
    hits = []
    if int(row["ews_r1_bureau_stress"]) == 1:
        hits.append("External Overdue/Stacking")
    if int(row["ews_r2_inst_slippage"]) == 1:
        hits.append("Late/Short EMIs")
    if int(row["ews_r3_card_util_spike"]) == 1:
        hits.append("Card Usage Spike")
    if int(row["ews_r4_card_atm_draw"]) == 1:
        hits.append("ATM Cash Drawdown")
    return ", ".join(hits) if hits else "None"


def deterministic_treatment_mask(sk_ids: pd.Series, treatment_pct: int = 80) -> np.ndarray:
    """Assign 80/20 Treatment/Control deterministically by SK_ID_CURR."""
    hashed = (sk_ids.to_numpy(dtype=np.int64) * np.int64(2654435761)) % 100
    return hashed < treatment_pct


def _evaluate_custom_scenario(scored: pd.DataFrame) -> dict:
    """Test any custom applicant condition live (local bundle) or via closest real match (cloud)."""
    st.markdown('<div class="cp-section-title">Test Custom Applicant Conditions</div>', unsafe_allow_html=True)
    s1, s2, s3, s4 = st.columns(4)
    with s1:
        contract_type = st.selectbox("Loan Type", ["Cash loans", "Revolving loans"])
        income_amt = st.number_input("Annual Income", min_value=20000, max_value=2000000, value=150000, step=10000)
        credit_amt = st.number_input("Loan Requested", min_value=30000, max_value=3000000, value=450000, step=25000)
        annuity_amt = st.number_input("EMI Amount", min_value=2000, max_value=300000, value=24000, step=1000)
    with s2:
        has_bureau = st.checkbox("Has Credit Bureau File", value=True)
        ext2 = st.slider("Credit Score (0.05-0.85)", 0.05, 0.85, 0.52, 0.01, disabled=not has_bureau)
        emp_years = st.slider("Job Tenure (Years)", 0.0, 35.0, 5.0, 0.5)
        age_years = st.slider("Age (Years)", 21, 69, 34, 1)
    with s3:
        bur_overdue = st.number_input("Other Bank Overdue", min_value=0, max_value=500000, value=0, step=5000, disabled=not has_bureau)
        bur_recent_6m = st.slider("New Loans (Last 6m)", 0, 8, 0, 1, disabled=not has_bureau)
        bur_active_ratio = st.slider("Active Debt Ratio (%)", 0, 120, 35, 5, disabled=not has_bureau) / 100.0
        inst_dpd_6m = st.slider("Max EMI Days Late (6m)", 0, 120, 0, 5)
    with s4:
        has_inst = st.checkbox("Has Past EMI History", value=True)
        has_card = st.checkbox("Has Credit Card", value=False)
        cc_util = st.slider("Card Usage (%)", 0, 120, 40, 5, disabled=not has_card) / 100.0
        cc_spike = st.slider("60-Day Card Jump (%)", -30, 80, 5, 5, disabled=not has_card) / 100.0
        cc_atm = st.slider("ATM Cash Withdrawals (%)", 0, 80, 0, 5, disabled=not has_card) / 100.0

    r1 = int(has_bureau and (bur_overdue > 0 or (bur_recent_6m >= 3 and bur_active_ratio > 0.70)))
    r2 = int(has_inst and (inst_dpd_6m > 30))
    r3 = int(has_card and (cc_util > 0.85 and cc_spike > 0.25))
    r4 = int(has_card and (cc_atm > 0.30))
    is_thin = int(not has_bureau)

    payload = {
        "NAME_CONTRACT_TYPE": contract_type,
        "NAME_INCOME_TYPE": "Working",
        "NAME_EDUCATION_TYPE": "Secondary / secondary special",
        "OCCUPATION_TYPE": "Laborers",
        "AMT_INCOME_TOTAL": float(income_amt),
        "AMT_CREDIT": float(credit_amt),
        "AMT_ANNUITY": float(annuity_amt),
        "AMT_GOODS_PRICE": float(credit_amt),
        "age_years": float(age_years),
        "employed_years_clean": float(emp_years) if emp_years > 0 else np.nan,
        "is_employed_sentinel": 0 if emp_years > 0 else 1,
        "annuity_to_income_dti": float(annuity_amt) / max(float(income_amt), 1.0),
        "credit_to_income_lti": float(credit_amt) / max(float(income_amt), 1.0),
        "credit_to_annuity_term": float(credit_amt) / max(float(annuity_amt), 1.0),
        "EXT_SOURCE_1": np.nan,
        "EXT_SOURCE_2": float(ext2) if has_bureau else np.nan,
        "EXT_SOURCE_3": float(ext2) if has_bureau else np.nan,
        "ext_source_mean": float(ext2) if has_bureau else np.nan,
        "ext_source_min": float(ext2) if has_bureau else np.nan,
        "ext_source_missing_count": 1 if has_bureau else 3,
        "has_bureau_record": int(has_bureau),
        "has_card_history": int(has_card),
        "has_installment_history": int(has_inst),
        "is_thin_file": is_thin,
        "bureau_total_overdue": float(bur_overdue) if has_bureau else np.nan,
        "bureau_recent_loans_6m": float(bur_recent_6m) if has_bureau else np.nan,
        "bureau_active_debt_ratio": float(bur_active_ratio) if has_bureau else np.nan,
        "cc_util_last_3m_max": float(cc_util) if has_card else np.nan,
        "cc_util_spike_60d": float(cc_spike) if has_card else np.nan,
        "cc_atm_draw_ratio_3m": float(cc_atm) if has_card else np.nan,
        "inst_max_dpd_6m": float(inst_dpd_6m) if has_inst else np.nan,
        "ews_r1_bureau_stress": r1,
        "ews_r2_inst_slippage": r2,
        "ews_r3_card_util_spike": r3,
        "ews_r4_card_atm_draw": r4,
        "ews_flag_count": r1 + r2 + r3 + r4,
        "ews_any_flag": int((r1 + r2 + r3 + r4) > 0),
    }

    if BUNDLE_PATH.exists():
        try:
            from src.models.predict_applicant import score_single_applicant

            live_res = score_single_applicant(payload, bundle_path=BUNDLE_PATH)
            payload["SK_ID_CURR"] = 999999
            payload["TARGET"] = -1
            payload["pd_calibrated"] = live_res["pd_calibrated"]
            payload["pd_logreg_cal"] = np.nan
            payload["risk_grade"] = live_res["risk_grade"]
            payload["top_reason_1"], payload["top_reason_2"], payload["top_reason_3"] = live_res["top_reasons"]
            payload["top_shap_1"], payload["top_shap_2"], payload["top_shap_3"] = live_res["top_shaps"]
            payload["_score_source"] = "Live Model Prediction"
            return payload
        except ImportError:
            pass

    cand = scored.copy()
    sub = cand[(cand["is_thin_file"] == is_thin) & (cand["ews_any_flag"] == payload["ews_any_flag"])]
    if sub.empty:
        sub = cand[cand["ews_any_flag"] == payload["ews_any_flag"]]
    if sub.empty:
        sub = cand

    dti_dist = np.abs(sub["annuity_to_income_dti"].fillna(0.16) - payload["annuity_to_income_dti"]) * 4.0
    ext_dist = np.abs(sub["EXT_SOURCE_2"].fillna(0.5) - (float(ext2) if has_bureau else 0.5)) * 3.0
    cred_dist = np.abs(sub["AMT_CREDIT"] - float(credit_amt)) / 500000.0
    best_idx = (dti_dist + ext_dist + cred_dist).idxmin()
    matched = sub.loc[best_idx].to_dict()
    matched["_score_source"] = f"Closest Real Match (ID {int(matched['SK_ID_CURR'])})"
    return matched


def render_tab_scorecard() -> None:
    scored = load_scored_portfolio()

    prime_candidates = scored[
        (scored["risk_grade"].str.startswith("A"))
        & (scored["ews_any_flag"] == 0)
        & (scored["has_installment_history"] == 1)
    ]
    thin_candidates = scored[(scored["is_thin_file"] == 1) & (scored["pd_calibrated"].between(0.08, 0.16))]
    ews_candidates = scored[(scored["ews_flag_count"] >= 2) & (scored["pd_calibrated"] >= 0.18)]

    m_col, d_col = st.columns([1.2, 1.0])
    with m_col:
        lookup_mode = st.selectbox(
            "Choose Customer or Test Mode",
            [
                "Prime Safe Customer (Cross-Sell Eligible)",
                "New-to-Credit Customer (Thin-File)",
                "High-Risk Flagged Customer",
                "Browse Sample (500 IDs)",
                "Search Any Customer ID",
                "Test Custom Scenario",
            ],
        )

    if lookup_mode == "Test Custom Scenario":
        with d_col:
            st.caption("Adjust sliders below to test any hypothetical borrower.")
        cust = _evaluate_custom_scenario(scored)
        is_live_custom = True
    else:
        is_live_custom = False
        with d_col:
            if lookup_mode == "Prime Safe Customer (Cross-Sell Eligible)" and not prime_candidates.empty:
                selected_id = int(prime_candidates["SK_ID_CURR"].iloc[0])
                st.text_input("Selected Customer ID", value=str(selected_id), disabled=True)
            elif lookup_mode == "New-to-Credit Customer (Thin-File)" and not thin_candidates.empty:
                selected_id = int(thin_candidates["SK_ID_CURR"].iloc[0])
                st.text_input("Selected Customer ID", value=str(selected_id), disabled=True)
            elif lookup_mode == "High-Risk Flagged Customer" and not ews_candidates.empty:
                selected_id = int(ews_candidates["SK_ID_CURR"].iloc[0])
                st.text_input("Selected Customer ID", value=str(selected_id), disabled=True)
            elif lookup_mode == "Browse Sample (500 IDs)":
                sample_ids = scored["SK_ID_CURR"].head(500).tolist()
                selected_id = int(st.selectbox("Pick Customer ID", options=sample_ids, index=0))
            else:
                selected_id = int(
                    st.number_input(
                        "Enter Customer ID",
                        min_value=int(scored["SK_ID_CURR"].min()),
                        max_value=int(scored["SK_ID_CURR"].max()),
                        value=int(scored["SK_ID_CURR"].iloc[0]),
                        step=1,
                    )
                )

        matched = scored.loc[scored["SK_ID_CURR"] == selected_id]
        if matched.empty:
            fallback_id = int(scored["SK_ID_CURR"].iloc[0])
            st.warning(f"Customer {selected_id} is in the training set. Showing test customer {fallback_id} instead.")
            matched = scored.loc[scored["SK_ID_CURR"] == fallback_id]
        cust = matched.iloc[0].to_dict()

    left_sc, right_xs = st.columns([1.05, 1.0], gap="medium")

    with left_sc:
        st.markdown('<div class="cp-section-title">Customer Risk Scorecard</div>', unsafe_allow_html=True)

        pd_cal = float(cust["pd_calibrated"])
        pd_lr = cust.get("pd_logreg_cal", np.nan)
        pd_lr_txt = f"{float(pd_lr)*100:.2f}%" if pd.notna(pd_lr) else "N/A"
        grade = str(cust["risk_grade"])
        tone = grade_tone(grade)

        if is_live_custom:
            outcome_txt = str(cust.get("_score_source", "Custom Scenario"))
            outcome_tone = "slate"
            id_disp = "CUSTOM TEST"
        else:
            outcome_txt = "Defaulted" if int(cust["TARGET"]) == 1 else "Repaid On Time"
            outcome_tone = "red" if int(cust["TARGET"]) == 1 else "green"
            id_disp = f"ID {int(cust['SK_ID_CURR'])}"

        st.markdown(
            f"""
            <div class="cp-panel">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.5rem;">
                    <div>
                        <span style="font-size:0.75rem; color:{MUTED}; font-weight:600;">APPLICANT</span><br/>
                        <span style="font-size:1.10rem; font-weight:700; color:{NAVY};">{id_disp}</span>
                    </div>
                    <div style="text-align:right;">
                        {badge_html(grade, tone)} &nbsp; {badge_html(outcome_txt, outcome_tone)}
                    </div>
                </div>
                <div style="display:grid; grid-template-columns:repeat(3, 1fr); gap:0.5rem; border-top:1px solid #E2E8F0; padding-top:0.55rem;">
                    <div><span style="font-size:0.72rem; color:{MUTED};">Default Risk (PD)</span><br/><strong style="font-size:1.05rem; color:{NAVY};">{pd_cal*100:.2f}%</strong></div>
                    <div><span style="font-size:0.72rem; color:{MUTED};">Baseline Score</span><br/><strong style="font-size:1.05rem; color:{SLATE};">{pd_lr_txt}</strong></div>
                    <div><span style="font-size:0.72rem; color:{MUTED};">Loan Requested</span><br/><strong style="font-size:1.05rem; color:{NAVY};">{cust['AMT_CREDIT']:,.0f}</strong></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        prov_flags = (
            f"{badge_html('Bureau: ' + ('Yes' if cust['has_bureau_record'] == 1 else 'No'), 'slate')} "
            f"{badge_html('Card: ' + ('Yes' if cust['has_card_history'] == 1 else 'No'), 'slate')} "
            f"{badge_html('EMIs: ' + ('Yes' if cust['has_installment_history'] == 1 else 'No'), 'slate')} "
            f"{badge_html('New to Credit' if cust['is_thin_file'] == 1 else 'Credit File Exists', 'amber' if cust['is_thin_file'] == 1 else 'green')}"
        )
        st.markdown(prov_flags, unsafe_allow_html=True)

        dti_str = f"{cust['annuity_to_income_dti']*100:.1f}%" if pd.notna(cust["annuity_to_income_dti"]) else "N/A"
        ext2_str = f"{cust['EXT_SOURCE_2']:.2f}" if pd.notna(cust["EXT_SOURCE_2"]) else "Missing"
        ovd_str = f"{cust['bureau_total_overdue']:,.0f}" if pd.notna(cust["bureau_total_overdue"]) else "No Bureau Record"
        cc_str = f"{cust['cc_util_last_3m_max']*100:.0f}%" if pd.notna(cust["cc_util_last_3m_max"]) else "No Card"
        dpd_str = f"{cust['inst_max_dpd_6m']:.0f} days" if pd.notna(cust["inst_max_dpd_6m"]) else "No EMI History"

        profile_tbl = pd.DataFrame(
            [
                {"Detail": "Loan Type & Job", "Value": f"{cust['NAME_CONTRACT_TYPE']} · {cust['NAME_INCOME_TYPE']}"},
                {"Detail": "Income & EMI Load (DTI)", "Value": f"{cust['AMT_INCOME_TOTAL']:,.0f} · {dti_str}"},
                {"Detail": "Bureau Score & Overdue", "Value": f"{ext2_str} · Overdue: {ovd_str}"},
                {"Detail": "Card Usage & Late EMI (6m)", "Value": f"{cc_str} · Max Late: {dpd_str}"},
                {"Detail": "Warning Alerts", "Value": _customer_triggers(cust)},
            ]
        )
        st.dataframe(profile_tbl, width="stretch", hide_index=True)

        st.markdown('<div class="cp-section-title">Top 3 Reasons Behind This Risk Score</div>', unsafe_allow_html=True)
        st.caption("Red bars increase risk; green bars lower risk.")
        shap_labels = [
            _clean_reason_text(cust["top_reason_1"]),
            _clean_reason_text(cust["top_reason_2"]),
            _clean_reason_text(cust["top_reason_3"]),
        ]
        shap_vals = [float(cust["top_shap_1"]), float(cust["top_shap_2"]), float(cust["top_shap_3"])]
        fig_sh = go.Figure(
            go.Bar(
                y=shap_labels[::-1],
                x=shap_vals[::-1],
                orientation="h",
                marker_color=[CRIMSON if v > 0 else GREEN for v in shap_vals[::-1]],
            )
        )
        plotly_banking_layout(fig_sh, height=215)
        fig_sh.update_layout(margin=dict(l=10, r=20, t=14, b=34))
        fig_sh.update_xaxes(title_text="Risk Impact")
        st.plotly_chart(fig_sh, width="stretch")

    with right_xs:
        st.markdown('<div class="cp-section-title">Personal Loan Cross-Sell Eligibility</div>', unsafe_allow_html=True)

        xs1, xs2 = st.columns(2)
        with xs1:
            max_xs_pd = st.slider("Max Risk Allowed (%)", min_value=2.0, max_value=12.0, value=6.0, step=0.5)
            xs_spread_pct = st.slider("Net Interest Spread (%)", min_value=4.0, max_value=16.0, value=10.0, step=0.5)
        with xs2:
            xs_lgd_pct = st.slider("Loss If Defaulted (%)", min_value=40.0, max_value=90.0, value=70.0, step=5.0)
            xs_ops_cost = st.number_input("Campaign + Ops Cost", min_value=0, max_value=5000, value=1500, step=250)

        require_etb = st.checkbox("Must Have Past Bank History (Card or EMI)", value=True)
        exclude_thin = st.checkbox("Exclude New-to-Credit (Thin-File)", value=True)

        c_low_pd = pd_cal <= (max_xs_pd / 100.0)
        c_no_ews = int(cust["ews_any_flag"]) == 0
        c_etb = (int(cust["has_installment_history"]) == 1) or (int(cust["has_card_history"]) == 1)
        c_thick = int(cust["is_thin_file"]) == 0

        cust_ok = c_low_pd and c_no_ews and (c_etb if require_etb else True) and (c_thick if exclude_thin else True)
        verdict_badge = badge_html("QUALIFIED FOR OFFER" if cust_ok else "NOT ELIGIBLE", "green" if cust_ok else "red")
        st.markdown(f"**Decision:** &nbsp; {verdict_badge}", unsafe_allow_html=True)

        checks_df = pd.DataFrame(
            [
                {"Check": f"Risk <= {max_xs_pd:.1f}%", "Status": "PASS" if c_low_pd else f"FAIL ({pd_cal*100:.1f}%)"},
                {"Check": "No Warning Alerts", "Status": "PASS" if c_no_ews else "FAIL"},
                {"Check": "Existing Bank History", "Status": "PASS" if c_etb else ("FAIL" if require_etb else "SKIPPED")},
                {"Check": "Credit Bureau File", "Status": "PASS" if c_thick else ("FAIL" if exclude_thin else "SKIPPED")},
            ]
        )
        st.dataframe(checks_df, width="stretch", hide_index=True)

        pool_mask = (scored["pd_calibrated"] <= (max_xs_pd / 100.0)) & (scored["ews_any_flag"] == 0)
        if require_etb:
            pool_mask &= (scored["has_installment_history"] == 1) | (scored["has_card_history"] == 1)
        if exclude_thin:
            pool_mask &= scored["is_thin_file"] == 0

        pool_df = scored.loc[
            pool_mask, ["SK_ID_CURR", "pd_calibrated", "risk_grade", "AMT_CREDIT", "AMT_INCOME_TOTAL", "TARGET"]
        ].copy()
        pool_df["offer_ticket_mu"] = np.minimum(pool_df["AMT_CREDIT"], 2.5 * pool_df["AMT_INCOME_TOTAL"])
        is_treatment = deterministic_treatment_mask(pool_df["SK_ID_CURR"], treatment_pct=80)
        pool_df["campaign_arm"] = np.where(is_treatment, "Treatment_80pct", "Control_20pct")

        n_pool = len(pool_df)
        n_treat = int(is_treatment.sum())
        n_ctrl = n_pool - n_treat
        mean_pool_pd = float(pool_df["pd_calibrated"].mean()) if n_pool > 0 else 0.0
        obs_pool_bad = float(pool_df["TARGET"].mean()) if n_pool > 0 else 0.0

        st.markdown(
            f"""
            <div class="cp-panel">
                <div style="font-size:0.78rem; font-weight:700; color:{NAVY}; margin-bottom:0.3rem;">ELIGIBLE CAMPAIGN POOL (80% OFFER / 20% CONTROL)</div>
                <div style="font-size:0.84rem; color:{SLATE};">
                    Qualified Customers: <strong>{n_pool:,}</strong> ({100.0*n_pool/len(scored):.1f}%) &middot;
                    Offer (80%): <strong>{n_treat:,}</strong> &middot;
                    Holdout (20%): <strong>{n_ctrl:,}</strong><br/>
                    Avg Risk: <strong>{mean_pool_pd*100:.2f}%</strong> &middot;
                    Actual Default Rate: <strong>{obs_pool_bad*100:.2f}%</strong>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="cp-section-title">What-If Conversion Scenarios (80% Offer Group)</div>', unsafe_allow_html=True)
        st.caption("Projected profit if 3%, 5%, or 8% of qualified customers accept the offer.")
        treat_df = pool_df[is_treatment]
        spread = xs_spread_pct / 100.0
        lgd = xs_lgd_pct / 100.0
        if not treat_df.empty:
            p_vec = treat_df["pd_calibrated"].to_numpy(dtype=float)
            ead_vec = treat_df["offer_ticket_mu"].to_numpy(dtype=float)
            row_exp_profit = (1.0 - p_vec) * spread * ead_vec - p_vec * lgd * ead_vec - float(xs_ops_cost)
            total_treat_ead = float(np.sum(ead_vec))
            total_treat_profit = float(np.sum(row_exp_profit))
        else:
            total_treat_ead = 0.0
            total_treat_profit = 0.0

        sens_rows = []
        for conv_pct in (3.0, 5.0, 8.0):
            rate = conv_pct / 100.0
            sens_rows.append(
                {
                    "Take-Up Rate": f"{conv_pct:.0f}%",
                    "New Loans": f"{int(round(n_treat * rate)):,}",
                    "Loan Value (M)": f"{(total_treat_ead * rate) / 1e6:,.1f}",
                    "Expected Profit (M)": f"{(total_treat_profit * rate) / 1e6:,.2f}",
                }
            )
        st.dataframe(pd.DataFrame(sens_rows), width="stretch", hide_index=True)

        if not pool_df.empty:
            xs_csv = pool_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label=f"Download 80/20 Campaign List CSV ({n_pool:,} rows)",
                data=xs_csv,
                file_name="creditpulse_cross_sell_80_20_cohort.csv",
                mime="text/csv",
            )

    with st.expander("Quick Guide: How Customer Check & 80/20 Test Work", expanded=False):
        st.markdown(
            "- **Risk Score & Grade:** Predicted chance of default (`A` = safest under 4%, `E` = riskiest 22%+).\n"
            "- **Top 3 Reasons:** Main factors raising or lowering this customer's risk score.\n"
            "- **80/20 Test:** Send offers to 80% of safe customers and hold back 20% as a control group to measure true campaign impact."
        )
