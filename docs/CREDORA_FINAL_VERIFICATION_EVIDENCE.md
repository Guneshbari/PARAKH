# CREDORA Final Verification Evidence Log

**Branch:** `inti-dev`  
**Baseline Commit:** `1fa2ff7`  
**Date:** 2026-12-30  

## 1. Runtime Versions Verified

- **Python 3.11 venv (`/tmp/credora-py311`):** `Python 3.11.13`, `scikit-learn 1.9.1`, `lightgbm 4.7.0`, `shap 0.51.0`, `pandas 3.1.2`, `pyarrow 27.0.0`, `joblib 1.6.0`, `fastapi 0.170.6`, `SQLAlchemy 2.1.10`, `alembic 1.20.1`, `psycopg 3.3.11`, `python-multipart 0.0.37`, `seaborn 0.13.2`, `pytest 9.2.0`
- **Frontend:** `node v22.23.5`, `npm 10.9.9`, `next 16.3.5 (Turbopack)`, `react 19.2.8`, `typescript ^5`
- **Playwright MCP:** `@playwright/mcp@0.0.88`, Chromium `161.0.8219.4` (`chromium_headless_shell-1260`)

## 2. Exact Commands & Exit Codes Executed

| Command | Exit Code | Result |
| :--- | :---: | :--- |
| `cd frontend && npm ci` | `0` | `added 658 packages, and audited 665 packages in 2m` |
| `cd frontend && npm run typecheck` | `0` | **0 TypeScript errors** (after fixing 5 errors in `admin/applications/[id]/page.tsx` and `packages/api/index.ts`) |
| `cd frontend && npm run lint` | `1` | `127 problems (81 errors, 46 warnings)` — pre-existing `@typescript-eslint/no-explicit-any` & unused vars |
| `cd frontend && npm --workspace=web run build` | `0` | `Compiled successfully in 2.1s`, `20/20` static pages, `3` dynamic routes |
| `/tmp/credora-py311/bin/python -m pytest tests/ml tests/data tests/benchmarks -q --tb=short` | `0` | **`312 passed, 22 warnings in 259.36s`** (0 `InconsistentVersionWarning`, includes `test_predicted_probabilities_bounded` & `test_impact_benchmark.py`) |
| `cd backend && /tmp/credora-py311/bin/python -m pytest tests/test_segment01_security.py tests/test_document_requests.py tests/test_batch_d_shap_and_history.py tests/test_segment09_deployment.py -v --tb=short` | `1` → fixed | `105 passed, 1 failed` (fixture missing `gig_work_type="DELIVERY"`) |
| `cd backend && /tmp/credora-py311/bin/python -m pytest tests/test_segment01_security.py tests/test_segment04_student_engine.py -v --tb=short` | `0` | **`28 passed, 1 warning in 10.57s`** (includes fixed RBAC fixture + new `test_st08_verification_preserves_original_evidence_provenance`) |
| `curl -sI --max-time 15 https://credora-sable-zeta.vercel.app/` | `0` | `HTTP/2 200`, Vercel + HSTS + 4 security headers |

## 3. Existing 19 `VERIFY-*` Items Final Status

- **PASSED / VERIFIED (5):** `VERIFY-S01-01`, `VERIFY-S01-03`, `VERIFY-S01-04`, `VERIFY-S03-01`, `VERIFY-S05-01`
- **PARTIAL / PENDING INFRASTRUCTURE (14):** `VERIFY-S01-02`, `VERIFY-S01-05`, `VERIFY-S02-01`..`07`, `VERIFY-S06-01`, `VERIFY-S07-01`, `VERIFY-S08-01`, `VERIFY-S09-01` (live `TestClient` `/ready` test passed; Docker Compose non-root boot pending), `VERIFY-S09-02` (live Vercel frontend passed; backend URL/CORS/auth parity pending)

## 4. Frozen ML Artifact SHA-256 Verification (Before & After — Identical)

| Artifact | SHA-256 |
| :--- | :--- |
| `models/artifacts/FINAL_MODEL.json` | `e8f593bd1714bd93054fa897f343b900bf5c8c39b49d4c839a061b7cd1fb626f` |
| `models/artifacts/credit_risk_preprocessor.joblib` | `bba8d91afebb8e88fe1e9e30567b60817c77a28afa055befe1cbf77ed4039eb2` |
| `models/artifacts/logistic_regression_baseline.joblib` | `b92447a2f51aa246197433370152ce6ada320116d0b820e899a8049fc9136e69` |
| `models/artifacts/logistic_regression_baseline_metadata.json` | `02f593414f394459bc58ae181a8896f170e7e24bb5a7fc4fa0d180196d77c2ec` |
| `models/artifacts/volatility_aware_risk_model.joblib` | `88e8c4d6f75470a600b51e8f76fa442df7e43bb1766a7e759751a786e71c4060` |
| `models/artifacts/volatility_aware_risk_model_metadata.json` | `eee9cbb72110164a9190321017234863db3b2e4adb37455b090f940384bc9790` |
