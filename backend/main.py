"""FastAPI scoring service for CreditPulse (native LightGBM Booster + JSON Platt calibrator).

Uses non-pickle artifacts exported by backend/export_model.py.
"""

from __future__ import annotations

import json
import logging
import math
import os
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

import lightgbm as lgb
import numpy as np
import pandas as pd
import shap
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger("creditpulse_api")
logging.basicConfig(level=logging.INFO)

MODEL_DIR = Path(__file__).resolve().parent / "model"
MODEL_TXT_PATH = MODEL_DIR / "model.txt"
META_JSON_PATH = MODEL_DIR / "metadata.json"

RATE_LIMIT_MAX_REQUESTS = int(os.getenv("RATE_LIMIT_MAX_REQUESTS", "30"))
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))

STATE: dict[str, Any] = {}
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)
_RATE_LOCK = threading.Lock()


def _platt_calibrate(raw_prob: float, coef: float, intercept: float) -> float:
    p_clip = min(max(float(raw_prob), 1e-6), 1.0 - 1e-6)
    logit = math.log(p_clip / (1.0 - p_clip))
    z = coef * logit + intercept
    if z >= 0:
        exp_neg = math.exp(-z)
        return 1.0 / (1.0 + exp_neg)
    exp_pos = math.exp(z)
    return exp_pos / (1.0 + exp_pos)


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


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _enforce_rate_limit(ip: str) -> None:
    if RATE_LIMIT_MAX_REQUESTS <= 0:
        return
    now = time.monotonic()
    cutoff = now - RATE_LIMIT_WINDOW_SECONDS
    with _RATE_LOCK:
        bucket = _RATE_BUCKETS[ip]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT_MAX_REQUESTS:
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit exceeded ({RATE_LIMIT_MAX_REQUESTS} req/{RATE_LIMIT_WINDOW_SECONDS}s). Retry shortly.",
            )
        bucket.append(now)
        # Opportunistically prune idle IP buckets to avoid unbounded memory growth.
        if len(_RATE_BUCKETS) > 1000:
            stale = [k for k, v in _RATE_BUCKETS.items() if not v or v[-1] <= cutoff]
            for k in stale:
                del _RATE_BUCKETS[k]


def load_model_state() -> None:
    meta = json.loads(META_JSON_PATH.read_text(encoding="utf-8"))
    booster = lgb.Booster(model_file=str(MODEL_TXT_PATH))
    STATE["booster"] = booster
    STATE["calibrator"] = meta["calibrator"]
    STATE["lgb_features"] = meta["lgb_features"]
    STATE["cat_categories"] = meta["cat_categories"]
    STATE["reason_labels"] = meta["reason_labels"]
    STATE["explainer"] = shap.TreeExplainer(booster)


@asynccontextmanager
async def lifespan(_: FastAPI):
    load_model_state()
    yield
    STATE.clear()


app = FastAPI(
    title="CreditPulse Scoring API",
    version="2.0.0",
    lifespan=lifespan,
)

configured_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
if configured_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=configured_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )
    logger.info("CORS restricted to explicit origins: %s", configured_origins)
else:
    # Keep zero-downtime compatibility until CORS_ORIGINS is pinned on Render.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000"],
        allow_origin_regex=r"https://.*\.vercel\.app$",
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )
    logger.warning(
        "CORS_ORIGINS is unset; falling back to https://*.vercel.app regex. "
        "Pin CORS_ORIGINS to your exact frontend origin for production."
    )


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response: Response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


class ApplicantScenario(BaseModel):
    NAME_CONTRACT_TYPE: Literal["Cash loans", "Revolving loans"] = "Cash loans"
    NAME_INCOME_TYPE: Literal[
        "Businessman",
        "Commercial associate",
        "Maternity leave",
        "Pensioner",
        "State servant",
        "Student",
        "Unemployed",
        "Working",
    ] = "Working"
    OCCUPATION_TYPE: str | None = Field(default=None, max_length=64)
    AMT_INCOME_TOTAL: float = Field(150000.0, gt=0, le=50_000_000)
    AMT_CREDIT: float = Field(450000.0, gt=0, le=20_000_000)
    AMT_ANNUITY: float = Field(24000.0, gt=0, le=2_000_000)
    AMT_GOODS_PRICE: float | None = Field(default=None, gt=0, le=20_000_000)
    age_years: float = Field(34.0, ge=18, le=90)
    employed_years_clean: float | None = Field(5.0, ge=0, le=60)
    is_employed_sentinel: int = Field(0, ge=0, le=1)
    has_bureau_record: int = Field(1, ge=0, le=1)
    ext_source_1: float | None = Field(default=None, ge=0.0, le=1.0)
    ext_source_2: float | None = Field(default=0.52, ge=0.0, le=1.0)
    ext_source_3: float | None = Field(default=None, ge=0.0, le=1.0)
    bureau_total_overdue: float | None = Field(0.0, ge=0, le=50_000_000)
    bureau_recent_loans_6m: float | None = Field(0.0, ge=0, le=50)
    bureau_active_debt_ratio: float | None = Field(0.35, ge=0, le=10.0)
    has_installment_history: int = Field(1, ge=0, le=1)
    inst_max_dpd_6m: float | None = Field(0.0, ge=0, le=3650)
    inst_late_count_6m: float | None = Field(0.0, ge=0, le=200)
    inst_underpaid_count_12m: float | None = Field(0.0, ge=0, le=200)
    has_card_history: int = Field(0, ge=0, le=1)
    cc_util_last_3m_max: float | None = Field(default=None, ge=0, le=5.0)
    cc_util_spike_60d: float | None = Field(default=None, ge=-5.0, le=5.0)
    cc_atm_draw_ratio_3m: float | None = Field(default=None, ge=0, le=5.0)

    @field_validator("OCCUPATION_TYPE")
    @classmethod
    def validate_occupation(cls, v: str | None) -> str | None:
        if v is None or v == "":
            return None
        allowed = STATE.get("cat_categories", {}).get("OCCUPATION_TYPE")
        if allowed is not None and v not in allowed:
            raise ValueError(f"Unsupported OCCUPATION_TYPE: {v!r}")
        return v


@app.get("/")
def root() -> dict[str, Any]:
    return {
        "service": "CreditPulse Scoring API",
        "version": "2.0.0",
        "status": "ok",
        "model_format": "lightgbm_native_txt",
        "endpoints": ["/health", "/score"],
    }


@app.get("/health")
def health() -> dict[str, Any]:
    if "booster" not in STATE:
        raise HTTPException(status_code=503, detail="Model not loaded")
    return {
        "status": "ok",
        "model": "champion_lightgbm",
        "model_format": "native_txt_no_pickle",
        "features": len(STATE["lgb_features"]),
        "cors_strict": bool(configured_origins),
    }


@app.post("/score")
def score_applicant(req: ApplicantScenario, request: Request) -> dict[str, Any]:
    _enforce_rate_limit(_client_ip(request))
    if "booster" not in STATE:
        raise HTTPException(status_code=503, detail="Model not loaded")

    has_bureau = bool(req.has_bureau_record)
    has_inst = bool(req.has_installment_history)
    has_card = bool(req.has_card_history)
    is_sentinel = bool(req.is_employed_sentinel)

    # Preserve 0.0 years of tenure separately from DAYS_EMPLOYED == 365243 sentinel.
    emp_years = np.nan if (is_sentinel or req.employed_years_clean is None) else float(req.employed_years_clean)

    # Keep each external bureau score independent (never duplicate EXT_SOURCE_2 into EXT_SOURCE_3).
    ext1 = float(req.ext_source_1) if req.ext_source_1 is not None else np.nan
    ext2 = float(req.ext_source_2) if req.ext_source_2 is not None else np.nan
    ext3 = float(req.ext_source_3) if req.ext_source_3 is not None else np.nan
    ext_vals = [v for v in (ext1, ext2, ext3) if not math.isnan(v)]
    ext_missing_count = 3 - len(ext_vals)
    ext_mean = float(sum(ext_vals) / len(ext_vals)) if ext_vals else np.nan
    ext_min = float(min(ext_vals)) if ext_vals else np.nan

    # Matches sql/05_build_feature_store.sql exactly.
    is_thin_file = 1 if (ext_missing_count >= 2 and not has_bureau) else 0

    goods_price = float(req.AMT_GOODS_PRICE) if req.AMT_GOODS_PRICE is not None else np.nan
    credit_to_goods = float(req.AMT_CREDIT) / goods_price if not math.isnan(goods_price) else np.nan

    bur_overdue = float(req.bureau_total_overdue or 0.0) if has_bureau else np.nan
    bur_recent_6m = float(req.bureau_recent_loans_6m or 0.0) if has_bureau else np.nan
    bur_active_ratio = float(req.bureau_active_debt_ratio or 0.0) if has_bureau else np.nan

    inst_dpd_6m = float(req.inst_max_dpd_6m or 0.0) if has_inst else np.nan
    inst_late_6m = float(req.inst_late_count_6m or 0.0) if has_inst else np.nan
    inst_underpaid_12m = float(req.inst_underpaid_count_12m or 0.0) if has_inst else np.nan

    cc_util = float(req.cc_util_last_3m_max or 0.0) if has_card else np.nan
    cc_spike = float(req.cc_util_spike_60d or 0.0) if has_card else np.nan
    cc_atm = float(req.cc_atm_draw_ratio_3m or 0.0) if has_card else np.nan

    payload: dict[str, Any] = {
        "NAME_CONTRACT_TYPE": req.NAME_CONTRACT_TYPE,
        "NAME_INCOME_TYPE": req.NAME_INCOME_TYPE,
        "OCCUPATION_TYPE": req.OCCUPATION_TYPE if req.OCCUPATION_TYPE else np.nan,
        "AMT_INCOME_TOTAL": float(req.AMT_INCOME_TOTAL),
        "AMT_CREDIT": float(req.AMT_CREDIT),
        "AMT_ANNUITY": float(req.AMT_ANNUITY),
        "AMT_GOODS_PRICE": goods_price,
        "age_years": float(req.age_years),
        "employed_years_clean": emp_years,
        "is_employed_sentinel": 1 if is_sentinel else 0,
        "annuity_to_income_dti": float(req.AMT_ANNUITY) / float(req.AMT_INCOME_TOTAL),
        "credit_to_income_lti": float(req.AMT_CREDIT) / float(req.AMT_INCOME_TOTAL),
        "credit_to_annuity_term": float(req.AMT_CREDIT) / float(req.AMT_ANNUITY),
        "credit_to_goods_ratio": credit_to_goods,
        "EXT_SOURCE_1": ext1,
        "EXT_SOURCE_2": ext2,
        "EXT_SOURCE_3": ext3,
        "ext_source_mean": ext_mean,
        "ext_source_min": ext_min,
        "ext_source_missing_count": ext_missing_count,
        "has_bureau_record": int(has_bureau),
        "has_card_history": int(has_card),
        "has_installment_history": int(has_inst),
        "is_thin_file": is_thin_file,
        "bureau_total_overdue": bur_overdue,
        "bureau_recent_loans_6m": bur_recent_6m,
        "bureau_active_debt_ratio": bur_active_ratio,
        "cc_util_last_3m_max": cc_util,
        "cc_util_spike_60d": cc_spike,
        "cc_atm_draw_ratio_3m": cc_atm,
        "inst_max_dpd_6m": inst_dpd_6m,
        "inst_late_count_6m": inst_late_6m,
        "inst_underpaid_count_12m": inst_underpaid_12m,
    }

    lgb_features: list[str] = STATE["lgb_features"]
    cat_categories: dict[str, list[str]] = STATE["cat_categories"]
    reason_labels: dict[str, str] = STATE["reason_labels"]

    row = {col: payload.get(col, np.nan) for col in lgb_features}
    provided_count = sum(1 for v in row.values() if not (v is None or (isinstance(v, float) and math.isnan(v))))

    X_row = pd.DataFrame([row])
    for col in lgb_features:
        if col in cat_categories:
            cat_type = pd.CategoricalDtype(categories=cat_categories[col], ordered=False)
            X_row[col] = X_row[col].where(X_row[col].isna(), X_row[col].astype(str)).astype(cat_type)
        else:
            X_row[col] = pd.to_numeric(X_row[col], errors="coerce").astype(float)

    raw_prob = float(STATE["booster"].predict(X_row)[0])
    cal = STATE["calibrator"]
    cal_pd = _platt_calibrate(raw_prob, float(cal["coef"]), float(cal["intercept"]))
    grade = _assign_risk_grade(cal_pd)

    shap_raw = STATE["explainer"].shap_values(X_row)
    shap_pos = np.asarray(shap_raw[1] if isinstance(shap_raw, list) else shap_raw, dtype=float)[0]
    top_idx = np.argsort(-shap_pos)[:3]

    top_reasons = [
        reason_labels.get(lgb_features[j], lgb_features[j])
        if shap_pos[j] > 0
        else f"Risk reducer: {reason_labels.get(lgb_features[j], lgb_features[j])}"
        for j in top_idx
    ]
    top_shaps = [round(float(shap_pos[j]), 4) for j in top_idx]

    # Exact EWS rules matching src/features/woe_iv_and_ews.py.
    r1 = int(
        has_bureau
        and (
            (req.bureau_total_overdue or 0) > 0
            or ((req.bureau_recent_loans_6m or 0) >= 3 and (req.bureau_active_debt_ratio or 0) > 0.70)
        )
    )
    r2 = int(
        has_inst
        and (
            (req.inst_max_dpd_6m or 0) > 30
            or ((req.inst_late_count_6m or 0) >= 2 and (req.inst_underpaid_count_12m or 0) >= 1)
        )
    )
    r3 = int(has_card and ((req.cc_util_last_3m_max or 0) > 0.85 and (req.cc_util_spike_60d or 0) > 0.25))
    r4 = int(has_card and ((req.cc_atm_draw_ratio_3m or 0) > 0.30))

    return {
        "pd_calibrated": round(cal_pd, 6),
        "risk_grade": grade,
        "top_reasons": top_reasons,
        "top_shaps": top_shaps,
        "is_thin_file": bool(is_thin_file),
        "ews_flags": {
            "r1": bool(r1),
            "r2": bool(r2),
            "r3": bool(r3),
            "r4": bool(r4),
            "any": bool(r1 or r2 or r3 or r4),
            "count": r1 + r2 + r3 + r4,
        },
        "feature_coverage": {
            "provided": provided_count,
            "total": len(lgb_features),
            "ext_source_missing_count": ext_missing_count,
        },
        "source": "Live LightGBM + SHAP",
    }
