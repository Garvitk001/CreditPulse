090+

# CreditPulse — System Design & Engineering Blueprint

**Retail Credit Underwriting, Behavioral Early-Warning & Portfolio Economics Engine**

> **Document Purpose:** End-to-end engineering, data science, relational SQL, and UI/UX specification for **CreditPulse**. Designed to mirror production workflows in a retail bank, NBFC, or FinTech credit risk team—avoiding toy Kaggle shortcuts (single-CSV modeling, SMOTE probability distortion, row-fanout SQL joins, and generic AI-styled dashboards).

---

## 1. The Real Banking Problem & Why Existing Portfolios Fail

Retail lending teams (Personal Loans, Credit Cards, Consumer Durables) lose money at four concrete points in the credit lifecycle:

| # | Real-World Failure Mode                                 | Financial Impact                                                                                                                                                                              | How CreditPulse Solves It                                                                                                                                                                                  |
| - | ------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1 | **Fragmented Relational Data & SQL Grain Bugs**   | Joining `1:N` bureau or installment tables directly to applicants duplicates rows, inflating balances and corrupting underwriting rules.                                                    | DuckDB SQL warehouse with strict pre-aggregation CTEs at `(SK_ID_PREV, NUM_INSTALMENT_NUMBER)` and `SK_ID_CURR` grain, gated by `COUNT(*) = COUNT(DISTINCT SK_ID_CURR)`.                             |
| 2 | **Late Behavioral Risk Detection**                | Waiting until 90+ Days Past Due (NPA) causes sharp drops in recovery rates and higher provisioning.                                                                                           | Deterministic pre-application Early-Warning rules (utilization velocity spikes, cash-advance jumps, installment DPD roll-rates, inquiry bursts + overdue debt).                                            |
| 3 | **Uncalibrated ML Scores Without Financial Math** | Using raw accuracy (`95%` on 8% default data) or `SMOTE` inflates predicted default probabilities, breaking loss reserves and cutoff decisions.                                           | Class-weighted modeling + Isotonic Calibration (zero SMOTE), evaluated on KS, Gini, Decile Lift, and plugged into an Expected Loss & Net Margin cutoff formula.                                            |
| 4 | **Blind Cross-Sell & Thin-File Exclusion**        | Offering pre-approved loans without risk filtering increases defaults; blindly filling missing bureau fields with `0` treats New-to-Credit (NTC) applicants like zero-debt prime borrowers. | Native `NaN` handling + explicit thin-file flags (`is_thin_file`, `has_card_history`, `has_bureau_record`) + an 80/20 Champion-Challenger eligibility filter with conversion sensitivity analysis. |

### 1.2 End-to-End Walkthrough: One Applicant's Journey (Illustrative Example)

To see how every layer connects, trace one hypothetical applicant requesting a **₹2,00,000** loan:

1. **Raw Relational Data (4 Tables):**
   * `application_train`: Salary `₹50,000/mo`, requested loan `₹2,00,000`, annuity `₹11,000/mo`, `EXT_SOURCE_2 = 0.34`, `AMT_REQ_CREDIT_BUREAU_MON = 3`.
   * `bureau`: 2 active external loans, `₹18,000` overdue balance.
   * `credit_card_balance`: Utilization jumped from `32%` (4 months ago) to `89%` (last month) + `₹35,000` ATM cash drawdown on a `₹1,00,000` limit.
   * `installments_payments`: 1 EMI of `₹8,000` paid in 2 split transactions (`₹4,000` on due date, `₹4,000` 12 days late).
2. **Layer 1 (DuckDB SQL Warehouse):**
   * Groups the split EMI first → counts **1** late/underpaid installment (not 2), `max_dpd_6m = 12`.
   * Flags `cc_util_spike_60d = +57%`, `cc_atm_draw_ratio_3m = 35%`, `bureau_total_overdue = 18,000`, `annuity_to_income_dti = 22%`.
   * Produces **1 single verified row** for this customer.
3. **Layer 2 (Early-Warning Rule Engine):**
   * Fires **Rule 1** (3 bureau inquiries + overdue > 0), **Rule 3** (card util > 85% with > 25% spike), and **Rule 4** (ATM drawdown > 30% of limit).
4. **Layer 3 (Calibrated PD + SHAP):**
   * LightGBM + Isotonic Calibration outputs **Calibrated PD = 18.5%** (Risk Grade `D`).
   * SHAP Top-3 Adverse-Action Codes: *(1) Low `EXT_SOURCE_2`, (2) Card utilization spike +57%, (3) Active external bureau overdue ₹18,000*.
5. **Layer 4 (Profit Math & Decision):**
   * Assuming `Yield = 18%`, `Cost of Funds = 8%`, `LGD = 70%`, `EAD = ₹2,00,000`, `Ops Cost = ₹2,000`:
     $$
     \text{Expected Profit} = (1 - 0.185)(0.18 - 0.08)(200000) - (0.185)(0.70)(200000) - 2000 = 16,300 - 25,900 - 2,000 = -₹11,600
     $$
   * **Verdict:** **DECLINE** for new loan and **INELIGIBLE** for Personal Loan Cross-Sell (saving the bank ₹11,600 in expected net loss).

---

## 2. Dataset Source, Ingestion & Relational Database Connectivity

### 2.1 Dataset Source & Authenticity

* **Source:** Kaggle — *Home Credit Default Risk* competition (`home-credit-default-risk`), released by **Home Credit** (an international consumer finance lender).
* **Is This Real Data?** **Yes.** It contains real, historical, anonymized consumer loan applications and actual 12-month repayment/default outcomes (`TARGET`), paired with real prior credit bureau tradelines, card balances, and EMI payment logs. **Zero synthetic training rows are generated.**
  * *Privacy Anonymizations to Know:* Monetary amounts are in anonymized numeric Monetary Units (`MU`; displayed cleanly as `MU` or illustrative `₹` scale with clear labeling), calendar dates are shifted to relative days/months prior to application (`DAYS_CREDIT < 0`, `MONTHS_BALANCE <= 0`), and `EXT_SOURCE_1/2/3` are normalized external bureau scores in `[0, 1]`.
* **Acquisition Method:** Programmatic download via `kagglehub` (`kagglehub.competition_download("home-credit-default-risk")`) or Kaggle CLI (`kaggle competitions download -c home-credit-default-risk`), stored locally in `data/raw/` (git-ignored).
* **Core Relational Tables Used (4 of 7 competition tables):**
  1. `application_train.csv` — Application-time underwriting snapshot (`T = 0`), demographics, income, loan amount, external scores (`EXT_SOURCE_1/2/3`), bureau inquiry counters, and 12-month default label (`TARGET` $\in \{0, 1\}$).
  2. `bureau.csv` — External credit bureau tradelines (other banks/NBFCs) prior to application (`DAYS_CREDIT < 0`).
  3. `credit_card_balance.csv` — Historical monthly snapshots (`MONTHS_BALANCE <= 0`) of the customer's prior Home Credit revolving cards.
  4. `installments_payments.csv` — Historical scheduled vs. actual EMI payments on prior Home Credit loans.

> **Why DuckDB instead of Pandas or a heavy remote DB?**
> The raw CSVs exceed ~2.5 GB uncompressed. Loading all tables into Pandas causes memory pressure or crashes on standard laptops. **DuckDB** queries raw CSV/Parquet files directly on disk using vectorized SQL (CTEs, window functions, partitioned aggregations) in seconds, while keeping `.sql` scripts 100% portable to PostgreSQL/Snowflake.

### 2.2 Relational Schema & Connectivity Architecture

```mermaid
erDiagram
    APPLICATION_TRAIN ||--o{ BUREAU : "SK_ID_CURR (1:N)"
    APPLICATION_TRAIN ||--o{ CREDIT_CARD_BALANCE : "SK_ID_CURR (1:N via SK_ID_PREV)"
    APPLICATION_TRAIN ||--o{ INSTALLMENTS_PAYMENTS : "SK_ID_CURR (1:N via SK_ID_PREV)"

    APPLICATION_TRAIN {
        bigint SK_ID_CURR PK
        tinyint TARGET
        double AMT_INCOME_TOTAL
        double AMT_CREDIT
        double AMT_ANNUITY
        int DAYS_EMPLOYED
        double EXT_SOURCE_1
        double EXT_SOURCE_2
        double EXT_SOURCE_3
        double AMT_REQ_CREDIT_BUREAU_MON
    }
    BUREAU {
        bigint SK_ID_CURR FK
        bigint SK_ID_BUREAU PK
        varchar CREDIT_ACTIVE
        varchar CREDIT_TYPE
        int DAYS_CREDIT
        double AMT_CREDIT_SUM
        double AMT_CREDIT_SUM_DEBT
        double AMT_CREDIT_SUM_OVERDUE
    }
    CREDIT_CARD_BALANCE {
        bigint SK_ID_CURR FK
        bigint SK_ID_PREV
        int MONTHS_BALANCE
        double AMT_BALANCE
        double AMT_CREDIT_LIMIT_ACTUAL
        double AMT_DRAWINGS_ATM_CURRENT
        int SK_DPD
    }
    INSTALLMENTS_PAYMENTS {
        bigint SK_ID_CURR FK
        bigint SK_ID_PREV
        int NUM_INSTALMENT_NUMBER
        double DAYS_INSTALMENT
        double DAYS_ENTRY_PAYMENT
        double AMT_INSTALMENT
        double AMT_PAYMENT
    }
```

### 2.3 Two-Stage Runtime Connectivity (Preventing Dashboard OOM)

* **Stage 1 — Offline Analytical & ML Pipeline (Local / CI Batch):**
  ```
  Raw CSVs (data/raw/)
     └─► DuckDB SQL Warehouse (sql/*.sql)
            ├─► Feature Store Parquet (data/processed/features_master.parquet)
            └─► Python ML & Calibration Pipeline (src/models/*.py)
                   └─► Compact App Artifacts (data/artifacts/*.parquet, < 15 MB total)
  ```
* **Stage 2 — Online Serving Layer (Streamlit Cloud, < 1 GB RAM limit):**
  * The Streamlit app **never** loads raw 2.5 GB CSVs, never trains models at runtime, and never executes full-dataset `shap.TreeExplainer` inside UI callbacks.
  * It connects via **in-memory DuckDB / PyArrow** directly to pre-scored Parquet artifacts (`scored_portfolio.parquet`, `decile_metrics.parquet`, `roll_rates.parquet`, `woe_iv_table.parquet`, `psi_monitor.parquet`), guaranteeing **< 2 second** cold load and sub-100ms filter interactions.

### 2.4 Core SQL Warehouse Pattern (Two-Stage Zero-Fanout CTEs)

To eliminate row multiplication and partial-payment bugs, all relational SQL scripts follow this exact 2-stage aggregation structure:

```sql
-- Stage 1: Fix grain at individual installment level (SK_ID_PREV + NUM_INSTALMENT_NUMBER)
WITH inst_grouped AS (
    SELECT
        SK_ID_CURR,
        SK_ID_PREV,
        NUM_INSTALMENT_NUMBER,
        MAX(DAYS_INSTALMENT)                         AS due_day,
        MAX(DAYS_ENTRY_PAYMENT)                      AS last_pay_day,
        MAX(AMT_INSTALMENT)                          AS scheduled_amt,
        SUM(COALESCE(AMT_PAYMENT, 0))                AS paid_amt
    FROM read_csv_auto('data/raw/installments_payments.csv')
    WHERE DAYS_INSTALMENT < 0
    GROUP BY SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_NUMBER
),
-- Stage 2: Roll up cleanly to 1 row per applicant (SK_ID_CURR)
inst_features AS (
    SELECT
        SK_ID_CURR,
        1 AS has_installment_history,
        COUNT(*) FILTER (WHERE due_day >= -180 AND last_pay_day > due_day) AS inst_late_count_6m,
        COUNT(*) FILTER (WHERE due_day >= -365 AND paid_amt < scheduled_amt - 1.0) AS inst_underpaid_count_12m,
        MAX(CASE WHEN due_day >= -180 THEN GREATEST(0, COALESCE(last_pay_day - due_day, 0)) END) AS inst_max_dpd_6m
    FROM inst_grouped
    GROUP BY SK_ID_CURR
)
-- Final Gate: Assert COUNT(*) = COUNT(DISTINCT SK_ID_CURR) after LEFT JOINs
SELECT a.SK_ID_CURR, COALESCE(i.has_installment_history, 0) AS has_installment_history, i.* EXCLUDE (SK_ID_CURR, has_installment_history)
FROM read_csv_auto('data/raw/application_train.csv') a
LEFT JOIN inst_features i USING (SK_ID_CURR);
```

---

## 3. Real Data Traps, Cleaning, NaN Strategy & Standardization

### 3.1 Real Dataset Traps & Exact SQL/Code Fixes

| Trap Discovered in Schema                                               | What Breaks If Ignored                                                                                                                                                 | Exact Fix in CreditPulse                                                                                                                                                                                                          |
| ----------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Partial EMI Splitting (`installments_payments`)**             | A single installment (`NUM_INSTALMENT_NUMBER`) often has multiple partial payment rows. Counting late rows directly counts 1 late EMI as 2–3 late EMIs.             | Pre-aggregate at `(SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_NUMBER)` first: compute `SUM(AMT_PAYMENT)`, `MAX(AMT_INSTALMENT)`, `MAX(DAYS_ENTRY_PAYMENT)`, and `MAX(DAYS_INSTALMENT)` before flagging late/shortfall EMIs. |
| **Sentinel Value `DAYS_EMPLOYED = 365243`**                     | Unemployed/pensioner records are encoded as `+365,243` days (~1,000 years employed), distorting tenure distributions and linear model weights.                       | Create `is_employed_sentinel = (DAYS_EMPLOYED = 365243)`, then replace `365243` with `NULL` before computing employment years.                                                                                              |
| **Zero/Tiny Card Limits (`credit_card_balance`)**               | Inactive or closed cards have `AMT_CREDIT_LIMIT_ACTUAL = 0`, causing `Balance / Limit` to produce `Inf` or absurd utilization spikes (`> 5000%`).              | Guard with `CASE WHEN AMT_CREDIT_LIMIT_ACTUAL > 0 THEN AMT_BALANCE / AMT_CREDIT_LIMIT_ACTUAL ELSE NULL END` and cap extreme over-limit ratios cleanly during linear scaling.                                                    |
| **Inquiry Column Mismatch (`bureau` vs `application_train`)** | `bureau.csv` stores prior *opened tradelines* (`DAYS_CREDIT`), not hard credit inquiries. Querying `bureau` for "30-day inquiries" measures the wrong concept. | Use `AMT_REQ_CREDIT_BUREAU_MON` (and `QRT`, `YEAR`) from `application_train` for inquiry velocity, and `bureau` for active loans, overdue amounts, and debt-to-limit exposure.                                          |
| **Coverage Gaps Across Tables**                                   | Not every applicant has a prior Home Credit card or external bureau record; exact null/coverage percentages will be logged in Step 1 profiling.                        | Separate population flags (`has_bureau_record`, `has_card_history`, `has_installment_history`) and report rule coverage % explicitly on the dashboard.                                                                      |
| **Temporal Leakage & Anomalies**                                  | Any record with `DAYS_CREDIT >= 0` or `MONTHS_BALANCE > 0` leaks post-application information.                                                                     | Filter `DAYS_CREDIT < 0`, `MONTHS_BALANCE <= 0`, and `DAYS_INSTALMENT < 0` inside base SQL CTEs; assert zero post-`T0` rows.                                                                                              |

### 3.2 Missing Value (`NaN`) Philosophy — Model-Specific Handling

In retail credit, **missingness carries risk signal**. Having no credit card history or no external bureau score (`EXT_SOURCE_1/2/3 = NULL`) identifies a **Thin-File / New-to-Credit (NTC)** customer—fundamentally different from someone with a `0%` card utilization or a `0.0` bureau score.

1. **Structural Missingness Flags (Created for ALL models):**
   * `has_bureau_record` (`0/1`)
   * `has_card_history` (`0/1`)
   * `has_installment_history` (`0/1`)
   * `ext_source_missing_count` (`0` to `3`) and `is_thin_file` (`ext_source_missing_count >= 2 AND has_bureau_record = 0`)
2. **For Champion Model (LightGBM):**
   * **Keep `NaN` values native** for continuous behavioral/bureau ratios (utilization, DPD, `EXT_SOURCE_*`). LightGBM learns optimal default split directions for missing values without artificial zero/median distortion.
   * Only fill count/sum exposure features (`bureau_active_count`, `bureau_total_overdue`) with `0` *when* `has_bureau_record = 1` and the specific sub-metric is absent; keep `NaN` when `has_bureau_record = 0`.
3. **For Challenger Model (Logistic Regression):**
   * Linear models cannot ingest `NaN` natively. Rather than naive median imputation (which mixes thin-file customers into the middle of the distribution), **apply Weight of Evidence (WoE) binning** fitted strictly on the training fold.
   * `Missing` becomes its own explicit WoE bin (e.g., `WoE(Missing)`), capturing exact empirical risk of missing records cleanly on a log-odds scale.

### 3.3 Transformations & Standardization

* **Outlier & Ratio Handling:**
  * Log-transform skewed monetary quantities (`log1p(AMT_INCOME_TOTAL)`, `log1p(AMT_CREDIT)`, `log1p(bureau_total_debt)`) for linear baselines and visualizations.
  * Winsorize/clip unbounded ratios (e.g., `DTI`, `utilization`) at `[0, 99.5th percentile]` computed strictly on the training split (for Logistic Regression only; LightGBM is rank-invariant to monotone transformations).
* **Standardization:**
  * **Logistic Regression:** After WoE encoding (or on numeric fallback features), apply `StandardScaler` fitted strictly on `X_train` inside a scikit-learn `Pipeline` (`fit_transform` on train, `transform` on val/test).
  * **LightGBM:** No feature scaling applied—preserves raw banking units (`DPD days`, `₹/$ exposure`, `% utilization`) so thresholds and SHAP explanations stay directly interpretable to risk analysts.

---

## 4. Feature Engineering Catalog — What Every Feature Solves

Every engineered feature must justify its existence with a concrete credit-risk or fraud hypothesis:

### 4.1 Delinquency & Payment Discipline (`installments_payments` CTE)

| Feature                                | SQL Definition (Post-Grouped by Installment)                                                                            | Risk / Fraud Problem Solved                                                                                                 |
| -------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| `inst_late_count_6m` / `12m`       | Count of grouped installments with `max_entry_date > due_date` in last 6m / 12m (`DAYS_INSTALMENT >= -180 / -365`). | Detects worsening payment discipline and liquidity stress before full 90+ DPD write-off.                                    |
| `inst_underpaid_count_12m`           | Count of grouped installments where `sum_paid < scheduled_amt - 1.0`.                                                 | Catches "token/partial payments" where borrowers pay small amounts to dodge collections calls while still building arrears. |
| `inst_max_dpd_3m` / `6m` / `12m` | `MAX(GREATEST(0, max_entry_date - due_date))` across 3m, 6m, 12m windows.                                             | Separates minor 2-day salary timing mismatches from severe 30+/60+ DPD delinquency.                                         |
| `inst_dpd_trend_3m_vs_12m`           | `inst_max_dpd_3m - avg_dpd_prior_9m`                                                                                  | Captures **recent deterioration**—a customer clean 9 months ago who just slipped 25 DPD in the last quarter.         |
| `inst_payment_ratio_12m`             | `SUM(AMT_PAYMENT) / NULLIF(SUM(AMT_INSTALMENT), 0)`                                                                   | Measures repayment capacity (< 1.0 = shortfall accumulation; > 1.0 = prepaying/healthy cashflow).                           |

### 4.2 Revolving Utilization & Bust-Out Velocity (`credit_card_balance` CTE)

| Feature                       | SQL Definition (Window Functions over `MONTHS_BALANCE`)                                                         | Risk / Fraud Problem Solved                                                                                                             |
| ----------------------------- | ----------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- |
| `cc_util_last_3m_max`       | `MAX(AMT_BALANCE / NULLIF(AMT_CREDIT_LIMIT_ACTUAL, 0))` over `MONTHS_BALANCE >= -3`.                          | Measures peak credit line exhaustion—high utilization (> 80%) correlates strongly with default probability.                            |
| `cc_util_spike_60d`         | `cc_util_last_2m_avg - cc_util_prior_4m_avg`                                                                    | Classic **bust-out / financial distress signal**: sudden jump from ~30% to > 85% across 2 billing cycles.                         |
| `cc_atm_draw_ratio_3m`      | `SUM(AMT_DRAWINGS_ATM_CURRENT) / NULLIF(MAX(AMT_CREDIT_LIMIT_ACTUAL), 0)` over last 3 months.                   | **Cash-advance distress signal**: using expensive credit-card ATM cash indicates severe cash crunch or potential card-bust fraud. |
| `cc_min_pay_only_months_6m` | Count of recent 6 months where `AMT_PAYMENT_TOTAL_CURRENT <= AMT_INST_MIN_REGULARITY * 1.05` while balance > 0. | Identifies "revolver trap" borrowers paying only minimum due while compounding high APR interest.                                       |
| `cc_max_dpd_6m`             | `MAX(SK_DPD)` over recent 6 billing cycles.                                                                     | Direct card delinquency severity prior to new loan application.                                                                         |

### 4.3 External Bureau Exposure & Inquiry Stress (`bureau` + `application_train`)

| Feature                         | SQL / Feature Definition                                                   | Risk / Fraud Problem Solved                                                                         |
| ------------------------------- | -------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------- |
| `bureau_active_loans`         | `COUNT(*) FILTER (WHERE CREDIT_ACTIVE = 'Active')`                       | Over-leveraging / loan-stacking across multiple external lenders.                                   |
| `bureau_total_overdue`        | `SUM(GREATEST(0, AMT_CREDIT_SUM_OVERDUE))`                               | Direct indicator of existing default/arrears outside our bank.                                      |
| `bureau_debt_to_credit_ratio` | `SUM(GREATEST(0, AMT_CREDIT_SUM_DEBT)) / NULLIF(SUM(AMT_CREDIT_SUM), 0)` | Overall external revolving/installment balance burden vs. lifetime sanctioned limits.               |
| `bureau_active_debt_ratio`    | Same debt-to-credit ratio filtered strictly to `CREDIT_ACTIVE = 'Active'` | Prevents closed historical loans from masking current leverage on active external tradelines.       |
| `bureau_recent_loans_6m`      | `COUNT(*) FILTER (WHERE DAYS_CREDIT >= -180)`                            | Rapid recent borrowing ("credit hunger") across multiple institutions.                              |
| `app_bureau_inq_mon`          | `AMT_REQ_CREDIT_BUREAU_MON` (from `application_train`)                 | Recent hard bureau pulls; multiple pulls in 30 days + overdue debt flags urgent distress borrowing. |

### 4.4 Underwriting Capacity, Stability & Bureau Score Signals (`application_train`)

| Feature                       | Definition                                            | Risk / Fraud Problem Solved                                                                                   |
| ----------------------------- | ----------------------------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| `annuity_to_income_dti`     | `AMT_ANNUITY / NULLIF(AMT_INCOME_TOTAL, 0)`         | Primary **Debt-Service-to-Income (DTI / FOIR)** underwriting ratio—measures monthly EMI affordability. |
| `credit_to_income_lti`      | `AMT_CREDIT / NULLIF(AMT_INCOME_TOTAL, 0)`          | Loan-to-Income leverage ratio; guards against over-sized ticket approvals relative to income.                 |
| `credit_to_annuity_term`    | `AMT_CREDIT / NULLIF(AMT_ANNUITY, 0)`               | Implied loan tenure proxy (longer tenure = lower monthly burden, higher cumulative exposure).                 |
| `ext_source_mean` / `min` | Mean & minimum across non-null `EXT_SOURCE_1, 2, 3` | Consolidated external credit bureau score (CIBIL/Experian proxy); minimum highlights worst-bureau red flag.   |
| `employed_years_clean`      | `ABS(NULLIF(DAYS_EMPLOYED, 365243)) / 365.25`       | Income stability without the `365243` sentinel bug.                                                         |

---

## 5. Portfolio Analysis, Early-Warning Rules & Governance

### 5.1 Portfolio MIS & Segmentation Analysis

* Portfolio baseline KPIs: Total Applications, Overall Default Rate (Bad Rate), Total & Mean Exposure (`AMT_CREDIT`), Average DTI.
* Cross-tabbed Default Rate Heatmaps:
  * Income Bracket $\times$ DTI Tier
  * Employment Type $\times$ Risk Grade
  * **Thick-File vs. Thin-File (NTC)** default comparison (demonstrates why external bureau data alone is insufficient).

### 5.2 Deterministic Early-Warning / Fraud Rule Engine

Rules are segmented by **eligible population** and reported alongside **Rule Coverage %**, **Hit Rate %**, and **Bad Rate Lift vs. Portfolio Average**:

1. **Rule 1 — Bureau Overdue or Rapid Loan-Stacking** *(Eligible: Bureau-covered applicants, `85.68%`)*
   `bureau_total_overdue > 0 OR (bureau_recent_loans_6m >= 3 AND bureau_active_debt_ratio > 0.70)`
   *(Uses `bureau_active_debt_ratio` rather than lifetime debt ratio so old closed loans never hide active over-leveraging.)*
2. **Rule 2 — Installment Slippage / Partial-Pay Alert** *(Eligible: Prior Loan Customers)*
   `inst_max_dpd_6m > 30 OR (inst_late_count_6m >= 2 AND inst_underpaid_count_12m >= 1)`
3. **Rule 3 — Revolving Card Utilization Surge** *(Eligible: ETB Cardholders)*
   `cc_util_last_3m_max > 0.85 AND cc_util_spike_60d > 0.25`
4. **Rule 4 — Cash-Advance Liquidity Distress** *(Eligible: ETB Cardholders)*
   `cc_atm_draw_ratio_3m > 0.30`

### 5.3 Delinquency Roll-Rate Migration Matrix

Using historical consecutive monthly card snapshots (`credit_card_balance.csv`, `MONTHS_BALANCE <= 0`, consecutive `(SK_ID_PREV, MONTHS_BALANCE -> MONTHS_BALANCE + 1)` transitions), construct a **4×4 Roll-Rate Transition Matrix** across buckets:

* `Current (0 DPD)` $\rightarrow$ `1–30 DPD` $\rightarrow$ `31–60 DPD` $\rightarrow$ `60+ DPD`
  Shows exact flow-forward ("roll-forward") vs. cure ("roll-back") percentages—the core MIS view used by Collections and Provisioning teams.

---

## 6. ML Modeling, Calibration, Validation & Decision Economics

### 6.1 Leak-Free Training Pipeline

```
Master Feature Parquet (1 row per SK_ID_CURR)
   │
   ├─► Stratified Split (70% Train / 15% Calibration-Val / 15% Holdout Test)
   │      (Split strictly BEFORE WoE binning, scaling, or calibration;
   │       protected attributes CODE_GENDER & NAME_FAMILY_STATUS excluded for Fair Lending)
   │
   ├─► Feature Screening on Train Only:
   │      Compute WoE & Information Value (IV); drop IV < 0.02 noise features;
   │      audit monotonic WoE logic for business defensibility.
   │
   ├─► Model A (Challenger - Regulatory Baseline):
   │      WoE-Encoded + StandardScaled Logistic Regression (class_weight='balanced')
   │      + Isotonic/Platt Calibration on Validation Fold
   │
   ├─► Model B (Champion - Production Gradient Boosting):
   │      LightGBM (native NaN handling, scale_pos_weight tuned or unweighted + calibration)
   │      + Isotonic Calibration on Validation Fold (NO SMOTE)
   │
   └─► Final Evaluation on Untouched Holdout Test Fold:
          ROC-AUC | KS Statistic | Gini | Decile Lift | Brier Score | PSI | SHAP Codes
```

> **Why No SMOTE?**
> SMOTE generates synthetic minority samples and shifts predicted probabilities far above the true ~8% base default rate (e.g., turning an actual 10% risk borrower into a 55% predicted PD). Since Expected Loss ($EL = PD \times LGD \times EAD$) requires **true probability calibration**, we rely on native base-rate preservation / `scale_pos_weight` followed by **Isotonic Calibration** so predicted PD per decile stays within **$\pm 1\%$** of actual default rates.

### 6.2 Banking Validation Benchmarks & Governance

* **Discrimination:** ROC-AUC (`0.76–0.78`), KS Statistic (`> 0.38`), Gini Coefficient (`2 * AUC - 1 > 0.52`).
* **Risk Capture (Decile Lift):** Top 2 riskiest deciles (`20%` of applicants) capture `45–55%+` of all defaults.
* **Calibration:** Mean predicted PD within `±1.0%` of observed Bad Rate across all 10 deciles + Brier Score comparison.
* **Stability & Limitations (Interview Readiness):**
  * Compute **PSI (Population Stability Index)** & **CSI** across Train vs. Holdout (and across key segments), flagging `PSI > 0.10` (moderate shift) and `> 0.25` (retraining trigger).
  * Document **No Native Calendar OOT Split** (Home Credit anonymizes dates as relative days) and **Reject Inference Selection Bias** (labels exist only for originated loans, not rejected applicants) as explicit governance caveats.

### 6.3 Regulatory Explainability (SHAP Adverse-Action Reason Codes)

For every scored customer in the holdout/serving cohort, compute `shap.TreeExplainer` values offline and map the **Top 3 positive risk drivers** (features pushing PD *upward*) into clean human-readable banking reason codes—e.g.:

* *"Low external bureau score (`EXT_SOURCE_2`)"*
* *"High active external bureau overdue balance"*
* *"2+ late/underpaid installments in past 6 months"*
* *"Elevated Debt-to-Income (Annuity / Income) ratio"*

### 6.4 Unit-Economics Approval Cutoff & 80/20 Cross-Sell Simulator

Instead of arbitrary score cutoffs, every applicant's approval decision uses **Expected Net Contribution**:

$$
\text{Expected Net Profit} = (1 - PD) \cdot (\text{Interest Yield} - \text{Cost of Funds}) \cdot EAD - PD \cdot LGD \cdot EAD - \text{Acquisition/Ops Cost}
$$

* **EAD Modes:**
  * *Contract-Aware (Default):* `'Cash loans'` (`90.5%` of book) use $EAD = \text{AMT\_CREDIT}$; `'Revolving loans'` (`9.5%` of book) use $EAD = CCF \times \text{AMT\_CREDIT}$ (where `AMT_CREDIT` is the requested credit limit—avoiding the trap of pulling historical `credit_card_balance` which is missing for `71.74%` of applicants).
  * *Flat Principal Sensitivity:* Applies $EAD = \text{AMT\_CREDIT}$ uniformly across all products.
* **Margin Basis:** `(Yield - CoF)` represents effective net interest spread over the expected loan horizon (median `credit_to_annuity_term = 20` periods).
* **Cross-Sell Campaign Designer (Honest Experimental Framing):**
  * Filters **Low-Risk ETB Customers** (e.g., Risk Grade `A` or `B`, zero active EWS distress triggers, healthy prior payment history).
  * Generates an exportable **80% Treatment / 20% Control** randomized split for campaign execution, alongside a **Conversion Rate Sensitivity Table** (e.g., `3%`, `5%`, `8%` take-up scenarios) rather than fabricating historical campaign uplift.

### 6.5 Mathematical Formulas, Thresholds & Worked Profit Example

| Metric                             | Formula                                                                                                                  | Decision / Interpretation Threshold                                                                                                |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| **Weight of Evidence (WoE)** | $\text{WoE}_i = \ln\left(\frac{\%\text{ of Non-Defaulters}_i}{\%\text{ of Defaulters}_i}\right)$                       | Positive = safer than average; Negative = riskier than average.                                                                    |
| **Information Value (IV)**   | $\text{IV} = \sum_i (\%\text{Good}_i - \%\text{Bad}_i) \cdot \text{WoE}_i$                                             | `< 0.02`: Useless (drop) · `0.02–0.1`: Weak · `0.1–0.3`: Medium · `0.3–0.5`: Strong · `> 0.5`: Check for leakage! |
| **KS Statistic**             | $\max_t \lvert \text{CDF}_{\text{Bad}}(t) - \text{CDF}_{\text{Good}}(t) \rvert$                                        | `> 0.35` strong separation in retail unsecured credit.                                                                           |
| **Gini Coefficient**         | $2 \times \text{ROC-AUC} - 1$                                                                                          | `> 0.50` (corresponds to AUC `> 0.75`).                                                                                        |
| **PSI (Stability)**          | $\sum_i (\%\text{Actual}_i - \%\text{Expected}_i) \cdot \ln\left(\frac{\%\text{Actual}_i}{\%\text{Expected}_i}\right)$ | `< 0.10`: Stable · `0.10–0.25`: Monitor · `> 0.25`: Retrain trigger.                                                      |
| **Break-Even PD**            | $PD_{\text{BE}} = \frac{(\text{Yield} - \text{CoF}) - \frac{\text{Ops Cost}}{EAD}}{(\text{Yield} - \text{CoF}) + LGD}$ | Approving any borrower with $PD > PD_{\text{BE}}$ loses money on average.                                                        |

**Risk Grade Mapping (Calibrated PD Bands):**

* **Grade A (Prime):** $PD < 4\%$ · **Grade B (Near-Prime):** $4\% \le PD < 8\%$ · **Grade C (Standard):** $8\% \le PD < 14\%$ · **Grade D (Sub-Prime):** $14\% \le PD < 22\%$ · **Grade E (High Risk):** $PD \ge 22\%$

**Why the Profit Curve Has a True Peak:**
With `Yield = 18%`, `Cost of Funds = 8%` (Net Spread = `10%`), `LGD = 70%`, `EAD = ₹1,00,000`, and `Acquisition/Ops Cost = ₹1,500` (`1.5%` of EAD):

$$
PD_{\text{BE}} = \frac{0.10 - 0.015}{0.10 + 0.70} = \frac{0.085}{0.80} = 10.625\%
$$

* Below `PD = 10.6%`, approving more applicants **adds net profit**.
* Above `PD = 10.6%`, marginal defaults cost more than interest spread earns, so **total portfolio profit peaks around `PD ≈ 10–11%` and falls afterward**.

---

## 7. Professional Banking UI/UX Specification (Strict Anti-AI-Template Rules)

The dashboard must look like an **internal institutional risk & treasury workbench** (Moody's CreditLens / Bloomberg Risk / Tier-1 Bank Risk MIS), **not** an AI-generated demo template.

### 7.1 Visual & Aesthetic Guardrails ("Do Not Use" vs. "Use")

| Strict Rule                    | Forbidden (AI-Made Look)                                                                                    | Required (Institutional Banking Look)                                                                                                                                                                                                                                                                                                                        |
| ------------------------------ | ----------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Color Palette**        | Purple/neon gradients, dark cyberpunk glow cards, bright rainbow charts.                                    | **Light Institutional Theme:** Crisp off-white canvas (`#F7F8FA`), pure white flat panels (`#FFFFFF`), 1px hairline borders (`#E2E8F0`), Deep Navy primary (`#0F2942`), Slate secondary (`#475569`). Semantic colors **strictly muted & reserved for status**: Forest Green (`#15803D`), Amber (`#B45309`), Crimson (`#B91C1C`). |
| **Typography & Numbers** | Oversized playful fonts, emojis (`🚀`, `🔥`, `💡`, `📊`) in headers or tabs, inconsistent decimals. | Clean sans-serif (`Inter` / `IBM Plex Sans` fallback) for labels + **monospace / `tabular-nums`** for all financial figures, PDs, percentages, and IDs so table columns align vertically to the pixel.                                                                                                                                           |
| **Buttons & Controls**   | Pill-shaped gradient buttons, glowing hover shadows, animated cards, decorative badges.                     | Flat rectangular controls (`border-radius: 3px–4px`), crisp `1px solid` borders, clear active-tab underline bar (`2px solid #0F2942`), compact horizontal filter bar at top of each view.                                                                                                                                                             |
| **Charts**               | 3D charts, heavy gridlines, rotated overlapping labels, multi-color bars when single-series.                | Plotly / Matplotlib with **single muted slate/navy tone** for baseline bars, **crimson highlight** strictly for risk thresholds/defaulters, horizontal subtle gridlines (`#EEF2F6`), direct data labels on decile/roll-rate cells, zero chartjunk.                                                                                             |
| **Tables**               | Unformatted raw Pandas dumps (`0.08123456`), missing alignment, no export.                                | Formatted banking ledger tables: right-aligned currency/ratios (`₹` or `$` with comma separators, `0.00%` PDs), Risk Grade pills (`A`–`E`) with subtle tinted borders, and a functional **`Export CSV`** button for Risk Ops queues & 80/20 campaign lists.                                                                              |

### 7.2 4-Tab Application Layout

1. **Tab 1 — Executive Portfolio MIS**
   * *Top KPI Strip (5 flat hairline cells):* Portfolio Exposure (`EAD`), Observed Bad Rate, Calibrated Mean PD, Top-20% Default Capture, Max PSI Status (`Pass / Monitor`).
   * *Left Panel:* Default Rate Heatmap (`Income Tier × DTI Bracket`).
   * *Right Panel:* Thick-File vs. Thin-File (NTC) Risk Comparison + Decile Lift & Calibration Verification Chart.
2. **Tab 2 — Early-Warning & Roll-Rate Queue**
   * *Top Filter Bar:* Rule Selector (Rules 1–4), Minimum PD Threshold, Thin/Thick Segment filter, Population Coverage indicator.
   * *Main Split:* Left = Filterable Account Alert Ledger (`SK_ID_CURR`, Calibrated PD, Risk Grade, Triggered Rule Code, Bureau Overdue, Card Util Spike, Recent Max DPD) + `Export Queue CSV`; Right = `4×4` Delinquency Roll-Rate Migration Matrix.
3. **Tab 3 — Cutoff & Unit-Economics Simulator**
   * *Control Sidebar / Top Strip:* Interactive sliders for `PD Cutoff (0.02–0.35)`, `Interest Yield (%)`, `Cost of Funds (%)`, `LGD (%)`, `Acquisition/Ops Cost`, and `EAD Basis` toggle (`Term Loan` vs `Card CCF`).
   * *Dynamic Outputs:* Net Portfolio Profit Curve (with vertical markers for **Current Cutoff**, **Optimal Profit Peak**, and **Break-Even PD**), plus 4-metric delta table (`Approval Rate`, `Approved Bad Rate`, `Total Expected Loss`, `Net Expected Contribution`).
4. **Tab 4 — Customer Scorecard & Cross-Sell Engine**
   * *Customer Lookup:* Select `SK_ID_CURR` (with quick presets: *Prime Grade A*, *Thin-File Borderline*, *High-Risk EWS Triggered*).
   * *Left Card:* Underwriting Decision Summary (Calibrated PD, Grade `A–E`, Bureau & Card History Flags, Top-3 Adverse-Action Reason Codes with horizontal SHAP contribution bars).
   * *Right Card:* **ETB Cross-Sell Campaign Designer** — live eligibility verdict (`Qualified` / `Ineligible` + exact failing criteria), randomized `80/20` Champion-Challenger cohort assignment preview, conversion sensitivity table (`3%`, `5%`, `8%`), and `Download 80/20 Target List CSV`.

### 7.3 Institutional Dashboard Wireframes (4-Tab Layout)

```text
+-----------------------------------------------------------------------------------+
| CREDITPULSE  |  Retail Credit Underwriting & Portfolio Risk Workbench   [v2.0]   |
+-----------------------------------------------------------------------------------+
| [1. Executive MIS]  [2. EWS & Roll-Rates]  [3. Cutoff & Profit]  [4. Scorecard]   |
+-----------------------------------------------------------------------------------+
| KPI 1: Total EAD  | KPI 2: Observed Bad | KPI 3: Mean PD | KPI 4: Top-20% | PSI   |
| ₹4,218 Cr         | 8.07%               | 8.05%          | 51.4% Capture  | 0.012 |
+----------------------------------+------------------------------------------------+
| Default Rate Heatmap             | Decile Lift & Calibration Verification         |
| (Income Tier x DTI Bracket)      | [Actual Bad Rate bars vs Predicted PD line]    |
+----------------------------------+------------------------------------------------+
```

```text
+--- TAB 2: EWS & ROLL-RATE QUEUE -------------------+--- TAB 3: CUTOFF SIMULATOR ----+
| Filters: [Rule v] [Min PD v] [Segment v] [Export]  | PD Cutoff: [===|-----] 10.5%  |
|----------------------------------------------------| Yield: 18% | CoF: 8% | LGD: 70%|
| SK_ID   | PD    | Grade | Triggers   | Overdue     |--------------------------------|
| 104821  | 24.1% | E     | R1, R3, R4 | ₹42,500     | [Net Profit Curve w/ Peak Line]|
| 119034  | 16.8% | D     | R2         | ₹0          | Approval: 68% | Net Profit: +X |
+----------------------------------------------------+--------------------------------+
| 4x4 DPD Roll-Rate Matrix (Current -> 1-30 -> 31-60 -> 60+ DPD)                      |
+-------------------------------------------------------------------------------------+
```

---

## 8. Repository Structure & Execution Roadmap

```text
CreditPulse/
├── DESIGN.md                        # System architecture & banking spec (this file)
├── README.md                        # Recruiter summary, architecture diagram, live metrics
├── requirements.txt                 # Pinned lightweight runtime + dev dependencies
├── data/
│   ├── raw/                         # Kaggle Home Credit CSVs (git-ignored)
│   ├── processed/                   # DuckDB feature store & intermediate splits (git-ignored)
│   └── artifacts/                   # Compact <15MB Parquet & metadata for Streamlit Cloud
├── sql/
│   ├── 01_ingest_and_audit.sql      # Raw profiling, null/coverage audit, sentinel checks
│   ├── 02_clean_and_agg_bureau.sql  # 1:1 bureau exposure & overdue aggregation
│   ├── 03_clean_and_agg_cards.sql   # Utilization velocity, ATM drawdown, card DPD
│   ├── 04_clean_and_agg_inst.sql    # Grouped partial-EMI fix & 3m/6m/12m DPD
│   └── 05_build_feature_store.sql   # Master join + COUNT(*)=COUNT(DISTINCT SK_ID_CURR) gate
├── src/
│   ├── ingest/download_and_profile.py
│   ├── pipeline/build_warehouse.py
│   ├── features/woe_iv_and_ews.py   # Train-only WoE/IV, roll-rates, 4 EWS rules
│   ├── models/train_and_calibrate.py# LogReg vs LightGBM, Isotonic cal, PSI, SHAP export
│   └── economics/simulator.py       # Expected Loss & Unit-Economics cutoff math
└── app/
    ├── streamlit_app.py             # Institutional 4-tab Risk Workbench
    ├── styles.py                    # Custom CSS (banking typography, tabular-nums, hairline UI)
    └── tabs/
        ├── tab_mis.py
        ├── tab_ews.py
        ├── tab_cutoff.py
        └── tab_scorecard.py
```

### Milestone Execution Plan

* **Milestone 1 (Data & Warehouse):** Set up project structure, download Kaggle dataset via `kagglehub`, profile exact row counts/coverage/nulls via DuckDB, and verify the 1:1 relational SQL feature pipeline.
* **Milestone 2 (Risk Diagnostics & Screening):** Run train-only WoE/IV screening, validate all 4 Early-Warning rules with coverage statistics, and generate the historical DPD Roll-Rate transition matrix.
* **Milestone 3 (Modeling, Calibration & Governance):** Train Challenger (WoE Logistic Regression) vs. Champion (Calibrated LightGBM), verify AUC/KS/Gini/Decile Lift/Calibration `±1%`, compute PSI, and pre-score + extract Top-3 SHAP reason codes into `data/artifacts/`.
* **Milestone 4 (Institutional Banking UI & Deployment):** Build the clean 4-tab Streamlit Risk Workbench matching Section 7's anti-AI banking design spec, verify `< 2s` load time, and finalize `README.md` for Streamlit Cloud + GitHub.

---

## 9. Banking, Credit Risk & ML Glossary (Interview Reference)

| Term                                     | Plain Definition                                                                                                            | Key Factors Driving It                                                       | Why Banks Use It                                                                 |
| ---------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| **PD (Probability of Default)**    | Likelihood (`0%–100%`) that a borrower defaults (90+ DPD) within 12 months.                                              | External bureau score, past DPD, utilization spike, DTI, income stability.   | Core underwriting score for approvals, pricing, and Expected Loss.               |
| **LGD (Loss Given Default)**       | `%` of exposure the bank permanently loses *after* collections & collateral recovery.                                   | Product type (secured vs unsecured), recovery efficiency, collateral value.  | Unsecured cards/personal loans typically carry `60%–85%` LGD.                 |
| **EAD (Exposure at Default)**      | Total rupee/dollar amount at risk at the moment of default.                                                                 | Sanctioned loan principal (term loans) or `Drawn + CCF * Undrawn` (cards). | Scales PD & LGD into actual currency loss.                                       |
| **CCF (Credit Conversion Factor)** | `%` of unused credit limit a distressed customer draws down before defaulting.                                            | Remaining undrawn limit, behavioral stress, velocity.                        | Prevents underestimating card risk on high-limit customers.                      |
| **EL (Expected Loss)**             | $EL = PD \times LGD \times EAD$ — statistically expected credit loss on a loan/book.                                     | Product of PD, LGD, and EAD.                                                 | Sets loan pricing, approval cutoffs, and accounting provisions.                  |
| **DPD & NPA**                      | **Days Past Due** (days an EMI is late); **90+ DPD = NPA** (Non-Performing Asset).                              | Cashflow crunch, over-leveraging, missed auto-debits.                        | Regulatory delinquency buckets (`0`, `1–30`, `31–60`, `60+`, `90+`). |
| **Roll-Rate / Migration**          | `%` of accounts moving from one DPD bucket to a worse bucket (roll-forward) vs. recovering (cure).                        | Collection intensity, borrower liquidity, macro stress.                      | Forecasts next-quarter NPAs before accounts reach 90+ DPD.                       |
| **DTI / FOIR & LTI**               | Monthly debt obligations / monthly income (`DTI`/`FOIR`); loan size / annual income (`LTI`).                          | Existing EMIs, requested annuity, verified net income.                       | Ensures borrower has disposable income to pay EMI.                               |
| **ETB vs. NTB / NTC**              | **Existing-to-Bank** (has prior products) vs. **New-to-Bank** / **New-to-Credit** (**Thin-File**).  | Prior account tenure, bureau tradeline depth.                                | Thin-file customers lack bureau history and need alternate/internal signals.     |
| **Bust-Out / Util Spike**          | Rapidly maxing out credit lines or taking cash advances right before defaulting.                                            | Sudden utilization jump (`>25%`), ATM cash drawdowns (`>30%`).           | Separates intentional fraud or acute distress from normal spending.              |
| **WoE & IV**                       | Log-odds risk encoding per bin (**WoE**) and overall predictive power (**IV**).                                 | Event rate (`Bad%` vs `Good%`) in each bucket.                           | Standard regulatory method for interpretable scorecards and screening features.  |
| **KS & Gini**                      | **KS:** Max gap between Good and Bad cumulative score distributions; **Gini:** `2*AUC - 1`.                   | Model's ability to push defaulters to top risk deciles.                      | Replaces accuracy on imbalanced (`~8%` default) portfolios.                    |
| **Calibration & Brier**            | Aligning predicted PD with actual observed default rate per decile (checked via Brier Score).                               | Base rate preservation + Isotonic/Platt scaling (no SMOTE).                  | Makes Expected Loss currency calculations mathematically valid.                  |
| **PSI & CSI**                      | Measures score distribution shift (**PSI**) or feature shift (**CSI**) over time.                               | Macroeconomic shifts, marketing channel changes, policy loosening.           | Early warning that a deployed model is going stale and needs retraining.         |
| **OOT & Reject Inference**         | **Out-of-Time:** validating on future months; **Reject Inference:** unobserved defaults on declined applicants. | Temporal drift, approval policy selection bias.                              | Two classic model governance checks in Tier-1 bank model audits.                 |
| **Adverse-Action SHAP**            | Per-customer top features pushing predicted PD upward.                                                                      | Individual borrower risk drivers (`EXT_SOURCE`, overdue, DPD, DTI).          | Regulatory explainability for telling declined applicants exact denial reasons.  |
| **80/20 Champion-Challenger**      | Sending offers to 80% eligible customers (Test) while holding out 20% (Control).                                            | Randomization seed, eligibility thresholds, minimum cell sample size.        | Proves true incremental campaign profit instead of guessing uplift.              |

### 9.1 Deep Dive: How Core Banking Mechanics Work Together
1. **Credit Loss Trio ($EL = PD \times LGD \times EAD$):** `PD` tells *how likely* a borrower is to fail, `EAD` tells *how much money* is exposed at that moment (including `CCF * Undrawn` on cards), and `LGD` tells *how much remains unrecovered* after collections. Multiplying them converts an ML probability into exact rupees/dollars of expected credit loss.
2. **Net Contribution & Break-Even PD:** A bank borrows money at **Cost of Funds (`CoF`)**, lends at **Interest Yield**, and spends **Acquisition/Ops Cost** per booked loan. Only borrowers whose `PD < Break-Even PD` generate positive expected margin.
3. **Why Thin-File (NTC) Needs Special Treatment:** External bureau scores (`EXT_SOURCE_*`) and `bureau.csv` dominate underwriting for Thick-File borrowers, but New-to-Credit customers often lack both. Preserving native missingness + `is_thin_file` prevents the model from mistaking "no bureau history" for "zero debt."
4. **Why Calibration Beats SMOTE:** Class imbalance (~8% default) tempts beginners into SMOTE, which fabricates synthetic defaulters and inflates predicted probabilities (e.g., 10% real risk becomes 50%). Calibrated probabilities (`±1%` per decile) keep Expected Loss and cutoff optimization mathematically truthful.

### 9.2 Interview Defense Playbook (Common Recruiter Traps & Exact Answers)

| Interviewer Trap Question | Wrong / Junior Answer | Senior Banking Defense |
|---|---|---|
| *"Your dataset has ~8% defaults. Why didn't you use SMOTE?"* | "I forgot / SMOTE took too long." | SMOTE fabricates synthetic defaulters and inflates predicted PDs (turning 10% risk into ~50%), breaking $EL = PD \times LGD \times EAD$. We use native weighting + **Isotonic Calibration** so predicted PD matches observed default rates within `±1%` per decile. |
| *"Why didn't you fill `NaN` values with `0` or median?"* | "LightGBM handles everything automatically." | In retail credit, missingness is a real segment signal: no credit card (`NULL`) $\neq$ `0%` utilization. We preserve native `NaN`s for LightGBM, add explicit `has_*` / `is_thin_file` flags, and let WoE assign `Missing` its own empirical log-odds bin for Logistic Regression. |
| *"What is your model's accuracy?"* | "92% accuracy!" | Accuracy is misleading on imbalanced credit books (predicting all good yields ~92%). We evaluate **ROC-AUC, KS Statistic, Gini, Top-20% Decile Lift, and Brier Score**. |
| *"How did you prove Cross-Sell profit without campaign data?"* | "We assumed 15% uplift and simulated targets." | Home Credit has no campaign offer/take-up ground truth, so we never fabricate uplift. Tab 4 filters eligible low-PD ETB borrowers, exports an auditable **80/20 Champion-Challenger split**, and reports transparent `3%/5%/8%` conversion sensitivity scenarios. |
| *"How did you avoid join inflation on `installments_payments`?"* | "I grouped by `SK_ID_CURR` directly." | One EMI (`NUM_INSTALMENT_NUMBER`) can have multiple partial payment rows. We aggregate at `(SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_NUMBER)` *first* before counting late/underpaid installments, then roll up to `SK_ID_CURR` with `COUNT(*) = COUNT(DISTINCT SK_ID_CURR)` assertions. |
| *"What limits this model from immediate production rollout?"* | "Nothing, AUC is 0.77!" | Two standard banking governance gaps: **(1) Reject Inference** (defaults are unobserved on declined applicants) and **(2) Out-of-Time (OOT) validation** (Kaggle shifts dates to relative days, so production rollout requires OOT backtesting and monthly PSI drift alerts). |

---

## 10. Zero-Fake-Result, Missing-CSV-Record & Anti-Hallucination Policy

To ensure CreditPulse **never fabricates insights, hallucinates scores, or misleads risk managers**, the system enforces six strict engineering rules:

### 10.1 What Happens When a Customer Has NO Record in a CSV?
In Home Credit, every applicant exists in `application_train.csv`, **but many applicants have zero rows in `bureau.csv`, `credit_card_balance.csv`, or `installments_payments.csv`** (because they never had a prior card, prior Home Credit loan, or external bureau loan).

| Situation | Wrong / Fake Approach | CreditPulse Real-Data Protocol |
|---|---|---|
| Customer missing in `credit_card_balance.csv` | Fill `utilization = 0` and `atm_draw = 0` (pretends customer is a low-usage prime cardholder). | Keep behavioral metrics **`NULL` / `NaN`**, set `has_card_history = 0`. Dashboard MIS shows a separate `"No Card History"` cohort; Card EWS rules only evaluate `has_card_history = 1` and report exact population coverage %. |
| Customer missing in `bureau.csv` | Fill `active_loans = 0` and `bureau_score = median` (hides Thin-File uncertainty). | Set `has_bureau_record = 0`, keep bureau ratios `NULL`, set `is_thin_file` flag. LightGBM branches on native `NaN`; Logistic Regression assigns `Missing` its own empirical WoE bin. |
| Customer missing in `installments_payments.csv` | Count `0` late EMIs as proof of "clean repayment track record". | Set `has_installment_history = 0` and keep `inst_max_dpd_*` as `NULL` so NTB applicants aren't falsely scored as seasoned ETB repayers. |

**Concrete Illustration (Applicant Without Card History):**
Suppose Applicant `X` appears in `application_train.csv` for a new personal loan, **but has 0 rows in `credit_card_balance.csv`**:
* After our `LEFT JOIN`, `has_card_history = 0`, while `cc_util_last_3m_max`, `cc_util_spike_60d`, and `cc_atm_draw_ratio_3m` remain **`NULL` / `NaN`**.
* **MIS Charts:** Applicant `X` is grouped under `"No Card History"`—never mixed into `"0%–30% Low Utilization"`.
* **Early-Warning Rules:** Card rules (`R3`, `R4`) are skipped (`N/A`) rather than falsely marking `X` as `"No Card Risk"`; rule coverage % is reported transparently against eligible cardholders.
* **Milestone 1 Coverage Audit:** During raw DuckDB profiling (`sql/01_ingest_and_audit.sql`), exact match rates (`%` of `application_train` borrowers present in `bureau`, `credit_card_balance`, and `installments_payments`) will be measured and logged rather than guessed.

### 10.2 Strict Separation: Observed Data vs. Policy Assumptions
* **100% Data-Observed (From Real CSVs & Trained Models):** `TARGET` default labels, `AMT_CREDIT` / `AMT_INCOME_TOTAL` / `AMT_ANNUITY`, bureau overdue amounts, card utilization/drawdowns, installment DPD, calibrated `PD`, `KS`/`Gini`/`AUC`/`Brier`, `PSI`, and `SHAP` feature attributions.
* **Explicitly Labeled Bank Policy Assumptions (Interactive Sliders, Never Claimed as CSV Ground Truth):** `Interest Yield (%)`, `Cost of Funds (%)`, `LGD (%)`, `Ops Cost`, `Card CCF (%)`, and Cross-Sell `Conversion Sensitivity (3% / 5% / 8%)`.

### 10.3 Six Anti-Hallucination Guardrails Enforced in Code
1. **Zero Synthetic Training Rows:** No SMOTE, ADASYN, or synthetic borrower generation anywhere in modeling.
2. **Zero Fake Cross-Sell Uplift:** Home Credit contains no campaign response labels; Tab 4 designs an auditable **80/20 Champion-Challenger split** and clearly labels conversion ROI as *scenario sensitivity*, never observed campaign lift.
3. **Zero `1:N` Join Inflation:** Every SQL merge runs `COUNT(*) == COUNT(DISTINCT SK_ID_CURR)` and `SUM(AMT_CREDIT)` invariance assertions against raw `application_train.csv`.
4. **Zero Split Leakage:** Train / Calibration-Val / Holdout-Test split occurs *before* WoE binning, ratio winsorization, scaling, or Isotonic Calibration; all headline metrics are reported strictly on the untouched Holdout Test set.
5. **No Small-Sample Illusion (`N < 30`):** Portfolio MIS heatmaps display cell sample counts `N` alongside Bad Rate and flag/mask low-sample cells (`N < 30`) so random 1-of-2 outliers never look like systemic risk pockets.
6. **Temporal Integrity Gate:** All historical CTEs assert `DAYS_CREDIT < 0`, `MONTHS_BALANCE <= 0`, and `DAYS_INSTALMENT < 0` so future post-application activity never leaks into `T=0` scoring.

