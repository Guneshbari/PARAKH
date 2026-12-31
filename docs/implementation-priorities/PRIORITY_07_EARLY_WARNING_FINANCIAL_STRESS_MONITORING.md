# Priority 7 — Early-Warning and Financial Stress Monitoring

**Programme:** FlexiCredit Evolution — Eight Priority Implementation Programme  
**Priority:** 7 of 8  
**Policy Versions:**
- Monitoring Policy: `credora-early-warning-v1.0.0`
- Severity Policy: `credora-warning-severity-v1.0.0`
- Deduplication Policy: `credora-warning-deduplication-v1.0.0`  
**Branch:** `inti-dev`  
**Starting Commit:** `b14f415266bc11f6db85d0d9b0f108600807fe78`  
**Current Alembic Head (Pre-P7):** `f6a7b8c9d0e1`

---

## 1. Pre-Implementation Integration Mapping

| Existing Component | Reuse in Priority 7 | Boundary / Non-Modification Rule |
| :--- | :--- | :--- |
| **Operational Alerts (`operational_alerts`)** | Kept strictly for system/pipeline incidents (`ASSESSMENT_FAILURE`, `SYSTEM_HEALTH`). | Priority 7 uses dedicated applicant financial warning tables (`financial_warnings`, `financial_warning_events`, `warning_notifications`, `monitoring_evaluation_runs`). |
| **Priority 2 (`IncomeSource`, `IncomeEvent`)** | Source-attributed settled payouts, delays, reversals/refunds excluded, recurrence classification. | Read-only; no mutation of P2 records or semantics. |
| **Priority 3 (`IncomeSimulationRun`)** | Persisted `EXPECTED` and `STRESS` scenario projections across distinct simulation runs. | Read-only; duplicate reads of the same run ID are never counted twice. |
| **Priority 4 (`AffordabilityAssessment`)** | Essential expenses, existing obligations, eligible liquid reserves, required reserve, evidence freshness. | Read-only; never recomputes affordability with a different formula. |
| **Priority 6 (`RepaymentOptimizationRun`)** | Persisted `FEASIBLE` / `INFEASIBLE` / `INSUFFICIENT_EVIDENCE` outcomes and stress headroom. | Read-only; never overrides P6 classifications. |
| **Student Evidence (`StudentProfile`, `StudentExpenseRecord`, `StudentLiquidityRecord`)** | Recurring expenses (`ONE_TIME` excluded), obligations, and fresh liquid reserves (`<= 90 days`). | Preserves `credora-student-deterministic v1.2.0`. |
| **Frozen ML (`models/artifacts/*`)** | Untouched; no predictive ML model introduced. | All 6 SHA256 hashes verified before & after. |

---

## 2. Seven Signal Families & Provisional Policy Defaults

All initial thresholds are **provisional configurable policy defaults**, NOT empirically validated regulatory standards.

1. **`PAYOUT_DECLINE`**:
   - Compares recent window settled income (default 30 days) against prior baseline window (preceding 60 days normalized to 30-day equivalent) for eligible settled events (`SETTLED`, excluding `REVERSED`/`REFUNDED`/`FAILED`/`PENDING`), requiring `>= 2` valid baseline events and `>= 1` valid recent observation (missing data => `INSUFFICIENT_EVIDENCE`).
   - Thresholds (provisional): decline `>= 20%` (`LOW`), `>= 30%` (`MODERATE`), `>= 45%` (`HIGH`), `>= 60%` (`CRITICAL`).
2. **`INCOME_GAP`**:
   - Requires `REGULAR` or `SEASONAL_PATTERN` recurrence (or `>= 3` historical settled payouts to establish cadence). Does not assume fixed cadence when history is insufficient. Distinguishes `DELAYED` payouts from confirmed gaps.
   - Measures days since last settled receipt vs median interval (`>= 1.75x` median interval and `>= 14` days => `MODERATE`; `>= 2.5x` => `HIGH`; `>= 3.5x` => `CRITICAL`).
3. **`REDUCED_WORK_ACTIVITY`**:
   - Consumes consented activity/event-count or `ApplicantProfile.average_working_days` / settled event cadence across equivalent 30-day windows (never GPS, contacts, or missing-telemetry inference).
   - Decline in active earning days/events `>= 25%` (`LOW`), `>= 40%` (`MODERATE`), `>= 60%` (`HIGH`).
4. **`ESSENTIAL_EXPENSE_INCREASE`**:
   - Compares current recurring essential monthly expenses (`ONE_TIME` excluded) against prior persisted affordability/expense baseline.
   - Increase `>= 15%` (`LOW`), `>= 25%` (`MODERATE`), `>= 40%` (`HIGH`), `>= 60%` (`CRITICAL`).
5. **`OBLIGATION_INCREASE`**:
   - Compares current recurring monthly debt obligations against prior persisted baseline (deduplicated by assessment/source).
   - Increase `>= 15%` (`LOW`), `>= 25%` (`MODERATE`), `>= 40%` (`HIGH`), `>= 60%` (`CRITICAL`).
6. **`LIQUIDITY_BUFFER_DECLINE`**:
   - Uses Priority 4 eligible liquid reserves and freshness (`<= 90 days`). Missing/stale liquidity => `INSUFFICIENT_EVIDENCE` (never treated as zero).
   - Decline `>= 20%` (`LOW`), `>= 35%` (`MODERATE`), `>= 50%` (`HIGH`), or reserves falling below `required_minimum_liquidity_reserve` (`HIGH` / `CRITICAL` when `< 50%` of required reserve).
7. **`REPEATED_SCENARIO_SHORTFALL`**:
   - Inspects distinct persisted P3/P4/P6 run IDs (never counting duplicate reads of the same ID).
   - `>= 2` distinct runs with stress-only shortfall (`EXPECTED_AFFORDABLE_STRESS_VULNERABLE` or P6 stress-infeasible) => `MODERATE` (3+ => `HIGH`); `>= 2` distinct runs with expected-scenario shortfall (`UNAFFORDABLE_EXPECTED`) => `HIGH` (3+ => `CRITICAL`).

---

## 3. Deduplication & Lifecycle Rules

- **Deduplication Key:** `sha256(f"{applicant_profile_id}:{signal_code}:{source_context}:{window_key}")[:48]`
- **States:** `ACTIVE`, `ACKNOWLEDGED`, `RESOLVED`, `SUPERSEDED`, `EXPIRED`.
- Unchanged evidence (`evidence_fingerprint` match) produces no duplicate warning or redundant event.
- Material worsening upgrades severity and appends a `SEVERITY_CHANGED` event.
- Material improvement supported by fresh eligible evidence transitions `ACTIVE`/`ACKNOWLEDGED` -> `RESOLVED` with a `RESOLVED` event. Missing/stale data never auto-resolves an active warning.

---

## 4. Persistence, Notifications & Security

- **Migration:** `a7b8c9d0e1f2_add_early_warning_monitoring_tables.py` (`down_revision = "f6a7b8c9d0e1"`).
- **Notifications:** `IN_APP_ONLY` (`WarningNotification`), idempotent per `(warning_id, event_type, evidence_fingerprint)`.
- **Security:** JWT auth, applicant ownership enforcement, Reviewer/Admin RBAC, DPDP consent check, and 8 audit events (`FINANCIAL_MONITORING_EVALUATION_CREATED`, `FINANCIAL_MONITORING_EVALUATION_ACCESSED`, `FINANCIAL_WARNING_ACCESSED`, `FINANCIAL_WARNING_ACKNOWLEDGED`, `FINANCIAL_WARNING_RESOLVED`, `FINANCIAL_WARNING_SEVERITY_CHANGED`, `FINANCIAL_WARNING_NOTIFICATION_CREATED`, `FINANCIAL_WARNING_NOTIFICATION_ACCESSED`).
