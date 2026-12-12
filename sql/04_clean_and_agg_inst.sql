-- Step 4: Two-stage installment aggregation to eliminate partial-EMI double counting
-- Stage 1 aggregates by (SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_NUMBER) first.
-- Stage 2 rolls up payment discipline, underpayments, and DPD windows to SK_ID_CURR.

CREATE OR REPLACE TABLE feat_inst AS
WITH inst_grouped AS (
    SELECT
        SK_ID_CURR,
        SK_ID_PREV,
        NUM_INSTALMENT_NUMBER,
        MAX(DAYS_INSTALMENT) AS due_day,
        MAX(DAYS_ENTRY_PAYMENT) AS last_pay_day,
        MAX(COALESCE(AMT_INSTALMENT, 0.0)) AS scheduled_amt,
        SUM(COALESCE(AMT_PAYMENT, 0.0)) AS paid_amt
    FROM raw_inst
    WHERE DAYS_INSTALMENT < 0
    GROUP BY SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_NUMBER
),
inst_scored AS (
    SELECT
        *,
        CASE
            WHEN last_pay_day IS NOT NULL THEN GREATEST(0.0, last_pay_day - due_day)
            ELSE NULL
        END AS dpd_days,
        CASE
            WHEN last_pay_day IS NOT NULL AND last_pay_day > due_day THEN 1 ELSE 0
        END AS is_late_payment,
        CASE
            WHEN scheduled_amt > 1.0 AND paid_amt < scheduled_amt - 1.0 THEN 1 ELSE 0
        END AS is_underpaid,
        CASE
            WHEN last_pay_day IS NULL AND scheduled_amt > 0.0 THEN 1 ELSE 0
        END AS is_unpaid_missing_entry
    FROM inst_grouped
)
SELECT
    SK_ID_CURR,
    1 AS has_installment_history,
    COUNT(*) AS inst_total_count,
    COUNT(*) FILTER (WHERE due_day >= -90 AND is_late_payment = 1) AS inst_late_count_3m,
    COUNT(*) FILTER (WHERE due_day >= -180 AND is_late_payment = 1) AS inst_late_count_6m,
    COUNT(*) FILTER (WHERE due_day >= -365 AND is_late_payment = 1) AS inst_late_count_12m,
    COUNT(*) FILTER (WHERE due_day >= -365 AND is_underpaid = 1) AS inst_underpaid_count_12m,
    COUNT(*) FILTER (WHERE due_day >= -365 AND is_unpaid_missing_entry = 1) AS inst_unpaid_count_12m,
    MAX(dpd_days) FILTER (WHERE due_day >= -90) AS inst_max_dpd_3m,
    MAX(dpd_days) FILTER (WHERE due_day >= -180) AS inst_max_dpd_6m,
    MAX(dpd_days) FILTER (WHERE due_day >= -365) AS inst_max_dpd_12m,
    AVG(dpd_days) FILTER (WHERE due_day BETWEEN -365 AND -91) AS inst_avg_dpd_prior_9m,
    MAX(dpd_days) FILTER (WHERE due_day >= -90)
        - AVG(dpd_days) FILTER (WHERE due_day BETWEEN -365 AND -91) AS inst_dpd_trend_3m_vs_12m,
    SUM(paid_amt) FILTER (WHERE due_day >= -365)
        / NULLIF(SUM(scheduled_amt) FILTER (WHERE due_day >= -365), 0.0) AS inst_payment_ratio_12m
FROM inst_scored
GROUP BY SK_ID_CURR;
