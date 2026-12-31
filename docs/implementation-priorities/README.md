# CREDORA — FlexiCredit Evolution: Eight Priority Implementation Programme

**Platform:** CREDORA (formerly PARAKH) — Alternative Credit Assessment & FlexiCredit Affordability System  
**Repository:** `Guneshbari/PARAKH` (`origin`: `git@github.com:Guneshbari/PARAKH.git`)  
**Implementation Branch:** `inti-dev`  
**Baseline Commit:** `aa9a1c0` (`HEAD` at Priority 1 start)  
**Programme Objective:** Evolve CREDORA with **FlexiCredit** — an Income-Volatility-Aware Credit Affordability and Repayment Stress Assessment System supporting both **Students** and **Gig Workers**, while preserving all existing credit-risk engines, frozen ML artifacts, DPDP privacy controls, and auditability guarantees.

---

## 1. Non-Negotiable Preservation Constraints

Every priority in this programme MUST uphold the following invariants:

1. **Student Deterministic Policy (`credora-student-deterministic v1.2.0`):** Do not alter Student assessment thresholds, evidence sufficiency rules (`INSUFFICIENT_EVIDENCE` / `LIMITED_EVIDENCE` / `SUFFICIENT_EVIDENCE`), category-specific verification semantics, or liquidity freshness (`MAX_LIQUIDITY_EVIDENCE_AGE_DAYS = 90`).
2. **Frozen ML Artifacts:** Preserve all six files under `models/artifacts/` and their exact SHA256 hashes. Do not retrain, replace, refit, or silently modify the Gig Worker LightGBM model (`volatility-aware-risk-model v1.0.0`).
3. **ML-05 Governance Boundary:** Do not modify `ML-05` optional-feature defaults or missing-feature behavior without explicit ML-governance approval.
4. **Gig Worker Sufficiency Gate:** Preserve `observed_days >= 30`, `payout_count >= 4`, and `group_count >= 2` (`src/ml/inference/input_validator.py`).
5. **Risk vs. Affordability Separation:** Never conflate credit-risk probability (`CreditAssessment.risk_probability` / `credit_score`) with repayment affordability, and never convert simulated affordability into an actual loan approval or lending decision.
6. **Security, Privacy & DPDP:** Preserve JWT authentication, RBAC (`APPLICANT`, `REVIEWER`, `ADMIN`), applicant isolation, explicit consent enforcement, data minimization (`PROHIBITED_FIELDS`), and immutable `AuditLog` trails.
7. **Zero Unnecessary Dependencies:** Add external packages only when strictly necessary and justified.

---

## 2. Eight Priority Roadmap & Status

| Priority | Title | Status | Dependencies | Specification | Completion Report |
| :---: | :--- | :---: | :---: | :--- | :--- |
| **1** | **System Audit & Integration Foundation** | `COMPLETED` *(with documented local env blockers)* | None | [PRIORITY_01_SYSTEM_AUDIT_AND_FOUNDATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/PRIORITY_01_SYSTEM_AUDIT_AND_FOUNDATION.md) | [COMPLETED_PRIORITY_01_SYSTEM_AUDIT_AND_FOUNDATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_01_SYSTEM_AUDIT_AND_FOUNDATION.md) |
| **2** | **Multi-Source Income Aggregation** | `COMPLETED` *(with documented local env blockers)* | Priority 1 | [PRIORITY_02_MULTI_SOURCE_INCOME_AGGREGATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/PRIORITY_02_MULTI_SOURCE_INCOME_AGGREGATION.md) | [COMPLETED_PRIORITY_02_MULTI_SOURCE_INCOME_AGGREGATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_02_MULTI_SOURCE_INCOME_AGGREGATION.md) |
| **3** | **Income Scenario Simulation** | `COMPLETED` | Priority 1, 2 | [PRIORITY_03_INCOME_SCENARIO_SIMULATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/PRIORITY_03_INCOME_SCENARIO_SIMULATION.md) (+ [CI Remediation](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/PRIORITY_03_CI_REMEDIATION.md)) | [COMPLETED_PRIORITY_03_INCOME_SCENARIO_SIMULATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_03_INCOME_SCENARIO_SIMULATION.md) (+ [CI Remediation](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_03_CI_REMEDIATION.md)) |
| **4** | **Dedicated Affordability Engine** | `COMPLETED` | Priority 1, 2, 3 | [PRIORITY_04_DEDICATED_AFFORDABILITY_ENGINE.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/PRIORITY_04_DEDICATED_AFFORDABILITY_ENGINE.md) | [COMPLETED_PRIORITY_04_DEDICATED_AFFORDABILITY_ENGINE.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_04_DEDICATED_AFFORDABILITY_ENGINE.md) |
| **5** | **Comparison Dashboard & Explainable Report** | `COMPLETED` | Priority 1, 2, 3, 4 | [PRIORITY_05_FIXED_VARIABLE_INCOME_COMPARISON_AND_EXPLAINABLE_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/PRIORITY_05_FIXED_VARIABLE_INCOME_COMPARISON_AND_EXPLAINABLE_REPORT.md) | [COMPLETED_PRIORITY_05_FIXED_VARIABLE_INCOME_COMPARISON_AND_EXPLAINABLE_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_05_FIXED_VARIABLE_INCOME_COMPARISON_AND_EXPLAINABLE_REPORT.md) |
| **6** | **Adaptive Repayment Optimization** | `COMPLETED` | Priority 1, 3, 4 | [PRIORITY_06_ADAPTIVE_REPAYMENT_OPTIMIZATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/PRIORITY_06_ADAPTIVE_REPAYMENT_OPTIMIZATION.md) | [COMPLETED_PRIORITY_06_ADAPTIVE_REPAYMENT_OPTIMIZATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_06_ADAPTIVE_REPAYMENT_OPTIMIZATION.md) |
| **7** | **Early-Warning & Financial Stress Monitoring** | `COMPLETED` | Priority 1, 2, 3, 4 | [PRIORITY_07_EARLY_WARNING_FINANCIAL_STRESS_MONITORING.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/PRIORITY_07_EARLY_WARNING_FINANCIAL_STRESS_MONITORING.md) | [COMPLETED_PRIORITY_07_EARLY_WARNING_FINANCIAL_STRESS_MONITORING.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_07_EARLY_WARNING_FINANCIAL_STRESS_MONITORING.md) |
| **8** | **Multilingual Explanations & Fairness Evaluation** | `COMPLETED` *(pending remote CI)* | Priority 1, 4, 5 | [PRIORITY_08_MULTILINGUAL_EXPLANATIONS_AND_WORKER_FAIRNESS.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/PRIORITY_08_MULTILINGUAL_EXPLANATIONS_AND_WORKER_FAIRNESS.md) | [COMPLETED_PRIORITY_08_MULTILINGUAL_EXPLANATIONS_AND_WORKER_FAIRNESS.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_08_MULTILINGUAL_EXPLANATIONS_AND_WORKER_FAIRNESS.md) |

---

## 3. Programme Architecture Summary

```
Existing Risk Engines (PRESERVED)                  New FlexiCredit Simulation Layer (Priorities 2-8)
─────────────────────────────────                  ────────────────────────────────────────────────
Student: assess_student_profile (v1.2.0)           P2: IncomeSource + IncomeEvent Aggregation
Gig Worker: TelemetryFeaturePipeline               P3: 3-Scenario + Fixed-Baseline Income Simulator
         -> MLModelAdapter -> RiskPredictor        P4: Deterministic Affordability Engine (4 tiers)
         -> Frozen LightGBM + TreeSHAP             P6: Adaptive Repayment Plan Optimizer
                                                   P7: Early-Warning Stress Monitor
         └──────────────────┬──────────────────┘   P8: Multilingual Templates (EN/HI) + Fairness Audit
                            ▼
                 P5: Unified Comparison Dashboard & Explainable Report
                 (Explicitly separates Credit Risk from Repayment Affordability)
```

---

## 4. Programme Acceptance Gates

Each priority requires:
1. Implementation strictly scoped to that priority without breaking prior priorities or preserved engines.
2. Unit, integration, and mathematical/contract benchmark tests passing with exact recorded commands.
3. Verification that all 6 frozen ML artifact SHA256 hashes remain unchanged.
4. Frontend `eslint`, `tsc --noEmit`, and `next build` passing when frontend files are touched.
5. Updated documentation and completion report committed to `origin/inti-dev` with green CI (`Backend Regression & Integrity CI` and `CREDORA Full-Stack CI`).
