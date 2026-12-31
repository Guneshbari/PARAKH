# Priority 6 — Adaptive Repayment Optimization and Feasible Repayment Schedule Comparison

**Programme:** FlexiCredit Evolution — Eight Priority Implementation Programme  
**Priority:** 6 of 8  
**Policy Version:** `credora-repayment-optimizer-v1.0.0` (`ranking-v1.0.0`)  
**Branch:** `inti-dev`  
**Starting Commit:** `0e63b0e15d02eb6e3946f031a7a6dca2329859f3`  
**Current Alembic Head (Pre-P6):** `e5f6a7b8c9d0`  

---

## 1. Pre-Implementation Audit & Authoritative Input Boundaries

| Upstream Source | Authoritative Data Consumed by Priority 6 | Preservation Rule |
| :--- | :--- | :--- |
| **Priority 2 (`IncomeSource` / `IncomeEvent`)** | Source-level payout history, currency, and earned-vs-settled distinctions (via P3/P4). | Read-only; never mutated. |
| **Priority 3 (`IncomeSimulationRun`)** | Persisted `OPTIMISTIC`, `EXPECTED`, `STRESS`, and `FIXED_MONTHLY_INCOME_BASELINE` monthly income projections, currency, and `data_sufficiency`. | Read-only; never mutated or overridden. |
| **Priority 4 (`AffordabilityAssessment`)** | Persisted `classification`, `evidence_sufficient`, `max_sustainable_emi_expected`, `max_sustainable_emi_stress`, `required_minimum_liquidity_reserve`, `eligible_liquid_reserves`, `scenario_breakdown` (`essential_monthly_expenses`, `existing_monthly_obligations`, `reserve_replenishment_deduction`), `policy_version`. | Hard reference; P6 never overrides P4 classification or relaxes P4 stress/liquidity safeguards. |
| **Student Engine (`v1.2.0`) & ML (`v1.0.0`)** | Existing `CreditAssessment` risk engines and 6 frozen artifacts under `models/artifacts/`. | Strictly untouched; SHA256 hashes verified before & after. |

---

## 2. Architecture (`backend/app/flexicredit/repayment/`)

- `policy.py` — Versioned `RepaymentOptimizerPolicy` (`credora-repayment-optimizer-v1.0.0`) and `RANKING_POLICY_VERSION = "credora-repayment-ranking-v1.0.0"`, bounds validation, and `Decimal` quantization helpers.
- `models.py` — Immutable dataclasses (`ScheduleEntry`, `CandidateSpec`, `ConstraintCheckResult`, `EvaluatedPlan`, `OptimizationResult`, `FeeTreatment`, `RepaymentFrequency`, `FeasibilityStatus`).
- `schedule.py` — Pure deterministic amortization schedule builder, periodic rate conversion, EAR calculation, upfront vs financed fee handling, and exact final-installment reconciliation.
- `candidate_generator.py` — Bounded deterministic candidate generator (`MAX_CANDIDATES = 64`), deduplicating economically identical `(principal, annual_rate, upfront_fee, financed_fee, tenure_periods, frequency, start_date)` tuples.
- `feasibility.py` — Scenario-aware hard-constraint evaluator (`FEASIBLE`, `INFEASIBLE`, `INSUFFICIENT_EVIDENCE`) across `EXPECTED` and `STRESS` scenarios, Priority 4 `max_sustainable_emi` caps, liquidity reserve checks, and caller cost caps.
- `ranking.py` — Transparent min-max multi-criteria ranking of `FEASIBLE` plans only, with explicit per-criterion contributions and deterministic tie-breaking.
- `explanation.py` — Human-readable acceptance/rejection explanations and non-lending simulation disclaimers.
- `engine.py` — Pure orchestration entry point `run_repayment_optimization(...)` with zero HTTP/DB dependencies.

---

## 3. Mathematical Specification

1. **Periodic Rate & Effective Annual Rate (EAR):**
   - Periods per year $k$: `MONTHLY` $= 12$, `BIWEEKLY` $= 26$, `WEEKLY` $= 52$.
   - Periodic rate: $r = \frac{R_{\text{annual}}}{100 \times k}$ (quantized to 10 decimal places for intermediate compounding, `ROUND_HALF_UP`).
   - Effective Annual Rate: $\text{EAR} = \left((1 + r)^k - 1\right) \times 100$.
2. **Fee Handling:**
   - Total fee $F = \text{round}_2(F_{\text{flat}} + P \times \frac{F_{\text{pct}}}{100})$.
   - `UPFRONT`: $P_0 = P$, $F_{\text{upfront}} = F$, $F_{\text{financed}} = 0$.
   - `FINANCED`: $P_0 = P + F$, $F_{\text{upfront}} = 0$, $F_{\text{financed}} = F$.
3. **Standard Fixed-Period Amortization:**
   - If $r = 0$: $I = \text{round}_2(P_0 / n)$.
   - If $r > 0$: $I = \text{round}_2\left(P_0 \cdot \frac{r (1 + r)^n}{(1 + r)^n - 1}\right)$.
   - Periods $t = 1 \dots n-1$: $\text{interest}_t = \text{round}_2(B_{t-1} \cdot r)$, $\text{principal}_t = \min(B_{t-1}, I - \text{interest}_t)$, $B_t = B_{t-1} - \text{principal}_t$.
   - Final period $t = n$: $\text{interest}_n = \text{round}_2(B_{n-1} \cdot r)$, $\text{principal}_n = B_{n-1}$, $\text{installment}_n = \text{principal}_n + \text{interest}_n$, $B_n = 0.00$.
   - Reconciliation invariant: $\sum_{t=1}^n \text{principal}_t = P_0$ and $B_n = 0.00$.
4. **Monthly-Equivalent Installment & Burden Ratios:**
   - $I_{\text{monthly}} = \text{round}_2(I \times \frac{k}{12})$.
   - For scenario $s \in \{\text{EXPECTED}, \text{STRESS}\}$ with monthly income $Y_s$, existing obligations $D$, and effective residual $E_{\text{res},s}$:
     - $\text{Installment-to-Income}_s = I_{\text{monthly}} / Y_s$
     - $\text{Total-DTI}_s = (D + I_{\text{monthly}}) / Y_s$
     - $\text{Installment-to-Residual}_s = I_{\text{monthly}} / E_{\text{res},s}$
5. **Hard Feasibility Constraints:**
   - Upstream Priority 4 `evidence_sufficient == True` and `classification != INSUFFICIENT_EVIDENCE`.
   - `EXPECTED` and `STRESS` monthly incomes present and $> 0$.
   - $I_{\text{monthly}} \le \text{max\_sustainable\_emi\_expected}$ and $I_{\text{monthly}} \le \text{max\_sustainable\_emi\_stress}$.
   - $\text{Installment-to-Income}_s \le 0.4000$, $\text{Total-DTI}_s \le 0.5000$, $\text{Installment-to-Residual}_s \le 0.6000$ for both `EXPECTED` and `STRESS`.
   - Stress residual after installment $\ge 0.00$; if `require_strict_reserve_coverage` is enabled, `eligible_liquid_reserves >= required_minimum_liquidity_reserve`.
   - Schedule reconciles exactly.
6. **Transparent Ranking (`FEASIBLE` plans only):**
   - Weighted normalized score: `0.35 * stress_headroom + 0.25 * low_total_cost + 0.20 * low_expected_burden + 0.10 * short_tenure + 0.10 * liquidity_buffer`.
   - Tie-breaker: `(composite_score DESC, stress_headroom DESC, total_repayment ASC, tenure_months ASC, candidate_id ASC)`.

---

## 4. Persistence, API & Security

- **Models:** `RepaymentOptimizationRun`, `RepaymentPlanCandidate` (with JSONB/JSON schedule snapshot for exact reproducibility and fast retrieval) in `backend/app/models/repayment.py`.
- **Migration:** Linear Alembic migration `f6a7b8c9d0e1_add_repayment_optimization_tables.py` with `down_revision = "e5f6a7b8c9d0"`.
- **API Routes (`/api/v1/repayment`):**
  - `GET /meta/policy`
  - `POST /optimizations`
  - `GET /optimizations`
  - `GET /optimizations/{optimization_id}`
  - `GET /optimizations/{optimization_id}/plans/{plan_id}`
  - `GET /optimizations/{optimization_id}/explanation`
- **Audit Events:** `REPAYMENT_OPTIMIZATION_CREATED`, `REPAYMENT_OPTIMIZATION_ACCESSED`, `REPAYMENT_PLAN_ACCESSED`.
- **Security:** JWT authentication, applicant isolation (`403` on cross-applicant access), Reviewer/Admin RBAC for reviewer workflows, DPDP consent check via `ConsentService`.

---

## 5. Benchmark & Acceptance Criteria

- **Benchmark Suite (`REP-OPT-BENCH`):** >= 30 independent oracle & property tests in `backend/tests/test_priority06_repayment_optimization.py`.
- **E2E & CI:** Authenticated Playwright coverage for applicant/reviewer repayment optimization, PostgreSQL 16 migration & persistence tests, frontend lint/typecheck/build, Docker smoke, and green CI.
