"""Execute the DuckDB relational SQL warehouse scripts and verify 1:1 grain integrity."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import duckdb

ROOT_DIR = Path(__file__).resolve().parents[2]
SQL_DIR = ROOT_DIR / "sql"
PROCESSED_DIR = ROOT_DIR / "data" / "processed"
ARTIFACTS_DIR = ROOT_DIR / "data" / "artifacts"

SQL_PIPELINE = [
    "01_ingest_and_audit.sql",
    "02_clean_and_agg_bureau.sql",
    "03_clean_and_agg_cards.sql",
    "04_clean_and_agg_inst.sql",
    "05_build_feature_store.sql",
]


def run_warehouse() -> None:
    """Run all SQL scripts sequentially inside DuckDB and assert warehouse integrity."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

    db_path = PROCESSED_DIR / "creditpulse.duckdb"
    con = duckdb.connect(str(db_path))

    try:
        for script_name in SQL_PIPELINE:
            script_path = SQL_DIR / script_name
            print(f"Running {script_name}...")
            con.execute(script_path.read_text(encoding="utf-8"))

        coverage = con.execute("SELECT * FROM audit_table_coverage").fetchdf()
        anomalies = con.execute("SELECT * FROM audit_data_anomalies").fetchdf()
        integrity = con.execute("SELECT * FROM audit_warehouse_integrity").fetchdf()

        print("\n=== Table Coverage Audit ===")
        print(coverage.to_string(index=False))

        print("\n=== Data Anomalies & Leakage Audit ===")
        print(anomalies.to_string(index=False))

        print("\n=== Master Warehouse Integrity Gate ===")
        print(integrity.to_string(index=False))

        row = integrity.iloc[0]
        assert int(row["raw_app_rows"]) == int(row["master_rows"]), "Row count mismatch after joins!"
        assert int(row["master_rows"]) == int(row["master_distinct_customers"]), "Duplicate SK_ID_CURR detected!"
        assert abs(float(row["raw_total_credit"]) - float(row["master_total_credit"])) < 1.0, (
            "AMT_CREDIT sum altered by relational joins!"
        )

        audit_payload = {
            "table_coverage": coverage.to_dict(orient="records"),
            "data_anomalies": anomalies.iloc[0].to_dict(),
            "warehouse_integrity": integrity.iloc[0].to_dict(),
        }
        audit_out = ARTIFACTS_DIR / "warehouse_audit.json"
        audit_out.write_text(json.dumps(audit_payload, indent=2, default=str), encoding="utf-8")
        print(f"\nSaved verified warehouse audit to {audit_out}")
        print(f"Feature store Parquet ready at {PROCESSED_DIR / 'features_master.parquet'}")
    finally:
        con.close()


if __name__ == "__main__":
    sys.exit(0 if run_warehouse() is None else 1)
