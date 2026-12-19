"""Lightweight FastAPI scoring service for CreditPulse live LightGBM + SHAP inference."""

from __future__ import annotations

import os
import pickle
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import shap
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

BUNDLE_PATH = Path(__file__).resolve().parent / "champion_bundle.pkl"

REASON_LABELS: dict[str, str] = {
    "EXT_SOURCE_1": "Low external credit bureau score (Source 1)",
    "EXT_SOURCE_2": "Low external credit bureau score (Source 2)",
    "EXT_SOURCE_3": "Low external credit bureau score (Source 3)",
    "ext_source_mean": "Weak composite external bureau score",
    "ext_source_min": "Weakest external bureau score flag",
    "ext_source_missing_count": "Thin external bureau score coverage",
    "credit_to_annuity_term": "Extended or unbalanced loan repayment term",
    "annuity_to_income_dti": "Elevated Debt-to-Income (DTI) burden",
    "credit_to_income_lti": "High Loan-to-Income leverage ratio",
    "credit_to_goods_ratio": "Loan amount exceeds financed goods value",
    "AMT_CREDIT": "High requested loan exposure (EAD)",
    "AMT_ANNUITY": "High periodic EMI obligation",
    "AMT_GOODS_PRICE": "Financed asset price risk tier",
    "AMT_INCOME_TOTAL": "Income capacity tier",
    "age_years": "Borrower age profile",
    "employed_years_clean": "Short or unstable employment tenure",
    "is_employed_sentinel": "Unemployed or pensioner employment status",
    "CNT_CHILDREN": "Household dependent count",
    "CNT_FAM_MEMBERS": "Household size expense load",
    "FLAG_OWN_CAR": "Asset ownership indicator (vehicle)",
    "FLAG_OWN_REALTY": "Property ownership indicator",
    "NAME_CONTRACT_TYPE": "Loan contract product risk",
    "NAME_INCOME_TYPE": "Income source stability category",
    "NAME_EDUCATION_TYPE": "Education demographic risk profile",
    "NAME_HOUSING_TYPE": "Housing tenure stability profile",
    "OCCUPATION_TYPE": "Higher-risk occupation category",
    "ORGANIZATION_TYPE": "Employer industry risk tier",
    "REGION_RATING_CLIENT": "Higher-risk regional branch tier",
    "app_bureau_inq_mon": "Recent 30-day external bureau inquiries",
    "app_bureau_inq_qrt": "Quarterly external bureau inquiry volume",
    "app_bureau_inq_year": "Annual external bureau inquiry velocity",
    "has_bureau_inq_data": "Bureau inquiry history availability flag",
    "has_bureau_record": "External bureau file presence flag",
    "has_card_history": "Prior bank credit card relationship flag",
    "has_installment_history": "Prior bank installment history flag",
    "is_thin_file": "Thin-file / New-to-Credit (NTC) profile",
    "bureau_total_loans": "Total historical external bureau tradelines",
    "bureau_active_loans": "Multiple active external bureau tradelines",
    "bureau_closed_loans": "Closed external bureau tradeline depth",
    "bureau_recent_loans_6m": "Recent external loan-stacking (last 6m)",
    "bureau_recent_loans_12m": "High external borrowing velocity (last 12m)",
    "bureau_card_loans_count": "External credit card tradeline count",
    "bureau_microloan_count": "High share of high-risk microloans",
    "bureau_total_credit": "Total external bureau credit exposure",
    "bureau_total_debt": "Total active external bureau debt balance",
    "bureau_total_overdue": "Active external bureau overdue balance",
    "bureau_debt_to_credit_ratio": "High lifetime external debt-to-credit ratio",
    "bureau_active_debt_ratio": "High active external debt utilization",
    "bureau_overdue_loan_count": "Multiple overdue external bureau loans",
    "bureau_max_dpd": "High Days Past Due on external bureau loans",
    "bureau_prolong_count": "Repeated external loan extensions/prolongations",
    "bureau_days_since_last_credit": "Very recent external credit opening",
    "bureau_oldest_credit_days": "Short external credit bureau history age",
    "cc_months_count": "Credit card relationship tenure (months)",
    "cc_latest_limit": "Current revolving credit card limit tier",
    "cc_latest_balance": "Elevated current credit card balance",
    "cc_latest_util": "High latest credit card utilization ratio",
    "cc_util_last_3m_max": "Elevated recent 3-month card utilization",
    "cc_util_last_2m_avg": "High 60-day average card utilization",
    "cc_util_prior_4m_avg": "Prior-quarter card utilization baseline",
    "cc_util_12m_avg": "High 12-month average card utilization",
    "cc_util_spike_60d": "Sharp 60-day card utilization spike",
    "cc_atm_draw_ratio_3m": "Elevated ATM cash-advance drawdown ratio",
    "cc_min_pay_only_months_6m": "Repeated minimum-due-only card payments",
    "cc_max_dpd_6m": "Recent credit card delinquency (6m DPD)",
    "cc_max_dpd_12m": "Historical credit card delinquency (12m DPD)",
    "inst_total_count": "Prior installment payment depth",
    "inst_late_count_3m": "Late EMI payments in past 3 months",
    "inst_late_count_6m": "Multiple late EMI payments (last 6m)",
    "inst_late_count_12m": "Repeated late EMI payments (last 12m)",
    "inst_underpaid_count_12m": "Shortfall / underpaid EMI installments",
    "inst_unpaid_count_12m": "Unpaid / missing-entry EMI installments (12m)",
    "inst_max_dpd_3m": "Recent installment delinquency (last 3m)",
    "inst_max_dpd_6m": "Recent installment delinquency (last 6m)",
    "inst_max_dpd_12m": "Historical installment delinquency (last 12m)",
    "inst_avg_dpd_prior_9m": "Prior 9-month installment delinquency baseline",
    "inst_dpd_trend_3m_vs_12m": "Worsening recent EMI delinquency trend",
    "inst_payment_ratio_12m": "Low installment repayment coverage ratio",
}

STATE: dict[str, Any] = {}


def _to_logit(p: np.ndarray) -> np.ndarray:
    p_clip = np.clip(p, 1e-6, 1.0 - 1e-6)
    return np.log(p_clip / (1.0 - p_clip)).reshape(-1, 1)


def _apply_calibrator(calibrator_obj: tuple[str, object], raw_probs: np.ndarray) -> np.ndarray:
    kind, model = calibrator_obj
    if kind == "platt":
        return model.predict_proba(_to_logit(raw_probs))[:, 1]
    return np.clip(model.transform(raw_probs), 1e-5, 1.0 - 1e-5)


def _assign_risk_grade(pd_val: float) -> str:
    if pd_val <= 0.04:
        return "A (Prime <4%)"
    if pd_val <= 0.08:
        return "B (Near-Prime 4-8%)"
    if pd_val <= 0.14:
        return "C (Standard 8-14%)"
    if pd_val <= 0.22:
        return "D (Sub-Prime 14-22%)"
    return "E (High Risk >=22%)"


@asynccontextmanager
async def lifespan(_: FastAPI):
    with open(BUNDLE_PATH, "rb") as f:
        bundle = pickle.load(f)
    STATE["lgb_features"] = bundle["lgb_features"]
    STATE["cat_categories"] = bundle["cat_categories"]
    STATE["lgb_model"] = bundle["lgb_model"]
    STATE["lgb_calibrator"] = bundle["lgb_calibrator"]
    STATE["explainer"] = shap.TreeExplainer(bundle["lgb_model"])
    yield
    STATE.clear()


app = FastAPI(
    title="CreditPulse Live Scoring API",
    version="1.0.0",
    lifespan=lifespan,
)

extra_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", *extra_origins],
    allow_origin_regex=r"https://.*\.vercel\.app$",
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


class ApplicantScenario(BaseModel):
    NAME_CONTRACT_TYPE: str = "Cash loans"
    AMT_INCOME_TOTAL: float = Field(150000.0, gt=0)
    AMT_CREDIT: float = Field(450000.0, gt=0)
    AMT_ANNUITY: float = Field(24000.0, gt=0)
    age_years: float = Field(34.0, ge=18, le=90)
    employed_years_clean: float | None = Field(5.0, ge=0, le=60)
    has_bureau_record: int = Field(1, ge=0, le=1)
    ext_source_2: float | None = Field(0.52, ge=0.0, le=1.0)
    bureau_total_overdue: float | None = Field(0.0, ge=0)
    bureau_recent_loans_6m: float | None = Field(0.0, ge=0)
    bureau_active_debt_ratio: float | None = Field(0.35, ge=0)
    has_installment_history: int = Field(1, ge=0, le=1)
    inst_max_dpd_6m: float | None = Field(0.0, ge=0)
    has_card_history: int = Field(0, ge=0, le=1)
    cc_util_last_3m_max: float | None = Field(None, ge=0)
    cc_util_spike_60d: float | None = None
    cc_atm_draw_ratio_3m: float | None = Field(None, ge=0)


@app.get("/")
def root() -> dict[str, Any]:
    return {
        "service": "CreditPulse Live Scoring API",
        "status": "ok",
        "endpoints": ["/health", "/score"],
    }


@app.get("/health")
def health() -> dict[str, Any]:
    if "lgb_model" not in STATE:
        raise HTTPException(status_code=503, detail="Model not loaded")
    return {
        "status": "ok",
        "model": "champion_lightgbm",
        "features": len(STATE["lgb_features"]),
    }


@app.post("/score")
def score_applicant(req: ApplicantScenario) -> dict[str, Any]:
    if "lgb_model" not in STATE:
        raise HTTPException(status_code=503, detail="Model not loaded")

    has_bureau = bool(req.has_bureau_record)
    has_inst = bool(req.has_installment_history)
    has_card = bool(req.has_card_history)
    is_thin = 0 if has_bureau else 1

    emp_years = float(req.employed_years_clean) if req.employed_years_clean and req.employed_years_clean > 0 else np.nan
    ext2 = float(req.ext_source_2) if has_bureau and req.ext_source_2 is not None else np.nan
    bur_overdue = float(req.bureau_total_overdue or 0.0) if has_bureau else np.nan
    bur_recent_6m = float(req.bureau_recent_loans_6m or 0.0) if has_bureau else np.nan
    bur_active_ratio = float(req.bureau_active_debt_ratio or 0.0) if has_bureau else np.nan
    inst_dpd_6m = float(req.inst_max_dpd_6m or 0.0) if has_inst else np.nan
    cc_util = float(req.cc_util_last_3m_max or 0.0) if has_card else np.nan
    cc_spike = float(req.cc_util_spike_60d or 0.0) if has_card else np.nan
    cc_atm = float(req.cc_atm_draw_ratio_3m or 0.0) if has_card else np.nan

    payload: dict[str, Any] = {
        "NAME_CONTRACT_TYPE": req.NAME_CONTRACT_TYPE,
        "NAME_INCOME_TYPE": "Working",
        "NAME_EDUCATION_TYPE": "Secondary / secondary special",
        "OCCUPATION_TYPE": "Laborers",
        "AMT_INCOME_TOTAL": float(req.AMT_INCOME_TOTAL),
        "AMT_CREDIT": float(req.AMT_CREDIT),
        "AMT_ANNUITY": float(req.AMT_ANNUITY),
        "AMT_GOODS_PRICE": float(req.AMT_CREDIT),
        "age_years": float(req.age_years),
        "employed_years_clean": emp_years,
        "is_employed_sentinel": 0 if not np.isnan(emp_years) else 1,
        "annuity_to_income_dti": float(req.AMT_ANNUITY) / max(float(req.AMT_INCOME_TOTAL), 1.0),
        "credit_to_income_lti": float(req.AMT_CREDIT) / max(float(req.AMT_INCOME_TOTAL), 1.0),
        "credit_to_annuity_term": float(req.AMT_CREDIT) / max(float(req.AMT_ANNUITY), 1.0),
        "EXT_SOURCE_1": np.nan,
        "EXT_SOURCE_2": ext2,
        "EXT_SOURCE_3": ext2,
        "ext_source_mean": ext2,
        "ext_source_min": ext2,
        "ext_source_missing_count": 1 if has_bureau else 3,
        "has_bureau_record": int(has_bureau),
        "has_card_history": int(has_card),
        "has_installment_history": int(has_inst),
        "is_thin_file": is_thin,
        "bureau_total_overdue": bur_overdue,
        "bureau_recent_loans_6m": bur_recent_6m,
        "bureau_active_debt_ratio": bur_active_ratio,
        "cc_util_last_3m_max": cc_util,
        "cc_util_spike_60d": cc_spike,
        "cc_atm_draw_ratio_3m": cc_atm,
        "inst_max_dpd_6m": inst_dpd_6m,
    }

    lgb_features: list[str] = STATE["lgb_features"]
    cat_categories: dict[str, list[str]] = STATE["cat_categories"]
    row = {col: payload.get(col, np.nan) for col in lgb_features}
    X_row = pd.DataFrame([row])
    for col in lgb_features:
        if col in cat_categories:
            cat_type = pd.CategoricalDtype(categories=cat_categories[col], ordered=False)
            X_row[col] = X_row[col].where(X_row[col].isna(), X_row[col].astype(str)).astype(cat_type)
        else:
            X_row[col] = pd.to_numeric(X_row[col], errors="coerce").astype(float)

    raw_prob = STATE["lgb_model"].predict_proba(X_row)[:, 1]
    cal_pd = float(_apply_calibrator(STATE["lgb_calibrator"], raw_prob)[0])
    grade = _assign_risk_grade(cal_pd)

    shap_raw = STATE["explainer"].shap_values(X_row)
    shap_pos = np.asarray(shap_raw[1] if isinstance(shap_raw, list) else shap_raw, dtype=float)[0]
    top_idx = np.argsort(-shap_pos)[:3]

    top_reasons = [
        REASON_LABELS.get(lgb_features[j], lgb_features[j])
        if shap_pos[j] > 0
        else f"Below-average risk: {REASON_LABELS.get(lgb_features[j], lgb_features[j])}"
        for j in top_idx
    ]
    top_shaps = [round(float(shap_pos[j]), 4) for j in top_idx]

    r1 = int(has_bureau and ((req.bureau_total_overdue or 0) > 0 or ((req.bureau_recent_loans_6m or 0) >= 3 and (req.bureau_active_debt_ratio or 0) > 0.70)))
    r2 = int(has_inst and ((req.inst_max_dpd_6m or 0) > 30))
    r3 = int(has_card and ((req.cc_util_last_3m_max or 0) > 0.85 and (req.cc_util_spike_60d or 0) > 0.25))
    r4 = int(has_card and ((req.cc_atm_draw_ratio_3m or 0) > 0.30))

    return {
        "pd_calibrated": round(cal_pd, 6),
        "risk_grade": grade,
        "top_reasons": top_reasons,
        "top_shaps": top_shaps,
        "ews_flags": {
            "r1": bool(r1),
            "r2": bool(r2),
            "r3": bool(r3),
            "r4": bool(r4),
            "any": bool(r1 or r2 or r3 or r4),
            "count": r1 + r2 + r3 + r4,
        },
        "source": "Live LightGBM + SHAP",
    }
