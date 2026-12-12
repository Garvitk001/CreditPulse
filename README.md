# CreditPulse — Retail Credit Risk, Early-Warning & Decision Engine

**How retail banks and FinTech lenders decide *who* gets a loan, *how early* they spot distress before default, and *what cutoff* maximizes real portfolio profit.**

---

## Plain-English Overview (For Non-Technical Readers, Recruiters & Business Leaders)

### The Business Problem
Every day, retail banks and digital lenders review thousands of loan applications. Most student or generic ML demos fail in real banking for three simple reasons:
1. **Fragmented Customer History:** A borrower's story is spread across separate systems—their loan application, external credit bureau records, credit card statements, and past EMI payment logs. Joining them carelessly double-counts payments and creates false alarms.
2. **Spotting Trouble Too Late:** Waiting until a customer is 90+ days overdue (NPA) means most of the money is already lost. Risk teams need early warning signs (sudden credit card limit spikes, ATM cash withdrawals, or repeated partial EMI payments) weeks earlier.
3. **A Risk Score Alone Does Not Make a Loan Decision:** Knowing a borrower has an "18% chance of default" does not tell a manager whether to approve or reject the loan. Approval depends on **Expected Profit vs. Expected Loss**: comparing interest income against funding cost, operations cost, and likely loss if the borrower defaults.

### What CreditPulse Delivers (4-Tab Banking Workbench)
CreditPulse turns raw multi-table lending records into four practical views built for Risk, Credit, Fraud, and Portfolio teams:

| Dashboard Tab | Who Uses It | What Question It Answers |
|---|---|---|
| **1. Executive Portfolio MIS** | Portfolio Head / MIS Team | *"What is our overall default rate, where is risk concentrated across income & debt tiers, and how well is our risk model calibrated?"* |
| **2. Early-Warning & Roll-Rates** | Fraud & Collections Ops | *"Which accounts are flashing distress signals right now (utilization spikes, ATM cash drawdowns, overdue external debt, late EMIs), and how fast do late accounts roll into severe delinquency?"* |
| **3. Cutoff & Profit Simulator** | Credit Policy & Finance | *"If we change our PD approval cutoff, interest yield, or loss assumptions, where does net portfolio profit peak—and do real historical defaults confirm that peak?"* |
| **4. Scorecard & 80/20 Cross-Sell** | Underwriters & Growth | *"Why was this specific applicant graded A–E (top 3 human-readable reasons), and which safe existing customers qualify for a randomized 80/20 personal loan cross-sell test?"* |

### Headline Business Impact (Verified on Untouched Holdout Test Cohort, `N = 46,127`)
* **Risk Concentration:** Top 20% highest-risk applicants capture **`56.34%`** of all defaults (`3.59×` risk lift in the top decile).
* **Loss Reduction at Optimal Cutoff (`12.0%` PD):** Cuts the approved default rate nearly in half—from **`8.07%`** portfolio-wide down to **`4.44%`** while still approving **`80.23%`** of applicants.
* **Early-Warning Detection:** Deterministic distress rules flag `4.47%` of holdout accounts carrying a **`17.88%`** default rate (**`2.21×`** higher risk than baseline).
* **Collection Urgency Insight:** Historical monthly card transitions (`credit_card_balance.csv`) show that once an account reaches `31–60 DPD`, its cure rate drops from `58.86%` to **`24.43%`**, and **`52.45%`** roll straight into `60+ DPD`.

---

## Technical Architecture & Engineering Deep Dive (For Data Analysts, Risk Engineers & Data Scientists)

### End-to-End Pipeline

```text
Kaggle Home Credit Default Risk (Raw CSVs ~2.5 GB | 19.47M total rows)
  ├── application_train.csv     (307,511 applicants | 8.07% observed default rate)
  ├── bureau.csv                (1,716,428 external tradelines | 85.69% applicant coverage)
  ├── credit_card_balance.csv   (3,840,312 card snapshots | 28.26% applicant coverage)
  └── installments_payments.csv (13,605,401 EMI logs | 94.84% applicant coverage)
           │
           ▼  DuckDB Relational SQL Warehouse (sql/01..05 | 1:1 SK_ID_CURR verified grain)
data/processed/features_master.parquet (307,511 x 82 | 25.22 MB)
           │
           ▼  Leak-Free 70/15/15 Split -> Train-Only WoE/IV -> LogReg vs LightGBM + Platt Calibration
data/artifacts/ (Compact Parquet & JSON, 4.74 MB total for <2s Streamlit Cloud load)
           │
           ▼  Institutional 4-Tab Streamlit Workbench (app/streamlit_app.py)
```

### Verified Model & Governance Benchmarks (Holdout Test Split, `N = 46,127`)

| Layer / Metric | Target Benchmark | Verified Result |
|---|---|---|
| **SQL Warehouse Grain** | `0` duplicate `SK_ID_CURR` rows | `307,511 == 307,511` (`0` duplicates, exact `AMT_CREDIT` sum invariance) |
| **Challenger (WoE LogReg — Platt Cal)** | Interpretable regulatory baseline | `ROC-AUC: 0.7596` \| `KS: 0.3935` \| `Gini: 0.5192` \| `Brier: 0.06800` |
| **Champion (LightGBM — Platt Cal)** | `AUC 0.75–0.78`, `KS > 0.35`, `Gini > 0.50` | **`ROC-AUC: 0.7802`** \| **`KS: 0.4335`** \| **`Gini: 0.5604`** \| **`Brier: 0.06632`** |
| **Top-2 Decile Default Capture** | `45%–55%+` in top 20% risk | **`56.34%`** captured (`Decile 1 Lift: 3.59x`) |
| **Probability Calibration** | Predicted PD aligned to actual bad rate | Mean Pred PD **`8.028%`** vs Observed **`8.073%`** (`9/10` deciles within `±0.90%`; Decile 2 `-1.52%`) |
| **Online vs. Batch Scoring Parity** | Exact match (`predict_applicant.py`) | **`0.0000000`** max PD discrepancy across tested applicants |
| **Thin-File (NTC) Performance** | Preserved native `NaN` + explicit flags | `ROC-AUC: 0.7813` \| `KS: 0.4318` (`n = 3,935`) |
| **Unit-Economics Peak Alignment** | Expected vs. Realized `TARGET` backtest | Both Model-Expected (`1,394.2M MU`) & Realized Backtest (`1,418.0M MU`) peak at **`12.0%` PD** |

### Real Banking Traps Caught & Solved
1. **Partial-EMI Double Counting (`sql/04_clean_and_agg_inst.sql`):** Single installments split across multiple payment rows are pre-aggregated at `(SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_NUMBER)` before counting late or underpaid EMIs.
2. **Sentinel, Zero-Limit & Active-Debt Guards (`sql/01..03`):**
   * Replaced `55,374` `DAYS_EMPLOYED = 365243` sentinel rows with `NULL` + `is_employed_sentinel`.
   * Guarded `753,823` card snapshots with `AMT_CREDIT_LIMIT_ACTUAL <= 0` against `Inf` utilization.
   * Added `bureau_active_debt_ratio` strictly on `CREDIT_ACTIVE = 'Active'` so closed historical loans do not mask active over-leveraging.
3. **Zero-SMOTE Calibration & Honest Missingness (`src/models/train_and_calibrate.py`):**
   * Banned SMOTE (which fabricates synthetic defaults and breaks $EL = PD \times LGD \times EAD$). Preserved native `NaN`s + `has_card_history`, `has_bureau_record`, `has_installment_history`, and `is_thin_file` for LightGBM; assigned `Missing` its own empirical WoE bin for Logistic Regression.
   * `71.74%` of applicants have no prior card history—never mislabeled as `0%` utilization.
4. **Fair-Lending & Anti-Hallucination Controls:**
   * Excluded protected attributes (`CODE_GENDER`, `NAME_FAMILY_STATUS`) from PD modeling and SHAP adverse-action codes while monitoring parity in MIS.
   * Separated data-observed metrics from interactive policy assumptions (`Yield`, `CoF`, `LGD`, `Ops Cost`, `CCF`) and labeled Cross-Sell conversion tables (`3%/5%/8%`) strictly as scenario sensitivities (no fabricated campaign uplift).
   * Suppressed/flagged low-sample heatmap cells (`N < 30`) and enforced `100%` human-readable SHAP mapping via automated assertions.

---

## Repository Structure

```text
CreditPulse/
├── app/
│   ├── streamlit_app.py              # Institutional 4-tab Risk Workbench
│   ├── data_loader.py                # mtime-aware cached Parquet/JSON loader
│   ├── styles.py                     # Flat hairline institutional CSS & Plotly layout
│   └── tabs/                         # tab_mis.py, tab_ews.py, tab_cutoff.py, tab_scorecard.py
├── sql/                              # Portable DuckDB SQL warehouse (01..05)
├── src/
│   ├── ingest/download_and_profile.py
│   ├── pipeline/build_warehouse.py
│   ├── features/woe_iv_and_ews.py    # 70/15/15 split, train-only WoE/IV, EWS, Roll-Rates
│   ├── models/train_and_calibrate.py # LogReg vs LightGBM, Platt calibration, PSI, SHAP
│   ├── models/predict_applicant.py   # Single-applicant online scoring helper
│   └── economics/simulator.py        # Contract-aware EAD & Expected/Realized Profit math
├── data/artifacts/                   # Lightweight pre-scored artifacts (4.74 MB)
├── tests/test_creditpulse.py         # Unit, EWS isolation, and artifact integrity tests
├── DESIGN.md                         # Full architecture, formulas, and interview glossary
├── requirements.txt                  # Lightweight runtime for Streamlit Cloud
└── requirements-pipeline.txt         # Full SQL/ML/SHAP training stack
```

---

## Quick Start

### Run the Live Dashboard (Using Pre-Scored Artifacts)
```powershell
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

### Reproduce the Full SQL + ML Pipeline From Scratch
```powershell
# 1. Install full pipeline dependencies
pip install -r requirements-pipeline.txt

# 2. Download / stage the 4 Home Credit CSVs into data/raw/
python src/ingest/download_and_profile.py

# 3. Build DuckDB SQL feature warehouse (19.47M raw rows -> features_master.parquet)
python src/pipeline/build_warehouse.py

# 4. Run splits, train-only WoE/IV screening, EWS rules & 4x4 DPD Roll-Rates
python src/features/woe_iv_and_ews.py

# 5. Train & calibrate models, run PSI/fairness audits & export SHAP artifacts
python src/models/train_and_calibrate.py

# 6. Run automated unit & integrity tests
python -m unittest discover -s tests -v
```

### Streamlit Community Cloud Deployment
Point Streamlit Cloud to `app/streamlit_app.py`. It automatically reads `requirements.txt` (5 lightweight runtime packages) and `data/artifacts/` (`4.74 MB`).

See [DESIGN.md](DESIGN.md) for complete mathematical formulas, feature-to-problem mappings, and interview defense playbook.
