# Priority 1 — Complete Repository Audit, Existing Capability Mapping, Integration Architecture and Implementation Foundation

**Programme:** FlexiCredit Evolution — Eight Priority Implementation Programme  
**Priority:** 1 of 8  
**Status:** `COMPLETED` *(with documented local environment blockers)*  
**Target Branch:** `inti-dev`  
**Completion Report:** [COMPLETED_PRIORITY_01_SYSTEM_AUDIT_AND_FOUNDATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_01_SYSTEM_AUDIT_AND_FOUNDATION.md)

---

## 1. Objective

Perform a comprehensive, evidence-backed audit of the merged CREDORA repository (`Guneshbari/PARAKH`, branch `inti-dev`) and establish the implementation foundation for Priorities 2–8 without implementing speculative business features, database migrations, API changes, or model modifications.

---

## 2. Audit Scope

1. **Frontend (`frontend/`):** Next.js 16 + React 19 + TypeScript web app (`apps/web`), Expo skeleton (`apps/mobile`), and shared workspace packages (`@parakh/api`, `@parakh/types`, `@parakh/validation`, `@parakh/design-tokens`).
2. **Backend (`backend/app/`):** FastAPI routers, Pydantic v2 schemas, services, repositories, SQLAlchemy 2.0 models, auth/RBAC, DPDP consent enforcement, Student deterministic engine, and Gig Worker ML adapter/pipeline.
3. **Database (`backend/alembic/` & `backend/app/models/`):** Schema tables, foreign keys, constraints, indexes, deletion behavior, and Alembic migration lineage (head `b2c3d4e5f6a7`).
4. **ML & Data (`src/ml/`, `src/data/`, `models/artifacts/`, `benchmarks/`):** Frozen LightGBM model, `CreditRiskPreprocessor`, `FeatureEngineer`, `TreeShapExplainer`, synthetic data generators, and benchmark suite.
5. **Workflows & Infrastructure (`.github/workflows/`, `docker-compose.yml`, `render.yaml`):** GitHub Actions CI, Dockerfiles, Render Blueprint, Vercel config, and test scripts.
6. **Documentation (`README.md`, `docs/`):** Architecture docs, inference contracts, `CREDORA_END_TO_END_GAP_ANALYSIS.md`, `CREDORA_REMEDIATION_MASTER_TRACKER.md`, and Segment 14C reports.

---

## 3. Required Investigation Tasks (`AUD-001` – `AUD-018`)

| Task ID | Investigation Requirement | Verification Target |
| :--- | :--- | :--- |
| `AUD-001` | Complete repository file inventory grouped by area | Section 3 of Completed Report |
| `AUD-002` | Trace Student and Gig Worker assessment workflows end-to-end | Section 4 of Completed Report |
| `AUD-003` | Capability matrix for all FlexiCredit requirements with exact file/test citations | Section 5 of Completed Report |
| `AUD-004` | Map all income, payout, expense, obligation, liquidity, evidence, and provenance models | Section 6 of Completed Report |
| `AUD-005` | Inventory volatility metrics, formulas, windows, units, and null handling | Section 8 of Completed Report |
| `AUD-006` | Inventory reusable frontend components and API contracts | Sections 7 & 9 of Completed Report |
| `AUD-007` | Map existing DB tables and identify future schema needs (no migrations created) | Section 6 & 13 of Completed Report |
| `AUD-008` | Define target architecture separating risk engines from FlexiCredit simulation | Section 12 of Completed Report |
| `AUD-009` | Define preliminary proposed data contracts for Priorities 2–8 | Section 13 of Completed Report |
| `AUD-010` | File-by-file impact matrix for Priorities 2–8 | Section 11 of Completed Report |
| `AUD-011` | Cross-priority dependencies and implementation order (confirming P2 independence from ML) | Section 14 of Completed Report |
| `AUD-012` | Run locally feasible baseline backend, ML, and data test suites | Section 10 of Completed Report |
| `AUD-013` | Verify Alembic migration lineage and PostgreSQL 16 test coverage/blockers | Section 10 of Completed Report |
| `AUD-014` | Verify frontend lint, typecheck, production build, and Playwright coverage | Section 10 of Completed Report |
| `AUD-015` | Verify SHA256 hashes of all 6 frozen ML artifacts before and after audit | Section 10.4 of Completed Report |
| `AUD-016` | Review README and documentation consistency (Students + Gig Workers) | Section 15 of Completed Report |
| `AUD-017` | Identify conflicts with remediation findings, `ML-05`, deployment gates, and `VERIFY-*` | Section 15 of Completed Report |
| `AUD-018` | Create implementation and acceptance plan for Priorities 2–8 | Section 16 of Completed Report |

---

## 4. Acceptance Criteria

- [x] Full repository audit completed with exact file paths, symbol names, and line-level evidence.
- [x] Both Student and Gig Worker workflows traced and documented.
- [x] Every FlexiCredit requirement classified with evidence.
- [x] File-by-file impact matrix produced for Priorities 2–8.
- [x] Target architecture separates credit-risk assessment from affordability and repayment simulation.
- [x] Proposed data contracts defined and marked as proposed (not implemented).
- [x] All locally feasible baseline tests executed and honestly reported with exact blockers.
- [x] All 6 frozen ML artifact SHA256 hashes verified unchanged.
- [x] Zero changes to Student policy (`v1.2.0`), ML artifacts, DB migrations, or public APIs.
- [x] Documentation committed and pushed to `origin/inti-dev`.
