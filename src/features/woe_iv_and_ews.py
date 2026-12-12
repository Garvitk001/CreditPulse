"""Milestone 2: Leak-free splits, train-only WoE/IV screening, EWS rule validation, and DPD roll-rates."""

from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

ROOT_DIR = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT_DIR / "data" / "raw"
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
ARTIFACTS_DIR = ROOT_DIR / "data" / "artifacts"

RANDOM_STATE = 42
ID_COLS = {"SK_ID_CURR", "TARGET"}
PROTECTED_COLS = {"CODE_GENDER", "NAME_FAMILY_STATUS"}


def create_stratified_splits(df: pd.DataFrame) -> pd.DataFrame:
    """Create deterministic 70/15/15 stratified train/cal_val/test split by SK_ID_CURR."""
    ordered = df[["SK_ID_CURR", "TARGET"]].sort_values("SK_ID_CURR").reset_index(drop=True)
    idx_train, idx_temp = train_test_split(
        ordered.index,
        test_size=0.30,
        random_state=RANDOM_STATE,
        stratify=ordered["TARGET"],
    )
    idx_cal, idx_test = train_test_split(
        idx_temp,
        test_size=0.50,
        random_state=RANDOM_STATE,
        stratify=ordered.loc[idx_temp, "TARGET"],
    )

    splits = pd.Series(index=ordered.index, dtype="object")
    splits.loc[idx_train] = "train"
    splits.loc[idx_cal] = "cal_val"
    splits.loc[idx_test] = "test"

    split_df = pd.DataFrame({"SK_ID_CURR": ordered["SK_ID_CURR"], "split": splits})
    split_df.to_parquet(PROCESSED_DIR / "split_assignments.parquet", index=False)
    return split_df


def _assign_numeric_bins(
    series: pd.Series,
    edges: list[float] | None,
    discrete_vals: list[float] | None,
) -> pd.Series:
    """Map numeric series into explicit string bins with Missing preserved."""
    out = pd.Series("Missing", index=series.index, dtype="object")
    non_null = series.dropna()
    if non_null.empty:
        return out

    if discrete_vals is not None:
        mapped = non_null.map(lambda v: str(v) if v in discrete_vals else "Other")
        out.loc[non_null.index] = mapped.astype(str)
        return out

    assert edges is not None and len(edges) >= 2
    binned = pd.cut(non_null, bins=edges, include_lowest=True)
    out.loc[non_null.index] = binned.astype(str)
    return out


def _assign_categorical_bins(series: pd.Series, kept_cats: list[str]) -> pd.Series:
    """Map categorical series into kept categories, _RARE_, and Missing."""
    filled = series.astype("object").where(series.notna(), "Missing").astype(str)
    kept_set = set(kept_cats) | {"Missing"}
    return filled.where(filled.isin(kept_set), "_RARE_")


def compute_train_woe_iv(
    train_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, dict]]:
    """Fit WoE/IV bins strictly on the training fold and return summaries + transformer spec."""
    y = train_df["TARGET"].astype(int)
    total_good = int((y == 0).sum())
    total_bad = int((y == 1).sum())

    summary_rows = []
    bin_rows = []
    woe_specs: dict[str, dict] = {}

    feature_cols = [c for c in train_df.columns if c not in (ID_COLS | PROTECTED_COLS)]

    for col in feature_cols:
        s = train_df[col]
        missing_pct = float(s.isna().mean() * 100.0)
        is_numeric = pd.api.types.is_numeric_dtype(s)

        if is_numeric:
            s_num = pd.to_numeric(s, errors="coerce").astype(float)
            non_null = s_num.dropna()
            nunique = int(non_null.nunique())

            if nunique == 0:
                continue
            elif nunique <= 10:
                discrete_vals = sorted(non_null.unique().tolist())
                spec = {"kind": "numeric_discrete", "discrete_vals": discrete_vals}
                binned = _assign_numeric_bins(s_num, None, discrete_vals)
            else:
                _, raw_edges = pd.qcut(non_null, q=10, retbins=True, duplicates="drop")
                edges = raw_edges.tolist()
                edges[0] = -np.inf
                edges[-1] = np.inf
                spec = {"kind": "numeric_quantile", "edges": edges}
                binned = _assign_numeric_bins(s_num, edges, None)
        else:
            filled = s.astype("object").where(s.notna(), "Missing").astype(str)
            freq = filled.value_counts(normalize=True)
            kept_cats = sorted([k for k, v in freq.items() if k != "Missing" and v >= 0.005])
            spec = {"kind": "categorical", "kept_cats": kept_cats}
            binned = _assign_categorical_bins(s, kept_cats)

        tmp = pd.DataFrame({"bin": binned, "y": y})
        grp = tmp.groupby("bin", dropna=False)["y"].agg(["count", "sum"]).reset_index()
        grp = grp.rename(columns={"sum": "bad_count"})
        grp["good_count"] = grp["count"] - grp["bad_count"]

        n_bins = len(grp)
        grp["dist_good"] = (grp["good_count"] + 0.5) / (total_good + 0.5 * n_bins)
        grp["dist_bad"] = (grp["bad_count"] + 0.5) / (total_bad + 0.5 * n_bins)
        grp["woe"] = np.log(grp["dist_good"] / grp["dist_bad"])
        grp["iv_contrib"] = (grp["dist_good"] - grp["dist_bad"]) * grp["woe"]
        grp["bad_rate"] = grp["bad_count"] / grp["count"]

        total_iv = float(grp["iv_contrib"].sum())
        if total_iv < 0.02:
            strength = "Drop (<0.02)"
        elif total_iv < 0.10:
            strength = "Weak (0.02-0.10)"
        elif total_iv < 0.30:
            strength = "Medium (0.10-0.30)"
        elif total_iv <= 0.50:
            strength = "Strong (0.30-0.50)"
        else:
            strength = "Very Strong / Audit (>0.50)"

        spec["woe_map"] = dict(zip(grp["bin"].astype(str), grp["woe"].astype(float)))
        spec["default_woe"] = 0.0
        spec["iv"] = total_iv
        woe_specs[col] = spec

        summary_rows.append(
            {
                "feature": col,
                "dtype": "numeric" if is_numeric else "categorical",
                "n_bins": n_bins,
                "missing_pct_train": round(missing_pct, 2),
                "iv": round(total_iv, 5),
                "iv_strength": strength,
                "keep_for_woe_model": total_iv >= 0.02,
            }
        )

        for idx, r in grp.sort_values("woe").iterrows():
            bin_rows.append(
                {
                    "feature": col,
                    "bin_label": str(r["bin"]),
                    "count": int(r["count"]),
                    "bad_count": int(r["bad_count"]),
                    "bad_rate": float(r["bad_rate"]),
                    "woe": float(r["woe"]),
                    "iv_contrib": float(r["iv_contrib"]),
                }
            )

    summary_df = pd.DataFrame(summary_rows).sort_values("iv", ascending=False).reset_index(drop=True)
    bins_df = pd.DataFrame(bin_rows)
    return summary_df, bins_df, woe_specs


def assign_ews_flags(df: pd.DataFrame) -> pd.DataFrame:
    """Compute per-applicant boolean flags for all 4 deterministic Early-Warning rules."""
    r1 = (df["has_bureau_record"] == 1) & (
        (df["bureau_total_overdue"].fillna(0) > 0)
        | (
            (df["bureau_recent_loans_6m"].fillna(0) >= 3)
            & (df["bureau_active_debt_ratio"].fillna(0) > 0.70)
        )
    )
    r2 = (df["has_installment_history"] == 1) & (
        (df["inst_max_dpd_6m"].fillna(0) > 30)
        | ((df["inst_late_count_6m"].fillna(0) >= 2) & (df["inst_underpaid_count_12m"].fillna(0) >= 1))
    )
    r3 = (
        (df["has_card_history"] == 1)
        & (df["cc_util_last_3m_max"].fillna(-1) > 0.85)
        & (df["cc_util_spike_60d"].fillna(-1) > 0.25)
    )
    r4 = (df["has_card_history"] == 1) & (df["cc_atm_draw_ratio_3m"].fillna(-1) > 0.30)

    flags = pd.DataFrame(
        {
            "ews_r1_bureau_stress": r1.astype(int),
            "ews_r2_inst_slippage": r2.astype(int),
            "ews_r3_card_util_spike": r3.astype(int),
            "ews_r4_card_atm_draw": r4.astype(int),
        },
        index=df.index,
    )
    flags["ews_flag_count"] = flags.sum(axis=1)
    flags["ews_any_flag"] = (flags["ews_flag_count"] > 0).astype(int)
    return flags


def evaluate_ews_rules(df: pd.DataFrame) -> pd.DataFrame:
    """Evaluate all 4 deterministic Early-Warning rules with transparent eligible coverage."""
    total_n = len(df)
    flags = assign_ews_flags(df)
    rules = [
        (
            "R1_BUREAU_OVERDUE_STACK",
            "Bureau Overdue > 0 OR 3+ New Loans in 6m with >70% Active Debt Ratio",
            df["has_bureau_record"] == 1,
            flags["ews_r1_bureau_stress"] == 1,
        ),
        (
            "R2_INST_SLIPPAGE",
            "Installment 30+ DPD or Repeated Late/Underpaid EMIs",
            df["has_installment_history"] == 1,
            flags["ews_r2_inst_slippage"] == 1,
        ),
        (
            "R3_CARD_UTIL_SPIKE",
            "Card Utilization > 85% with > +25% 60-Day Spike",
            df["has_card_history"] == 1,
            flags["ews_r3_card_util_spike"] == 1,
        ),
        (
            "R4_CARD_ATM_DRAW",
            "ATM / Cash-Advance Drawdowns > 30% of Card Limit",
            df["has_card_history"] == 1,
            flags["ews_r4_card_atm_draw"] == 1,
        ),
    ]

    rows = []
    for code, desc, eligible_mask, fired in rules:
        elig_n = int(eligible_mask.sum())
        flag_n = int(fired.sum())
        elig_bad = float(df.loc[eligible_mask, "TARGET"].mean()) if elig_n > 0 else 0.0
        flag_bad = float(df.loc[fired, "TARGET"].mean()) if flag_n > 0 else 0.0

        rows.append(
            {
                "rule_code": code,
                "description": desc,
                "eligible_count": elig_n,
                "eligible_coverage_pct": round(100.0 * elig_n / total_n, 2),
                "flagged_count": flag_n,
                "flagged_pct_of_eligible": round(100.0 * flag_n / elig_n, 2) if elig_n else 0.0,
                "eligible_baseline_bad_rate_pct": round(100.0 * elig_bad, 2),
                "flagged_bad_rate_pct": round(100.0 * flag_bad, 2),
                "risk_lift_vs_eligible": round(flag_bad / elig_bad, 2) if elig_bad > 0 else 0.0,
            }
        )

    any_flag = flags["ews_any_flag"] == 1
    any_bad = float(df.loc[any_flag, "TARGET"].mean())
    base_bad = float(df["TARGET"].mean())
    rows.append(
        {
            "rule_code": "ANY_EWS_RULE",
            "description": "Any Early-Warning Rule Triggered (Portfolio-Wide)",
            "eligible_count": total_n,
            "eligible_coverage_pct": 100.0,
            "flagged_count": int(any_flag.sum()),
            "flagged_pct_of_eligible": round(100.0 * float(any_flag.mean()), 2),
            "eligible_baseline_bad_rate_pct": round(100.0 * base_bad, 2),
            "flagged_bad_rate_pct": round(100.0 * any_bad, 2),
            "risk_lift_vs_eligible": round(any_bad / base_bad, 2),
        }
    )
    return pd.DataFrame(rows)


def compute_roll_rate_matrix() -> pd.DataFrame:
    """Compute consecutive monthly 4x4 DPD transition matrix from credit_card_balance.csv."""
    cards_csv = str(RAW_DIR / "credit_card_balance.csv")
    con = duckdb.connect()
    try:
        query = """
        WITH ordered_months AS (
            SELECT
                SK_ID_PREV,
                MONTHS_BALANCE,
                CASE
                    WHEN COALESCE(SK_DPD, 0) = 0 THEN '0_Current (0 DPD)'
                    WHEN SK_DPD BETWEEN 1 AND 30 THEN '1_1-30 DPD'
                    WHEN SK_DPD BETWEEN 31 AND 60 THEN '2_31-60 DPD'
                    ELSE '3_60+ DPD'
                END AS from_bucket,
                LEAD(MONTHS_BALANCE) OVER (PARTITION BY SK_ID_PREV ORDER BY MONTHS_BALANCE) AS next_month,
                LEAD(
                    CASE
                        WHEN COALESCE(SK_DPD, 0) = 0 THEN '0_Current (0 DPD)'
                        WHEN SK_DPD BETWEEN 1 AND 30 THEN '1_1-30 DPD'
                        WHEN SK_DPD BETWEEN 31 AND 60 THEN '2_31-60 DPD'
                        ELSE '3_60+ DPD'
                    END
                ) OVER (PARTITION BY SK_ID_PREV ORDER BY MONTHS_BALANCE) AS to_bucket
            FROM read_csv_auto(?, header = true)
            WHERE MONTHS_BALANCE <= 0
        ),
        transitions AS (
            SELECT
                from_bucket,
                to_bucket,
                COUNT(*) AS transition_count
            FROM ordered_months
            WHERE next_month = MONTHS_BALANCE + 1
            GROUP BY from_bucket, to_bucket
        )
        SELECT
            from_bucket,
            to_bucket,
            transition_count,
            ROUND(100.0 * transition_count / SUM(transition_count) OVER (PARTITION BY from_bucket), 2) AS transition_pct
        FROM transitions
        ORDER BY from_bucket, to_bucket;
        """
        return con.execute(query, [cards_csv]).fetchdf()
    finally:
        con.close()


def compute_mis_segments(df: pd.DataFrame) -> pd.DataFrame:
    """Pre-aggregate Income x DTI heatmap and Card Utilization cohort summary with N>=30 flags."""
    income_bins = pd.qcut(df["AMT_INCOME_TOTAL"], q=4, labels=["Q1_Low", "Q2_LowerMid", "Q3_UpperMid", "Q4_High"])
    dti_bins = pd.cut(
        df["annuity_to_income_dti"].fillna(-1),
        bins=[-2, 0, 0.12, 0.20, 0.30, np.inf],
        labels=["Missing", "<12%", "12-20%", "20-30%", ">30%"],
    )
    seg = (
        df.assign(segment_type="Income_x_DTI", dim_1=income_bins.astype(str), dim_2=dti_bins.astype(str))
        .groupby(["segment_type", "dim_1", "dim_2"], dropna=False)
        .agg(
            n_accounts=("SK_ID_CURR", "count"),
            bad_count=("TARGET", "sum"),
            total_ead=("AMT_CREDIT", "sum"),
        )
        .reset_index()
    )

    # Card cohort breakdown keeping No Card History strictly isolated from 0% util
    cc_bucket = pd.Series("No Card History", index=df.index, dtype="object")
    has_cc = (df["has_card_history"] == 1) & df["cc_util_last_3m_max"].notna()
    cc_bucket.loc[has_cc] = pd.cut(
        df.loc[has_cc, "cc_util_last_3m_max"],
        bins=[-0.001, 0.30, 0.60, 0.85, np.inf],
        labels=["0-30% Util", "30-60% Util", "60-85% Util", ">85% Util"],
    ).astype(str)
    cc_missing_util = (df["has_card_history"] == 1) & df["cc_util_last_3m_max"].isna()
    cc_bucket.loc[cc_missing_util] = "Card History (Inactive >3m / Zero Limit)"

    cc_seg = (
        df.assign(
            segment_type="Card_Utilization_Cohort",
            dim_1=cc_bucket,
            dim_2=np.where(df["is_thin_file"] == 1, "Thin-File", "Thick-File"),
        )
        .groupby(["segment_type", "dim_1", "dim_2"], dropna=False)
        .agg(
            n_accounts=("SK_ID_CURR", "count"),
            bad_count=("TARGET", "sum"),
            total_ead=("AMT_CREDIT", "sum"),
        )
        .reset_index()
    )

    combined = pd.concat([seg, cc_seg], ignore_index=True)
    combined["bad_rate_pct"] = (100.0 * combined["bad_count"] / combined["n_accounts"]).round(2)
    combined["low_sample_flag"] = combined["n_accounts"] < 30
    return combined


def main() -> int:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    master_path = PROCESSED_DIR / "features_master.parquet"
    print(f"Loading feature store from {master_path}...")
    df = pd.read_parquet(master_path)

    # Convert Decimal columns cleanly to float
    if "cc_latest_limit" in df.columns:
        df["cc_latest_limit"] = pd.to_numeric(df["cc_latest_limit"], errors="coerce")

    print("1. Creating deterministic 70/15/15 stratified split...")
    split_df = create_stratified_splits(df)
    split_summary = (
        df[["SK_ID_CURR", "TARGET"]]
        .merge(split_df, on="SK_ID_CURR")
        .groupby("split")["TARGET"]
        .agg(["count", "mean"])
    )
    split_summary["bad_rate_pct"] = (split_summary["mean"] * 100.0).round(4)
    print(split_summary[["count", "bad_rate_pct"]].to_string())

    train_ids = set(split_df.loc[split_df["split"] == "train", "SK_ID_CURR"])
    train_df = df[df["SK_ID_CURR"].isin(train_ids)].copy()

    print("\n2. Running train-only WoE & Information Value (IV) screening...")
    woe_summary, woe_bins, woe_specs = compute_train_woe_iv(train_df)
    woe_summary.to_parquet(ARTIFACTS_DIR / "woe_iv_summary.parquet", index=False)
    woe_bins.to_parquet(ARTIFACTS_DIR / "woe_bins.parquet", index=False)
    with open(PROCESSED_DIR / "woe_specs.pkl", "wb") as f:
        pickle.dump(woe_specs, f)

    print("Top 15 Features by Train IV:")
    print(woe_summary.head(15).to_string(index=False))
    print(
        f"Features kept (IV >= 0.02): {int(woe_summary['keep_for_woe_model'].sum())} / {len(woe_summary)}"
    )

    print("\n3. Evaluating 4 Early-Warning Rules (with eligible population coverage)...")
    ews_df = evaluate_ews_rules(df)
    ews_df.to_parquet(ARTIFACTS_DIR / "ews_rule_summary.parquet", index=False)
    print(ews_df.to_string(index=False))

    print("\n4. Computing 4x4 historical DPD Roll-Rate transition matrix from credit_card_balance...")
    roll_df = compute_roll_rate_matrix()
    roll_df.to_parquet(ARTIFACTS_DIR / "roll_rates.parquet", index=False)
    pivot_roll = roll_df.pivot(index="from_bucket", columns="to_bucket", values="transition_pct").fillna(0.0)
    print(pivot_roll.to_string())

    print("\n5. Pre-aggregating Portfolio MIS segments...")
    mis_df = compute_mis_segments(df)
    mis_df.to_parquet(ARTIFACTS_DIR / "mis_segments.parquet", index=False)
    print(f"Saved {len(mis_df)} MIS segment rows to {ARTIFACTS_DIR / 'mis_segments.parquet'}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
