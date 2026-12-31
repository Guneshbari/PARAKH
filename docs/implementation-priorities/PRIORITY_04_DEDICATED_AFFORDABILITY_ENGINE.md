# Priority 4 — Dedicated Affordability Assessment Engine

**Programme:** FlexiCredit Evolution — Eight Priority Implementation Programme  
**Priority:** 4 of 8  
**Status:** `IMPLEMENTED` *(pending remote CI verification)*  
**Target Branch:** `inti-dev`  
**Completion Report:** [COMPLETED_PRIORITY_04_DEDICATED_AFFORDABILITY_ENGINE.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_04_DEDICATED_AFFORDABILITY_ENGINE.md)

---

## 1. Objective & Scope

Implement a deterministic, explainable **Dedicated Affordability Assessment Engine** (`credora-affordability-v1.0.0`) for both **Students** and **Gig Workers**, completely independent of credit-risk probability (`RiskPredictor v1.0.0` / `student_engine v1.2.0`). Evaluates sustainable monthly repayment capacity across `OPTIMISTIC`, `EXPECTED`, and `STRESS` scenarios after essential recurring expenses, existing obligations, and minimum liquidity reserves.

---

## 2. Calculation Policy (`credora-affordability-v1.0.0`)

- **Residual Income:** `residual = scenario_monthly_income - essential_monthly_expenses - existing_monthly_obligations`
- **Liquidity Reserve Safeguard:** `required_reserve = (essential_monthly_expenses + existing_monthly_obligations) * min_liquidity_reserve_months` (`1.0x` default). If `eligible_liquid_reserves < required_reserve`, monthly reserve replenishment deduction = `shortfall / reserve_replenishment_months` (`3` months default). `effective_residual = residual - reserve_deduction`.
- **Maximum Sustainable EMI:** `min(max(0, effective_residual) * max_repayment_to_residual_ratio (0.60), max(0, scenario_income * max_total_debt_to_income_ratio (0.50) - existing_obligations))`.
- **Four Classifications:**
  1. `AFFORDABLE_ALL_SCENARIOS`
  2. `EXPECTED_AFFORDABLE_STRESS_VULNERABLE`
  3. `UNAFFORDABLE_EXPECTED`
  4. `INSUFFICIENT_EVIDENCE` (missing/stale/unverified evidence — never converted into `UNAFFORDABLE_EXPECTED`).

---

## 3. Architecture & Contracts

- **Domain Core:** `backend/app/flexicredit/affordability/{__init__,policy,engine}.py`
- **Persistence:** `AffordabilityAssessment` (`backend/app/models/affordability.py`), migration `e5f6a7b8c9d0_add_affordability_assessments_table.py` (head `e5f6a7b8c9d0`).
- **Service & API:** `AffordabilityService`, `AffordabilityAssessmentRepository`, `/api/v1/affordability/{assessments,assessments/{id},assessments/{id}/explanation,meta/assumptions}`.
- **Frontend:** `AffordabilityAssessmentCard.tsx` integrated into `/user/income`, backed by `@parakh/api`.
