"""Pure deterministic orchestration engine for Adaptive Repayment Optimization (Priority 6)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional, Sequence

from app.flexicredit.repayment.candidate_generator import generate_candidate_plans
from app.flexicredit.repayment.explanation import build_plan_explanation, build_run_summary
from app.flexicredit.repayment.feasibility import (
    UpstreamFinancialContext,
    evaluate_candidate_feasibility,
)
from app.flexicredit.repayment.models import (
    EvaluatedPlan,
    FeasibilityStatus,
    FeeTreatment,
    OptimizationOutcomeStatus,
    RepaymentFrequency,
)
from app.flexicredit.repayment.policy import RepaymentOptimizerPolicy, get_default_repayment_policy
from app.flexicredit.repayment.ranking import rank_feasible_plans
from app.flexicredit.repayment.schedule import build_amortization_schedule


@dataclass(frozen=True)
class OptimizationResult:
    """Complete deterministic output of a Priority 6 repayment optimization run."""

    policy_version: str
    ranking_policy_version: str
    outcome_status: OptimizationOutcomeStatus
    currency: str
    total_candidates: int
    feasible_count: int
    infeasible_count: int
    insufficient_evidence_count: int
    summary: str
    plans: List[EvaluatedPlan]
    policy_snapshot: Dict[str, Any]


def run_repayment_optimization(
    *,
    ctx: UpstreamFinancialContext,
    principals: Sequence[Decimal],
    annual_interest_rates_pct: Sequence[Decimal],
    flat_fee: Decimal = Decimal("0.00"),
    percentage_fee_pct: Decimal = Decimal("0.0000"),
    fee_treatments: Sequence[FeeTreatment] = (FeeTreatment.UPFRONT,),
    tenures_months: Sequence[int] = (6, 12, 18),
    frequencies: Sequence[RepaymentFrequency] = (RepaymentFrequency.MONTHLY,),
    start_dates: Sequence[date] = (date(2027, 1, 5),),
    preferred_tenure_months: Optional[int] = None,
    preferred_frequency: Optional[RepaymentFrequency] = None,
    preferred_start_date: Optional[date] = None,
    max_acceptable_total_repayment: Optional[Decimal] = None,
    max_acceptable_total_interest: Optional[Decimal] = None,
    preferred_max_installment: Optional[Decimal] = None,
    policy_overrides: Optional[Dict[str, Any]] = None,
) -> OptimizationResult:
    """Execute deterministic candidate generation, amortization, feasibility, and ranking."""
    policy: RepaymentOptimizerPolicy = get_default_repayment_policy(policy_overrides)

    candidates = generate_candidate_plans(
        principals=principals,
        annual_interest_rates_pct=annual_interest_rates_pct,
        flat_fee=flat_fee,
        percentage_fee_pct=percentage_fee_pct,
        fee_treatments=fee_treatments,
        tenures_months=tenures_months,
        frequencies=frequencies,
        start_dates=start_dates,
        preferred_tenure_months=preferred_tenure_months,
        preferred_frequency=preferred_frequency,
        preferred_start_date=preferred_start_date,
        policy=policy,
    )

    evaluated: List[EvaluatedPlan] = []
    for spec in candidates:
        amort = build_amortization_schedule(spec)
        (
            status,
            checks,
            exp_iti,
            stress_iti,
            exp_dti,
            stress_dti,
            exp_head,
            stress_head,
            liq_head,
        ) = evaluate_candidate_feasibility(
            spec=spec,
            amortization=amort,
            ctx=ctx,
            policy=policy,
            max_acceptable_total_repayment=max_acceptable_total_repayment,
            max_acceptable_total_interest=max_acceptable_total_interest,
            preferred_max_installment=preferred_max_installment,
        )
        explanation = build_plan_explanation(
            candidate_id=spec.candidate_id,
            status=status,
            constraints=checks,
            currency=ctx.currency,
            periodic_installment=str(amort.periodic_installment),
            frequency=spec.repayment_frequency.value,
            tenure_months=spec.tenure_months,
            total_interest=str(amort.total_interest),
            stress_headroom=str(stress_head) if stress_head is not None else None,
        )
        evaluated.append(
            EvaluatedPlan(
                spec=spec,
                amortization=amort,
                feasibility_status=status,
                constraints=checks,
                expected_installment_to_income=exp_iti,
                stress_installment_to_income=stress_iti,
                expected_total_dti=exp_dti,
                stress_total_dti=stress_dti,
                expected_headroom=exp_head,
                stress_headroom=stress_head,
                liquidity_reserve_headroom=liq_head,
                rank_position=None,
                ranking_score=None,
                ranking_breakdown=None,
                explanation=explanation,
            )
        )

    ranked_plans = rank_feasible_plans(evaluated, policy)

    feasible_count = sum(1 for p in ranked_plans if p.feasibility_status == FeasibilityStatus.FEASIBLE)
    infeasible_count = sum(1 for p in ranked_plans if p.feasibility_status == FeasibilityStatus.INFEASIBLE)
    insufficient_count = sum(1 for p in ranked_plans if p.feasibility_status == FeasibilityStatus.INSUFFICIENT_EVIDENCE)

    if feasible_count > 0:
        outcome = OptimizationOutcomeStatus.FEASIBLE_PLANS_FOUND
    elif insufficient_count > 0 and infeasible_count == 0:
        outcome = OptimizationOutcomeStatus.INSUFFICIENT_EVIDENCE
    else:
        outcome = OptimizationOutcomeStatus.NO_FEASIBLE_PLAN

    summary = build_run_summary(
        outcome_status=outcome,
        total_candidates=len(ranked_plans),
        feasible_count=feasible_count,
        infeasible_count=infeasible_count,
        insufficient_count=insufficient_count,
    )

    return OptimizationResult(
        policy_version=policy.policy_version,
        ranking_policy_version=policy.ranking_policy_version,
        outcome_status=outcome,
        currency=ctx.currency,
        total_candidates=len(ranked_plans),
        feasible_count=feasible_count,
        infeasible_count=infeasible_count,
        insufficient_evidence_count=insufficient_count,
        summary=summary,
        plans=ranked_plans,
        policy_snapshot=policy.to_dict(),
    )
