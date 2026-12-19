# CreditPulse

Retail credit risk, early-warning, and PD-cutoff decision workbench built on the Kaggle Home Credit Default Risk dataset (`307,511` applications, `19.47M` raw rows across 4 relational tables).

- **Streamlit App:** [creditpulseapp.streamlit.app](https://creditpulseapp.streamlit.app/)
- **Scoring API (FastAPI on Render):** [creditpulse-api-1h8o.onrender.com/health](https://creditpulse-api-1h8o.onrender.com/health)
- **Web Frontend (Next.js on Vercel):** deployed from `web/` (configured via `NEXT_PUBLIC_API_URL`)
- **Design Notes & Math Spec:** [DESIGN.md](DESIGN.md)

## Architecture

```text
Kaggle Home Credit CSVs (~2.5 GB, 19.47M rows)
  -> DuckDB SQL warehouse (sql/01..05, 1:1 SK_ID_CURR grain verified)
  -> features_master.parquet (307,511 x 82)
  -> Stratified 70/15/15 split, train-only WoE/IV, LogReg vs LightGBM, CV Platt calibration, SHAP
  -> data/artifacts/ (4.74 MB pre-scored holdout & governance tables)
       ├── app/streamlit_app.py        (Streamlit Cloud, 5 tabs)
       ├── web/                        (Next.js 15 + TypeScript + Tailwind + Recharts on Vercel)
       └── backend/                    (FastAPI + native LightGBM model.txt + SHAP on Render, no pickle)
```

## Holdout Results (`n = 46,127`)

| Check | Result |
|---|---|
| SQL grain integrity | `307,511 == 307,511` (`0` duplicate `SK_ID_CURR`, `AMT_CREDIT` sum invariant) |
| Champion LightGBM (Platt) | AUC `0.7802`, Gini `0.5604`, KS `0.4335`, Brier `0.06632` |
| Challenger LogReg WoE (Platt) | AUC `0.7596` (raw) / calibrated mean PD `8.009%`, Brier `0.06800` |
| Calibration alignment | Mean PD `8.028%` vs observed `8.073%` |
| Top-20% default capture | `56.34%` (`3.59x` lift in decile 1) |
| Thin-file subset (`n = 3,935`) | AUC `0.7813`, KS `0.4318` |
| EWS rules (test) | `2.21x` overall lift (`17.88%` bad rate); R2 late/underpaid EMIs `2.74x` (`22.49%`) |
| Card DPD roll rates | From 31-60 DPD: `24.43%` cure to current, `52.45%` roll to 60+ DPD |
| Standard cutoff backtest | Peak at `12.0%` PD (`80.23%` approved, `4.44%` bad rate; expected `1,394.2M`, realized `1,418.0M`) |
| Online vs batch parity | `0.0` diff between `champion_bundle.pkl` and exported `backend/model/model.txt` + JSON Platt params |

## Key Engineering Decisions

- **DuckDB SQL over Pandas:** Vectorized CTEs and window functions run directly on disk across `19.47M` rows in ~20s.
- **Partial-EMI grouping:** Aggregated by `(SK_ID_CURR, SK_ID_PREV, NUM_INSTALMENT_NUMBER)` before counting late/short EMIs so split payments are not double-counted.
- **Sentinel and divide-by-zero guards:** `55,374` rows with `DAYS_EMPLOYED = 365243` mapped to `NULL` plus `is_employed_sentinel` (`0.0` tenure stays distinct from the sentinel); `8,418` negative bureau debt rows clamped; `753,823` card snapshots with limit `<= 0` guarded.
- **No SMOTE / class-weighting:** Class-weighted LogReg pushed mean PD to `41.49%` (`Brier = 0.1985`), breaking Expected Loss math. 5-fold CV Platt calibration preserves probability scale.
- **Native NaNs for missing history:** `71.74%` of applicants have no `credit_card_balance` rows (`11.01%` default rate vs `5.63%` for 0-30% util cardholders). History absence is flagged explicitly instead of filled with `0`.
- **No pickle in the serving API:** `backend/export_model.py` exports native LightGBM `model.txt` and JSON Platt parameters + `REASON_LABELS` from `src/models/train_and_calibrate.py` so the container drops `scikit-learn` and avoids `pickle.load`.
- **Rule parity and input hardening:** `backend/main.py` enforces exact SQL `is_thin_file` (`ext_source_missing_count >= 2 AND has_bureau_record == 0`), full `R2` clause (`inst_max_dpd_6m > 30 OR (inst_late_count_6m >= 2 AND inst_underpaid_count_12m >= 1)`), independent `EXT_SOURCE_1/2/3`, strict Pydantic bounds/enums, per-IP rate limiting, security headers, and CSV formula-injection escaping in `web/src/lib/format.ts`.

## Known Limitations

1. **No Out-of-Time split:** Kaggle dates are anonymized relative offsets, so train/cal/test is random stratified. Low PSI (`0.00009`) does not prove temporal stability.
2. **Reject inference:** Outcomes exist only for originated loans, not declined applicants.
3. **1-period profit proxy:** Yield, funding cost, LGD, and CCF are policy assumptions in currency-agnostic units; loan tenor, discounting/NPV, taxes, collections cost, and Basel capital charges are omitted.
4. **Proxy features:** `CODE_GENDER` and `NAME_FAMILY_STATUS` are excluded from training, but `OCCUPATION_TYPE`, `ORGANIZATION_TYPE`, `REGION_RATING_CLIENT`, `NAME_EDUCATION_TYPE`, and `NAME_HOUSING_TYPE` remain and can correlate with protected groups.
5. **Public demo posture:** No authentication/login is implemented. Do not submit real borrower PII.
6. **Online feature coverage:** The custom scenario form collects core inputs rather than all 78 warehouse aggregates; omitted fields remain `NaN`. Set `CORS_ORIGINS` on Render to lock CORS strictly to your exact Vercel origin.

## Repository Layout

```text
app/                Streamlit dashboard (5 tabs)
backend/            FastAPI scoring API, Dockerfile, non-pickle model/, test_api.py
web/                Next.js 15 + TypeScript + Tailwind + Recharts app, tests/core.test.ts
sql/                DuckDB SQL warehouse scripts (01..05)
src/                Ingest, warehouse builder, WoE/IV & EWS, training/calibration, simulator
data/artifacts/     Pre-scored holdout and governance tables (4.74 MB)
tests/              Python pipeline unit tests
.github/workflows/  CI running backend API tests, tsc, web unit tests, and next build
```

## Local Run & Tests

```powershell
# Streamlit dashboard
pip install -r requirements.txt
streamlit run app/streamlit_app.py

# Pipeline unit tests (requires local data/processed/)
python -m unittest discover -s tests -v

# FastAPI backend & tests (uses committed backend/model/)
pip install -r backend/requirements.txt httpx
python -m unittest discover -s backend -p "test_*.py" -v
uvicorn main:app --app-dir backend --reload

# Next.js frontend, typecheck & unit tests
cd web
npm ci
npx tsc --noEmit
npm test
npm run build
```

See `render.yaml` for Render Docker deployment and `web/vercel.json` / `vercel.json` for Vercel settings.
