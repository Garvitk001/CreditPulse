-- Step 1: Ingest raw Kaggle Home Credit CSVs into DuckDB views and run data quality audits

CREATE OR REPLACE VIEW raw_app AS
SELECT * FROM read_csv_auto('data/raw/application_train.csv', header = true);

CREATE OR REPLACE VIEW raw_bureau AS
SELECT * FROM read_csv_auto('data/raw/bureau.csv', header = true);

CREATE OR REPLACE VIEW raw_cards AS
SELECT * FROM read_csv_auto('data/raw/credit_card_balance.csv', header = true);

CREATE OR REPLACE VIEW raw_inst AS
SELECT * FROM read_csv_auto('data/raw/installments_payments.csv', header = true);

-- Audit 1: Row counts, distinct customer grain, and coverage vs application_train
CREATE OR REPLACE TABLE audit_table_coverage AS
WITH app_ids AS (
    SELECT DISTINCT SK_ID_CURR FROM raw_app
),
bureau_ids AS (
    SELECT DISTINCT SK_ID_CURR FROM raw_bureau
),
card_ids AS (
    SELECT DISTINCT SK_ID_CURR FROM raw_cards
),
inst_ids AS (
    SELECT DISTINCT SK_ID_CURR FROM raw_inst
)
SELECT
    'application_train' AS table_name,
    (SELECT COUNT(*) FROM raw_app) AS total_rows,
    (SELECT COUNT(*) FROM app_ids) AS distinct_sk_id_curr,
    (SELECT COUNT(*) FROM app_ids) AS matched_applicants,
    100.0 AS applicant_coverage_pct
UNION ALL
SELECT
    'bureau' AS table_name,
    (SELECT COUNT(*) FROM raw_bureau) AS total_rows,
    (SELECT COUNT(*) FROM bureau_ids) AS distinct_sk_id_curr,
    (SELECT COUNT(*) FROM app_ids a INNER JOIN bureau_ids b USING (SK_ID_CURR)) AS matched_applicants,
    ROUND(100.0 * (SELECT COUNT(*) FROM app_ids a INNER JOIN bureau_ids b USING (SK_ID_CURR)) / (SELECT COUNT(*) FROM app_ids), 2) AS applicant_coverage_pct
UNION ALL
SELECT
    'credit_card_balance' AS table_name,
    (SELECT COUNT(*) FROM raw_cards) AS total_rows,
    (SELECT COUNT(*) FROM card_ids) AS distinct_sk_id_curr,
    (SELECT COUNT(*) FROM app_ids a INNER JOIN card_ids c USING (SK_ID_CURR)) AS matched_applicants,
    ROUND(100.0 * (SELECT COUNT(*) FROM app_ids a INNER JOIN card_ids c USING (SK_ID_CURR)) / (SELECT COUNT(*) FROM app_ids), 2) AS applicant_coverage_pct
UNION ALL
SELECT
    'installments_payments' AS table_name,
    (SELECT COUNT(*) FROM raw_inst) AS total_rows,
    (SELECT COUNT(*) FROM inst_ids) AS distinct_sk_id_curr,
    (SELECT COUNT(*) FROM app_ids a INNER JOIN inst_ids i USING (SK_ID_CURR)) AS matched_applicants,
    ROUND(100.0 * (SELECT COUNT(*) FROM app_ids a INNER JOIN inst_ids i USING (SK_ID_CURR)) / (SELECT COUNT(*) FROM app_ids), 2) AS applicant_coverage_pct;

-- Audit 2: Known schema anomalies, sentinel values, null rates, and future timestamp checks
CREATE OR REPLACE TABLE audit_data_anomalies AS
SELECT
    (SELECT ROUND(100.0 * AVG(TARGET), 4) FROM raw_app) AS target_bad_rate_pct,
    (SELECT COUNT(*) FROM raw_app WHERE DAYS_EMPLOYED = 365243) AS days_employed_sentinel_count,
    (SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE EXT_SOURCE_1 IS NULL) / COUNT(*), 2) FROM raw_app) AS ext_source_1_null_pct,
    (SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE EXT_SOURCE_2 IS NULL) / COUNT(*), 2) FROM raw_app) AS ext_source_2_null_pct,
    (SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE EXT_SOURCE_3 IS NULL) / COUNT(*), 2) FROM raw_app) AS ext_source_3_null_pct,
    (SELECT COUNT(*) FROM raw_bureau WHERE DAYS_CREDIT >= 0) AS bureau_non_negative_days_count,
    (SELECT COUNT(*) FROM raw_bureau WHERE AMT_CREDIT_SUM_DEBT < 0) AS bureau_negative_debt_count,
    (SELECT COUNT(*) FROM raw_cards WHERE MONTHS_BALANCE > 0) AS cards_future_months_count,
    (SELECT COUNT(*) FROM raw_cards WHERE AMT_CREDIT_LIMIT_ACTUAL <= 0) AS cards_zero_or_neg_limit_count,
    (SELECT COUNT(*) FROM raw_inst WHERE DAYS_INSTALMENT >= 0) AS inst_non_negative_due_days_count,
    (SELECT COUNT(*) FROM raw_inst WHERE DAYS_ENTRY_PAYMENT IS NULL) AS inst_null_entry_payment_count;
