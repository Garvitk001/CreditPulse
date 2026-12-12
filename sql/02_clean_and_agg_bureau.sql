-- Step 2: Aggregate external credit bureau tradelines to 1 row per SK_ID_CURR
-- Strictly filters DAYS_CREDIT < 0 to prevent post-application temporal leakage.

CREATE OR REPLACE TABLE feat_bureau AS
SELECT
    SK_ID_CURR,
    1 AS has_bureau_record,
    COUNT(*) AS bureau_total_loans,
    COUNT(*) FILTER (WHERE CREDIT_ACTIVE = 'Active') AS bureau_active_loans,
    COUNT(*) FILTER (WHERE CREDIT_ACTIVE = 'Closed') AS bureau_closed_loans,
    COUNT(*) FILTER (WHERE DAYS_CREDIT >= -180) AS bureau_recent_loans_6m,
    COUNT(*) FILTER (WHERE DAYS_CREDIT >= -365) AS bureau_recent_loans_12m,
    COUNT(*) FILTER (WHERE CREDIT_TYPE = 'Credit card') AS bureau_card_loans_count,
    COUNT(*) FILTER (WHERE CREDIT_TYPE = 'Microloan') AS bureau_microloan_count,
    SUM(GREATEST(0.0, COALESCE(AMT_CREDIT_SUM, 0.0))) AS bureau_total_credit,
    SUM(GREATEST(0.0, COALESCE(AMT_CREDIT_SUM_DEBT, 0.0))) AS bureau_total_debt,
    SUM(GREATEST(0.0, COALESCE(AMT_CREDIT_SUM_OVERDUE, 0.0))) AS bureau_total_overdue,
    SUM(GREATEST(0.0, COALESCE(AMT_CREDIT_SUM_DEBT, 0.0)))
        / NULLIF(SUM(GREATEST(0.0, COALESCE(AMT_CREDIT_SUM, 0.0))), 0.0) AS bureau_debt_to_credit_ratio,
    SUM(GREATEST(0.0, COALESCE(AMT_CREDIT_SUM_DEBT, 0.0))) FILTER (WHERE CREDIT_ACTIVE = 'Active')
        / NULLIF(SUM(GREATEST(0.0, COALESCE(AMT_CREDIT_SUM, 0.0))) FILTER (WHERE CREDIT_ACTIVE = 'Active'), 0.0) AS bureau_active_debt_ratio,
    COUNT(*) FILTER (WHERE COALESCE(AMT_CREDIT_SUM_OVERDUE, 0.0) > 0.0) AS bureau_overdue_loan_count,
    MAX(COALESCE(CREDIT_DAY_OVERDUE, 0)) AS bureau_max_dpd,
    SUM(COALESCE(CNT_CREDIT_PROLONG, 0)) AS bureau_prolong_count,
    MAX(DAYS_CREDIT) AS bureau_days_since_last_credit,
    MIN(DAYS_CREDIT) AS bureau_oldest_credit_days
FROM raw_bureau
WHERE DAYS_CREDIT < 0
GROUP BY SK_ID_CURR;
