"""Online single-applicant calibrated PD & SHAP adverse-action scoring helper."""

from __future__ import annotations

import pickle
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import shap

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src.models.train_and_calibrate import (
    apply_calibrator,
    assign_risk_grade,
    extract_top_shap_reasons,
)

BUNDLE_PATH = ROOT_DIR / "data" / "processed" / "champion_bundle.pkl"


def score_single_applicant(applicant_features: dict[str, Any], bundle_path: Path = BUNDLE_PATH) -> dict[str, Any]:
    """Score one unseen applicant dictionary and return calibrated PD, Risk Grade, and Top-3 SHAP reasons."""
    with open(bundle_path, "rb") as f:
        bundle = pickle.load(f)

    lgb_features: list[str] = bundle["lgb_features"]
    cat_categories: dict[str, list[str]] = bundle["cat_categories"]
    lgb_model = bundle["lgb_model"]
    lgb_calibrator = bundle["lgb_calibrator"]

    row = {col: applicant_features.get(col, np.nan) for col in lgb_features}
    X_row = pd.DataFrame([row])
    for col in lgb_features:
        if col in cat_categories:
            cat_type = pd.CategoricalDtype(categories=cat_categories[col], ordered=False)
            X_row[col] = X_row[col].where(X_row[col].isna(), X_row[col].astype(str)).astype(cat_type)
        else:
            X_row[col] = pd.to_numeric(X_row[col], errors="coerce").astype(float)

    raw_prob = lgb_model.predict_proba(X_row)[:, 1]
    cal_pd = float(apply_calibrator(lgb_calibrator, raw_prob)[0])
    grade = str(assign_risk_grade(pd.Series([cal_pd])).iloc[0])

    explainer = shap.TreeExplainer(lgb_model)
    shap_raw = explainer.shap_values(X_row)
    shap_pos = np.asarray(shap_raw[1] if isinstance(shap_raw, list) else shap_raw, dtype=float)
    reasons = extract_top_shap_reasons(shap_pos, lgb_features, top_k=3).iloc[0]

    return {
        "pd_calibrated": round(cal_pd, 6),
        "risk_grade": grade,
        "top_reasons": [
            str(reasons["top_reason_1"]),
            str(reasons["top_reason_2"]),
            str(reasons["top_reason_3"]),
        ],
        "top_shaps": [
            float(reasons["top_shap_1"]),
            float(reasons["top_shap_2"]),
            float(reasons["top_shap_3"]),
        ],
    }
