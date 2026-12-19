"""Unit tests for CreditPulse FastAPI scoring service."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import main as api


class TestScoringAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        api.load_model_state()
        cls.client = TestClient(api.app)

    def setUp(self) -> None:
        with api._RATE_LOCK:
            api._RATE_BUCKETS.clear()

    def test_health_and_security_headers(self) -> None:
        resp = self.client.get("/health")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["model_format"], "native_txt_no_pickle")
        self.assertEqual(body["features"], 78)
        self.assertEqual(resp.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(resp.headers.get("x-frame-options"), "DENY")

    def test_r2_combo_clause_fires_without_dpd_gt_30(self) -> None:
        resp = self.client.post(
            "/score",
            json={
                "has_installment_history": 1,
                "inst_max_dpd_6m": 10,
                "inst_late_count_6m": 2,
                "inst_underpaid_count_12m": 1,
            },
        )
        self.assertEqual(resp.status_code, 200)
        ews = resp.json()["ews_flags"]
        self.assertTrue(ews["r2"])
        self.assertTrue(ews["any"])

    def test_is_thin_file_matches_sql_rule(self) -> None:
        # has_bureau_record=0 with 2 external scores present (ext_missing_count=1) => NOT thin-file
        r_thick = self.client.post(
            "/score",
            json={"has_bureau_record": 0, "ext_source_1": 0.6, "ext_source_2": 0.5, "ext_source_3": None},
        )
        self.assertEqual(r_thick.status_code, 200)
        self.assertFalse(r_thick.json()["is_thin_file"])
        self.assertEqual(r_thick.json()["feature_coverage"]["ext_source_missing_count"], 1)

        # has_bureau_record=0 with >=2 missing external scores => thin-file
        r_thin = self.client.post(
            "/score",
            json={"has_bureau_record": 0, "ext_source_1": None, "ext_source_2": 0.5, "ext_source_3": None},
        )
        self.assertEqual(r_thin.status_code, 200)
        self.assertTrue(r_thin.json()["is_thin_file"])
        self.assertEqual(r_thin.json()["feature_coverage"]["ext_source_missing_count"], 2)

    def test_zero_job_tenure_is_not_sentinel(self) -> None:
        r_zero = self.client.post("/score", json={"employed_years_clean": 0.0, "is_employed_sentinel": 0})
        r_sent = self.client.post("/score", json={"employed_years_clean": None, "is_employed_sentinel": 1})
        self.assertEqual(r_zero.status_code, 200)
        self.assertEqual(r_sent.status_code, 200)
        self.assertNotEqual(r_zero.json()["pd_calibrated"], r_sent.json()["pd_calibrated"])

    def test_ext_sources_are_independent(self) -> None:
        r_base = self.client.post("/score", json={"ext_source_2": 0.5, "ext_source_3": None})
        r_ext3 = self.client.post("/score", json={"ext_source_2": 0.5, "ext_source_3": 0.8})
        self.assertEqual(r_base.status_code, 200)
        self.assertEqual(r_ext3.status_code, 200)
        self.assertEqual(r_base.json()["feature_coverage"]["ext_source_missing_count"], 2)
        self.assertEqual(r_ext3.json()["feature_coverage"]["ext_source_missing_count"], 1)
        self.assertNotEqual(r_base.json()["pd_calibrated"], r_ext3.json()["pd_calibrated"])

    def test_invalid_inputs_rejected_422(self) -> None:
        self.assertEqual(self.client.post("/score", json={"NAME_CONTRACT_TYPE": "banana"}).status_code, 422)
        self.assertEqual(self.client.post("/score", json={"AMT_INCOME_TOTAL": 10**12}).status_code, 422)
        self.assertEqual(self.client.post("/score", json={"OCCUPATION_TYPE": "Astronaut"}).status_code, 422)
        self.assertEqual(self.client.post("/score", json={"ext_source_2": 1.5}).status_code, 422)

    def test_rate_limit_429(self) -> None:
        old = api.RATE_LIMIT_MAX_REQUESTS
        api.RATE_LIMIT_MAX_REQUESTS = 3
        try:
            for _ in range(3):
                self.assertEqual(self.client.post("/score", json={}).status_code, 200)
            self.assertEqual(self.client.post("/score", json={}).status_code, 429)
        finally:
            api.RATE_LIMIT_MAX_REQUESTS = old


if __name__ == "__main__":
    unittest.main()
