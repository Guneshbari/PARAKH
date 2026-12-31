# Priority 2 — Multi-Source Income Aggregation Engine

**Programme:** FlexiCredit Evolution — Eight Priority Implementation Programme  
**Priority:** 2 of 8  
**Status:** `IMPLEMENTED` *(pending remote CI verification)*  
**Target Branch:** `inti-dev`  
**Completion Report:** [COMPLETED_PRIORITY_02_MULTI_SOURCE_INCOME_AGGREGATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_02_MULTI_SOURCE_INCOME_AGGREGATION.md)

---

## 1. Objective & Scope

Implement a normalized, auditable, database-backed **Multi-Source Income Aggregation Engine** for CREDORA's Gig Worker ecosystem (`backend/app/flexicredit/` + `IncomeSource`/`IncomeEvent` ORM models + `/api/v1/income/*` + `/user/income`) without modifying `credora-student-deterministic v1.2.0` or the six frozen ML artifacts under `models/artifacts/`.

---

## 2. Architecture & Module Responsibilities

- **`backend/app/models/income.py`**: `IncomeSource` and `IncomeEvent` SQLAlchemy 2.0 models, `IncomeSourceCategory` (7 categories), `IncomeSourceStatus`, `IncomeEventType`, `IncomeEventStatus`, `IncomeRecurrenceClassification`, reusing `EvidenceProvenance` and `VerificationStatus` from `app.models.student`.
- **`backend/alembic/versions/c3d4e5f6a7b8_add_income_sources_and_events_tables.py`**: Revises `b2c3d4e5f6a7` -> single head `c3d4e5f6a7b8`.
- **`backend/app/flexicredit/normalization.py`**: ISO-4217 validation, `Decimal` quantization (`ROUND_HALF_UP`, rejecting `float`), UTC timestamp normalization + original offset preservation, business-timezone (`Asia/Kolkata`) week/month bucketing, and explicit-rate currency normalization (never invents exchange rates).
- **`backend/app/flexicredit/idempotency.py`**: SHA-256 idempotency key (`EXT|{source_id}|{external_event_id}` or multi-attribute fallback fingerprint — never amount+date alone).
- **`backend/app/flexicredit/classification.py`**: Deterministic `REGULAR`, `IRREGULAR`, `SEASONAL_PATTERN`, `INSUFFICIENT_HISTORY` classification.
- **`backend/app/flexicredit/aggregation.py`**: Half-open `[start, end)` UTC window aggregation, multi-currency grouping, settled vs pending/delayed/reversed/refunded separation, source contribution %, HHI concentration, single-source dependency flag, missing-period detection, and anomaly notices.
- **`backend/app/repositories/income.py` & `backend/app/services/income_aggregation.py`**: Indexed DB queries, DPDP consent checks, atomic `IntegrityError` duplicate handling, and `AuditLog` persistence.
- **`backend/app/api/v1/income.py`**: Authenticated `/api/v1/income/*` endpoints with applicant ownership and Reviewer/Admin RBAC.
- **`src/data/synthetic/income_profiles.py`**: Deterministic seeded synthetic multi-source worker profiles (`SYNTHETIC_TEST_DATA`).
- **`frontend/apps/web/app/user/income/page.tsx` & `components/shared/IncomeSourceTimeline.tsx`**: Responsive UI for source management, event ingestion, weekly timeline chart, contribution breakdown, and data-quality notices.

---

## 3. Acceptance Criteria

- [x] Normalized `IncomeSource` and `IncomeEvent` models + Alembic migration `c3d4e5f6a7b8`.
- [x] All 7 income categories and 6 event statuses supported.
- [x] Idempotent sequential and concurrent ingestion (`uq_income_event_source_idempotency`).
- [x] All 14 benchmark fixtures (`INC-BENCH-001`..`014`) implemented and verified.
- [x] Student `v1.2.0` policy and 6 frozen ML artifact SHA256 hashes preserved unchanged.
- [x] Frontend `eslint`, `tsc --noEmit`, and `next build` pass.
