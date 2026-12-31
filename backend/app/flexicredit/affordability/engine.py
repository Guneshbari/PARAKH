"""Deterministic, explainable affordability calculation engine (Priority 4)."""
import enum
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

from app.flexicredit.affordability.policy import (
    AffordabilityAssumptions,
    get_default_affordability_assumptions,
)
from app.flexicredit.normalization import quantize_money, validate_currency

_ZERO = Decimal("0.00")
_Q2 = Decimal("0.01")
_Q4 = Decimal("0.0001")


class AffordabilityClassification(str, enum.Enum):
    """Four canonical FlexiCredit affordability classifications."""

    AFFORDABLE_ALL_SCENARIOS = "AFFORDABLE_ALL_SCENARIOS"
    EXPECTED_AFFORDABLE_STRESS_VULNERABLE = "EXPECTED_AFFORDABLE_STRESS_VULNERABLE"
    UNAFFORDABLE_EXPECTED = "UNAFFORDABLE_EXPECTED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


def _evaluate_scenario_capacity(
    scenario_name: str,
    monthly_income: Decimal,
    essential_expenses: Decimal,
    discretionary_expenses: Decimal,
    existing_obligations: Decimal,
    proposed_emi: Decimal,
    reserve_replenishment_deduction: Decimal,
    assumptions: AffordabilityAssumptions,
) -> Dict[str, Any]:
    """Compute scenario-specific residual income, max sustainable EMI, and safeguard checks."""
    residual_after_essential = (monthly_income - essential_expenses - existing_obligations).quantize(
        _Q2, rounding=ROUND_HALF_UP
    )
    effective_residual = (residual_after_essential - reserve_replenishment_deduction).quantize(
        _Q2, rounding=ROUND_HALF_UP
    )

    # Cap 1: repayment-to-residual safeguard
    cap_residual = (
        max(_ZERO, effective_residual) * assumptions.max_repayment_to_residual_ratio
    ).quantize(_Q2, rounding=ROUND_HALF_UP)

    # Cap 2: total debt-to-income safeguard
    max_total_debt = (monthly_income * assumptions.max_total_debt_to_income_ratio).quantize(
        _Q2, rounding=ROUND_HALF_UP
    )
    cap_dti = max(_ZERO, max_total_debt - existing_obligations).quantize(_Q2, rounding=ROUND_HALF_UP)

    max_sustainable_emi = min(cap_residual, cap_dti)

    if monthly_income > _ZERO:
        total_dti = ((existing_obligations + proposed_emi) / monthly_income).quantize(
            _Q4, rounding=ROUND_HALF_UP
        )
    else:
        total_dti = None

    breach_reasons: List[str] = []
    if monthly_income <= _ZERO:
        breach_reasons.append("Scenario monthly income is zero or negative.")
    if effective_residual <= _ZERO:
        breach_reasons.append(
            f"Effective residual income ({effective_residual}) after essential expenses, "
            f"obligations, and reserve replenishment is non-positive."
        )
    if proposed_emi > max_sustainable_emi:
        breach_reasons.append(
            f"Proposed EMI ({proposed_emi}) exceeds maximum sustainable EMI ({max_sustainable_emi})."
        )
    if total_dti is not None and total_dti > assumptions.max_total_debt_to_income_ratio:
        breach_reasons.append(
            f"Total debt-to-income ratio ({total_dti}) exceeds safeguard "
            f"({assumptions.max_total_debt_to_income_ratio})."
        )

    is_affordable = len(breach_reasons) == 0

    return {
        "scenario": scenario_name,
        "monthly_income": str(monthly_income),
        "essential_monthly_expenses": str(essential_expenses),
        "discretionary_monthly_expenses": str(discretionary_expenses),
        "existing_monthly_obligations": str(existing_obligations),
        "reserve_replenishment_deduction": str(reserve_replenishment_deduction),
        "residual_after_essential_and_debt": str(residual_after_essential),
        "effective_residual_income": str(effective_residual),
        "max_sustainable_emi": str(max_sustainable_emi),
        "proposed_emi": str(proposed_emi),
        "total_debt_to_income_ratio": str(total_dti) if total_dti is not None else None,
        "is_affordable": is_affordable,
        "breach_reasons": breach_reasons,
    }


def evaluate_affordability(
    *,
    applicant_segment: str,
    currency: str,
    proposed_emi: Decimal,
    scenario_monthly_incomes: Dict[str, Optional[Decimal]],
    essential_monthly_expenses: Optional[Decimal],
    discretionary_monthly_expenses: Optional[Decimal],
    existing_monthly_obligations: Optional[Decimal],
    eligible_liquid_reserves: Optional[Decimal],
    income_evidence_sufficient: bool,
    expense_evidence_sufficient: bool,
    liquidity_evidence_fresh: bool,
    all_critical_verified: bool = True,
    evidence_notes: Optional[List[str]] = None,
    assumptions_overrides: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Deterministic affordability evaluation across OPTIMISTIC, EXPECTED, and STRESS scenarios.

    Never conflates affordability with credit-risk probability or loan approval.
    Never converts INSUFFICIENT_EVIDENCE into UNAFFORDABLE_EXPECTED.
    """
    cur = validate_currency(currency)
    emi = quantize_money(proposed_emi)
    if emi <= _ZERO:
        raise ValueError("proposed_emi must be strictly positive.")

    assumptions = get_default_affordability_assumptions(assumptions_overrides)

    missing_or_insufficient: List[str] = list(evidence_notes or [])
    if not income_evidence_sufficient:
        missing_or_insufficient.append("Income evidence is missing or insufficient for reliable capacity estimation.")
    if essential_monthly_expenses is None or not expense_evidence_sufficient:
        missing_or_insufficient.append("Essential recurring monthly expense evidence is missing or insufficient.")
    if existing_monthly_obligations is None:
        missing_or_insufficient.append("Existing monthly debt obligations have not been declared.")
    if eligible_liquid_reserves is None or not liquidity_evidence_fresh:
        missing_or_insufficient.append(
            f"Fresh liquidity evidence (within {assumptions.max_liquidity_age_days} days) is missing or stale."
        )
    if assumptions.require_verified_evidence and not all_critical_verified:
        missing_or_insufficient.append("Critical financial evidence lacks independent verification.")

    for key in ("OPTIMISTIC", "EXPECTED", "STRESS"):
        if scenario_monthly_incomes.get(key) is None:
            missing_or_insufficient.append(f"Missing {key} scenario monthly income estimate.")

    # Strict sufficiency gate: return INSUFFICIENT_EVIDENCE without fabricating missing values
    if (
        not income_evidence_sufficient
        or essential_monthly_expenses is None
        or not expense_evidence_sufficient
        or existing_monthly_obligations is None
        or eligible_liquid_reserves is None
        or not liquidity_evidence_fresh
        or (assumptions.require_verified_evidence and not all_critical_verified)
        or any(scenario_monthly_incomes.get(k) is None for k in ("OPTIMISTIC", "EXPECTED", "STRESS"))
    ):
        return {
            "policy_version": assumptions.policy_version,
            "applicant_segment": applicant_segment,
            "currency": cur,
            "proposed_emi": str(emi),
            "classification": AffordabilityClassification.INSUFFICIENT_EVIDENCE.value,
            "evidence_sufficient": False,
            "max_sustainable_emi_expected": None,
            "max_sustainable_emi_stress": None,
            "required_minimum_liquidity_reserve": None,
            "eligible_liquid_reserves": str(quantize_money(eligible_liquid_reserves)) if eligible_liquid_reserves is not None else None,
            "liquidity_shortfall": None,
            "scenario_results": {},
            "missing_or_insufficient_reasons": missing_or_insufficient,
            "explanation": (
                "Affordability could not be reliably determined (INSUFFICIENT_EVIDENCE): "
                + "; ".join(missing_or_insufficient)
            ),
            "assumptions": assumptions.to_dict(),
            "limitations": [
                "Affordability assessment is a deterministic cashflow capacity calculation, NOT a credit-risk probability or loan approval.",
                "Missing or stale evidence is never silently treated as zero expenses or zero debt.",
            ],
        }

    ess = quantize_money(essential_monthly_expenses)
    disc = quantize_money(discretionary_monthly_expenses or _ZERO)
    debt = quantize_money(existing_monthly_obligations)
    liq = quantize_money(eligible_liquid_reserves)

    if ess < _ZERO or disc < _ZERO or debt < _ZERO or liq < _ZERO:
        raise ValueError("Expenses, obligations, and liquid reserves must be non-negative.")

    required_reserve = ((ess + debt) * assumptions.min_liquidity_reserve_months).quantize(
        _Q2, rounding=ROUND_HALF_UP
    )
    liquidity_shortfall = max(_ZERO, required_reserve - liq).quantize(_Q2, rounding=ROUND_HALF_UP)
    reserve_deduction = (
        (liquidity_shortfall / assumptions.reserve_replenishment_months).quantize(
            _Q2, rounding=ROUND_HALF_UP
        )
        if liquidity_shortfall > _ZERO
        else _ZERO
    )

    scenario_results: Dict[str, Dict[str, Any]] = {}
    for stype in ("OPTIMISTIC", "EXPECTED", "STRESS"):
        inc_val = quantize_money(scenario_monthly_incomes[stype])  # type: ignore[arg-type]
        if inc_val < _ZERO:
            raise ValueError(f"{stype} scenario monthly income cannot be negative.")
        scenario_results[stype] = _evaluate_scenario_capacity(
            scenario_name=stype,
            monthly_income=inc_val,
            essential_expenses=ess,
            discretionary_expenses=disc,
            existing_obligations=debt,
            proposed_emi=emi,
            reserve_replenishment_deduction=reserve_deduction,
            assumptions=assumptions,
        )

    opt_ok = scenario_results["OPTIMISTIC"]["is_affordable"]
    exp_ok = scenario_results["EXPECTED"]["is_affordable"]
    str_ok = scenario_results["STRESS"]["is_affordable"]

    if exp_ok and str_ok and opt_ok:
        classification = AffordabilityClassification.AFFORDABLE_ALL_SCENARIOS
        summary_msg = (
            f"Proposed EMI ({cur} {emi}) is within sustainable repayment capacity across "
            "OPTIMISTIC, EXPECTED, and STRESS scenarios."
        )
    elif exp_ok and not str_ok:
        classification = AffordabilityClassification.EXPECTED_AFFORDABLE_STRESS_VULNERABLE
        summary_msg = (
            f"Proposed EMI ({cur} {emi}) is affordable under EXPECTED conditions "
            f"(max sustainable {cur} {scenario_results['EXPECTED']['max_sustainable_emi']}), "
            f"but breaches safeguards under STRESS: "
            + "; ".join(scenario_results["STRESS"]["breach_reasons"])
        )
    else:
        classification = AffordabilityClassification.UNAFFORDABLE_EXPECTED
        summary_msg = (
            f"Proposed EMI ({cur} {emi}) exceeds sustainable capacity under EXPECTED conditions: "
            + "; ".join(scenario_results["EXPECTED"]["breach_reasons"])
        )

    return {
        "policy_version": assumptions.policy_version,
        "applicant_segment": applicant_segment,
        "currency": cur,
        "proposed_emi": str(emi),
        "classification": classification.value,
        "evidence_sufficient": True,
        "max_sustainable_emi_expected": scenario_results["EXPECTED"]["max_sustainable_emi"],
        "max_sustainable_emi_stress": scenario_results["STRESS"]["max_sustainable_emi"],
        "required_minimum_liquidity_reserve": str(required_reserve),
        "eligible_liquid_reserves": str(liq),
        "liquidity_shortfall": str(liquidity_shortfall),
        "scenario_results": scenario_results,
        "missing_or_insufficient_reasons": missing_or_insufficient,
        "explanation": summary_msg,
        "assumptions": assumptions.to_dict(),
        "limitations": [
            "Affordability assessment is a deterministic capacity calculation, NOT a credit-risk probability or loan approval decision.",
            "Stress-scenario capacity uses simulated income assumptions and does not represent guaranteed future cashflows.",
        ],
    }
