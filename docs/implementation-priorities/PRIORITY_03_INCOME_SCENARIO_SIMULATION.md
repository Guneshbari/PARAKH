# Priority 3 — Income Scenario Simulation Engine

**Programme:** FlexiCredit Evolution — Eight Priority Implementation Programme  
**Priority:** 3 of 8  
**Status:** `IMPLEMENTED` *(pending remote CI verification)*  
**Target Branch:** `inti-dev`  
**Completion Report:** [COMPLETED_PRIORITY_03_INCOME_SCENARIO_SIMULATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_03_INCOME_SCENARIO_SIMULATION.md)

---

## 1. Objective & Scope

Build a deterministic, explainable, and reproducible **Income Scenario Simulation Engine** consuming Priority 2's canonical `IncomeSource` / `IncomeEvent` aggregation (`flexicredit-income-aggregation/v1.0.0`). Generates three scenarios (`OPTIMISTIC`, `EXPECTED`, `STRESS`) plus an explicit `FIXED_MONTHLY_INCOME_BASELINE` over `1_MONTH`, `3_MONTHS`, and `6_MONTHS` horizons at `WEEKLY` and `MONTHLY` granularities, while preserving `credora-student-deterministic v1.2.0` and all six frozen ML artifacts.

---

## 2. Architecture, Formulas & Assumptions

- **`backend/app/flexicredit/scenario_assumptions.py`**: Versioned, bounded `ScenarioAssumptionProfile` (`assumptions/v1.0.0`, `flexicredit-scenario-sim/v1.0.0`, `python-mersenne-twister-seeded-v1`). Bounds: `activity_multiplier` `[0.20, 1.50]`, `income_adjustment_factor` `[0.25, 1.50]`, `payout_delay_days` `[0, 60]`, `gap_duration_days` `[0, 45]`, `gap_frequency_per_quarter` `[0, 6]`, `seasonal_multiplier` `[0.40, 1.60]`, `common_shock_correlation` `[0.00, 1.00]`.
- **`backend/app/flexicredit/simulation.py`**:
  - **Historical Analysis:** Strict `[observation_start, observation_end)` cutoff (zero future-data leakage); computes weekly mean, median, min, max, CV, settled count, and sufficiency tier (`INSUFFICIENT_DATA`, `LIMITED_DATA`, `ADEQUATE_DATA`, `STRONG_DATA`) + confidence (`LOW`, `MODERATE`, `HIGH`).
  - **Scenario Projection:** Per-source weekly baseline `net_settled / obs_weeks` scaled by `activity_multiplier * income_adjustment_factor * seasonal_multiplier * source_specific_shock * stochastic_factor` where `stochastic_factor` blends `common_z * corr + idio_z * (1 - corr)` using isolated `random.Random(seed)`.
  - **Payout Delays & Gaps:** Separates `projected_earned` from `projected_cash_receipts` (`receipt_idx = w_idx + delay_weeks`) without double-counting; zero-income gap weeks recorded explicitly in `income_gaps`.
  - **Fixed Baseline:** `weekly_median * 4.3333` per month (or `fixed_baseline_monthly_override`), compared via absolute and percentage differences against all three scenarios.
- **Persistence & API:** `IncomeSimulationRun` (`d4e5f6a7b8c9`), `IncomeSimulationRepository`, `IncomeSimulationService`, and `/api/v1/income/simulations` (`POST`, `GET`, `GET /{id}`, `GET /meta/assumptions`).
- **Frontend:** `ScenarioComparisonPanel.tsx` integrated into `/user/income` (`frontend/apps/web/app/user/income/page.tsx`) with `@parakh/api` types and methods.
