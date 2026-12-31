"""Pure deterministic composer for Fixed-vs-Variable Comparison & Explainable Reports (Priority 5)."""
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from app.flexicredit.normalization import DEFAULT_BUSINESS_TIMEZONE

REPORT_CONTRACT_VERSION = "flexicredit-report/v1.0.0"


def _fmt_dec(val: Any) -> Optional[str]:
    if val is None:
        return None
    return str(val)


def build_comparison_report_payload(
    *,
    applicant_profile_id: str,
    applicant_segment: str,
    is_synthetic: bool,
    income_summary: Optional[Dict[str, Any]],
    simulation_run: Optional[Dict[str, Any]],
    affordability_assessment: Optional[Dict[str, Any]],
    generated_at: Optional[datetime] = None,
    business_timezone: str = DEFAULT_BUSINESS_TIMEZONE,
) -> Dict[str, Any]:
    """Compose a canonical comparison and explainable report payload from persisted P2/P3/P4 records.

    Never recalculates or overrides the persisted Priority 4 affordability classification.
    Never fabricates missing income, expenses, obligations, or liquidity.
    """
    gen_dt = generated_at or datetime.now(timezone.utc)
    if gen_dt.tzinfo is None:
        gen_dt = gen_dt.replace(tzinfo=timezone.utc)

    sim_payload = (simulation_run or {}).get("result_payload") or {}
    sim_scenarios = sim_payload.get("scenarios") or {}
    fixed_baseline = sim_payload.get("fixed_monthly_income_baseline") or {}
    hist_summary = sim_payload.get("historical_summary") or {}

    p2_primary = (income_summary or {}).get("primary_summary") or {}
    currency = (
        (affordability_assessment or {}).get("currency")
        or (simulation_run or {}).get("currency")
        or (income_summary or {}).get("primary_currency")
        or "INR"
    )

    aff_breakdown = (affordability_assessment or {}).get("scenario_breakdown") or {}
    exp_row = aff_breakdown.get("EXPECTED") or {}
    str_row = aff_breakdown.get("STRESS") or {}
    opt_row = aff_breakdown.get("OPTIMISTIC") or {}

    # Fixed vs Variable comparison block
    fixed_monthly = (
        fixed_baseline.get("monthly_amount")
        or (simulation_run or {}).get("fixed_baseline_monthly")
    )
    fixed_vs_variable = {
        "fixed_baseline_monthly": _fmt_dec(fixed_monthly),
        "fixed_baseline_method": fixed_baseline.get("method"),
        "fixed_baseline_label": fixed_baseline.get(
            "label", "FIXED_MONTHLY_INCOME_BASELINE (Comparison Only — Not Guaranteed)"
        ),
        "observed_variable_net_settled": p2_primary.get("net_settled_income") or hist_summary.get("net_settled_income"),
        "observed_weekly_mean": hist_summary.get("weekly_mean"),
        "observed_weekly_median": hist_summary.get("weekly_median"),
        "observed_weekly_cv": hist_summary.get("weekly_cv"),
        "optimistic_monthly_income": (
            opt_row.get("monthly_income")
            or sim_scenarios.get("OPTIMISTIC", {}).get("average_monthly_projected_earned")
        ),
        "expected_monthly_income": (
            exp_row.get("monthly_income")
            or sim_scenarios.get("EXPECTED", {}).get("average_monthly_projected_earned")
        ),
        "stress_monthly_income": (
            str_row.get("monthly_income")
            or sim_scenarios.get("STRESS", {}).get("average_monthly_projected_earned")
        ),
        "expected_residual_income": exp_row.get("effective_residual_income"),
        "stress_residual_income": str_row.get("effective_residual_income"),
        "essential_monthly_expenses": exp_row.get("essential_monthly_expenses"),
        "discretionary_monthly_expenses": exp_row.get("discretionary_monthly_expenses"),
        "existing_monthly_obligations": exp_row.get("existing_monthly_obligations"),
        "eligible_liquid_reserves": (affordability_assessment or {}).get("eligible_liquid_reserves"),
        "required_minimum_liquidity_reserve": (affordability_assessment or {}).get("required_minimum_liquidity_reserve"),
        "max_sustainable_emi_expected": (affordability_assessment or {}).get("max_sustainable_emi_expected"),
        "max_sustainable_emi_stress": (affordability_assessment or {}).get("max_sustainable_emi_stress"),
        "proposed_emi": (affordability_assessment or {}).get("proposed_emi"),
        "affordability_classification": (affordability_assessment or {}).get("classification"),
    }

    # Positive & negative drivers derived strictly from persisted outputs
    positive_drivers: List[str] = []
    negative_drivers: List[str] = []

    if p2_primary.get("meaningful_source_count", 0) >= 2:
        positive_drivers.append(
            f"Diversified income across {p2_primary['meaningful_source_count']} meaningful sources."
        )
    elif p2_primary.get("single_source_dependency_flag"):
        negative_drivers.append(
            f"Single-source dependency: largest source contributes {p2_primary.get('largest_source_contribution_pct')}%."
        )

    if exp_row.get("is_affordable"):
        positive_drivers.append(
            f"Expected residual income ({currency} {exp_row.get('effective_residual_income')}) supports proposed EMI."
        )
    elif exp_row:
        for reason in exp_row.get("breach_reasons", []):
            negative_drivers.append(f"Expected scenario: {reason}")

    if str_row and str_row.get("is_affordable"):
        positive_drivers.append(
            f"Stress-resilient capacity: sustainable up to {currency} {str_row.get('max_sustainable_emi')} under stress."
        )
    elif str_row:
        for reason in str_row.get("breach_reasons", []):
            negative_drivers.append(f"Stress scenario: {reason}")

    if p2_primary.get("data_quality_warnings"):
        for w in p2_primary["data_quality_warnings"]:
            negative_drivers.append(f"Data notice ({w.get('code')}): {w.get('message')}")

    limitations: List[str] = []
    if affordability_assessment and affordability_assessment.get("limitations"):
        limitations.extend(affordability_assessment["limitations"])
    if sim_payload.get("limitations"):
        for lim in sim_payload["limitations"]:
            if lim not in limitations:
                limitations.append(lim)
    limitations.append(
        "Affordability assessment is a deterministic repayment-capacity evaluation and is strictly distinct from credit-risk probability (PD) or loan approval."
    )

    return {
        "report_contract_version": REPORT_CONTRACT_VERSION,
        "title": "CREDORA FlexiCredit — Fixed vs. Variable Income & Affordability Report",
        "generated_at_utc": gen_dt.isoformat(),
        "business_timezone": business_timezone,
        "applicant_reference": applicant_profile_id,
        "applicant_segment": applicant_segment,
        "is_synthetic_demo": is_synthetic,
        "synthetic_label": "SYNTHETIC_TEST_DATA (Demonstration Only)" if is_synthetic else "APPLICANT_SUBMITTED_EVIDENCE",
        "currency": currency,
        "source_identifiers": {
            "simulation_run_id": (simulation_run or {}).get("id"),
            "simulation_created_at": (simulation_run or {}).get("created_at"),
            "simulation_engine_version": (simulation_run or {}).get("engine_version"),
            "simulation_assumption_version": (simulation_run or {}).get("assumption_version"),
            "affordability_assessment_id": (affordability_assessment or {}).get("id"),
            "affordability_created_at": (affordability_assessment or {}).get("created_at"),
            "affordability_policy_version": (affordability_assessment or {}).get("policy_version"),
        },
        "income_profile_summary": {
            "recurrence_classification": (income_summary or {}).get("recurrence_classification"),
            "recurrence_rationale": (income_summary or {}).get("recurrence_rationale"),
            "distinct_active_source_count": (income_summary or {}).get("distinct_active_source_count"),
            "verified_source_count": (income_summary or {}).get("verified_source_count"),
            "pending_payout_amount": p2_primary.get("pending_payout_amount"),
            "delayed_payout_amount": p2_primary.get("delayed_payout_amount"),
            "weekly_totals": p2_primary.get("weekly_totals", []),
            "monthly_totals": p2_primary.get("monthly_totals", []),
            "source_breakdown": p2_primary.get("source_breakdown", []),
        },
        "fixed_vs_variable_comparison": fixed_vs_variable,
        "scenarios": {
            "OPTIMISTIC": sim_scenarios.get("OPTIMISTIC"),
            "EXPECTED": sim_scenarios.get("EXPECTED"),
            "STRESS": sim_scenarios.get("STRESS"),
        },
        "affordability": affordability_assessment,
        "explainability": {
            "classification": (affordability_assessment or {}).get("classification"),
            "classification_explanation": (affordability_assessment or {}).get("explanation"),
            "positive_drivers": positive_drivers,
            "negative_drivers": negative_drivers,
            "evidence_sufficient": (affordability_assessment or {}).get("evidence_sufficient"),
            "data_sufficiency": (simulation_run or {}).get("data_sufficiency"),
            "confidence_label": (simulation_run or {}).get("confidence_label"),
        },
        "methodology_summary": (
            "1) Priority 2 consolidates multi-source settled cashflow separately from pending/delayed/reversed payouts. "
            "2) Priority 3 projects Optimistic, Expected, and Stress income alongside a Fixed-Monthly Baseline. "
            "3) Priority 4 (credora-affordability-v1.0.0) evaluates residual income after essential expenses, existing "
            "obligations, and minimum liquidity reserve safeguards without conflating capacity with default probability."
        ),
        "limitations": limitations,
    }
