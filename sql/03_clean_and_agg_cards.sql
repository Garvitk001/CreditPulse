-- Step 3: Aggregate prior credit card monthly snapshots to 1 row per SK_ID_CURR
-- Stage 1 consolidates per (SK_ID_CURR, MONTHS_BALANCE) so customers with multiple cards
-- in the same month have combined balance vs combined valid credit limit (guarding limit <= 0).

CREATE OR REPLACE TABLE feat_cards AS
WITH monthly_card AS (
    SELECT
        SK_ID_CURR,
        MONTHS_BALANCE,
        CAST(SUM(COALESCE(AMT_BALANCE, 0.0)) AS DOUBLE) AS month_balance,
        CAST(SUM(CASE WHEN AMT_CREDIT_LIMIT_ACTUAL > 0 THEN AMT_CREDIT_LIMIT_ACTUAL ELSE 0.0 END) AS DOUBLE) AS month_limit,
        CASE
            WHEN SUM(CASE WHEN AMT_CREDIT_LIMIT_ACTUAL > 0 THEN AMT_CREDIT_LIMIT_ACTUAL ELSE 0.0 END) > 0.0
            THEN SUM(COALESCE(AMT_BALANCE, 0.0))
                 / SUM(CASE WHEN AMT_CREDIT_LIMIT_ACTUAL > 0 THEN AMT_CREDIT_LIMIT_ACTUAL ELSE 0.0 END)
            ELSE NULL
        END AS month_util,
        SUM(COALESCE(AMT_DRAWINGS_ATM_CURRENT, 0.0)) AS month_atm_draw,
        SUM(COALESCE(AMT_DRAWINGS_CURRENT, 0.0)) AS month_total_draw,
        MAX(
            CASE
                WHEN COALESCE(AMT_BALANCE, 0.0) > 0.0
                     AND COALESCE(AMT_PAYMENT_TOTAL_CURRENT, 0.0) <= COALESCE(AMT_INST_MIN_REGULARITY, 0.0) * 1.05
                THEN 1 ELSE 0
            END
        ) AS month_min_pay_only,
        MAX(COALESCE(SK_DPD, 0)) AS month_max_dpd
    FROM raw_cards
    WHERE MONTHS_BALANCE <= 0
    GROUP BY SK_ID_CURR, MONTHS_BALANCE
),
card_rolled AS (
    SELECT
        SK_ID_CURR,
        1 AS has_card_history,
        COUNT(*) AS cc_months_count,
        ARG_MAX(month_limit, MONTHS_BALANCE) AS cc_latest_limit,
        ARG_MAX(month_balance, MONTHS_BALANCE) AS cc_latest_balance,
        ARG_MAX(month_util, MONTHS_BALANCE) AS cc_latest_util,
        MAX(month_util) FILTER (WHERE MONTHS_BALANCE >= -3) AS cc_util_last_3m_max,
        AVG(month_util) FILTER (WHERE MONTHS_BALANCE >= -2) AS cc_util_last_2m_avg,
        AVG(month_util) FILTER (WHERE MONTHS_BALANCE BETWEEN -6 AND -3) AS cc_util_prior_4m_avg,
        AVG(month_util) FILTER (WHERE MONTHS_BALANCE >= -12) AS cc_util_12m_avg,
        SUM(month_atm_draw) FILTER (WHERE MONTHS_BALANCE >= -3)
            / NULLIF(MAX(month_limit) FILTER (WHERE MONTHS_BALANCE >= -3), 0.0) AS cc_atm_draw_ratio_3m,
        SUM(month_min_pay_only) FILTER (WHERE MONTHS_BALANCE >= -6) AS cc_min_pay_only_months_6m,
        MAX(month_max_dpd) FILTER (WHERE MONTHS_BALANCE >= -6) AS cc_max_dpd_6m,
        MAX(month_max_dpd) FILTER (WHERE MONTHS_BALANCE >= -12) AS cc_max_dpd_12m
    FROM monthly_card
    GROUP BY SK_ID_CURR
)
SELECT
    *,
    cc_util_last_2m_avg - cc_util_prior_4m_avg AS cc_util_spike_60d
FROM card_rolled;
