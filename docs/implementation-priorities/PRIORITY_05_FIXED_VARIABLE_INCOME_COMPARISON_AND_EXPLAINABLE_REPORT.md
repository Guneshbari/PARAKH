# Priority 5 — Fixed-Income vs Variable-Income Comparison Dashboard & Explainable Assessment Report

**Programme:** FlexiCredit Evolution — Eight Priority Implementation Programme  
**Priority:** 5 of 8  
**Status:** `IN_PROGRESS`  
**Target Branch:** `inti-dev`  
**Starting Commit:** `de60de8793d3b2bf6cac731929f25036e4453c30`  
**Alembic Head:** `e5f6a7b8c9d0` *(no new migration required; Priority 5 composes persisted P2, P3, and P4 records without altering schema)*

---

## 1. Objective & Scope

Deliver a complete, reviewer-ready **Fixed-Income vs Variable-Income Comparison Dashboard** and **Explainable Assessment Report** (both in-app HTML view and deterministic downloadable PDF) grounded strictly in persisted Priority 2 (`IncomeSource`, `IncomeEvent`), Priority 3 (`IncomeSimulationRun`), and Priority 4 (`AffordabilityAssessment`) records, supporting both **Gig Workers** and **Students** while preserving `credora-student-deterministic v1.2.0` and all six frozen ML artifacts.

---

## 2. Architecture & Data Flow

- **Backend Comparison & Report Module (`backend/app/flexicredit/reporting.py` & `report_pdf.py`):**
  - Pure deterministic composer `build_comparison_report_payload(...)` that reads persisted Priority 2 aggregation, Priority 3 simulation (`FIXED_MONTHLY_INCOME_BASELINE` vs `OPTIMISTIC` / `EXPECTED` / `STRESS`), and Priority 4 affordability (`AffordabilityAssessment`), without recalculating or overriding persisted classifications.
  - Pure-Python deterministic PDF 1.4 generator `render_report_pdf(...)` (zero external native dependencies).
- **Backend Service & API (`backend/app/services/flexicredit_report.py`, `backend/app/api/v1/flexicredit_reports.py`):**
  - `GET /api/v1/flexicredit/comparison` (applicant own profile, or `?applicant_profile_id=...` for Reviewer/Admin)
  - `GET /api/v1/flexicredit/demo-profiles` (Reviewer/Admin: lists synthetic Gig Worker & Student profiles for demonstration, or provisions a reproducible synthetic multi-source Gig Worker demo profile on demand)
  - `GET /api/v1/flexicredit/reports/{assessment_id}` (JSON/HTML report payload)
  - `GET /api/v1/flexicredit/reports/{assessment_id}/download` (downloadable `application/pdf` with sanitized `Content-Disposition`)
  - Enforces JWT auth, applicant ownership, Reviewer/Admin RBAC, DPDP consent, and `AuditLog` (`FLEXICREDIT_REPORT_ACCESSED`, `FLEXICREDIT_REPORT_DOWNLOADED`).
- **Frontend:**
  - Applicant & Reviewer reusable components: `FlexiCreditComparisonDashboard.tsx` (5 charts: historical income timeline, source breakdown, 3-scenario vs fixed baseline, residual vs EMI capacity, expense/obligation/liquidity breakdown) + `ExplainableReportModal.tsx`.
  - Integrated into `/user/income` (applicant) and `/admin/flexicredit` (reviewer demonstration workspace with synthetic Gig Worker selector, one-click simulation/affordability execution, comparison dashboard, and downloadable PDF report).

---

## 3. Acceptance Criteria & Test Plan

- [ ] 20+ independent benchmark cases (`REP-BENCH-001`..`020`) in `backend/tests/test_priority05_comparison_and_report.py`.
- [ ] RBAC, applicant isolation, audit logging, no silent recomputation on download, and PDF non-empty validation.
- [ ] Frontend `eslint` (`0E/0W`), `tsc --noEmit`, `next build`, and responsive layouts (`360x800`–`1440x900`).
- [ ] All 6 frozen ML artifact SHA256 hashes and Student `v1.2.0` unchanged.
- [ ] Both remote CI workflows (`Backend Regression & Integrity CI` and `CREDORA Full-Stack CI`) green.
