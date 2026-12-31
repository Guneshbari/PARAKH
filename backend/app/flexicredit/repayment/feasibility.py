"""Scenario-aware hard-constraint feasibility evaluator (Priority 6)."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional, Tuple

from app.flexicredit.repayment.models import (
    AmortizationResult,
    CandidateSpec,
    ConstraintCheckResult,
    FeasibilityStatus,
)
from app.flexicredit.repayment.policy import RepaymentOptimizerPolicy

_ZERO = Decimal("0.00")
_Q2 = Decimal("0.01")
_Q4 = Decimal("0.0001")


@dataclass(frozen=True)
class UpstreamFinancialContext:
    """Authoritative financial context extracted from persisted Priority 3 & 4 records."""

    applicant_segment: str
    currency: str
    p4_classification: str
    p4_evidence_sufficient: bool
    p4_max_sustainable_emi_expected: Optional[Decimal]
    p4_max_sustainable_emi_stress: Optional[Decimal]
    p4_required_minimum_liquidity_reserve: Optional[Decimal]
    p4_eligible_liquid_reserves: Optional[Decimal]
    essential_monthly_expenses: Optional[Decimal]
    existing_monthly_obligations: Optional[Decimal]
    reserve_replenishment_deduction: Optional[Decimal]
    expected_monthly_income: Optional[Decimal]
    stress_monthly_income: Optional[Decimal]
    optimistic_monthly_income: Optional[Decimal] = None
    income_timing_available: bool = True
    all_critical_verified: bool = True


def _q4(val: Decimal) -> Decimal:
    return val.quantize(_Q4, rounding=ROUND_HALF_UP)


def _q2(val: Decimal) -> Decimal:
    return val.quantize(_Q2, rounding=ROUND_HALF_UP)


def evaluate_candidate_feasibility(
    spec: CandidateSpec,
    amortization: AmortizationResult,
    ctx: UpstreamFinancialContext,
    policy: RepaymentOptimizerPolicy,
    *,
    max_acceptable_total_repayment: Optional[Decimal] = None,
    max_acceptable_total_interest: Optional[Decimal] = None,
    preferred_max_installment: Optional[Decimal] = None,
) -> Tuple[
    FeasibilityStatus,
    List[ConstraintCheckResult],
    Optional[Decimal],
    Optional[Decimal],
    Optional[Decimal],
    Optional[Decimal],
    Optional[Decimal],
    Optional[Decimal],
    Optional[Decimal],
]:
    """Evaluate all hard constraints across EXPECTED and STRESS scenarios."""
    checks: List[ConstraintCheckResult] = []
    i_monthly = amortization.monthly_equivalent_installment

    # 1. Schedule reconciliation
    checks.append(
        ConstraintCheckResult(
            code="SCHEDULE_RECONCILED",
            name="Amortization Schedule Reconciliation",
            passed=amortization.reconciled,
            is_missing_evidence=False,
            actual_value=str(amortization.reconciled),
            threshold_value="True",
            unit="boolean",
            message=(
                "Schedule principal and closing balance reconcile to 0.00."
                if amortization.reconciled
                else "Schedule failed principal/closing-balance reconciliation."
            ),
        )
    )

    # 2. Upstream Priority 4 evidence sufficiency
    p4_ev_ok = ctx.p4_evidence_sufficient and ctx.p4_classification != "INSUFFICIENT_EVIDENCE"
    checks.append(
        ConstraintCheckResult(
            code="UPSTREAM_EVIDENCE_SUFFICIENT",
            name="Priority 4 Evidence Sufficiency",
            passed=p4_ev_ok,
            is_missing_evidence=not p4_ev_ok,
            actual_value=ctx.p4_classification,
            threshold_value="evidence_sufficient=True",
            unit="classification",
            message=(
                "Priority 4 affordability evidence is sufficient."
                if p4_ev_ok
                else f"Upstream Priority 4 assessment reported {ctx.p4_classification}; missing or insufficient evidence."
            ),
        )
    )

    if policy.require_verified_evidence and not ctx.all_critical_verified:
        checks.append(
            ConstraintCheckResult(
                code="VERIFIED_EVIDENCE_REQUIRED",
                name="Verified Evidence Policy Gate",
                passed=False,
                is_missing_evidence=True,
                actual_value="False",
                threshold_value="True",
                unit="boolean",
                message="Policy requires verified critical income/expense/liquidity evidence.",
            )
        )

    # 3. Scenario income presence
    exp_inc_ok = ctx.expected_monthly_income is not None and ctx.expected_monthly_income > _ZERO
    stress_inc_ok = ctx.stress_monthly_income is not None and ctx.stress_monthly_income > _ZERO
    checks.append(
        ConstraintCheckResult(
            code="EXPECTED_INCOME_AVAILABLE",
            name="Expected Scenario Income Availability",
            passed=exp_inc_ok,
            is_missing_evidence=not exp_inc_ok,
            actual_value=str(ctx.expected_monthly_income) if ctx.expected_monthly_income is not None else None,
            threshold_value="> 0.00",
            unit=ctx.currency,
            message=(
                f"Expected monthly income is {ctx.expected_monthly_income} {ctx.currency}."
                if exp_inc_ok
                else "Expected scenario monthly income is missing or non-positive."
            ),
        )
    )
    checks.append(
        ConstraintCheckResult(
            code="STRESS_INCOME_AVAILABLE",
            name="Stress Scenario Income Availability",
            passed=stress_inc_ok,
            is_missing_evidence=not stress_inc_ok,
            actual_value=str(ctx.stress_monthly_income) if ctx.stress_monthly_income is not None else None,
            threshold_value="> 0.00",
            unit=ctx.currency,
            message=(
                f"Stress monthly income is {ctx.stress_monthly_income} {ctx.currency}."
                if stress_inc_ok
                else "Stress scenario monthly income is missing or non-positive."
            ),
        )
    )

    # 4. Priority 4 max sustainable EMI (Expected & Stress)
    if ctx.p4_max_sustainable_emi_expected is not None:
        exp_cap_ok = i_monthly <= ctx.p4_max_sustainable_emi_expected
        checks.append(
            ConstraintCheckResult(
                code="P4_MAX_EMI_EXPECTED",
                name="Priority 4 Expected Sustainable Capacity",
                passed=exp_cap_ok,
                is_missing_evidence=False,
                actual_value=str(i_monthly),
                threshold_value=str(ctx.p4_max_sustainable_emi_expected),
                unit=f"{ctx.currency}/month",
                message=(
                    f"Monthly-equivalent installment ({i_monthly}) is within Priority 4 expected cap ({ctx.p4_max_sustainable_emi_expected})."
                    if exp_cap_ok
                    else f"Monthly-equivalent installment ({i_monthly}) exceeds Priority 4 expected sustainable cap ({ctx.p4_max_sustainable_emi_expected})."
                ),
            )
        )
        expected_headroom = _q2(ctx.p4_max_sustainable_emi_expected - i_monthly)
    else:
        expected_headroom = None
        checks.append(
            ConstraintCheckResult(
                code="P4_MAX_EMI_EXPECTED",
                name="Priority 4 Expected Sustainable Capacity",
                passed=False,
                is_missing_evidence=True,
                actual_value=str(i_monthly),
                threshold_value=None,
                unit=f"{ctx.currency}/month",
                message="Priority 4 expected maximum sustainable EMI is unavailable.",
            )
        )

    if ctx.p4_max_sustainable_emi_stress is not None:
        stress_cap_ok = i_monthly <= ctx.p4_max_sustainable_emi_stress
        checks.append(
            ConstraintCheckResult(
                code="P4_MAX_EMI_STRESS",
                name="Priority 4 Stress Sustainable Capacity",
                passed=stress_cap_ok,
                is_missing_evidence=False,
                actual_value=str(i_monthly),
                threshold_value=str(ctx.p4_max_sustainable_emi_stress),
                unit=f"{ctx.currency}/month",
                message=(
                    f"Monthly-equivalent installment ({i_monthly}) is within Priority 4 stress cap ({ctx.p4_max_sustainable_emi_stress})."
                    if stress_cap_ok
                    else f"Monthly-equivalent installment ({i_monthly}) exceeds Priority 4 stress sustainable cap ({ctx.p4_max_sustainable_emi_stress})."
                ),
            )
        )
        stress_headroom = _q2(ctx.p4_max_sustainable_emi_stress - i_monthly)
    else:
        stress_headroom = None
        checks.append(
            ConstraintCheckResult(
                code="P4_MAX_EMI_STRESS",
                name="Priority 4 Stress Sustainable Capacity",
                passed=False,
                is_missing_evidence=True,
                actual_value=str(i_monthly),
                threshold_value=None,
                unit=f"{ctx.currency}/month",
                message="Priority 4 stress maximum sustainable EMI is unavailable.",
            )
        )

    # 5. Repayment burden & DTI ratios across EXPECTED and STRESS
    obligations = ctx.existing_monthly_obligations if ctx.existing_monthly_obligations is not None else _ZERO
    essential = ctx.essential_monthly_expenses if ctx.essential_monthly_expenses is not None else _ZERO
    replenish = ctx.reserve_replenishment_deduction if ctx.reserve_replenishment_deduction is not None else _ZERO

    exp_iti: Optional[Decimal] = None
    exp_dti: Optional[Decimal] = None
    if exp_inc_ok and ctx.expected_monthly_income is not None:
        exp_iti = _q4(i_monthly / ctx.expected_monthly_income)
        exp_dti = _q4((obligations + i_monthly) / ctx.expected_monthly_income)
        checks.append(
            ConstraintCheckResult(
                code="EXPECTED_INSTALLMENT_TO_INCOME",
                name="Expected Installment-to-Income Ratio",
                passed=exp_iti <= policy.max_installment_to_income_ratio,
                is_missing_evidence=False,
                actual_value=str(exp_iti),
                threshold_value=str(policy.max_installment_to_income_ratio),
                unit="ratio",
                message=(
                    f"Expected installment-to-income ({exp_iti}) <= {policy.max_installment_to_income_ratio}."
                    if exp_iti <= policy.max_installment_to_income_ratio
                    else f"Expected installment-to-income ({exp_iti}) exceeds limit ({policy.max_installment_to_income_ratio})."
                ),
            )
        )
        checks.append(
            ConstraintCheckResult(
                code="EXPECTED_TOTAL_DTI",
                name="Expected Total Debt-to-Income Ratio",
                passed=exp_dti <= policy.max_total_debt_to_income_ratio,
                is_missing_evidence=False,
                actual_value=str(exp_dti),
                threshold_value=str(policy.max_total_debt_to_income_ratio),
                unit="ratio",
                message=(
                    f"Expected total DTI ({exp_dti}) <= {policy.max_total_debt_to_income_ratio}."
                    if exp_dti <= policy.max_total_debt_to_income_ratio
                    else f"Expected total DTI ({exp_dti}) exceeds limit ({policy.max_total_debt_to_income_ratio})."
                ),
            )
        )

    stress_iti: Optional[Decimal] = None
    stress_dti: Optional[Decimal] = None
    if stress_inc_ok and ctx.stress_monthly_income is not None:
        stress_iti = _q4(i_monthly / ctx.stress_monthly_income)
        stress_dti = _q4((obligations + i_monthly) / ctx.stress_monthly_income)
        checks.append(
            ConstraintCheckResult(
                code="STRESS_INSTALLMENT_TO_INCOME",
                name="Stress Installment-to-Income Ratio",
                passed=stress_iti <= policy.max_installment_to_income_ratio,
                is_missing_evidence=False,
                actual_value=str(stress_iti),
                threshold_value=str(policy.max_installment_to_income_ratio),
                unit="ratio",
                message=(
                    f"Stress installment-to-income ({stress_iti}) <= {policy.max_installment_to_income_ratio}."
                    if stress_iti <= policy.max_installment_to_income_ratio
                    else f"Stress installment-to-income ({stress_iti}) exceeds limit ({policy.max_installment_to_income_ratio})."
                ),
            )
        )
        checks.append(
            ConstraintCheckResult(
                code="STRESS_TOTAL_DTI",
                name="Stress Total Debt-to-Income Ratio",
                passed=stress_dti <= policy.max_total_debt_to_income_ratio,
                is_missing_evidence=False,
                actual_value=str(stress_dti),
                threshold_value=str(policy.max_total_debt_to_income_ratio),
                unit="ratio",
                message=(
                    f"Stress total DTI ({stress_dti}) <= {policy.max_total_debt_to_income_ratio}."
                    if stress_dti <= policy.max_total_debt_to_income_ratio
                    else f"Stress total DTI ({stress_dti}) exceeds limit ({policy.max_total_debt_to_income_ratio})."
                ),
            )
        )

        # Effective stress residual after installment
        if ctx.essential_monthly_expenses is not None:
            stress_effective_residual = _q2(
                ctx.stress_monthly_income - essential - obligations - replenish - i_monthly
            )
            checks.append(
                ConstraintCheckResult(
                    code="STRESS_RESIDUAL_BUFFER",
                    name="Post-Installment Stress Residual Buffer",
                    passed=stress_effective_residual >= policy.min_post_installment_stress_residual,
                    is_missing_evidence=False,
                    actual_value=str(stress_effective_residual),
                    threshold_value=str(policy.min_post_installment_stress_residual),
                    unit=f"{ctx.currency}/month",
                    message=(
                        f"Stress residual after installment ({stress_effective_residual}) >= {policy.min_post_installment_stress_residual}."
                        if stress_effective_residual >= policy.min_post_installment_stress_residual
                        else f"Stress residual after installment ({stress_effective_residual}) falls below minimum buffer ({policy.min_post_installment_stress_residual})."
                    ),
                )
            )

    # 6. Liquidity reserve check
    liquidity_headroom: Optional[Decimal] = None
    if ctx.p4_eligible_liquid_reserves is not None and ctx.p4_required_minimum_liquidity_reserve is not None:
        liquidity_headroom = _q2(ctx.p4_eligible_liquid_reserves - ctx.p4_required_minimum_liquidity_reserve)
        if policy.require_strict_reserve_coverage:
            liq_ok = liquidity_headroom >= _ZERO
            checks.append(
                ConstraintCheckResult(
                    code="LIQUIDITY_RESERVE_COVERAGE",
                    name="Minimum Liquidity Reserve Coverage",
                    passed=liq_ok,
                    is_missing_evidence=False,
                    actual_value=str(ctx.p4_eligible_liquid_reserves),
                    threshold_value=str(ctx.p4_required_minimum_liquidity_reserve),
                    unit=ctx.currency,
                    message=(
                        f"Eligible liquid reserves ({ctx.p4_eligible_liquid_reserves}) meet required reserve ({ctx.p4_required_minimum_liquidity_reserve})."
                        if liq_ok
                        else f"Eligible liquid reserves ({ctx.p4_eligible_liquid_reserves}) are below required reserve ({ctx.p4_required_minimum_liquidity_reserve})."
                    ),
                )
            )
    elif policy.require_strict_reserve_coverage:
        checks.append(
            ConstraintCheckResult(
                code="LIQUIDITY_RESERVE_COVERAGE",
                name="Minimum Liquidity Reserve Coverage",
                passed=False,
                is_missing_evidence=True,
                actual_value=None,
                threshold_value=str(ctx.p4_required_minimum_liquidity_reserve) if ctx.p4_required_minimum_liquidity_reserve is not None else None,
                unit=ctx.currency,
                message="Eligible liquid reserves are missing for strict reserve coverage check.",
            )
        )

    # 7. Optional caller cost/installment caps
    if max_acceptable_total_repayment is not None:
        cap_rep_ok = amortization.total_repayment <= max_acceptable_total_repayment
        checks.append(
            ConstraintCheckResult(
                code="CALLER_MAX_TOTAL_REPAYMENT",
                name="Maximum Acceptable Total Repayment",
                passed=cap_rep_ok,
                is_missing_evidence=False,
                actual_value=str(amortization.total_repayment),
                threshold_value=str(max_acceptable_total_repayment),
                unit=ctx.currency,
                message=(
                    f"Total repayment ({amortization.total_repayment}) <= limit ({max_acceptable_total_repayment})."
                    if cap_rep_ok
                    else f"Total repayment ({amortization.total_repayment}) exceeds caller limit ({max_acceptable_total_repayment})."
                ),
            )
        )

    if max_acceptable_total_interest is not None:
        cap_int_ok = amortization.total_interest <= max_acceptable_total_interest
        checks.append(
            ConstraintCheckResult(
                code="CALLER_MAX_TOTAL_INTEREST",
                name="Maximum Acceptable Total Interest",
                passed=cap_int_ok,
                is_missing_evidence=False,
                actual_value=str(amortization.total_interest),
                threshold_value=str(max_acceptable_total_interest),
                unit=ctx.currency,
                message=(
                    f"Total interest ({amortization.total_interest}) <= limit ({max_acceptable_total_interest})."
                    if cap_int_ok
                    else f"Total interest ({amortization.total_interest}) exceeds caller limit ({max_acceptable_total_interest})."
                ),
            )
        )

    if preferred_max_installment is not None:
        cap_inst_ok = amortization.periodic_installment <= preferred_max_installment
        checks.append(
            ConstraintCheckResult(
                code="CALLER_MAX_INSTALLMENT",
                name="Preferred Maximum Installment",
                passed=cap_inst_ok,
                is_missing_evidence=False,
                actual_value=str(amortization.periodic_installment),
                threshold_value=str(preferred_max_installment),
                unit=ctx.currency,
                message=(
                    f"Periodic installment ({amortization.periodic_installment}) <= limit ({preferred_max_installment})."
                    if cap_inst_ok
                    else f"Periodic installment ({amortization.periodic_installment}) exceeds caller limit ({preferred_max_installment})."
                ),
            )
        )

    # Classification rule:
    # Any confirmed non-evidence hard-constraint violation => INFEASIBLE
    # Else any missing mandatory evidence => INSUFFICIENT_EVIDENCE
    # Else => FEASIBLE
    has_confirmed_violation = any((not c.passed) and (not c.is_missing_evidence) for c in checks)
    has_missing_evidence = any((not c.passed) and c.is_missing_evidence for c in checks)

    if has_confirmed_violation:
        status = FeasibilityStatus.INFEASIBLE
    elif has_missing_evidence:
        status = FeasibilityStatus.INSUFFICIENT_EVIDENCE
    else:
        status = FeasibilityStatus.FEASIBLE

    return (
        status,
        checks,
        exp_iti,
        stress_iti,
        exp_dti,
        stress_dti,
        expected_headroom,
        stress_headroom,
        liquidity_headroom,
    )
