"""Export lightweight, dictionary-encoded JSON bundles from data/artifacts/ for the Vercel Next.js app."""

from __future__ import annotations

import gzip
import json
import math
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[2]
ARTIFACTS_DIR = ROOT_DIR / "data" / "artifacts"
OUT_DIR = ROOT_DIR / "web" / "public" / "data"

REASON_SUFFIX_RE = re.compile(r"\s*\([+-]?[\d.]+\)$")


def clean_num(val: Any, decimals: int | None = None) -> int | float | None:
    if val is None or (isinstance(val, float) and (math.isnan(val) or math.isinf(val))):
        return None
    if pd.isna(val):
        return None
    if isinstance(val, (np.integer, int)):
        return int(val)
    if isinstance(val, (np.floating, float)):
        f = float(val)
        return round(f, decimals) if decimals is not None else f
    if isinstance(val, (np.bool_, bool)):
        return bool(val)
    return val


def df_to_records(df: pd.DataFrame, decimals: int = 5) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for row in df.to_dict(orient="records"):
        records.append(
            {
                k: (
                    v
                    if isinstance(v, (str, bool))
                    else clean_num(v, decimals=decimals)
                )
                for k, v in row.items()
            }
        )
    return records


def clean_reason(text: Any) -> str:
    return REASON_SUFFIX_RE.sub("", str(text)).strip()


def export_summary() -> dict[str, Any]:
    model_metrics = json.loads((ARTIFACTS_DIR / "model_metrics.json").read_text(encoding="utf-8"))
    warehouse_audit = json.loads((ARTIFACTS_DIR / "warehouse_audit.json").read_text(encoding="utf-8"))

    scored = pd.read_parquet(ARTIFACTS_DIR / "scored_portfolio.parquet", columns=["SK_ID_CURR", "TARGET", "AMT_CREDIT", "ews_any_flag", "ews_flag_count"])

    summary = {
        "meta": {
            "test_count": int(len(scored)),
            "test_bad_count": int(scored["TARGET"].sum()),
            "test_bad_rate_pct": round(100.0 * float(scored["TARGET"].mean()), 4),
            "test_total_ead": round(float(scored["AMT_CREDIT"].sum()), 2),
            "test_flagged_count": int((scored["ews_any_flag"] == 1).sum()),
            "test_multi_flagged_count": int((scored["ews_flag_count"] >= 2).sum()),
            "sk_id_min": int(scored["SK_ID_CURR"].min()),
            "sk_id_max": int(scored["SK_ID_CURR"].max()),
            "default_sk_id": int(scored["SK_ID_CURR"].iloc[0]),
        },
        "model_metrics": model_metrics,
        "warehouse_audit": warehouse_audit,
        "decile_lift": df_to_records(pd.read_parquet(ARTIFACTS_DIR / "decile_lift.parquet"), decimals=4),
        "mis_segments": df_to_records(pd.read_parquet(ARTIFACTS_DIR / "mis_segments.parquet"), decimals=4),
        "segment_fairness_audit": df_to_records(pd.read_parquet(ARTIFACTS_DIR / "segment_fairness_audit.parquet"), decimals=5),
        "psi_csi_monitor": df_to_records(pd.read_parquet(ARTIFACTS_DIR / "psi_csi_monitor.parquet"), decimals=6),
        "woe_iv_top10": df_to_records(
            pd.read_parquet(ARTIFACTS_DIR / "woe_iv_summary.parquet").head(10)[
                ["feature", "missing_pct_train", "iv", "iv_strength"]
            ],
            decimals=4,
        ),
        "ews_rule_summary_test": df_to_records(pd.read_parquet(ARTIFACTS_DIR / "ews_rule_summary_test.parquet"), decimals=4),
        "ews_rule_summary_full": df_to_records(pd.read_parquet(ARTIFACTS_DIR / "ews_rule_summary.parquet"), decimals=4),
        "roll_rates": df_to_records(pd.read_parquet(ARTIFACTS_DIR / "roll_rates.parquet"), decimals=4),
    }
    return summary


def export_portfolio() -> dict[str, Any]:
    cols = [
        "SK_ID_CURR",
        "TARGET",
        "NAME_CONTRACT_TYPE",
        "NAME_INCOME_TYPE",
        "AMT_INCOME_TOTAL",
        "AMT_CREDIT",
        "annuity_to_income_dti",
        "EXT_SOURCE_2",
        "has_bureau_record",
        "has_card_history",
        "has_installment_history",
        "is_thin_file",
        "bureau_total_overdue",
        "cc_util_last_3m_max",
        "inst_max_dpd_6m",
        "pd_calibrated",
        "pd_logreg_cal",
        "risk_grade",
        "ews_r1_bureau_stress",
        "ews_r2_inst_slippage",
        "ews_r3_card_util_spike",
        "ews_r4_card_atm_draw",
        "ews_flag_count",
        "ews_any_flag",
        "top_reason_1",
        "top_shap_1",
        "top_reason_2",
        "top_shap_2",
        "top_reason_3",
        "top_shap_3",
    ]
    df = pd.read_parquet(ARTIFACTS_DIR / "scored_portfolio.parquet", columns=cols)

    # Dictionary-encode repeated string columns for a compact payload.
    contract_types = sorted(df["NAME_CONTRACT_TYPE"].astype(str).unique().tolist())
    income_types = sorted(df["NAME_INCOME_TYPE"].astype(str).unique().tolist())
    risk_grades = sorted(df["risk_grade"].astype(str).unique().tolist())

    c_map = {v: i for i, v in enumerate(contract_types)}
    i_map = {v: i for i, v in enumerate(income_types)}
    g_map = {v: i for i, v in enumerate(risk_grades)}

    r1_clean = df["top_reason_1"].map(clean_reason)
    r2_clean = df["top_reason_2"].map(clean_reason)
    r3_clean = df["top_reason_3"].map(clean_reason)
    reason_vocab = sorted(set(r1_clean) | set(r2_clean) | set(r3_clean))
    r_map = {v: i for i, v in enumerate(reason_vocab)}

    # Bit-pack binary flags into a single integer per row:
    # bit 0: has_bureau_record
    # bit 1: has_card_history
    # bit 2: has_installment_history
    # bit 3: is_thin_file
    # bit 4: ews_r1_bureau_stress
    # bit 5: ews_r2_inst_slippage
    # bit 6: ews_r3_card_util_spike
    # bit 7: ews_r4_card_atm_draw
    # bit 8: ews_any_flag
    # bit 9: TARGET
    # bit 10: is_revolving
    flags = (
        (df["has_bureau_record"].fillna(0).to_numpy(dtype=np.int64) << 0)
        | (df["has_card_history"].fillna(0).to_numpy(dtype=np.int64) << 1)
        | (df["has_installment_history"].fillna(0).to_numpy(dtype=np.int64) << 2)
        | (df["is_thin_file"].fillna(0).to_numpy(dtype=np.int64) << 3)
        | (df["ews_r1_bureau_stress"].fillna(0).to_numpy(dtype=np.int64) << 4)
        | (df["ews_r2_inst_slippage"].fillna(0).to_numpy(dtype=np.int64) << 5)
        | (df["ews_r3_card_util_spike"].fillna(0).to_numpy(dtype=np.int64) << 6)
        | (df["ews_r4_card_atm_draw"].fillna(0).to_numpy(dtype=np.int64) << 7)
        | (df["ews_any_flag"].fillna(0).to_numpy(dtype=np.int64) << 8)
        | (df["TARGET"].fillna(0).to_numpy(dtype=np.int64) << 9)
        | ((df["NAME_CONTRACT_TYPE"] == "Revolving loans").to_numpy(dtype=np.int64) << 10)
    )

    prime_ids = (
        df.loc[
            df["risk_grade"].str.startswith("A")
            & (df["ews_any_flag"] == 0)
            & (df["has_installment_history"] == 1),
            "SK_ID_CURR",
        ]
        .head(100)
        .astype(int)
        .tolist()
    )
    thin_ids = (
        df.loc[
            (df["is_thin_file"] == 1) & (df["pd_calibrated"].between(0.08, 0.16)),
            "SK_ID_CURR",
        ]
        .head(100)
        .astype(int)
        .tolist()
    )
    ews_ids = (
        df.loc[(df["ews_flag_count"] >= 2) & (df["pd_calibrated"] >= 0.18), "SK_ID_CURR"]
        .head(100)
        .astype(int)
        .tolist()
    )

    def opt_list(series: pd.Series, decimals: int) -> list[float | int | None]:
        arr = series.to_numpy(dtype=float)
        out: list[float | int | None] = []
        for x in arr:
            if np.isnan(x) or np.isinf(x):
                out.append(None)
            elif decimals == 0:
                out.append(int(round(x)))
            else:
                out.append(round(float(x), decimals))
        return out

    return {
        "n": int(len(df)),
        "dict": {
            "contractTypes": contract_types,
            "incomeTypes": income_types,
            "riskGrades": risk_grades,
            "reasons": reason_vocab,
        },
        "presets": {
            "prime": prime_ids,
            "thin": thin_ids,
            "flagged": ews_ids,
        },
        "cols": {
            "id": df["SK_ID_CURR"].astype(int).tolist(),
            "flags": flags.astype(int).tolist(),
            "ewsCount": df["ews_flag_count"].astype(int).tolist(),
            "contract": df["NAME_CONTRACT_TYPE"].map(c_map).astype(int).tolist(),
            "incomeType": df["NAME_INCOME_TYPE"].map(i_map).astype(int).tolist(),
            "grade": df["risk_grade"].map(g_map).astype(int).tolist(),
            "income": [int(round(x)) for x in df["AMT_INCOME_TOTAL"].to_numpy(dtype=float)],
            "credit": [int(round(x)) for x in df["AMT_CREDIT"].to_numpy(dtype=float)],
            "dti": opt_list(df["annuity_to_income_dti"], 4),
            "ext2": opt_list(df["EXT_SOURCE_2"], 3),
            "overdue": opt_list(df["bureau_total_overdue"], 0),
            "ccUtil": opt_list(df["cc_util_last_3m_max"], 3),
            "dpd6m": opt_list(df["inst_max_dpd_6m"], 0),
            "pd": [round(float(x), 5) for x in df["pd_calibrated"].to_numpy(dtype=float)],
            "pdLr": opt_list(df["pd_logreg_cal"], 5),
            "r1": r1_clean.map(r_map).astype(int).tolist(),
            "s1": [round(float(x), 4) for x in df["top_shap_1"].to_numpy(dtype=float)],
            "r2": r2_clean.map(r_map).astype(int).tolist(),
            "s2": [round(float(x), 4) for x in df["top_shap_2"].to_numpy(dtype=float)],
            "r3": r3_clean.map(r_map).astype(int).tolist(),
            "s3": [round(float(x), 4) for x in df["top_shap_3"].to_numpy(dtype=float)],
        },
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    summary = export_summary()
    summary_path = OUT_DIR / "summary.json"
    summary_bytes = json.dumps(summary, separators=(",", ":")).encode("utf-8")
    summary_path.write_bytes(summary_bytes)

    portfolio = export_portfolio()
    portfolio_path = OUT_DIR / "portfolio.json"
    portfolio_bytes = json.dumps(portfolio, separators=(",", ":")).encode("utf-8")
    portfolio_path.write_bytes(portfolio_bytes)

    for label, path, raw in [
        ("summary.json", summary_path, summary_bytes),
        ("portfolio.json", portfolio_path, portfolio_bytes),
    ]:
        gz_len = len(gzip.compress(raw))
        print(f"{label}: raw={len(raw)/1024:.1f} KB, gzip={gz_len/1024:.1f} KB -> {path}")
    print(f"Reason vocab size: {len(portfolio['dict']['reasons'])}")
    print(
        f"Presets: prime={len(portfolio['presets']['prime'])}, "
        f"thin={len(portfolio['presets']['thin'])}, "
        f"flagged={len(portfolio['presets']['flagged'])}"
    )


if __name__ == "__main__":
    main()
