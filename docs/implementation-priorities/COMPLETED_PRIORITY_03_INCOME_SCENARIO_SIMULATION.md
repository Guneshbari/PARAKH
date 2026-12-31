# Completed Priority 3 — Income Scenario Simulation Engine

**Programme:** FlexiCredit Evolution — Eight Priority Implementation Programme  
**Priority:** 3 of 8  
**Completion Date:** 2026-12-31  
**Starting Commit SHA:** `7ada23756080794c9ccc9a12a1a64f7ecdb74c83`  
**Branch:** `inti-dev`  
**Priority 3 Acceptance Verdict:** **`PRIORITY 3 ACCEPTED WITH DOCUMENTED BLOCKERS`** *(all 20 `SIM-BENCH-001`–`020` benchmarks, persistence, reproducibility, performance, Student regression, and frontend lint/typecheck/build checks passed locally; live PostgreSQL 16 persistence/concurrency, `python-multipart` API route tests, and Playwright E2E await remote CI completion).*

---

## 1. Priority 2 CI Baseline Reconciliation

- `52923215443` (`Backend Regression & Integrity CI`): `completed -> success`.
- `52923215454` (`CREDORA Full-Stack CI`): `ml-regression-and-benchmarks`, `frontend-lint-typecheck-build`, `backend-unit-security-api` all `completed -> success`; `postgresql-16-integration` failed (remediated in `IncomeAggregationService.ingest_event` by using `source_id` instead of expired `source.id` after `db.rollback()`).
- **Priority 3 CI Remediation:** Run `52924364015` (`postgresql-16-integration`) failed on `VERIFY-S02-04` stale head assertion `b2c3d4e5f6a7` -> `d4e5f6a7b8c9`; see [COMPLETED_PRIORITY_03_CI_REMEDIATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_03_CI_REMEDIATION.md).

---

## 2. Implementation Summary

- **Domain Engine:** `backend/app/flexicredit/scenario_assumptions.py` (`assumptions/v1.0.0`, `flexicredit-scenario-sim/v1.0.0`) & `backend/app/flexicredit/simulation.py` (`analyze_historical_income`, `run_income_simulation`).
- **Database & Migration:** `backend/app/models/simulation.py` (`IncomeSimulationRun`), migration `d4e5f6a7b8c9_add_income_simulation_runs_table.py` (head `d4e5f6a7b8c9`).
- **Service & API:** `backend/app/repositories/simulation.py`, `backend/app/schemas/simulation.py`, `backend/app/services/simulation.py`, `backend/app/api/v1/simulations.py` (`/api/v1/income/simulations*`), audit events `INCOME_SIMULATION_CREATED` & `INCOME_SIMULATION_ACCESSED`.
- **Frontend:** `frontend/apps/web/components/shared/ScenarioComparisonPanel.tsx`, integrated into `/user/income`, backed by `@parakh/api`.

---

## 3. Benchmark (`SIM-BENCH-001`–`020`) & Test Results

| Suite | Scope | Result | Notes |
| :--- | :--- | :---: | :--- |
| **Priority 3 Suite** | `tests/test_priority03_income_simulation.py` (`SIM-BENCH-001..020` + perf) | `PASS` (`10 passed, 1 skipped`) | Live PG 16 test skipped locally; enabled in CI `postgresql-16-integration`. |
| **Priority 2 + DB + Student Regression** | `test_priority02`, `test_segment02`, `test_segment09`, `test_migrations`, `test_models`, `test_student_workflow`, `test_segment04_student_engine` | `PASS` | Executed after final edit. |
| **Frontend Lint, Typecheck & Build** | `cd frontend && npm run lint && npm run typecheck && npm --workspace=web run build` | `PASS` | `eslint`: 0E/0W; `tsc`: 0 errors; `next build`: 21/21 routes. |
| **Frozen ML Artifact Hashes** | `sha256sum models/artifacts/*` | `VERIFIED` | All 6 SHA256 hashes unchanged. |

---

## 4. File Impact Matrix

| Repository area | Exact file path | Action | Reason | Contract / schema impact | Database impact | Test evidence | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :---: |
| FlexiCredit Core | `backend/app/flexicredit/{scenario_assumptions,simulation}.py` | Created | Deterministic 3-scenario + fixed baseline engine | `flexicredit-scenario-sim/v1.0.0` | None | `test_priority03_income_simulation.py` | `VERIFIED` |
| Backend Models & DB | `backend/app/models/simulation.py`, `alembic/versions/d4e5f6a7b8c9_*.py`, `__init__.py`, `applicant.py` | Created/Modified | Persist immutable `IncomeSimulationRun` | New ORM entity | Table `income_simulation_runs` (head `d4e5f6a7b8c9`) | `test_migrations.py`, `test_models.py` | `VERIFIED` |
| Backend API/Svc | `backend/app/{schemas,repositories,services,api/v1}/simulation*.py`, `router.py`, `deps.py`, `audit_events.py` | Created/Modified | `/api/v1/income/simulations*` endpoints | 4 new endpoints | Reads/writes `income_simulation_runs` | `test_priority03_income_simulation.py` | `IMPLEMENTED` |
| Frontend | `frontend/packages/api/{types,index}.ts`, `ScenarioComparisonPanel.tsx`, `app/user/income/page.tsx` | Created/Modified | Scenario comparison chart & history UI | Typed simulation API | None | `eslint`, `tsc`, `next build` | `VERIFIED` |
| CI & Tests | `.github/workflows/{backend-ci,credora-full-stack-ci}.yml`, `test_segment02_database.py`, `test_segment09_deployment.py` | Modified | Add P3 tests & head `d4e5f6a7b8c9` | None | PG 16 migration check | `test_segment02_database.py` | `VERIFIED` |
| Preserved Core | `student_engine.py` (`v1.2.0`), `models/artifacts/*`, `predictor.py` | Unchanged | Non-negotiable preservation | None | None | Hash & Student tests | `VERIFIED` |

---

## 5. Priority 4 Integration Contract

Priority 4 (Dedicated Affordability Engine) consumes `IncomeSimulationRun.result_payload` (`scenarios.{OPTIMISTIC,EXPECTED,STRESS}.{average_monthly_projected_earned,total_projected_cash_receipts,monthly_periods}`, `fixed_monthly_income_baseline.monthly_amount`, `data_sufficiency`, `confidence_label`, `currency`) without modifying Priority 3 runs.
