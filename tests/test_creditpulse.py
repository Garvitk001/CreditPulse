"""Automated unit and artifact integrity tests for CreditPulse."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.tabs.tab_scorecard import deterministic_treatment_mask
from src.economics.simulator import compute_breakeven_pd, compute_contract_ead, evaluate_cutoff, simulate_cutoff_curve
from src.features.woe_iv_and_ews import assign_ews_flags
from src.models.train_and_calibrate import REASON_LABELS


class TestCreditPulse(unittest.TestCase):
    def test_contract_aware_ead_handles_revolving_vs_cash(self) -> None:
        df = pd.DataFrame(
            {
                "NAME_CONTRACT_TYPE": ["Cash loans", "Revolving loans"],
                "AMT_CREDIT": [200000.0, 100000.0],
            }
        )
        ead = compute_contract_ead(df, ccf=0.60, ead_mode="contract_aware")
        np.testing.assert_allclose(ead, [200000.0, 60000.0])

        ead_flat = compute_contract_ead(df, ccf=0.60, ead_mode="flat_principal")
        np.testing.assert_allclose(ead_flat, [200000.0, 100000.0])

    def test_evaluate_cutoff_expected_and_realized_math(self) -> None:
        pd_scores = np.array([0.05, 0.25])
        y_true = np.array([0.0, 1.0])
        ead = np.array([100000.0, 100000.0])
        res = evaluate_cutoff(
            pd_scores=pd_scores,
            y_true=y_true,
            ead=ead,
            cutoff=0.10,
            yield_pct=18.0,
            cof_pct=8.0,
            lgd_pct=70.0,
            ops_cost=1500.0,
        )
        self.assertEqual(res["approved_count"], 1)
        self.assertAlmostEqual(res["expected_loss"], 0.05 * 0.70 * 100000.0)
        self.assertAlmostEqual(res["net_expected_profit"], 0.95 * 0.10 * 100000.0 - 3500.0 - 1500.0)
        self.assertAlmostEqual(res["realized_net_profit"], 1.0 * 0.10 * 100000.0 - 0.0 - 1500.0)

        zero_res = evaluate_cutoff(pd_scores, y_true, ead, cutoff=0.01)
        self.assertEqual(zero_res["approved_count"], 0)
        self.assertEqual(zero_res["net_expected_profit"], 0.0)

    def test_negative_spread_selects_reject_all_zero_cutoff(self) -> None:
        df = pd.DataFrame(
            {
                "NAME_CONTRACT_TYPE": ["Cash loans", "Cash loans"],
                "AMT_CREDIT": [100000.0, 100000.0],
                "pd_calibrated": [0.05, 0.15],
                "TARGET": [0, 1],
            }
        )
        _, opt = simulate_cutoff_curve(df, yield_pct=10.0, cof_pct=14.0, lgd_pct=70.0, ops_cost=1500.0)
        self.assertEqual(opt["cutoff"], 0.0)
        self.assertEqual(opt["approved_count"], 0)
        self.assertEqual(opt["net_expected_profit"], 0.0)

    def test_breakeven_pd_range(self) -> None:
        be = compute_breakeven_pd(yield_pct=18.0, cof_pct=8.0, lgd_pct=70.0, ops_cost=1500.0, mean_ead=100000.0)
        self.assertAlmostEqual(be, (0.10 - 0.015) / (0.10 + 0.70), places=6)

    def test_ews_flags_respect_missing_history_isolation(self) -> None:
        df = pd.DataFrame(
            {
                "has_bureau_record": [0, 1],
                "bureau_total_overdue": [5000.0, 0.0],
                "bureau_recent_loans_6m": [4, 3],
                "bureau_active_debt_ratio": [0.95, 0.85],
                "has_installment_history": [0, 1],
                "inst_max_dpd_6m": [45.0, 0.0],
                "inst_late_count_6m": [3, 2],
                "inst_underpaid_count_12m": [2, 1],
                "has_card_history": [0, 1],
                "cc_util_last_3m_max": [0.95, 0.92],
                "cc_util_spike_60d": [0.50, 0.30],
                "cc_atm_draw_ratio_3m": [0.60, 0.40],
            }
        )
        flags = assign_ews_flags(df)
        # Row 0 has has_* = 0 across all 3 tables, so no rule may fire on missing provenance
        self.assertEqual(int(flags.loc[0, "ews_any_flag"]), 0)
        # Row 1 has all 4 triggers active
        self.assertEqual(int(flags.loc[1, "ews_flag_count"]), 4)

    def test_deterministic_80_20_hash_stability(self) -> None:
        ids_full = pd.Series([100002, 100003, 100004, 100006, 100007])
        mask_full = deterministic_treatment_mask(ids_full)
        subset = pd.Series([100003, 100007])
        mask_sub = deterministic_treatment_mask(subset)
        self.assertEqual(mask_full.iloc[1] if hasattr(mask_full, "iloc") else mask_full[1], mask_sub[0])
        self.assertEqual(mask_full[4], mask_sub[1])

    def test_artifacts_integrity_and_fair_lending(self) -> None:
        art_dir = ROOT_DIR / "data" / "artifacts"
        scored = pd.read_parquet(art_dir / "scored_portfolio.parquet")
        self.assertEqual(scored["SK_ID_CURR"].nunique(), len(scored))

        # Protected attributes must not appear in model features or IV screening
        woe = pd.read_parquet(art_dir / "woe_iv_summary.parquet")
        imp = pd.read_parquet(art_dir / "feature_importance.parquet")
        for protected in ("CODE_GENDER", "NAME_FAMILY_STATUS"):
            self.assertNotIn(protected, set(woe["feature"]))
            self.assertNotIn(protected, set(imp["feature"]))

        # Every SHAP top feature must have a human-readable banking label
        for col in ("top_feature_1", "top_feature_2", "top_feature_3"):
            unmapped = set(scored[col].unique()) - set(REASON_LABELS)
            self.assertEqual(unmapped, set(), f"Unmapped SHAP features in {col}: {unmapped}")

        # Warehouse audit invariance
        audit = json.loads((art_dir / "warehouse_audit.json").read_text(encoding="utf-8"))
        wh = audit["warehouse_integrity"]
        self.assertEqual(wh["raw_app_rows"], wh["master_rows"])
        self.assertEqual(wh["master_rows"], wh["master_distinct_customers"])

        # Simulator runs cleanly on scored artifact
        curve, opt = simulate_cutoff_curve(scored)
        self.assertGreater(opt["net_expected_profit"], 0.0)
        self.assertIn("realized_net_profit", curve.columns)

        # Online single-applicant scorer works if local bundle exists
        bundle_path = ROOT_DIR / "data" / "processed" / "champion_bundle.pkl"
        if bundle_path.exists():
            from src.models.predict_applicant import score_single_applicant

            sample_row = scored.iloc[0].to_dict()
            res = score_single_applicant(sample_row, bundle_path=bundle_path)
            self.assertGreater(res["pd_calibrated"], 0.0)
            self.assertEqual(len(res["top_reasons"]), 3)


if __name__ == "__main__":
    unittest.main()
