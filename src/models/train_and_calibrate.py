"""Milestone 3: Challenger (WoE LogReg) vs Champion (Calibrated LightGBM), PSI, Fairness, and SHAP."""

from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import shap
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT_DIR))

from src.economics.simulator import simulate_cutoff_curve
from src.features.woe_iv_and_ews import (
    _assign_categorical_bins,
    _assign_numeric_bins,
    assign_ews_flags,
    evaluate_ews_rules,
)

PROCESSED_DIR = ROOT_DIR / "data" / "processed"
ARTIFACTS_DIR = ROOT_DIR / "data" / "artifacts"

RANDOM_STATE = 42
EXCLUDED_MODEL_COLS = {"SK_ID_CURR", "TARGET", "CODE_GENDER", "NAME_FAMILY_STATUS"}

CATEGORICAL_COLS = [
    "NAME_CONTRACT_TYPE",
    "FLAG_OWN_CAR",
    "FLAG_OWN_REALTY",
    "NAME_INCOME_TYPE",
    "NAME_EDUCATION_TYPE",
    "NAME_HOUSING_TYPE",
    "OCCUPATION_TYPE",
    "ORGANIZATION_TYPE",
]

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


def compute_ks_stat(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    """Compute Kolmogorov-Smirnov (KS) maximum separation between good and bad CDFs."""
    fpr, tpr, _ = roc_curve(y_true, y_prob)
    return float(np.max(np.abs(tpr - fpr)))


def _to_logit(p: np.ndarray) -> np.ndarray:
    p_clip = np.clip(p, 1e-6, 1.0 - 1e-6)
    return np.log(p_clip / (1.0 - p_clip)).reshape(-1, 1)


def fit_best_calibrator(raw_cal: np.ndarray, y_cal: np.ndarray) -> tuple[str, object]:
    """Select Platt (logit sigmoid) vs Isotonic via 5-fold CV Brier on cal_val (zero test peeking)."""
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    platt_oof = np.zeros_like(raw_cal, dtype=float)
    iso_oof = np.zeros_like(raw_cal, dtype=float)

    for tr_i, va_i in skf.split(raw_cal, y_cal):
        platt = LogisticRegression(C=1e6, solver="lbfgs")
        platt.fit(_to_logit(raw_cal[tr_i]), y_cal[tr_i])
        platt_oof[va_i] = platt.predict_proba(_to_logit(raw_cal[va_i]))[:, 1]

        iso = IsotonicRegression(out_of_bounds="clip")
        iso.fit(raw_cal[tr_i], y_cal[tr_i])
        iso_oof[va_i] = iso.transform(raw_cal[va_i])

    brier_platt = brier_score_loss(y_cal, platt_oof)
    brier_iso = brier_score_loss(y_cal, iso_oof)

    if brier_platt <= brier_iso:
        final = LogisticRegression(C=1e6, solver="lbfgs")
        final.fit(_to_logit(raw_cal), y_cal)
        return f"Platt (CV Brier {brier_platt:.5f} <= Iso {brier_iso:.5f})", ("platt", final)

    final = IsotonicRegression(out_of_bounds="clip")
    final.fit(raw_cal, y_cal)
    return f"Isotonic (CV Brier {brier_iso:.5f} < Platt {brier_platt:.5f})", ("isotonic", final)


def apply_calibrator(calibrator_obj: tuple[str, object], raw_probs: np.ndarray) -> np.ndarray:
    kind, model = calibrator_obj
    if kind == "platt":
        return model.predict_proba(_to_logit(raw_probs))[:, 1]
    return np.clip(model.transform(raw_probs), 1e-5, 1.0 - 1e-5)


def compute_metrics(y_true: np.ndarray, y_prob: np.ndarray) -> dict[str, float]:
    """Compute core banking validation metrics."""
    auc = float(roc_auc_score(y_true, y_prob))
    ks = compute_ks_stat(y_true, y_prob)
    return {
        "roc_auc": round(auc, 4),
        "gini": round(2.0 * auc - 1.0, 4),
        "ks_stat": round(ks, 4),
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 5),
        "mean_pred_pd_pct": round(100.0 * float(np.mean(y_prob)), 3),
        "actual_bad_rate_pct": round(100.0 * float(np.mean(y_true)), 3),
    }


def transform_woe(
    df: pd.DataFrame,
    features: list[str],
    woe_specs: dict[str, dict],
) -> pd.DataFrame:
    """Apply train-fitted WoE mapping to any dataset split without leakage."""
    woe_cols: dict[str, pd.Series] = {}
    for col in features:
        spec = woe_specs[col]
        kind = spec["kind"]
        if kind == "numeric_discrete":
            s_num = pd.to_numeric(df[col], errors="coerce").astype(float)
            binned = _assign_numeric_bins(s_num, None, spec["discrete_vals"])
        elif kind == "numeric_quantile":
            s_num = pd.to_numeric(df[col], errors="coerce").astype(float)
            binned = _assign_numeric_bins(s_num, spec["edges"], None)
        else:
            binned = _assign_categorical_bins(df[col], spec["kept_cats"])
        woe_cols[col] = binned.map(spec["woe_map"]).fillna(spec["default_woe"]).astype(float)
    return pd.DataFrame(woe_cols, index=df.index)


def prune_collinear_woe(
    X_train_woe: pd.DataFrame,
    ranked_features: list[str],
    threshold: float = 0.85,
) -> tuple[list[str], list[dict[str, object]]]:
    """Greedily retain highest-IV features while dropping pairs with |corr| > threshold."""
    corr = X_train_woe[ranked_features].corr().abs()
    kept: list[str] = []
    dropped: list[dict[str, object]] = []

    for feat in ranked_features:
        conflict = None
        max_r = 0.0
        for prev in kept:
            r = float(corr.loc[feat, prev])
            if r > threshold:
                conflict = prev
                max_r = r
                break
        if conflict is not None:
            dropped.append({"dropped_feature": feat, "kept_higher_iv_feature": conflict, "abs_corr": round(max_r, 4)})
        else:
            kept.append(feat)
    return kept, dropped


def build_decile_lift(y_true: np.ndarray, pd_cal: np.ndarray) -> pd.DataFrame:
    """Create 10-decile risk ranking, calibration check, and default capture table."""
    frame = pd.DataFrame({"y": y_true, "pd": pd_cal}).sort_values("pd", ascending=False).reset_index(drop=True)
    frame["decile"] = pd.qcut(frame.index, q=10, labels=list(range(1, 11)))

    total_bads = float(frame["y"].sum())
    base_rate = float(frame["y"].mean())

    agg = (
        frame.groupby("decile", observed=False)
        .agg(
            n_accounts=("y", "count"),
            actual_bads=("y", "sum"),
            actual_bad_rate_pct=("y", lambda s: 100.0 * s.mean()),
            mean_pred_pd_pct=("pd", lambda s: 100.0 * s.mean()),
            min_pd_pct=("pd", lambda s: 100.0 * s.min()),
            max_pd_pct=("pd", lambda s: 100.0 * s.max()),
        )
        .reset_index()
    )
    agg["decile"] = agg["decile"].astype(int)
    agg["calib_diff_pct"] = (agg["mean_pred_pd_pct"] - agg["actual_bad_rate_pct"]).round(3)
    agg["bad_share_pct"] = (100.0 * agg["actual_bads"] / total_bads).round(2)
    agg["cum_bad_capture_pct"] = agg["bad_share_pct"].cumsum().round(2)
    agg["lift"] = (agg["actual_bad_rate_pct"] / (100.0 * base_rate)).round(2)

    for c in ["actual_bad_rate_pct", "mean_pred_pd_pct", "min_pd_pct", "max_pd_pct"]:
        agg[c] = agg[c].round(3)
    return agg


def compute_psi_1d(expected: np.ndarray, actual: np.ndarray, n_bins: int = 10) -> float:
    """Compute Population Stability Index (PSI) using quantile edges fitted on expected (train)."""
    exp_clean = expected[~np.isnan(expected)]
    act_clean = actual[~np.isnan(actual)]
    if len(exp_clean) == 0 or len(act_clean) == 0:
        return 0.0

    _, edges = pd.qcut(exp_clean, q=n_bins, retbins=True, duplicates="drop")
    edges = edges.tolist()
    edges[0] = -np.inf
    edges[-1] = np.inf

    exp_counts = pd.cut(exp_clean, bins=edges, include_lowest=True).value_counts().sort_index()
    act_counts = pd.cut(act_clean, bins=edges, include_lowest=True).value_counts().sort_index()

    exp_pct = np.maximum(exp_counts.to_numpy(dtype=float) / len(exp_clean), 1e-6)
    act_pct = np.maximum(act_counts.to_numpy(dtype=float) / len(act_clean), 1e-6)
    return float(np.sum((act_pct - exp_pct) * np.log(act_pct / exp_pct)))


def assign_risk_grade(pd_series: pd.Series) -> pd.Series:
    """Map calibrated PD into standard 5-tier banking Risk Grades (A to E)."""
    return pd.cut(
        pd_series,
        bins=[-0.001, 0.04, 0.08, 0.14, 0.22, 1.01],
        labels=["A (Prime <4%)", "B (Near-Prime 4-8%)", "C (Standard 8-14%)", "D (Sub-Prime 14-22%)", "E (High Risk >=22%)"],
    ).astype(str)


def prepare_lgb_frames(
    train_df: pd.DataFrame,
    cal_df: pd.DataFrame,
    test_df: pd.DataFrame,
    feature_cols: list[str],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Prepare feature matrices for LightGBM preserving native NaNs and train-only categories."""
    X_tr = train_df[feature_cols].copy()
    X_ca = cal_df[feature_cols].copy()
    X_te = test_df[feature_cols].copy()

    for col in CATEGORICAL_COLS:
        if col not in feature_cols:
            continue
        cats = sorted(X_tr[col].dropna().astype(str).unique().tolist())
        cat_type = pd.CategoricalDtype(categories=cats, ordered=False)
        for frame in (X_tr, X_ca, X_te):
            frame[col] = frame[col].where(frame[col].isna(), frame[col].astype(str)).astype(cat_type)
    return X_tr, X_ca, X_te


def extract_top_shap_reasons(
    shap_matrix: np.ndarray,
    feature_names: list[str],
    top_k: int = 3,
) -> pd.DataFrame:
    """Extract Top-K upward-risk SHAP features and human-readable adverse-action codes."""
    n_rows = shap_matrix.shape[0]
    idx_sorted = np.argsort(-shap_matrix, axis=1)[:, :top_k]
    rows_idx = np.arange(n_rows)[:, None]
    top_vals = shap_matrix[rows_idx, idx_sorted]

    out: dict[str, list] = {}
    for rank in range(top_k):
        col_indices = idx_sorted[:, rank]
        vals = top_vals[:, rank]
        feat_codes = [feature_names[j] for j in col_indices]
        labels = [
            f"{REASON_LABELS.get(f, f)} (+{v:.3f})" if v > 0 else f"Below-average risk factor: {f} ({v:.3f})"
            for f, v in zip(feat_codes, vals)
        ]
        out[f"top_reason_{rank + 1}"] = labels
        out[f"top_feature_{rank + 1}"] = feat_codes
        out[f"top_shap_{rank + 1}"] = np.round(vals, 4)
    return pd.DataFrame(out)


def main() -> int:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    print("1. Loading master feature store and deterministic splits...")
    df = pd.read_parquet(PROCESSED_DIR / "features_master.parquet")
    splits = pd.read_parquet(PROCESSED_DIR / "split_assignments.parquet")
    df = df.merge(splits, on="SK_ID_CURR", how="inner")

    train_df = df[df["split"] == "train"].reset_index(drop=True)
    cal_df = df[df["split"] == "cal_val"].reset_index(drop=True)
    test_df = df[df["split"] == "test"].reset_index(drop=True)

    y_train = train_df["TARGET"].to_numpy(dtype=int)
    y_cal = cal_df["TARGET"].to_numpy(dtype=int)
    y_test = test_df["TARGET"].to_numpy(dtype=int)

    # ------------------------------------------------------------------
    # MODEL A: Challenger - WoE + Collinearity-Pruned Logistic Regression
    # ------------------------------------------------------------------
    print("2. Training Challenger: WoE + Collinearity-Pruned Logistic Regression...")
    woe_summary = pd.read_parquet(ARTIFACTS_DIR / "woe_iv_summary.parquet")
    with open(PROCESSED_DIR / "woe_specs.pkl", "rb") as f:
        woe_specs = pickle.load(f)

    iv_candidates = woe_summary.loc[woe_summary["keep_for_woe_model"], "feature"].tolist()
    X_tr_woe_all = transform_woe(train_df, iv_candidates, woe_specs)
    kept_lr_feats, dropped_lr = prune_collinear_woe(X_tr_woe_all, iv_candidates, threshold=0.85)
    print(f"   WoE Logistic features: {len(kept_lr_feats)} kept after pruning {len(dropped_lr)} collinear features:")
    for d in dropped_lr:
        print(f"     - Dropped {d['dropped_feature']} (|r|={d['abs_corr']} with {d['kept_higher_iv_feature']})")

    X_tr_lr = X_tr_woe_all[kept_lr_feats]
    X_ca_lr = transform_woe(cal_df, kept_lr_feats, woe_specs)
    X_te_lr = transform_woe(test_df, kept_lr_feats, woe_specs)

    lr_pipe = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("logreg", LogisticRegression(class_weight="balanced", C=1.0, max_iter=1000, random_state=RANDOM_STATE)),
        ]
    )
    lr_pipe.fit(X_tr_lr, y_train)

    raw_cal_lr = lr_pipe.predict_proba(X_ca_lr)[:, 1]
    raw_test_lr = lr_pipe.predict_proba(X_te_lr)[:, 1]

    lr_cal_desc, lr_calibrator = fit_best_calibrator(raw_cal_lr, y_cal)
    print(f"   Challenger Calibrator Selected: {lr_cal_desc}")
    pd_test_lr_cal = apply_calibrator(lr_calibrator, raw_test_lr)

    iv_lookup = dict(zip(woe_summary["feature"], woe_summary["iv"]))
    coef_df = pd.DataFrame(
        {
            "feature": kept_lr_feats,
            "std_coef": np.round(lr_pipe.named_steps["logreg"].coef_[0], 4),
            "abs_std_coef": np.round(np.abs(lr_pipe.named_steps["logreg"].coef_[0]), 4),
            "iv": [iv_lookup[f] for f in kept_lr_feats],
        }
    ).sort_values("abs_std_coef", ascending=False)
    coef_df.to_parquet(ARTIFACTS_DIR / "logreg_coefficients.parquet", index=False)

    # ------------------------------------------------------------------
    # MODEL B: Champion - LightGBM + Isotonic Calibration (No SMOTE)
    # ------------------------------------------------------------------
    print("\n3. Training Champion: Regularized LightGBM (native NaNs, no SMOTE)...")
    lgb_features = [c for c in df.columns if c not in (EXCLUDED_MODEL_COLS | {"split"})]
    missing_reason_map = sorted(set(lgb_features) - set(REASON_LABELS))
    assert not missing_reason_map, f"Missing banking REASON_LABELS for: {missing_reason_map}"
    X_tr_lgb, X_ca_lgb, X_te_lgb = prepare_lgb_frames(train_df, cal_df, test_df, lgb_features)

    lgb_model = lgb.LGBMClassifier(
        objective="binary",
        n_estimators=1500,
        learning_rate=0.03,
        num_leaves=31,
        max_depth=6,
        min_child_samples=100,
        subsample=0.8,
        subsample_freq=1,
        colsample_bytree=0.75,
        reg_alpha=1.0,
        reg_lambda=5.0,
        random_state=RANDOM_STATE,
        n_jobs=-1,
        verbose=-1,
    )
    lgb_model.fit(
        X_tr_lgb,
        y_train,
        eval_set=[(X_ca_lgb, y_cal)],
        eval_metric="auc",
        callbacks=[lgb.early_stopping(stopping_rounds=75, verbose=False)],
    )
    print(f"   LightGBM best_iteration_: {lgb_model.best_iteration_}")

    raw_tr_lgb = lgb_model.predict_proba(X_tr_lgb)[:, 1]
    raw_cal_lgb = lgb_model.predict_proba(X_ca_lgb)[:, 1]
    raw_test_lgb = lgb_model.predict_proba(X_te_lgb)[:, 1]

    lgb_cal_desc, lgb_calibrator = fit_best_calibrator(raw_cal_lgb, y_cal)
    print(f"   Champion Calibrator Selected  : {lgb_cal_desc}")

    pd_tr_lgb_cal = apply_calibrator(lgb_calibrator, raw_tr_lgb)
    pd_test_lgb_cal = apply_calibrator(lgb_calibrator, raw_test_lgb)

    # Save gain-based LightGBM feature importance
    imp_df = pd.DataFrame(
        {
            "feature": lgb_features,
            "gain_importance": lgb_model.booster_.feature_importance(importance_type="gain"),
            "split_importance": lgb_model.booster_.feature_importance(importance_type="split"),
        }
    ).sort_values("gain_importance", ascending=False)
    imp_df.to_parquet(ARTIFACTS_DIR / "feature_importance.parquet", index=False)

    # ------------------------------------------------------------------
    # BANKING VALIDATION SUITE (Strictly on Untouched Test Split)
    # ------------------------------------------------------------------
    print("\n4. Evaluating on Untouched Test Split (46,127 borrowers)...")
    metrics_lr_raw = compute_metrics(y_test, raw_test_lr)
    metrics_lr_cal = compute_metrics(y_test, pd_test_lr_cal)
    metrics_lgb_raw = compute_metrics(y_test, raw_test_lgb)
    metrics_lgb_cal = compute_metrics(y_test, pd_test_lgb_cal)

    print("   Challenger (WoE LogReg, Uncalibrated):", metrics_lr_raw)
    print("   Challenger (WoE LogReg, Calibrated)  :", metrics_lr_cal)
    print("   Champion   (LightGBM, Uncalibrated)  :", metrics_lgb_raw)
    print("   Champion   (LightGBM, Calibrated)    :", metrics_lgb_cal)

    decile_df = build_decile_lift(y_test, pd_test_lgb_cal)
    decile_df.to_parquet(ARTIFACTS_DIR / "decile_lift.parquet", index=False)
    print("\n=== Test Split Decile Lift & Calibration Table (Champion LightGBM) ===")
    print(decile_df.to_string(index=False))

    top2_capture = float(decile_df.loc[decile_df["decile"] == 2, "cum_bad_capture_pct"].iloc[0])
    max_abs_calib_err = float(decile_df["calib_diff_pct"].abs().max())
    print(f"\nTop-2 Decile Default Capture: {top2_capture:.2f}% | Max Decile Calibration Error: ±{max_abs_calib_err:.3f}%")

    # ------------------------------------------------------------------
    # GOVERNANCE: PSI, CSI, THIN-FILE & FAIR-LENDING AUDIT
    # ------------------------------------------------------------------
    print("\n5. Running PSI/CSI stability & Segment/Fairness audits...")
    score_psi = compute_psi_1d(pd_tr_lgb_cal, pd_test_lgb_cal, n_bins=10)
    psi_rows = [
        {
            "metric_name": "Champion Calibrated PD Score",
            "kind": "PSI",
            "psi_csi_value": round(score_psi, 5),
            "status": "Stable (<0.10)" if score_psi < 0.10 else ("Monitor (0.10-0.25)" if score_psi <= 0.25 else "Alert (>0.25)"),
        }
    ]
    top_csi_feats = [
        "ext_source_mean",
        "EXT_SOURCE_2",
        "EXT_SOURCE_3",
        "credit_to_annuity_term",
        "employed_years_clean",
        "bureau_debt_to_credit_ratio",
        "annuity_to_income_dti",
        "AMT_CREDIT",
        "AMT_INCOME_TOTAL",
        "age_years",
    ]
    for feat in top_csi_feats:
        val = compute_psi_1d(
            pd.to_numeric(train_df[feat], errors="coerce").to_numpy(dtype=float),
            pd.to_numeric(test_df[feat], errors="coerce").to_numpy(dtype=float),
            n_bins=10,
        )
        psi_rows.append(
            {
                "metric_name": feat,
                "kind": "CSI",
                "psi_csi_value": round(val, 5),
                "status": "Stable (<0.10)" if val < 0.10 else ("Monitor (0.10-0.25)" if val <= 0.25 else "Alert (>0.25)"),
            }
        )
    psi_df = pd.DataFrame(psi_rows)
    psi_df.to_parquet(ARTIFACTS_DIR / "psi_csi_monitor.parquet", index=False)
    print(f"   Score PSI (Train vs Test): {score_psi:.5f}")

    # Segment & Fair-Lending audit
    audit_frames = [
        ("Thin-File (NTC)", test_df["is_thin_file"] == 1),
        ("Thick-File", test_df["is_thin_file"] == 0),
        ("Has Card History", test_df["has_card_history"] == 1),
        ("No Card History", test_df["has_card_history"] == 0),
        ("Fairness Audit: Female (F)", test_df["CODE_GENDER"] == "F"),
        ("Fairness Audit: Male (M)", test_df["CODE_GENDER"] == "M"),
    ]
    seg_rows = []
    for label, mask in audit_frames:
        idx = mask.to_numpy()
        m = compute_metrics(y_test[idx], pd_test_lgb_cal[idx])
        approval_at_10pct = float(np.mean(pd_test_lgb_cal[idx] <= 0.10) * 100.0)
        seg_rows.append(
            {
                "segment": label,
                "n_accounts": int(idx.sum()),
                "approval_rate_at_10pct_cutoff": round(approval_at_10pct, 2),
                **m,
            }
        )
    seg_audit_df = pd.DataFrame(seg_rows)
    seg_audit_df.to_parquet(ARTIFACTS_DIR / "segment_fairness_audit.parquet", index=False)
    print("\n=== Segment & Fair-Lending Audit (Test Split) ===")
    print(seg_audit_df.to_string(index=False))

    # ------------------------------------------------------------------
    # SHAP ADVERSE-ACTION REASON CODES & SCORED PORTFOLIO ARTIFACT
    # ------------------------------------------------------------------
    print("\n6. Computing SHAP TreeExplainer values on test split (46,127 rows)...")
    explainer = shap.TreeExplainer(lgb_model)
    shap_raw = explainer.shap_values(X_te_lgb)
    if isinstance(shap_raw, list):
        shap_pos = np.asarray(shap_raw[1], dtype=float)
    else:
        shap_pos = np.asarray(shap_raw, dtype=float)

    reasons_df = extract_top_shap_reasons(shap_pos, lgb_features, top_k=3)
    ews_flags = assign_ews_flags(test_df)
    ews_test_summary = evaluate_ews_rules(test_df)
    ews_test_summary.to_parquet(ARTIFACTS_DIR / "ews_rule_summary_test.parquet", index=False)

    export_cols = [
        "SK_ID_CURR",
        "TARGET",
        "NAME_CONTRACT_TYPE",
        "CODE_GENDER",
        "NAME_INCOME_TYPE",
        "NAME_EDUCATION_TYPE",
        "OCCUPATION_TYPE",
        "AMT_INCOME_TOTAL",
        "AMT_CREDIT",
        "AMT_ANNUITY",
        "age_years",
        "employed_years_clean",
        "annuity_to_income_dti",
        "credit_to_income_lti",
        "credit_to_annuity_term",
        "EXT_SOURCE_1",
        "EXT_SOURCE_2",
        "EXT_SOURCE_3",
        "ext_source_mean",
        "has_bureau_record",
        "has_card_history",
        "has_installment_history",
        "is_thin_file",
        "bureau_active_loans",
        "bureau_total_overdue",
        "bureau_active_debt_ratio",
        "bureau_recent_loans_6m",
        "cc_latest_limit",
        "cc_latest_balance",
        "cc_util_last_3m_max",
        "cc_util_spike_60d",
        "cc_atm_draw_ratio_3m",
        "cc_max_dpd_6m",
        "inst_max_dpd_6m",
        "inst_late_count_6m",
        "inst_underpaid_count_12m",
    ]
    scored = test_df[export_cols].copy()
    scored["pd_calibrated"] = np.round(pd_test_lgb_cal, 6)
    scored["pd_logreg_cal"] = np.round(pd_test_lr_cal, 6)
    scored["risk_grade"] = assign_risk_grade(scored["pd_calibrated"])
    scored = pd.concat([scored, ews_flags.reset_index(drop=True), reasons_df.reset_index(drop=True)], axis=1)

    scored_path = ARTIFACTS_DIR / "scored_portfolio.parquet"
    scored.to_parquet(scored_path, index=False)
    print(f"Saved scored portfolio ({len(scored)} rows, {scored_path.stat().st_size / 1024**2:.2f} MB) to {scored_path}")

    # Verify default Unit-Economics Cutoff curve on real calibrated test PDs
    curve_df, optimal = simulate_cutoff_curve(scored)
    print("\n=== Default Unit-Economics Cutoff Check (Yield=18%, CoF=8%, LGD=70%, Ops=1500, CCF=0.65) ===")
    print(
        f"Optimal Cutoff: {optimal['cutoff']:.2%} | Break-Even PD: {optimal['breakeven_pd']:.2%} | "
        f"Approval Rate: {optimal['approval_rate_pct']:.2f}% | Approved Bad Rate: {optimal['approved_bad_rate_pct']:.2f}% | "
        f"Net Profit: {optimal['net_expected_profit']:,.0f}"
    )

    metrics_payload = {
        "splits": {"train": len(train_df), "cal_val": len(cal_df), "test": len(test_df)},
        "challenger_woe_logreg": {
            "n_features": len(kept_lr_feats),
            "dropped_collinear": dropped_lr,
            "uncalibrated_test": metrics_lr_raw,
            "calibrated_test": metrics_lr_cal,
        },
        "champion_lightgbm": {
            "n_features": len(lgb_features),
            "best_iteration": int(lgb_model.best_iteration_),
            "excluded_protected": sorted(EXCLUDED_MODEL_COLS),
            "uncalibrated_test": metrics_lgb_raw,
            "calibrated_test": metrics_lgb_cal,
            "top2_decile_capture_pct": top2_capture,
            "max_decile_calib_err_pct": max_abs_calib_err,
            "score_psi": round(score_psi, 5),
        },
        "default_economics_optimal": optimal,
    }
    (ARTIFACTS_DIR / "model_metrics.json").write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")
    print(f"Saved model metrics JSON to {ARTIFACTS_DIR / 'model_metrics.json'}")

    cat_categories = {col: X_tr_lgb[col].cat.categories.tolist() for col in CATEGORICAL_COLS if col in lgb_features}
    bundle = {
        "lgb_model": lgb_model,
        "lgb_calibrator": lgb_calibrator,
        "lgb_features": lgb_features,
        "cat_categories": cat_categories,
    }
    with open(PROCESSED_DIR / "champion_bundle.pkl", "wb") as f:
        pickle.dump(bundle, f)
    print(f"Saved inference bundle to {PROCESSED_DIR / 'champion_bundle.pkl'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
