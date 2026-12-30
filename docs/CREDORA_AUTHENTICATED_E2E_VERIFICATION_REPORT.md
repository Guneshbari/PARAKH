# Segment 11 — Authenticated End-to-End Playwright Verification Report

**Repository:** `Guneshbari/PARAKH` (`origin`: `git@github.com:Guneshbari/PARAKH.git`)  
**Branch:** `inti-dev`  
**Baseline Commit:** `72b5d2e` (`fix(frontend): resolve ESLint errors and warnings`)  
**E2E Suite Commit:** `e651b22` (`test(e2e): add authenticated full-role Playwright verification`)  
**Date:** 2026-12-30  

---

## 1. Remote CI Baseline (`run 52799060593`, commit `72b5d2e` — ALL 6 JOBS GREEN)

- **URL:** https://github.com/Guneshbari/PARAKH/actions/runs/52799060593
- **`Backend Regression & Integrity CI`:** https://github.com/Guneshbari/PARAKH/actions/runs/52799060490 (`completed | success`)

| Job | Status | Conclusion |
| :--- | :---: | :---: |
| `backend-unit-security-api` | `completed` | **`success`** |
| `postgresql-16-integration` | `completed` | **`success`** |
| `ml-regression-and-benchmarks` | `completed` | **`success`** |
| `frontend-lint-typecheck-build` | `completed` | **`success`** |
| `docker-production-smoke` | `completed` | **`success`** |
| `playwright-public-responsive-smoke` | `completed` | **`success`** |

## 2. Segment 11 Authenticated E2E Suite Implemented (`e651b22`)

- **Script:** [authenticated-full-stack.mjs](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/frontend/apps/web/e2e/authenticated-full-stack.mjs)
- **CI Job:** `authenticated-playwright-e2e` in [credora-full-stack-ci.yml](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/.github/workflows/credora-full-stack-ci.yml) (no `continue-on-error`; uploads screenshots, `summary.json`, and `stack.log` on `always()`).
- **Coverage:**
  - `E2E-AUTH-01`: Unauthenticated redirects (`/user/dashboard`, `/user/student`, `/admin/dashboard` → `/login`).
  - `E2E-AUTH-03`: Invalid credentials rejected (`HTTP 401`).
  - `E2E-AUTH-05`: Tampered/invalid JWT rejected (`HTTP 401`).
  - `E2E-STUDENT`: Real UI login → `/user/student` → profile segment `STUDENT` → application create → DPDP consent → deterministic assessment (`risk_probability === null`) → reload persistence.
  - `E2E-GIG-WORKER`: Real UI login → `/user/dashboard` → segment `GIG_WORKER` → insufficient telemetry gate (`risk_level === 'INSUFFICIENT'`, `credit_score === null`) → reload persistence.
  - `E2E-AUTH-06`: Cross-applicant ownership isolation (`HTTP 403` both directions).
  - `E2E-AUTH-04`: Server-side RBAC boundaries (`APPLICANT` blocked from `/audit-logs` & `/analytics/portfolio`; `REVIEWER` blocked from creating `ADMIN`).
  - `E2E-REVIEWER`: Real UI login → `/admin/applications` → 3 independent outcomes (`ADDITIONAL_INFORMATION_REQUIRED`, `ESCALATED` → `MANUAL_REVIEW`, `REVIEWED` → `COMPLETED`) + invalid outcome `422`.
  - `E2E-ADMIN`: Real UI login → `/admin/dashboard`, `/admin/analytics`, `/admin/audit-logs`, `/admin/model-insights` + persisted audit log check.
- **New Live 7-Job CI Run (`e651b22`):** https://github.com/Guneshbari/PARAKH/actions/runs/52800765203 *(in progress at report time — not claimed passed until completed)*.

## 3. Original 19 `VERIFY-*` ID Reconciliation

- **Verified Passed in Local + Live CI (`72b5d2e`):** `VERIFY-S01-01`, `VERIFY-S01-02`, `VERIFY-S01-03`, `VERIFY-S01-04`, `VERIFY-S02-01`, `VERIFY-S02-02`, `VERIFY-S02-03`, `VERIFY-S02-07`, `VERIFY-S03-01`, `VERIFY-S05-01`, `VERIFY-S09-01` (**11/19**).
- **Pending Live `e651b22` Completion / Dedicated Check:** `VERIFY-S01-05`, `VERIFY-S02-04`, `VERIFY-S02-05`, `VERIFY-S02-06`, `VERIFY-S06-01`, `VERIFY-S07-01`, `VERIFY-S08-01` (**7/19**).
- **Externally Blocked (Production Backend Access):** `VERIFY-S09-02` (**1/19**).

## 4. Dispositions & Invariants

- **`ML-05`:** Retained **`OPEN`** (model-governance decision required; measured `n=200` mean PD `0.0061` vs `0.0308`).
- **`OPS-03`:** Retained **`PARTIALLY_REMEDIATED`** (Vercel public frontend verified; live production backend URL/CORS/auth parity unverified).
- **Student policy `credora-student-deterministic v1.2.0` & all 6 frozen ML artifacts:** Untouched (verified pre/post in CI job `ml-regression-and-benchmarks`).
