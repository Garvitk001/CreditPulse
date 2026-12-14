# CreditPulse — Retail Credit Risk, Early-Warning & Decision Engine

**[Open Live Interactive App → creditpulseapp.streamlit.app](https://creditpulseapp.streamlit.app/)** · **[Full System Design & Math Spec](DESIGN.md)**

**An end-to-end banking & FinTech analytics platform showing how lenders combine relational SQL warehousing, behavioral risk monitoring, calibrated machine learning, and financial profit math to make real loan approval decisions.**

> **Why CreditPulse Stands Out:** Most student portfolios load a single Kaggle CSV, apply `SMOTE`, and report `95% accuracy`. Real banking teams cannot use raw accuracy or distorted probabilities—they need **leak-free multi-table SQL**, **calibrated default probabilities ($PD$)**, **Early-Warning signals**, **Expected Loss ($EL = PD \times LGD \times EAD$) cutoff math**, and **regulatory explainability (SHAP)**.

### 30-Second Recruiter Tour ([Launch Live App](https://creditpulseapp.streamlit.app/))
1. **Tab 1 (`Portfolio Overview`):** Check how calibrated predictions (`8.03%`) match actual defaults (`8.07%`), catching **`56.3%`** of all defaults in the riskiest 20% of loans.
2. **Tab 3 (`Profit & Cutoff`):** Switch the *Policy Scenario Preset* to **Recession Stress** or **Loss-Making Rate** to see the optimal cutoff shift dynamically (and verify against the dotted green **Actual Backtest Profit** curve).
3. **Tab 5 (`How It Works & Audit`):** See the plain-English 5-step loan check flow and how CreditPulse prevents SMOTE inflation, `fillna(0)` bias, and duplicate SQL counting.

---

## Quick Role Fit (For Recruiters & Hiring Managers)

| Target Role | What CreditPulse Demonstrates |
|---|---|
| **Data Analyst / Banking MIS** | DuckDB SQL across `19.47M` raw rows (`4` relational tables, CTEs, window functions), `0`-duplicate grain gates, segment heatmaps with `N < 30` small-sample suppression, and CSV-exportable ops queues. |
| **Credit / Risk / Fraud Analyst** | `4` deterministic Early-Warning Rules (`2.21×` holdout risk lift), `4×4` DPD Roll-Rate migration matrix (`3.74M` monthly card transitions), Thin-File vs. Thick-File segmentation, and `80/20` Champion-Challenger campaign design. |
| **Data Scientist (FinTech / Risk)** | Leak-free `70/15/15` pipeline, train-only WoE/IV screening, collinearity-pruned Logistic Regression vs. Regularized LightGBM, CV-selected **Platt Calibration** (no SMOTE), **KS / Gini / Decile Lift / Brier / PSI**, Fair-Lending exclusions, and SHAP Adverse-Action codes. |

---

## 1. The Real Banking Problem

Retail lenders (Personal Loans & Credit Cards) lose money in four concrete operational gaps:

1. **Fragmented Relational Data & Silent SQL Bugs:** Applicant data sits across separate tables (`application`, external `bureau`, monthly `credit_card_balance`, and `installments_payments`). Joining `1:N` tables without proper pre-aggregation duplicates rows, double-counts partial EMI payments, and corrupts exposure totals.
2. **Detecting Distress Too Late (90+ DPD NPA Cliff):** Once a borrower reaches 90+ Days Past Due (NPA), recovery drops sharply. Collections and risk teams need behavioral distress signals (utilization surges, ATM cash drawdowns, external overdue debt, late/short EMIs) *before* accounts roll forward.
3. **ML Risk Scores Without Financial Economics:** Predicting `PD = 18%` does not answer *"Approve or Reject?"* Approval depends on **Net Expected Profit**—weighing Interest Margin (`Yield - Cost of Funds`) against **Expected Loss ($EL = PD \times LGD \times EAD$)** and processing costs.
4. **Thin-File Exclusion & Fake Cross-Sell Uplift:** Filling missing bureau/card fields with `0` falsely treats New-to-Credit (NTC) applicants like `0%`-utilization prime borrowers, while untargeted cross-sell offers inflate default rates.

---

## 2. The Solution: 4-Layer CreditPulse Architecture

```text
Kaggle Home Credit Default Risk (Raw CSVs ~2.5 GB | 19.47M total rows)
  ├── application_train.csv     (307,511 loan applications | 8.07% default rate)
  ├── bureau.csv                (1,716,428 external bureau loans | 85.69% coverage)
  ├── credit_card_balance.csv   (3,840,312 monthly card snapshots | 28.26% coverage)
  └── installments_payments.csv (13,605,401 scheduled vs paid EMIs | 94.84% coverage)
           │
           ▼  Layer 1: DuckDB SQL Feature Warehouse (sql/01..05 | 1:1 SK_ID_CURR verified)
data/processed/features_master.parquet (307,511 x 82 | 25.22 MB)
           │
           ▼  Layer 2 & 3: Diagnostics, Challenger vs Champion Training, Platt Cal & SHAP
data/artifacts/ (Pre-scored Holdout Cohort & Governance Tables | 4.74 MB total)
           │
           ▼  Layer 4: 5-Tab Institutional Workbench (app/streamlit_app.py | <2s load)
  [1. Portfolio Overview]  [2. Early Warnings]  [3. Profit & Cutoff]  [4. Customer Check]  [5. How It Works & Audit]
```

### What Each Dashboard Tab Does (Plain-English Walkthrough)
1. **Portfolio Overview:** Shows overall portfolio health, Income × Debt-to-Income (DTI) default heatmap, Decile Calibration alignment (`D1` riskiest to `D10` safest), Card Usage vs. Thin-File risk separation, Champion vs. Challenger benchmarks, Fair-Lending checks, and PSI drift monitoring.
2. **Early Warnings:** Evaluates 4 deterministic distress rules with exact coverage transparency, provides a filterable Risk Ops investigation queue with CSV export, and visualizes the `4×4` monthly DPD Roll-Rate migration matrix.
3. **Profit & Cutoff:** Lets policy managers test macro scenarios (*Standard Policy*, *Recession Stress*, *Growth Mode*, *Loss-Making Spread*) or tune `Max PD Cutoff`, `Yield %`, `Funding Cost %`, `LGD %`, `Ops Cost`, and `Revolving CCF %` to pinpoint the **profit-maximizing cutoff**—verified against an **Actual Observed (`TARGET`) Backtest Profit curve**.
4. **Customer Check:** Supports inspecting Prime, Thin-File, or Flagged holdout cohorts, searching any `SK_ID_CURR`, or running the **Test Custom Scenario** stress-tester—showing calibrated PD, Grade (`A`–`E`), Top-3 human-readable SHAP risk drivers, and an **80/20 Cross-Sell Campaign Designer** with CSV export.
5. **How It Works & Audit:** Explains in plain English what happens when a borrower requests a loan, the 6 checks evaluated on every application, how CreditPulse prevents fake numbers/hallucinations, and the live raw dataset audit counts.

---

## 3. Success Criteria & Verified Results (Untouched Holdout Test, `N = 46,127`)

| Banking Metric / Gate | Target Criteria | Verified Result | What It Proves |
|---|---|---|---|
| **SQL Grain Integrity** | `0` duplicate `SK_ID_CURR` rows | **`307,511 == 307,511`** (`AMT_CREDIT` sum invariant) | Zero `1:N` join fan-out bugs |
| **Champion ROC-AUC / Gini** | `AUC 0.75–0.78`, `Gini > 0.50` | **`AUC: 0.7802`** \| **`Gini: 0.5604`** | Strong discrimination on real noisy credit data |
| **KS Statistic** | `> 0.35` separation | **`0.4335`** (vs. `0.3935` LogReg baseline) | Clean separation between good and bad distributions |
| **Risk Capture (Top-20% Lift)** | `45%–55%+` defaults captured | **`56.34%`** captured (**`3.59×`** lift in Decile 1) | Actionable risk ranking for underwriting cutoffs |
| **Probability Calibration** | Predicted PD aligned to observed bad rate | Mean PD **`8.028%`** vs Observed **`8.073%`** (`Brier: 0.06632`; `9/10` deciles within `±0.90%`, D2 `-1.52%`) | Expected Loss currency math is mathematically valid |
| **Thin-File (NTC) Stability** | Strong ranking without bureau depth | **`AUC: 0.7813`** \| **`KS: 0.4318`** (`n = 3,935`) | Internal SQL + native `NaN` handling works for NTC |
| **Early-Warning Rules Lift** | High-risk concentration vs baseline | **`2.21×`** overall test lift (`17.88%` bad rate; **`2.74×`** on Late EMI Rule R2) | Flags distress weeks before 90+ DPD NPA |
| **DPD Roll-Rate Insight** | Cure vs roll-forward tracking | Cure drops `58.86%` (`1–30d`) → **`24.43%`** (`31–60d`); **`52.45%`** roll to `60+ DPD` | Quantifies why collections must act before 30 DPD |
| **Profit Cutoff Backtest** | Non-trivial peak confirmed on real defaults | Both Model-Expected (`1,394.2M`) & Realized `TARGET` (`1,418.0M`) peak at **`12.0%` PD** | Cuts approved Bad Rate from `8.07%` to **`4.44%`** at `80.23%` approval |
| **Online vs. Batch Parity** | Exact score consistency | **`0.0000000`** max PD diff (`predict_applicant.py`) | Production-ready single-borrower inference |

---

## 4. Key Implementation & Model Decisions (The "Why")

### Decision 1: Why DuckDB SQL Warehouse Instead of Pandas?
Raw CSVs total ~2.5 GB (`19.47M` rows). DuckDB runs vectorized SQL CTEs and window functions directly on disk in ~20 seconds, eliminating RAM crashes while keeping `.sql` logic portable to PostgreSQL or Snowflake.

### Decision 2: Data Traps Caught & Fixed in SQL (`sql/01..05`)
* **Partial-EMI Grouping (`installments_payments`):** Single installments split across multiple partial payments are pre-aggregated at `(SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_NUMBER)` *before* counting late/underpaid EMIs—preventing 1 late EMI from counting as 2–3.
* **Sentinel & Zero-Limit Guards:** Converted `55,374` `DAYS_EMPLOYED = 365243` (~1,000 years employed) rows to `NULL` + `is_employed_sentinel`, clamped `8,418` negative bureau debt rows, filtered `25` non-negative `DAYS_CREDIT` rows, and guarded `753,823` card snapshots with `AMT_CREDIT_LIMIT_ACTUAL <= 0` against `Inf` utilization.
* **Active vs. Lifetime Bureau Leverage (`bureau_active_debt_ratio`):** Dividing current debt by lifetime closed + active credit limits hid high active leverage; filtering strictly to `CREDIT_ACTIVE = 'Active'` expanded Rule 1 detection from `4,078` to `6,603` accounts at an `18.14%` bad rate (`2.35×` lift).

### Decision 3: Why Platt Calibration Instead of SMOTE?
In credit risk, `SMOTE` synthesizes fake defaulters and inflates predicted probabilities. On our own data, class-weighted Logistic Regression (`class_weight='balanced'`) achieved `AUC = 0.7596` **but inflated average PD to `41.49%` (`Brier = 0.1985`)**, which destroys Expected Loss math. Instead, we ran **5-fold CV on the calibration fold (`cal_val`)** selecting **Platt (Logit) Calibration** over Isotonic (avoiding step-plateaus and `0%/100%` clipping), restoring Challenger mean PD to `8.009%` (`Brier = 0.06800`) and Champion LightGBM to `8.028%` (`Brier = 0.06632`).

### Decision 4: Why Native `NaN` + Missingness Flags Instead of `fillna(0)`?
In `application_train`, **`71.74%` of applicants have zero rows in `credit_card_balance.csv`**. Filling missing utilization with `0` treats them as low-usage prime cardholders. In reality, `"No Card History (Thin-File)"` defaults at **`11.01%`**, nearly double `"0–30% Low Util (Thick-File)"` (**`5.63%`**). We preserve native `NaN`s + explicit flags (`has_card_history`, `has_bureau_record`, `has_installment_history`, `is_thin_file`) for LightGBM, and let **WoE binning** assign `Missing` its own empirical log-odds bin for Logistic Regression.

### Decision 5: Fair-Lending, Collinearity Pruning & Anti-Hallucination Controls
* **Protected Attributes Excluded:** `CODE_GENDER` and `NAME_FAMILY_STATUS` are excluded from PD model training and SHAP reasons (retained solely for MIS fairness parity checks).
* **Collinearity Pruning:** Greedy `|r| > 0.85` filtering on train WoE features pruned `4` redundant features (`ext_source_min`, `cc_latest_util`, `cc_util_last_2m_avg`, `cc_util_prior_4m_avg`) before fitting Logistic Regression (`42` clean features kept).
* **Contract-Aware EAD:** Uses `AMT_CREDIT` for `Cash loans` (`90.5%`) and `CCF × AMT_CREDIT` for `Revolving loans` (`9.5%`), avoiding `0` EAD on non-cardholders.
* **Zero Fake Uplift:** Home Credit lacks campaign response labels; Tab 4 generates a deterministic `SK_ID_CURR`-hashed **80/20 Champion-Challenger split** and clearly labels `3% / 5% / 8%` conversion ROI as scenario sensitivities.

---

## 5. Testing, Verification & Production Governance

* **Leakage Prevention:** Stratified `70 / 15 / 15` split (`SK_ID_CURR`-sorted) executed *before* WoE binning, scaling, or Platt calibration; all headline metrics reported strictly on the untouched `46,127` Holdout Test split.
* **Automated Unit & Integrity Tests ([tests/test_creditpulse.py](tests/test_creditpulse.py)):**
  * `python -m unittest discover -s tests -v` (`7/7` passing): Contract-aware EAD, Expected & Realized Profit math, negative-spread `0.0%` Reject-All cutoff, `NaN` isolation on EWS rules, deterministic 80/20 hash stability, Fair-Lending exclusion, `100%` human-readable SHAP label coverage, and live-vs-batch scoring parity.
* **UI Runtime Verification:** Verified via Streamlit `AppTest` across all 5 tabs, stress presets, and custom scenario mode (`4.74 MB` artifact footprint, lightweight 5-package `requirements.txt` deployed live at [creditpulseapp.streamlit.app](https://creditpulseapp.streamlit.app/)).
* **Honest Limitations (Production Roadmap):**
  1. *Out-of-Time (OOT) Validation:* Kaggle dates are anonymized as relative days, so `PSI = 0.00009` reflects random stratified parity; production rollout requires chronological OOT backtesting and monthly PSI drift alerts (`> 0.10` / `> 0.25`).
  2. *Reject Inference:* `TARGET` exists only for originated loans, not declined applicants (standard underwriting selection bias).
  3. *Policy Sliders vs. Ground Truth:* `LGD`, `Yield`, `Cost of Funds`, and `CCF` are interactive policy assumptions separated from CSV-observed inputs.

---

## 6. Repository Structure & Quick Start

```text
CreditPulse/
├── app/
│   ├── streamlit_app.py              # 5-Tab Institutional Workbench
│   ├── data_loader.py                # mtime-aware cached Parquet/JSON loader
│   ├── styles.py                     # Institutional IBM Plex CSS & Plotly helpers
│   └── tabs/                         # tab_mis, tab_ews, tab_cutoff, tab_scorecard, tab_audit
├── sql/                              # DuckDB SQL scripts (01_ingest_and_audit .. 05_build_feature_store)
├── src/
│   ├── ingest/download_and_profile.py
│   ├── pipeline/build_warehouse.py
│   ├── features/woe_iv_and_ews.py    # Splits, train-only WoE/IV, EWS rules, 4x4 Roll-Rates
│   ├── models/train_and_calibrate.py # LogReg vs LightGBM, CV Platt cal, PSI, Fairness, SHAP
│   ├── models/predict_applicant.py   # Single-borrower online scoring helper
│   └── economics/simulator.py        # Contract-aware EAD & Expected/Realized Profit engine
├── data/artifacts/                   # Lightweight pre-scored artifacts (4.74 MB)
├── tests/test_creditpulse.py         # Automated unit & integrity test suite
├── DESIGN.md                         # Full math formulas, SQL catalog & interview glossary
├── requirements.txt                  # Lightweight runtime for Streamlit Cloud (5 packages)
└── requirements-pipeline.txt         # Full offline SQL/ML/SHAP training stack
```

### Run Dashboard Locally (Uses Pre-Scored Artifacts)
```powershell
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

### Reproduce Full SQL Warehouse, Training & Tests
```powershell
pip install -r requirements-pipeline.txt
python src/ingest/download_and_profile.py
python src/pipeline/build_warehouse.py
python src/features/woe_iv_and_ews.py
python src/models/train_and_calibrate.py
python -m unittest discover -s tests -v
```

### Live Deployment (Streamlit Community Cloud)
Live at **[https://creditpulseapp.streamlit.app/](https://creditpulseapp.streamlit.app/)** — configured with `app/streamlit_app.py`, installing the 5 lightweight runtime packages from `requirements.txt` and serving the `4.74 MB` pre-scored artifacts in `data/artifacts/`.

See [DESIGN.md](DESIGN.md) for the complete mathematical reference, feature-by-feature catalog, and banking interview defense playbook.
