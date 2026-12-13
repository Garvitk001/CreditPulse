"""Tab 4: Individual Customer Underwriting Scorecard, Live Scenario Tester & 80/20 Cross-Sell Engine."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.data_loader import load_scored_portfolio
from app.styles import CRIMSON, GREEN, MUTED, NAVY, SLATE, badge_html, grade_tone, plotly_banking_layout

ROOT_DIR = Path(__file__).resolve().parents[2]
BUNDLE_PATH = ROOT_DIR / "data" / "processed" / "champion_bundle.pkl"


def _customer_triggers(row: dict | pd.Series) -> str:
    hits = []
    if int(row["ews_r1_bureau_stress"]) == 1:
        hits.append("R1: Bureau Overdue/Stacking")
    if int(row["ews_r2_inst_slippage"]) == 1:
        hits.append("R2: Installment Slippage")
    if int(row["ews_r3_card_util_spike"]) == 1:
        hits.append("R3: Card Util Spike")
    if int(row["ews_r4_card_atm_draw"]) == 1:
        hits.append("R4: Card ATM Cash Draw")
    return ", ".join(hits) if hits else "None (Clean)"


def deterministic_treatment_mask(sk_ids: pd.Series, treatment_pct: int = 80) -> np.ndarray:
    """Assign 80/20 Treatment/Control deterministically by SK_ID_CURR so slider changes never flip arms."""
    hashed = (sk_ids.to_numpy(dtype=np.int64) * np.int64(2654435761)) % 100
    return hashed < treatment_pct


def _evaluate_custom_scenario(scored: pd.DataFrame) -> dict:
    """Build a custom applicant scenario and score live (local bundle) or via nearest holdout match (cloud)."""
    st.markdown('<div class="cp-section-title">Custom Applicant Scenario Inputs (Test Any Condition)</div>', unsafe_allow_html=True)
    s1, s2, s3, s4 = st.columns(4)
    with s1:
        contract_type = st.selectbox("Loan Type", ["Cash loans", "Revolving loans"])
        income_amt = st.number_input("Annual/Periodic Income (MU)", min_value=20000, max_value=2000000, value=150000, step=10000)
        credit_amt = st.number_input("Requested Loan (MU)", min_value=30000, max_value=3000000, value=450000, step=25000)
        annuity_amt = st.number_input("Periodic EMI / Annuity (MU)", min_value=2000, max_value=300000, value=24000, step=1000)
    with s2:
        has_bureau = st.checkbox("Has External Bureau File", value=True)
        ext2 = st.slider("External Bureau Score (EXT_SOURCE_2)", 0.05, 0.85, 0.52, 0.01, disabled=not has_bureau)
        emp_years = st.slider("Employment Tenure (Years)", 0.0, 35.0, 5.0, 0.5)
        age_years = st.slider("Applicant Age (Years)", 21, 69, 34, 1)
    with s3:
        bur_overdue = st.number_input("External Bureau Overdue (MU)", min_value=0, max_value=500000, value=0, step=5000, disabled=not has_bureau)
        bur_recent_6m = st.slider("New Bureau Loans (Last 6m)", 0, 8, 0, 1, disabled=not has_bureau)
        bur_active_ratio = st.slider("Active Bureau Debt Ratio (%)", 0, 120, 35, 5, disabled=not has_bureau) / 100.0
        inst_dpd_6m = st.slider("Max Prior EMI DPD (Last 6m)", 0, 120, 0, 5)
    with s4:
        has_inst = st.checkbox("Has Prior Installment History", value=True)
        has_card = st.checkbox("Has Prior Credit Card History", value=False)
        cc_util = st.slider("Recent Card Utilization (%)", 0, 120, 40, 5, disabled=not has_card) / 100.0
        cc_spike = st.slider("60-Day Card Util Spike (%)", -30, 80, 5, 5, disabled=not has_card) / 100.0
        cc_atm = st.slider("ATM Cash-Draw Ratio (%)", 0, 80, 0, 5, disabled=not has_card) / 100.0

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

    # Try live LightGBM + SHAP scoring when local model bundle is available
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
            payload["_score_source"] = "Live Calibrated LightGBM + SHAP"
            return payload
        except ImportError:
            pass

    # Cloud-safe fallback: find closest real holdout applicant matching scenario constraints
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
    matched["_score_source"] = f"Nearest Holdout Match (SK_ID_CURR={int(matched['SK_ID_CURR'])})"
    return matched


def render_tab_scorecard() -> None:
    scored = load_scored_portfolio()

    st.markdown(
        '<div class="cp-note"><strong>Plain-English Summary:</strong> Inspect any real holdout applicant or switch to <strong>Live Scenario Stress-Tester</strong> to test how income, debt load, bureau overdue, or card spikes change risk grade, SHAP denial reasons, and Cross-Sell eligibility.</div>',
        unsafe_allow_html=True,
    )

    prime_candidates = scored[
        (scored["risk_grade"].str.startswith("A"))
        & (scored["ews_any_flag"] == 0)
        & (scored["has_installment_history"] == 1)
    ]
    thin_candidates = scored[(scored["is_thin_file"] == 1) & (scored["pd_calibrated"].between(0.08, 0.16))]
    ews_candidates = scored[(scored["ews_flag_count"] >= 2) & (scored["pd_calibrated"] >= 0.18)]

    lookup_mode = st.radio(
        "Applicant Lookup Mode",
        [
            "Prime Grade A (Cross-Sell Eligible)",
            "Thin-File Borderline",
            "Multi-Rule EWS High Risk",
            "Browse Sample (500 IDs)",
            "Search Any Holdout ID",
            "Live Scenario Stress-Tester",
        ],
        horizontal=True,
    )

    if lookup_mode == "Live Scenario Stress-Tester":
        cust = _evaluate_custom_scenario(scored)
        is_live_custom = True
    else:
        is_live_custom = False
        if lookup_mode == "Prime Grade A (Cross-Sell Eligible)" and not prime_candidates.empty:
            selected_id = int(prime_candidates["SK_ID_CURR"].iloc[0])
        elif lookup_mode == "Thin-File Borderline" and not thin_candidates.empty:
            selected_id = int(thin_candidates["SK_ID_CURR"].iloc[0])
        elif lookup_mode == "Multi-Rule EWS High Risk" and not ews_candidates.empty:
            selected_id = int(ews_candidates["SK_ID_CURR"].iloc[0])
        elif lookup_mode == "Browse Sample (500 IDs)":
            sample_ids = scored["SK_ID_CURR"].head(500).tolist()
            selected_id = int(st.selectbox("Select from 500 Holdout IDs", options=sample_ids, index=0))
        else:
            selected_id = int(
                st.number_input(
                    "Enter Any Holdout SK_ID_CURR (46,127 IDs)",
                    min_value=int(scored["SK_ID_CURR"].min()),
                    max_value=int(scored["SK_ID_CURR"].max()),
                    value=int(scored["SK_ID_CURR"].iloc[0]),
                    step=1,
                )
            )

        matched = scored.loc[scored["SK_ID_CURR"] == selected_id]
        if matched.empty:
            fallback_id = int(scored["SK_ID_CURR"].iloc[0])
            st.warning(f"SK_ID_CURR {selected_id} is not in the Holdout Test cohort (it belongs to Train or Cal-Val). Showing {fallback_id} instead.")
            matched = scored.loc[scored["SK_ID_CURR"] == fallback_id]
        cust = matched.iloc[0].to_dict()

    left_sc, right_xs = st.columns([1.05, 1.0], gap="medium")

    # ------------------------------------------------------------------
    # LEFT PANEL: Customer Underwriting Scorecard & SHAP Reasons
    # ------------------------------------------------------------------
    with left_sc:
        st.markdown('<div class="cp-section-title">Individual Underwriting Scorecard & Explainability</div>', unsafe_allow_html=True)

        pd_cal = float(cust["pd_calibrated"])
        pd_lr = cust.get("pd_logreg_cal", np.nan)
        pd_lr_txt = f"{float(pd_lr)*100:.2f}%" if pd.notna(pd_lr) else "Live Mode"
        grade = str(cust["risk_grade"])
        tone = grade_tone(grade)

        if is_live_custom:
            outcome_txt = str(cust.get("_score_source", "Custom Stress Scenario"))
            outcome_tone = "slate"
            id_disp = "CUSTOM SCENARIO"
        else:
            outcome_txt = "Observed Default (TARGET=1)" if int(cust["TARGET"]) == 1 else "Observed Non-Default (TARGET=0)"
            outcome_tone = "red" if int(cust["TARGET"]) == 1 else "green"
            id_disp = str(int(cust["SK_ID_CURR"]))

        st.markdown(
            f"""
            <div class="cp-panel">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.5rem;">
                    <div>
                        <span style="font-size:0.78rem; color:{MUTED}; font-weight:600;">APPLICANT PROFILE</span><br/>
                        <span style="font-family:IBM Plex Mono,monospace; font-size:1.10rem; font-weight:700; color:{NAVY};">{id_disp}</span>
                    </div>
                    <div style="text-align:right;">
                        {badge_html(grade, tone)} &nbsp; {badge_html(outcome_txt, outcome_tone)}
                    </div>
                </div>
                <div style="display:grid; grid-template-columns:repeat(3, 1fr); gap:0.5rem; border-top:1px solid #E2E8F0; padding-top:0.55rem;">
                    <div><span style="font-size:0.72rem; color:{MUTED};">Calibrated LightGBM PD</span><br/><strong style="font-family:IBM Plex Mono,monospace; font-size:1.05rem; color:{NAVY};">{pd_cal*100:.2f}%</strong></div>
                    <div><span style="font-size:0.72rem; color:{MUTED};">Challenger LogReg PD</span><br/><strong style="font-family:IBM Plex Mono,monospace; font-size:1.05rem; color:{SLATE};">{pd_lr_txt}</strong></div>
                    <div><span style="font-size:0.72rem; color:{MUTED};">Requested Credit</span><br/><strong style="font-family:IBM Plex Mono,monospace; font-size:1.05rem; color:{NAVY};">{cust['AMT_CREDIT']:,.0f} MU</strong></div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        prov_flags = (
            f"{badge_html('Bureau: ' + ('Yes' if cust['has_bureau_record'] == 1 else 'No Record'), 'slate')} "
            f"{badge_html('Card: ' + ('Yes' if cust['has_card_history'] == 1 else 'No History'), 'slate')} "
            f"{badge_html('Installments: ' + ('Yes' if cust['has_installment_history'] == 1 else 'No History'), 'slate')} "
            f"{badge_html('Thin-File (NTC)' if cust['is_thin_file'] == 1 else 'Thick-File', 'amber' if cust['is_thin_file'] == 1 else 'green')}"
        )
        st.markdown(prov_flags, unsafe_allow_html=True)

        dti_str = f"{cust['annuity_to_income_dti']*100:.1f}%" if pd.notna(cust["annuity_to_income_dti"]) else "N/A"
        ext2_str = f"{cust['EXT_SOURCE_2']:.3f}" if pd.notna(cust["EXT_SOURCE_2"]) else "Missing"
        ovd_str = f"{cust['bureau_total_overdue']:,.0f}" if pd.notna(cust["bureau_total_overdue"]) else "No Bureau Record"
        cc_str = f"{cust['cc_util_last_3m_max']*100:.1f}%" if pd.notna(cust["cc_util_last_3m_max"]) else "No Card History"
        dpd_str = f"{cust['inst_max_dpd_6m']:.0f} days" if pd.notna(cust["inst_max_dpd_6m"]) else "No EMI History"

        profile_tbl = pd.DataFrame(
            [
                {"Attribute": "Contract / Income Type", "Observed Value": f"{cust['NAME_CONTRACT_TYPE']} | {cust['NAME_INCOME_TYPE']}"},
                {"Attribute": "Income & Debt-to-Income (DTI)", "Observed Value": f"{cust['AMT_INCOME_TOTAL']:,.0f} MU | DTI {dti_str}"},
                {"Attribute": "External Score 2 / Bureau Overdue", "Observed Value": f"{ext2_str} | Overdue: {ovd_str}"},
                {"Attribute": "Recent Card Util / Max EMI DPD 6m", "Observed Value": f"{cc_str} | DPD 6m: {dpd_str}"},
                {"Attribute": "Early-Warning Triggers", "Observed Value": _customer_triggers(cust)},
            ]
        )
        st.dataframe(profile_tbl, width="stretch", hide_index=True)

        st.markdown('<div class="cp-section-title">Top-3 SHAP Risk Drivers (Why This Score Was Assigned)</div>', unsafe_allow_html=True)
        st.caption("Red = pushes default risk upward (adverse action driver); Green = protective factor reducing default risk.")
        shap_labels = [str(cust["top_reason_1"]), str(cust["top_reason_2"]), str(cust["top_reason_3"])]
        shap_vals = [float(cust["top_shap_1"]), float(cust["top_shap_2"]), float(cust["top_shap_3"])]
        fig_sh = go.Figure(
            go.Bar(
                y=shap_labels[::-1],
                x=shap_vals[::-1],
                orientation="h",
                marker_color=[CRIMSON if v > 0 else GREEN for v in shap_vals[::-1]],
            )
        )
        plotly_banking_layout(fig_sh, "", height=225)
        fig_sh.update_layout(margin=dict(l=12, r=20, t=18, b=34))
        fig_sh.update_xaxes(title_text="SHAP Log-Odds Impact")
        st.plotly_chart(fig_sh, width="stretch")

    # ------------------------------------------------------------------
    # RIGHT PANEL: ETB Cross-Sell Eligibility & Deterministic 80/20 Split
    # ------------------------------------------------------------------
    with right_xs:
        st.markdown('<div class="cp-section-title">ETB Personal Loan Cross-Sell & 80/20 Campaign Designer</div>', unsafe_allow_html=True)

        xs1, xs2 = st.columns(2)
        with xs1:
            max_xs_pd = st.slider("Cross-Sell Max PD (%)", min_value=2.0, max_value=12.0, value=6.0, step=0.5)
            xs_spread_pct = st.slider("Cross-Sell Net Spread (%)", min_value=4.0, max_value=16.0, value=10.0, step=0.5)
        with xs2:
            xs_lgd_pct = st.slider("Cross-Sell LGD (%)", min_value=40.0, max_value=90.0, value=70.0, step=5.0)
            xs_ops_cost = st.number_input("Campaign + Origination Ops (MU)", min_value=0, max_value=5000, value=1500, step=250)

        require_etb = st.checkbox("Require Prior Clean ETB History (Card or Installment)", value=True)
        exclude_thin = st.checkbox("Exclude Thin-File (NTC) from Auto-Pre-Approval", value=True)

        c_low_pd = pd_cal <= (max_xs_pd / 100.0)
        c_no_ews = int(cust["ews_any_flag"]) == 0
        c_etb = (int(cust["has_installment_history"]) == 1) or (int(cust["has_card_history"]) == 1)
        c_thick = int(cust["is_thin_file"]) == 0

        cust_ok = c_low_pd and c_no_ews and (c_etb if require_etb else True) and (c_thick if exclude_thin else True)
        verdict_badge = badge_html("QUALIFIED FOR CROSS-SELL" if cust_ok else "INELIGIBLE FOR CROSS-SELL", "green" if cust_ok else "red")
        st.markdown(f"**Selected Applicant Verdict:** &nbsp; {verdict_badge}", unsafe_allow_html=True)

        checks_df = pd.DataFrame(
            [
                {"Rule Gate": f"Calibrated PD <= {max_xs_pd:.1f}%", "Result": "PASS" if c_low_pd else f"FAIL ({pd_cal*100:.2f}%)"},
                {"Rule Gate": "Zero Active EWS Distress Flags", "Result": "PASS" if c_no_ews else f"FAIL ({_customer_triggers(cust)})"},
                {"Rule Gate": "Prior ETB Loan/Card Track Record", "Result": "PASS" if c_etb else ("FAIL (NTB)" if require_etb else "WAIVED")},
                {"Rule Gate": "Thick-File Bureau Coverage", "Result": "PASS" if c_thick else ("FAIL (Thin-File)" if exclude_thin else "WAIVED")},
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
                <div style="font-size:0.78rem; font-weight:700; color:{NAVY}; margin-bottom:0.35rem;">PORTFOLIO CAMPAIGN POOL (HASH-STABLE 80/20 SPLIT)</div>
                <div style="font-family:IBM Plex Mono,monospace; font-size:0.84rem; color:{SLATE};">
                    Eligible Pool: <strong>{n_pool:,}</strong> ({100.0*n_pool/len(scored):.1f}%) &nbsp;|&nbsp;
                    80% Test: <strong>{n_treat:,}</strong> &nbsp;|&nbsp;
                    20% Control: <strong>{n_ctrl:,}</strong><br/>
                    Pool Mean Calibrated PD: <strong>{mean_pool_pd*100:.2f}%</strong> &nbsp;|&nbsp;
                    Observed Pool Bad Rate: <strong>{obs_pool_bad*100:.2f}%</strong>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown('<div class="cp-section-title">Assumed Take-Up Scenario Sensitivity (No Fake Uplift Claimed)</div>', unsafe_allow_html=True)
        st.caption("Home Credit has no historical offer-response labels. Uses exact row-level PD and income-capped offer ticket (min(Credit, 2.5x Income)) on the 80% Treatment arm.")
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
                    "Assumed Conversion": f"{conv_pct:.0f}%",
                    "Projected Bookings (80% Arm)": f"{int(round(n_treat * rate)):,}",
                    "Projected Disbursed EAD (M MU)": f"{(total_treat_ead * rate) / 1e6:,.1f}",
                    "Projected Net Profit (M MU)": f"{(total_treat_profit * rate) / 1e6:,.2f}",
                }
            )
        st.dataframe(pd.DataFrame(sens_rows), width="stretch", hide_index=True)

        if not pool_df.empty:
            xs_csv = pool_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label=f"Download 80/20 Champion-Challenger Target List CSV ({n_pool:,} rows)",
                data=xs_csv,
                file_name="creditpulse_cross_sell_80_20_cohort.csv",
                mime="text/csv",
            )
