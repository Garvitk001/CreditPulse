-- Step 5: Build master 1:1 customer feature store (SK_ID_CURR grain)
-- Preserves native NULLs for missing bureau/card/installment history and sets explicit flags.

CREATE OR REPLACE TABLE features_master AS
WITH app_clean AS (
    SELECT
        SK_ID_CURR,
        TARGET,
        NAME_CONTRACT_TYPE,
        CODE_GENDER,
        FLAG_OWN_CAR,
        FLAG_OWN_REALTY,
        CNT_CHILDREN,
        CNT_FAM_MEMBERS,
        NAME_INCOME_TYPE,
        NAME_EDUCATION_TYPE,
        NAME_FAMILY_STATUS,
        NAME_HOUSING_TYPE,
        OCCUPATION_TYPE,
        ORGANIZATION_TYPE,
        REGION_RATING_CLIENT,
        AMT_INCOME_TOTAL,
        AMT_CREDIT,
        AMT_ANNUITY,
        AMT_GOODS_PRICE,
        ROUND(ABS(DAYS_BIRTH) / 365.25, 2) AS age_years,
        CASE WHEN DAYS_EMPLOYED = 365243 THEN 1 ELSE 0 END AS is_employed_sentinel,
        CASE
            WHEN DAYS_EMPLOYED = 365243 THEN NULL
            ELSE ROUND(ABS(DAYS_EMPLOYED) / 365.25, 2)
        END AS employed_years_clean,
        AMT_ANNUITY / NULLIF(AMT_INCOME_TOTAL, 0.0) AS annuity_to_income_dti,
        AMT_CREDIT / NULLIF(AMT_INCOME_TOTAL, 0.0) AS credit_to_income_lti,
        AMT_CREDIT / NULLIF(AMT_ANNUITY, 0.0) AS credit_to_annuity_term,
        AMT_CREDIT / NULLIF(AMT_GOODS_PRICE, 0.0) AS credit_to_goods_ratio,
        EXT_SOURCE_1,
        EXT_SOURCE_2,
        EXT_SOURCE_3,
        (CASE WHEN EXT_SOURCE_1 IS NULL THEN 1 ELSE 0 END)
            + (CASE WHEN EXT_SOURCE_2 IS NULL THEN 1 ELSE 0 END)
            + (CASE WHEN EXT_SOURCE_3 IS NULL THEN 1 ELSE 0 END) AS ext_source_missing_count,
        (
            COALESCE(EXT_SOURCE_1, 0.0)
            + COALESCE(EXT_SOURCE_2, 0.0)
            + COALESCE(EXT_SOURCE_3, 0.0)
        ) / NULLIF(
            (CASE WHEN EXT_SOURCE_1 IS NOT NULL THEN 1 ELSE 0 END)
            + (CASE WHEN EXT_SOURCE_2 IS NOT NULL THEN 1 ELSE 0 END)
            + (CASE WHEN EXT_SOURCE_3 IS NOT NULL THEN 1 ELSE 0 END),
            0
        ) AS ext_source_mean,
        LEAST(
            COALESCE(EXT_SOURCE_1, 999.0),
            COALESCE(EXT_SOURCE_2, 999.0),
            COALESCE(EXT_SOURCE_3, 999.0)
        ) AS _ext_min_raw,
        AMT_REQ_CREDIT_BUREAU_MON AS app_bureau_inq_mon,
        AMT_REQ_CREDIT_BUREAU_QRT AS app_bureau_inq_qrt,
        AMT_REQ_CREDIT_BUREAU_YEAR AS app_bureau_inq_year,
        CASE WHEN AMT_REQ_CREDIT_BUREAU_MON IS NOT NULL THEN 1 ELSE 0 END AS has_bureau_inq_data
    FROM raw_app
)
SELECT
    a.* EXCLUDE (_ext_min_raw),
    CASE WHEN a._ext_min_raw = 999.0 THEN NULL ELSE a._ext_min_raw END AS ext_source_min,
    COALESCE(b.has_bureau_record, 0) AS has_bureau_record,
    COALESCE(c.has_card_history, 0) AS has_card_history,
    COALESCE(i.has_installment_history, 0) AS has_installment_history,
    CASE
        WHEN a.ext_source_missing_count >= 2 AND COALESCE(b.has_bureau_record, 0) = 0 THEN 1
        ELSE 0
    END AS is_thin_file,
    b.* EXCLUDE (SK_ID_CURR, has_bureau_record),
    c.* EXCLUDE (SK_ID_CURR, has_card_history),
    i.* EXCLUDE (SK_ID_CURR, has_installment_history)
FROM app_clean a
LEFT JOIN feat_bureau b USING (SK_ID_CURR)
LEFT JOIN feat_cards c USING (SK_ID_CURR)
LEFT JOIN feat_inst i USING (SK_ID_CURR);

-- Integrity verification table: must show zero row fan-out and exact AMT_CREDIT sum invariance
CREATE OR REPLACE TABLE audit_warehouse_integrity AS
SELECT
    (SELECT COUNT(*) FROM raw_app) AS raw_app_rows,
    (SELECT COUNT(*) FROM features_master) AS master_rows,
    (SELECT COUNT(DISTINCT SK_ID_CURR) FROM features_master) AS master_distinct_customers,
    (SELECT ROUND(SUM(AMT_CREDIT), 2) FROM raw_app) AS raw_total_credit,
    (SELECT ROUND(SUM(AMT_CREDIT), 2) FROM features_master) AS master_total_credit,
    (SELECT ROUND(100.0 * AVG(TARGET), 4) FROM features_master) AS master_bad_rate_pct,
    (SELECT ROUND(100.0 * AVG(is_thin_file), 2) FROM features_master) AS thin_file_pct;

COPY (SELECT * FROM features_master ORDER BY SK_ID_CURR) TO 'data/processed/features_master.parquet' (FORMAT PARQUET, COMPRESSION ZSTD);
