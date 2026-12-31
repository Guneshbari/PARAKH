"""Human-readable explanations for candidate repayment plans and run outcomes (Priority 6)."""
from __future__ import annotations

from typing import List

from app.flexicredit.repayment.models import (
    ConstraintCheckResult,
    FeasibilityStatus,
    OptimizationOutcomeStatus,
)


def build_plan_explanation(
    *,
    candidate_id: str,
    status: FeasibilityStatus,
    constraints: List[ConstraintCheckResult],
    currency: str,
    periodic_installment: str,
    frequency: str,
    tenure_months: int,
    total_interest: str,
    stress_headroom: str | None,
) -> str:
    """Produce a clear, non-lending-offer explanation of why a plan passed or failed."""
    if status == FeasibilityStatus.FEASIBLE:
        headroom_text = (
            f" Stress capacity headroom is {stress_headroom} {currency}/month."
            if stress_headroom is not None
            else ""
        )
        return (
            f"{candidate_id} ({frequency.lower()} over {tenure_months} months, installment {periodic_installment} {currency}, "
            f"total interest {total_interest} {currency}) satisfies all expected, stress, and liquidity safeguards.{headroom_text} "
            "This is a hypothetical planning simulation, not a loan offer or approval."
        )

    failed = [c for c in constraints if not c.passed]
    reasons = "; ".join(c.message for c in failed[:4])
    if status == FeasibilityStatus.INSUFFICIENT_EVIDENCE:
        return (
            f"{candidate_id} cannot be verified as feasible due to insufficient or missing evidence: {reasons}"
        )
    return f"{candidate_id} is infeasible under configured constraints: {reasons}"


def build_run_summary(
    *,
    outcome_status: OptimizationOutcomeStatus,
    total_candidates: int,
    feasible_count: int,
    infeasible_count: int,
    insufficient_count: int,
) -> str:
    """Produce a concise run-level summary."""
    if outcome_status == OptimizationOutcomeStatus.FEASIBLE_PLANS_FOUND:
        return (
            f"Evaluated {total_candidates} simulated repayment configurations: {feasible_count} feasible, "
            f"{infeasible_count} infeasible, {insufficient_count} insufficient-evidence. "
            "Feasible plans are ordered by transparent stress-headroom and cost trade-offs and do not constitute loan offers."
        )
    if outcome_status == OptimizationOutcomeStatus.INSUFFICIENT_EVIDENCE:
        return (
            f"Evaluated {total_candidates} configurations, but upstream evidence is insufficient to confirm feasibility "
            f"({insufficient_count} insufficient-evidence, {infeasible_count} infeasible)."
        )
    return (
        f"NO_FEASIBLE_PLAN: None of the {total_candidates} evaluated configurations satisfied all expected, stress, "
        f"and liquidity hard constraints ({infeasible_count} infeasible, {insufficient_count} insufficient-evidence). "
        "Thresholds were not relaxed."
    )
