"""Deterministic student financial summary and alternative credit assessment engine.

Strictly separate from the gig-worker telemetry pipeline and LightGBM model.
Never requires gig-worker telemetry features, active working days, or payout counts.
Never penalizes absent conventional credit history.
"""
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.assessment.schemas import AssessmentResult
from app.models.assessment import RiskLevel
from app.models.student import (
    EvidenceProvenance,
    ExpenseCategory,
    FundingFrequency,
    FundingSourceType,
    StudentExpenseRecord,
    StudentFundingRecord,
    StudentLiquidityRecord,
    StudentProfile,
    VerificationStatus,
)

STUDENT_ENGINE_NAME = "credora-student-deterministic"
STUDENT_ENGINE_VERSION = "1.0.0"

_Q2 = Decimal("0.01")
_Q4 = Decimal("0.0001")

_FREQUENCY_TO_MONTHLY_FACTOR: Dict[FundingFrequency, Decimal] = {
    FundingFrequency.ONE_TIME: Decimal("0"),
    FundingFrequency.WEEKLY: Decimal("52") / Decimal("12"),
    FundingFrequency.MONTHLY: Decimal("1"),
    FundingFrequency.QUARTERLY: Decimal("1") / Decimal("3"),
    FundingFrequency.SEMESTER: Decimal("1") / Decimal("6"),
    FundingFrequency.ANNUAL: Decimal("1") / Decimal("12"),
}

_PROVENANCE_WEIGHT: Dict[EvidenceProvenance, Decimal] = {
    EvidenceProvenance.INDEPENDENTLY_VERIFIED: Decimal("1.0"),
    EvidenceProvenance.DOCUMENT_UPLOADED: Decimal("0.72"),
    EvidenceProvenance.SYNTHETIC_TEST_DATA: Decimal("0.65"),
    EvidenceProvenance.SELF_DECLARED: Decimal("0.45"),
}


def normalize_to_monthly(amount: Decimal, frequency: FundingFrequency) -> Decimal:
    """Normalize a recurring amount to its comparable monthly equivalent.

    ONE_TIME amounts strictly return Decimal('0.00') so they are never counted
    as recurring monthly income.
    """
    amt = Decimal(str(amount))
    factor = _FREQUENCY_TO_MONTHLY_FACTOR.get(frequency, Decimal("0"))
    return (amt * factor).quantize(_Q2, rounding=ROUND_HALF_UP)


def is_funding_record_currently_active(
    record: StudentFundingRecord,
    as_of: Optional[date] = None,
) -> bool:
    """Determine if a funding record should be included in active recurring calculations."""
    if not record.is_active:
        return False
    if record.payment_status and record.payment_status.upper() == "ENDED":
        return False
    ref_date = as_of or date.today()
    if record.end_date and record.end_date < ref_date:
        return False
    if record.start_date and record.start_date > ref_date:
        return False
    return True


def _estimate_continuity_score(record: StudentFundingRecord, ref_date: date) -> Decimal:
    """Estimate a 0..1 continuity score for a single active recurring funding source."""
    explicit = (record.expected_continuity or "").upper().strip()
    if explicit == "HIGH":
        base = Decimal("0.90")
    elif explicit == "MEDIUM":
        base = Decimal("0.65")
    elif explicit == "LOW":
        base = Decimal("0.35")
    elif record.source_type in (FundingSourceType.SCHOLARSHIP, FundingSourceType.GRANT):
        base = Decimal("0.80")
    elif record.source_type in (FundingSourceType.INTERNSHIP_STIPEND, FundingSourceType.PART_TIME_INCOME):
        base = Decimal("0.70")
    elif record.source_type == FundingSourceType.FAMILY_SUPPORT:
        # Never assume family support is guaranteed or permanent without evidence
        base = Decimal("0.55")
    else:
        base = Decimal("0.50")

    if record.end_date:
        days_remaining = (record.end_date - ref_date).days
        if days_remaining < 30:
            base = min(base, Decimal("0.30"))
        elif days_remaining < 90:
            base = min(base, Decimal("0.55"))
        elif days_remaining >= 180:
            base = min(Decimal("0.95"), base + Decimal("0.08"))

    if record.verification_status == VerificationStatus.VERIFIED:
        base = min(Decimal("1.00"), base + Decimal("0.08"))
    elif record.verification_status == VerificationStatus.REJECTED:
        base = Decimal("0.10")

    return base.quantize(_Q4, rounding=ROUND_HALF_UP)


def compute_student_financial_summary(
    student_profile: StudentProfile,
    funding_records: Sequence[StudentFundingRecord],
    expense_records: Sequence[StudentExpenseRecord],
    liquidity_records: Sequence[StudentLiquidityRecord],
    as_of: Optional[date] = None,
) -> Dict[str, Any]:
    """Compute reproducible monthly financial metrics from normalized student records."""
    ref_date = as_of or date.today()

    earned_monthly = Decimal("0.00")
    scholarship_grant_monthly = Decimal("0.00")
    family_support_monthly = Decimal("0.00")
    other_recurring_monthly = Decimal("0.00")
    one_time_total = Decimal("0.00")

    active_source_monthly: List[Tuple[StudentFundingRecord, Decimal]] = []
    provenance_breakdown: Dict[str, int] = {
        p.value: 0 for p in EvidenceProvenance
    }

    for rec in funding_records:
        prov_key = rec.evidence_provenance.value if rec.evidence_provenance else EvidenceProvenance.SELF_DECLARED.value
        provenance_breakdown[prov_key] = provenance_breakdown.get(prov_key, 0) + 1

        if rec.frequency == FundingFrequency.ONE_TIME:
            if rec.is_active:
                one_time_total += Decimal(str(rec.amount))
            continue

        if not is_funding_record_currently_active(rec, as_of=ref_date):
            continue

        monthly = normalize_to_monthly(rec.amount, rec.frequency)
        if monthly <= 0:
            continue

        active_source_monthly.append((rec, monthly))

        if rec.source_type in (FundingSourceType.INTERNSHIP_STIPEND, FundingSourceType.PART_TIME_INCOME):
            earned_monthly += monthly
        elif rec.source_type in (FundingSourceType.SCHOLARSHIP, FundingSourceType.GRANT):
            scholarship_grant_monthly += monthly
        elif rec.source_type == FundingSourceType.FAMILY_SUPPORT:
            family_support_monthly += monthly
        else:
            other_recurring_monthly += monthly

    total_recurring = (
        earned_monthly + scholarship_grant_monthly + family_support_monthly + other_recurring_monthly
    ).quantize(_Q2, rounding=ROUND_HALF_UP)

    living_monthly = Decimal("0.00")
    education_monthly = Decimal("0.00")
    debt_monthly = Decimal("0.00")
    other_expenses_monthly = Decimal("0.00")

    for exp in expense_records:
        prov_key = exp.evidence_provenance.value if exp.evidence_provenance else EvidenceProvenance.SELF_DECLARED.value
        provenance_breakdown[prov_key] = provenance_breakdown.get(prov_key, 0) + 1

        if exp.frequency == FundingFrequency.ONE_TIME:
            continue
        monthly = normalize_to_monthly(exp.amount, exp.frequency)
        if exp.category == ExpenseCategory.LIVING:
            living_monthly += monthly
        elif exp.category == ExpenseCategory.EDUCATION:
            education_monthly += monthly
        elif exp.category == ExpenseCategory.LOAN_REPAYMENT or exp.is_debt_obligation:
            debt_monthly += monthly
        else:
            other_expenses_monthly += monthly

    total_monthly_expenses = (
        living_monthly + education_monthly + debt_monthly + other_expenses_monthly
    ).quantize(_Q2, rounding=ROUND_HALF_UP)

    monthly_disposable = (total_recurring - total_monthly_expenses).quantize(_Q2, rounding=ROUND_HALF_UP)

    # Savings / liquid reserves are strictly NEVER added to recurring monthly income
    total_liquid_reserves = Decimal("0.00")
    for liq in liquidity_records:
        prov_key = liq.evidence_provenance.value if liq.evidence_provenance else EvidenceProvenance.SELF_DECLARED.value
        provenance_breakdown[prov_key] = provenance_breakdown.get(prov_key, 0) + 1
        total_liquid_reserves += Decimal(str(liq.balance))
    total_liquid_reserves = total_liquid_reserves.quantize(_Q2, rounding=ROUND_HALF_UP)

    expense_coverage_ratio: Optional[Decimal] = None
    if total_monthly_expenses > 0:
        expense_coverage_ratio = (total_recurring / total_monthly_expenses).quantize(_Q4, rounding=ROUND_HALF_UP)

    obligation_ratio: Optional[Decimal] = None
    if total_recurring > 0:
        obligation_ratio = (debt_monthly / total_recurring).quantize(_Q4, rounding=ROUND_HALF_UP)

    liquidity_buffer_months: Optional[Decimal] = None
    if total_monthly_expenses > 0:
        liquidity_buffer_months = (total_liquid_reserves / total_monthly_expenses).quantize(_Q2, rounding=ROUND_HALF_UP)

    # Herfindahl-Hirschman Index across active recurring funding sources (1.0 = single source)
    funding_concentration: Optional[Decimal] = None
    if total_recurring > 0 and active_source_monthly:
        hhi = sum(((m / total_recurring) ** 2 for _, m in active_source_monthly), Decimal("0"))
        funding_concentration = hhi.quantize(_Q4, rounding=ROUND_HALF_UP)

    # Weighted continuity score
    continuity_score: Optional[Decimal] = None
    if total_recurring > 0 and active_source_monthly:
        weighted_sum = sum(
            (_estimate_continuity_score(rec, ref_date) * m for rec, m in active_source_monthly),
            Decimal("0"),
        )
        continuity_score = (weighted_sum / total_recurring).quantize(_Q4, rounding=ROUND_HALF_UP)

    # Evidence completeness & missing information
    missing_info: List[str] = []
    completeness_points = 0
    total_points = 5

    if student_profile.institution_name and student_profile.course_or_programme:
        completeness_points += 1
    else:
        missing_info.append("Academic institution and programme details")

    if active_source_monthly:
        completeness_points += 1
    else:
        missing_info.append("At least one active recurring funding or income source")

    if len(expense_records) > 0:
        completeness_points += 1
    else:
        missing_info.append("Monthly living and education expenses")

    if len(liquidity_records) > 0:
        completeness_points += 1
    else:
        missing_info.append("Savings or liquid financial reserve balance")

    all_records_count = len(funding_records) + len(expense_records) + len(liquidity_records)
    if all_records_count > 0:
        weighted_prov = Decimal("0")
        for rec in list(funding_records) + list(expense_records) + list(liquidity_records):
            p = rec.evidence_provenance or EvidenceProvenance.SELF_DECLARED
            weighted_prov += _PROVENANCE_WEIGHT.get(p, Decimal("0.45"))
        avg_prov = weighted_prov / Decimal(str(all_records_count))
        if avg_prov >= Decimal("0.68"):
            completeness_points += 1
        else:
            missing_info.append("Supporting documents or independent verification for self-declared entries")
    else:
        avg_prov = Decimal("0")
        missing_info.append("Supporting financial records")

    profile_completion_percent = int(round((completeness_points / total_points) * 100))
    evidence_completeness_score = (
        Decimal(str(completeness_points)) / Decimal(str(total_points)) * Decimal("0.7")
        + avg_prov * Decimal("0.3")
    ).quantize(_Q4, rounding=ROUND_HALF_UP)

    return {
        "student_profile_id": student_profile.id,
        "total_monthly_recurring_support": total_recurring,
        "earned_monthly_income": earned_monthly.quantize(_Q2, rounding=ROUND_HALF_UP),
        "scholarship_and_grant_monthly": scholarship_grant_monthly.quantize(_Q2, rounding=ROUND_HALF_UP),
        "recurring_family_support": family_support_monthly.quantize(_Q2, rounding=ROUND_HALF_UP),
        "other_recurring_support": other_recurring_monthly.quantize(_Q2, rounding=ROUND_HALF_UP),
        "one_time_funding_total": one_time_total.quantize(_Q2, rounding=ROUND_HALF_UP),
        "total_monthly_expenses": total_monthly_expenses,
        "monthly_living_expenses": living_monthly.quantize(_Q2, rounding=ROUND_HALF_UP),
        "monthly_education_expenses": education_monthly.quantize(_Q2, rounding=ROUND_HALF_UP),
        "monthly_debt_obligations": debt_monthly.quantize(_Q2, rounding=ROUND_HALF_UP),
        "monthly_disposable_funds": monthly_disposable,
        "total_liquid_reserves": total_liquid_reserves,
        "expense_coverage_ratio": expense_coverage_ratio,
        "obligation_ratio": obligation_ratio,
        "liquidity_buffer_months": liquidity_buffer_months,
        "funding_source_concentration": funding_concentration,
        "funding_continuity_score": continuity_score,
        "active_funding_source_count": len(active_source_monthly),
        "evidence_completeness_score": evidence_completeness_score,
        "provenance_breakdown": provenance_breakdown,
        "missing_information": missing_info,
        "profile_completion_percent": profile_completion_percent,
    }


def assess_student_profile(
    student_profile: Optional[StudentProfile],
    funding_records: Sequence[StudentFundingRecord],
    expense_records: Sequence[StudentExpenseRecord],
    liquidity_records: Sequence[StudentLiquidityRecord],
    requested_loan_amount: Decimal,
    preferred_repayment_period: Optional[int] = None,
    as_of: Optional[date] = None,
) -> AssessmentResult:
    """Run the deterministic student alternative credit assessment engine.

    Returns INSUFFICIENT evidence instead of fabricating a score when
    fundamental student financial data is missing.
    """
    now_iso = datetime.now(timezone.utc).isoformat()
    repayment_months = preferred_repayment_period if preferred_repayment_period and preferred_repayment_period > 0 else 12
    estimated_monthly_repayment = (
        Decimal(str(requested_loan_amount)) / Decimal(str(repayment_months))
    ).quantize(_Q2, rounding=ROUND_HALF_UP)

    if student_profile is None:
        return AssessmentResult(
            risk_level=RiskLevel.INSUFFICIENT,
            assessment_status="INSUFFICIENT_EVIDENCE",
            model_name=STUDENT_ENGINE_NAME,
            model_version=STUDENT_ENGINE_VERSION,
            explanation={
                "applicant_segment": "STUDENT",
                "engine": STUDENT_ENGINE_NAME,
                "methodology_version": STUDENT_ENGINE_VERSION,
                "assessed_at": now_iso,
                "evidence_sufficiency": "INSUFFICIENT",
                "missing_signals": ["Student academic profile not created"],
                "limitations": [
                    "No student academic or financial profile exists to evaluate.",
                    "Conventional credit bureau history is not required and is treated neutrally.",
                ],
                "recommendations": [
                    "Complete your academic profile first.",
                    "Add active recurring funding sources (scholarships, stipends, part-time income, or family support).",
                    "Record monthly living expenses, obligations, and any savings.",
                ],
                "key_factors": [],
            },
        )

    summary = compute_student_financial_summary(
        student_profile=student_profile,
        funding_records=funding_records,
        expense_records=expense_records,
        liquidity_records=liquidity_records,
        as_of=as_of,
    )

    total_recurring: Decimal = summary["total_monthly_recurring_support"]
    total_expenses: Decimal = summary["total_monthly_expenses"]
    disposable: Decimal = summary["monthly_disposable_funds"]
    liquid_reserves: Decimal = summary["total_liquid_reserves"]
    coverage: Optional[Decimal] = summary["expense_coverage_ratio"]
    obligation_ratio: Optional[Decimal] = summary["obligation_ratio"]
    liquidity_months: Optional[Decimal] = summary["liquidity_buffer_months"]
    concentration: Optional[Decimal] = summary["funding_source_concentration"]
    continuity: Optional[Decimal] = summary["funding_continuity_score"]
    completeness: Decimal = summary["evidence_completeness_score"]
    active_sources: int = summary["active_funding_source_count"]
    missing_info: List[str] = list(summary["missing_information"])

    # Evidence sufficiency gate — do NOT fabricate scores with zero recurring support
    if total_recurring <= 0 and active_sources == 0:
        return AssessmentResult(
            risk_level=RiskLevel.INSUFFICIENT,
            assessment_status="INSUFFICIENT_EVIDENCE",
            model_name=STUDENT_ENGINE_NAME,
            model_version=STUDENT_ENGINE_VERSION,
            explanation={
                "applicant_segment": "STUDENT",
                "engine": STUDENT_ENGINE_NAME,
                "methodology_version": STUDENT_ENGINE_VERSION,
                "assessed_at": now_iso,
                "evidence_sufficiency": "INSUFFICIENT",
                "summary": {
            k: str(v) if isinstance(v, Decimal) or hasattr(v, "hex") else v
            for k, v in summary.items()
        },
                "missing_signals": missing_info or ["Active recurring financial support or income source"],
                "positive_factors": [],
                "risk_factors": ["No active recurring funding or income source recorded."],
                "limitations": [
                    "One-time awards and savings balances are not treated as recurring monthly income.",
                    "Conventional credit bureau history is not required and is treated neutrally.",
                ],
                "recommendations": [
                    "Add at least one active recurring funding source (scholarship, grant, stipend, part-time income, or recurring family support).",
                    "Attach supporting document references to improve evidence completeness.",
                ],
                "key_factors": [],
            },
        )

    # Calculate transparent component scores (0.0 to 1.0)
    # 1. Coverage & affordability (30%)
    if coverage is not None:
        if coverage >= Decimal("1.50"):
            coverage_component = Decimal("0.95")
        elif coverage >= Decimal("1.20"):
            coverage_component = Decimal("0.82")
        elif coverage >= Decimal("1.00"):
            coverage_component = Decimal("0.65")
        elif coverage >= Decimal("0.80"):
            coverage_component = Decimal("0.42")
        else:
            coverage_component = Decimal("0.20")
    else:
        # Expenses not yet provided — neutral conservative mid score, flagged in missing_info
        coverage_component = Decimal("0.55")

    # 2. Repayment affordability against disposable funds (20%)
    if total_expenses > 0:
        if disposable >= estimated_monthly_repayment * Decimal("1.5"):
            affordability_component = Decimal("0.92")
        elif disposable >= estimated_monthly_repayment:
            affordability_component = Decimal("0.74")
        elif disposable > 0:
            affordability_component = Decimal("0.48")
        else:
            affordability_component = Decimal("0.18")
    else:
        affordability_component = Decimal("0.55") if total_recurring >= estimated_monthly_repayment else Decimal("0.35")

    # 3. Funding continuity (20%)
    continuity_component = continuity if continuity is not None else Decimal("0.50")

    # 4. Liquidity buffer (15%)
    if liquidity_months is not None:
        if liquidity_months >= Decimal("6"):
            liquidity_component = Decimal("0.95")
        elif liquidity_months >= Decimal("3"):
            liquidity_component = Decimal("0.78")
        elif liquidity_months >= Decimal("1"):
            liquidity_component = Decimal("0.55")
        else:
            liquidity_component = Decimal("0.30")
    else:
        liquidity_component = Decimal("0.50") if liquid_reserves > 0 else Decimal("0.35")

    # 5. Diversification & evidence quality (15%)
    diversification_component = Decimal("0.85") if (concentration is not None and concentration <= Decimal("0.55")) else Decimal("0.58")
    quality_component = (diversification_component * Decimal("0.45") + completeness * Decimal("0.55"))

    # Weighted composite (0..1)
    composite = (
        coverage_component * Decimal("0.30")
        + affordability_component * Decimal("0.20")
        + continuity_component * Decimal("0.20")
        + liquidity_component * Decimal("0.15")
        + quality_component * Decimal("0.15")
    ).quantize(_Q4, rounding=ROUND_HALF_UP)

    # Map composite to 300-850 score scale (neutral bureau history assumption)
    score = int(round(300 + float(composite) * 550))
    score = max(300, min(850, score))

    risk_prob = (Decimal("1") - composite).quantize(_Q4, rounding=ROUND_HALF_UP)
    risk_prob = max(Decimal("0.0100"), min(Decimal("0.9900"), risk_prob))

    if score >= 690:
        risk_level = RiskLevel.LOWER
    elif score >= 560:
        risk_level = RiskLevel.MODERATE
    else:
        risk_level = RiskLevel.HIGHER

    # Positive, risk, limitation, and recommendation lists
    positive_factors: List[str] = []
    risk_factors: List[str] = []
    recommendations: List[str] = []
    key_factors: List[Dict[str, Any]] = []

    if summary["earned_monthly_income"] > 0:
        positive_factors.append(
            f"Active earned income (internships/part-time) of INR {summary['earned_monthly_income']}/month."
        )
        key_factors.append({
            "feature": "earned_monthly_income",
            "label": "Earned Monthly Income",
            "value": float(summary["earned_monthly_income"]),
            "direction": "positive",
            "impact": "high",
        })

    if summary["scholarship_and_grant_monthly"] > 0:
        positive_factors.append(
            f"Recurring scholarship/grant support of INR {summary['scholarship_and_grant_monthly']}/month."
        )
        key_factors.append({
            "feature": "scholarship_and_grant_monthly",
            "label": "Scholarship & Grant Support",
            "value": float(summary["scholarship_and_grant_monthly"]),
            "direction": "positive",
            "impact": "medium",
        })

    if summary["recurring_family_support"] > 0:
        positive_factors.append(
            f"Declared recurring family support of INR {summary['recurring_family_support']}/month (kept distinct from earned income)."
        )
        key_factors.append({
            "feature": "recurring_family_support",
            "label": "Recurring Family Support",
            "value": float(summary["recurring_family_support"]),
            "direction": "positive",
            "impact": "medium",
        })

    if coverage is not None:
        if coverage >= Decimal("1.20"):
            positive_factors.append(f"Recurring support covers {coverage:.2f}x of monthly expenses.")
        elif coverage < Decimal("1.00"):
            risk_factors.append(f"Expense coverage is below 1.0x ({coverage:.2f}x); potential monthly funding gap.")
            recommendations.append("Reduce discretionary expenses or document additional recurring funding.")
        key_factors.append({
            "feature": "expense_coverage_ratio",
            "label": "Expense Coverage Ratio",
            "value": float(coverage),
            "direction": "positive" if coverage >= Decimal("1.00") else "negative",
            "impact": "high",
        })

    if total_expenses > 0:
        if disposable < estimated_monthly_repayment:
            risk_factors.append(
                f"Estimated monthly repayment (INR {estimated_monthly_repayment}) exceeds disposable funds (INR {disposable})."
            )
            recommendations.append("Consider a lower loan amount or a longer repayment tenure.")
        else:
            positive_factors.append(
                f"Estimated monthly repayment (INR {estimated_monthly_repayment}) fits within disposable funds (INR {disposable})."
            )

    if obligation_ratio is not None and obligation_ratio > Decimal("0.35"):
        risk_factors.append(f"Existing debt obligations consume {obligation_ratio * 100:.1f}% of recurring funds.")
        recommendations.append("Avoid taking on overlapping repayment obligations until existing commitments reduce.")

    if liquidity_months is not None:
        if liquidity_months >= Decimal("3"):
            positive_factors.append(f"Liquid reserves cover approximately {liquidity_months:.1f} months of expenses.")
        elif liquidity_months < Decimal("1"):
            risk_factors.append("Liquid emergency reserves cover less than 1 month of expenses.")
            recommendations.append("Build a small liquid reserve buffer before borrowing.")

    if concentration is not None and concentration >= Decimal("0.85") and active_sources == 1:
        risk_factors.append("All recurring support depends on a single funding source (high concentration).")
        recommendations.append("Document secondary support, stipend, or reserve buffers to reduce concentration risk.")

    if summary["provenance_breakdown"].get(EvidenceProvenance.INDEPENDENTLY_VERIFIED.value, 0) == 0:
        recommendations.append(
            "All entries are currently unverified by an independent reviewer. Submit supporting documentation for verification."
        )

    limitations = [
        "This assessment uses a transparent, deterministic rule-based student methodology (v1.0.0), not a trained student ML model.",
        "Absent conventional credit bureau history is treated neutrally rather than penalized.",
        "Family support is evaluated separately from earned income and is not assumed permanently guaranteed.",
        "This score is a decision-support indicator and never constitutes a guaranteed loan approval.",
    ]

    funding_gap = max(Decimal("0.00"), total_expenses - total_recurring).quantize(_Q2, rounding=ROUND_HALF_UP)

    dti_val = obligation_ratio if obligation_ratio is not None else Decimal("0.0000")
    utilization_val = (
        min(Decimal("9.9999"), estimated_monthly_repayment / total_recurring).quantize(_Q4, rounding=ROUND_HALF_UP)
        if total_recurring > 0
        else None
    )

    explanation_payload = {
        "applicant_segment": "STUDENT",
        "engine": STUDENT_ENGINE_NAME,
        "methodology_version": STUDENT_ENGINE_VERSION,
        "assessed_at": now_iso,
        "evidence_sufficiency": "SUFFICIENT" if completeness >= Decimal("0.50") else "LIMITED",
        "estimated_monthly_repayment": str(estimated_monthly_repayment),
        "repayment_period_months": repayment_months,
        "funding_gap_monthly": str(funding_gap),
        "summary": {
            k: str(v) if isinstance(v, Decimal) or hasattr(v, "hex") else v
            for k, v in summary.items()
        },
        "positive_factors": positive_factors,
        "risk_factors": risk_factors,
        "missing_signals": missing_info,
        "limitations": limitations,
        "recommendations": recommendations,
        "key_factors": key_factors,
    }

    return AssessmentResult(
        score=score,
        risk_probability=risk_prob,
        risk_level=risk_level,
        confidence=completeness,
        debt_to_income=min(Decimal("9.9999"), dti_val),
        utilization=utilization_val,
        income_stability=continuity,
        repayment_reliability=affordability_component.quantize(_Q4, rounding=ROUND_HALF_UP),
        assessment_status="COMPLETED",
        model_name=STUDENT_ENGINE_NAME,
        model_version=STUDENT_ENGINE_VERSION,
        key_factors=[f["label"] for f in key_factors[:5]],
        explanation=explanation_payload,
    )
