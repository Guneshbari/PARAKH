"""Deterministic student financial summary and experimental assessment engine.

Milestone 10 — Assessment Integrity Closure (v1.2.0):
- Strictly separate from the gig-worker telemetry pipeline and LightGBM model.
- Centralized evidence eligibility policy: REJECTED records are strictly excluded
  from all recurring support, expense, and liquidity calculations.
- Recurring Expense Sufficiency Policy:
    ONE_TIME expense records are tracked separately and MUST NOT contribute to
    monthly recurring expense totals or satisfy the essential recurring expense
    evidence gate. Only eligible non-ONE_TIME expense records satisfy the gate.
- Category-Specific Verification Policy:
    No single verified record can upgrade unrelated evidence categories.
    * INSUFFICIENT_EVIDENCE: missing academic profile, zero eligible active
      recurring funding, or zero eligible recurring expenses. (score=None.)
    * SUFFICIENT_EVIDENCE: academic profile + >=1 eligible active recurring
      funding + >=1 eligible recurring expense + >=1 fresh eligible liquidity
      record AND at least one VERIFIED record in EACH of those three categories
      (funding, recurring expenses, fresh liquidity).
    * LIMITED_EVIDENCE: essential inputs exist (academic profile + eligible
      active recurring funding + eligible recurring expenses), but fresh
      liquidity is missing or any category lacks independent verification.
- Liquidity Evidence Freshness Policy:
    Default MAX_LIQUIDITY_EVIDENCE_AGE_DAYS = 90 days relative to the
    deterministic reference date (as_of or date.today()).
    * Missing as_of_date -> excluded from current reserves (missing_date_liquidity_count).
    * Future-dated (as_of_date > ref_date) -> excluded from current reserves (future_dated_liquidity_count).
    * Stale ((ref_date - as_of_date).days > max_age_days) -> excluded from current reserves (stale_liquidity_count).
    * Stale/missing-date/future-dated records are NOT treated as REJECTED.
- Experimental Index Disclaimer:
    The 300–850 output is an experimental rule-based internal assessment index,
    NOT a bureau credit score or statistically calibrated probability of default
    (risk_probability is strictly None).
- Repayment estimates are simple principal / tenure estimates excluding interest
  and fees.
- Missing conventional credit history is treated neutrally (zero penalty).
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
STUDENT_ENGINE_VERSION = "1.2.0"

MAX_LIQUIDITY_EVIDENCE_AGE_DAYS = 90

EVIDENCE_INSUFFICIENT = "INSUFFICIENT_EVIDENCE"
EVIDENCE_LIMITED = "LIMITED_EVIDENCE"
EVIDENCE_SUFFICIENT = "SUFFICIENT_EVIDENCE"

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
    EvidenceProvenance.INDEPENDENTLY_VERIFIED: Decimal("1.00"),
    EvidenceProvenance.DOCUMENT_UPLOADED: Decimal("0.70"),
    EvidenceProvenance.SYNTHETIC_TEST_DATA: Decimal("0.60"),
    EvidenceProvenance.SELF_DECLARED: Decimal("0.40"),
}


def is_evidence_eligible(verification_status: Optional[VerificationStatus]) -> bool:
    """Centralized evidence eligibility policy.

    REJECTED records are strictly excluded from all valid calculations and can
    never improve an assessment score.
    """
    return verification_status != VerificationStatus.REJECTED


def classify_liquidity_freshness(
    as_of_date: Optional[date],
    ref_date: date,
    max_age_days: int = MAX_LIQUIDITY_EVIDENCE_AGE_DAYS,
) -> str:
    """Classify a liquidity record's date freshness relative to ref_date.

    Returns one of: 'FRESH', 'MISSING_DATE', 'FUTURE_DATED', 'STALE'.
    """
    if as_of_date is None:
        return "MISSING_DATE"
    if as_of_date > ref_date:
        return "FUTURE_DATED"
    if (ref_date - as_of_date).days > max_age_days:
        return "STALE"
    return "FRESH"


def normalize_to_monthly(amount: Decimal, frequency: FundingFrequency) -> Decimal:
    """Normalize a recurring amount to its comparable monthly equivalent.

    ONE_TIME amounts strictly return Decimal('0.00') so they are never counted
    as recurring monthly income or recurring monthly expenses.
    """
    amt = Decimal(str(amount))
    factor = _FREQUENCY_TO_MONTHLY_FACTOR.get(frequency, Decimal("0"))
    return (amt * factor).quantize(_Q2, rounding=ROUND_HALF_UP)


def compute_simple_repayment_estimate(
    requested_loan_amount: Decimal,
    preferred_repayment_period: Optional[int],
) -> Tuple[Optional[Decimal], Optional[int], str]:
    """Compute a transparent, interest-and-fees-exclusive simple repayment estimate."""
    amt = Decimal(str(requested_loan_amount))
    if amt <= 0:
        return None, None, "Invalid loan amount; repayment estimate unavailable."
    if preferred_repayment_period is None:
        months = 12
        est = (amt / Decimal(str(months))).quantize(_Q2, rounding=ROUND_HALF_UP)
        return (
            est,
            months,
            "Simple principal-only estimate using default 12-month tenure; excludes interest and fees.",
        )
    if preferred_repayment_period <= 0:
        return None, None, "Invalid repayment period (must be > 0 months); repayment estimate unavailable."
    months = int(preferred_repayment_period)
    est = (amt / Decimal(str(months))).quantize(_Q2, rounding=ROUND_HALF_UP)
    return (
        est,
        months,
        f"Simple principal-only estimate over {months} months (principal / tenure); excludes interest and fees.",
    )


def is_funding_record_currently_active(
    record: StudentFundingRecord,
    as_of: Optional[date] = None,
) -> bool:
    """Determine if a funding record is eligible and active for recurring calculations."""
    if not is_evidence_eligible(record.verification_status):
        return False
    if not record.is_active:
        return False
    if record.payment_status and record.payment_status.upper() == "ENDED":
        return False
    ref_date = as_of or datetime.now(timezone.utc).date()
    if record.end_date and record.end_date < ref_date:
        return False
    if record.start_date and record.start_date > ref_date:
        return False
    return True


def _estimate_continuity_score(record: StudentFundingRecord, ref_date: date) -> Decimal:
    """Estimate a 0..1 continuity score for a single eligible recurring funding source."""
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

    return base.quantize(_Q4, rounding=ROUND_HALF_UP)


def compute_student_financial_summary(
    student_profile: StudentProfile,
    funding_records: Sequence[StudentFundingRecord],
    expense_records: Sequence[StudentExpenseRecord],
    liquidity_records: Sequence[StudentLiquidityRecord],
    as_of: Optional[date] = None,
    max_liquidity_age_days: int = MAX_LIQUIDITY_EVIDENCE_AGE_DAYS,
) -> Dict[str, Any]:
    """Compute reproducible monthly financial metrics from eligible student records."""
    ref_date = as_of or datetime.now(timezone.utc).date()

    earned_monthly = Decimal("0.00")
    scholarship_grant_monthly = Decimal("0.00")
    family_support_monthly = Decimal("0.00")
    other_recurring_monthly = Decimal("0.00")
    one_time_total = Decimal("0.00")

    active_source_monthly: List[Tuple[StudentFundingRecord, Decimal]] = []
    provenance_breakdown: Dict[str, int] = {p.value: 0 for p in EvidenceProvenance}
    verification_breakdown: Dict[str, int] = {v.value: 0 for v in VerificationStatus}
    eligible_records: List[Any] = []

    rejected_funding_count = 0
    rejected_expense_count = 0
    rejected_liquidity_count = 0

    # Category-specific verification counters (core eligible records only)
    verified_active_recurring_funding_count = 0
    verified_recurring_expense_count = 0
    verified_fresh_liquidity_count = 0

    for rec in funding_records:
        prov_key = rec.evidence_provenance.value if rec.evidence_provenance else EvidenceProvenance.SELF_DECLARED.value
        provenance_breakdown[prov_key] = provenance_breakdown.get(prov_key, 0) + 1
        ver_key = rec.verification_status.value if rec.verification_status else VerificationStatus.UNVERIFIED.value
        verification_breakdown[ver_key] = verification_breakdown.get(ver_key, 0) + 1

        if not is_evidence_eligible(rec.verification_status):
            rejected_funding_count += 1
            continue

        if rec.frequency == FundingFrequency.ONE_TIME:
            if rec.is_active:
                one_time_total += Decimal(str(rec.amount))
            continue

        if not is_funding_record_currently_active(rec, as_of=ref_date):
            continue

        monthly = normalize_to_monthly(rec.amount, rec.frequency)
        if monthly <= 0:
            continue

        eligible_records.append(rec)
        active_source_monthly.append((rec, monthly))
        if rec.verification_status == VerificationStatus.VERIFIED:
            verified_active_recurring_funding_count += 1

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
    eligible_expense_count = 0
    eligible_recurring_expense_count = 0
    one_time_expense_total = Decimal("0.00")

    for exp in expense_records:
        prov_key = exp.evidence_provenance.value if exp.evidence_provenance else EvidenceProvenance.SELF_DECLARED.value
        provenance_breakdown[prov_key] = provenance_breakdown.get(prov_key, 0) + 1
        ver_key = exp.verification_status.value if exp.verification_status else VerificationStatus.UNVERIFIED.value
        verification_breakdown[ver_key] = verification_breakdown.get(ver_key, 0) + 1

        if not is_evidence_eligible(exp.verification_status):
            rejected_expense_count += 1
            continue

        eligible_expense_count += 1

        # ONE_TIME expenses MUST NOT contribute to recurring monthly expenses
        # or satisfy the essential recurring expense evidence gate.
        if exp.frequency == FundingFrequency.ONE_TIME:
            one_time_expense_total += Decimal(str(exp.amount))
            continue

        monthly = normalize_to_monthly(exp.amount, exp.frequency)
        if monthly <= 0:
            continue

        eligible_records.append(exp)
        eligible_recurring_expense_count += 1
        if exp.verification_status == VerificationStatus.VERIFIED:
            verified_recurring_expense_count += 1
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

    has_recurring_expenses = eligible_recurring_expense_count > 0

    monthly_disposable: Optional[Decimal] = None
    if has_recurring_expenses:
        monthly_disposable = (total_recurring - total_monthly_expenses).quantize(_Q2, rounding=ROUND_HALF_UP)

    # Liquidity freshness policy: only FRESH, eligible liquidity contributes to
    # current reserves, liquidity buffer months, and liquidity sufficiency.
    fresh_eligible_liquidity_count = 0
    stale_liquidity_count = 0
    missing_date_liquidity_count = 0
    future_dated_liquidity_count = 0
    total_liquid_reserves = Decimal("0.00")

    for liq in liquidity_records:
        prov_key = liq.evidence_provenance.value if liq.evidence_provenance else EvidenceProvenance.SELF_DECLARED.value
        provenance_breakdown[prov_key] = provenance_breakdown.get(prov_key, 0) + 1
        ver_key = liq.verification_status.value if liq.verification_status else VerificationStatus.UNVERIFIED.value
        verification_breakdown[ver_key] = verification_breakdown.get(ver_key, 0) + 1

        if not is_evidence_eligible(liq.verification_status):
            rejected_liquidity_count += 1
            continue

        freshness = classify_liquidity_freshness(
            liq.as_of_date,
            ref_date=ref_date,
            max_age_days=max_liquidity_age_days,
        )
        if freshness == "STALE":
            stale_liquidity_count += 1
            continue
        if freshness == "MISSING_DATE":
            missing_date_liquidity_count += 1
            continue
        if freshness == "FUTURE_DATED":
            future_dated_liquidity_count += 1
            continue

        eligible_records.append(liq)
        fresh_eligible_liquidity_count += 1
        if liq.verification_status == VerificationStatus.VERIFIED:
            verified_fresh_liquidity_count += 1
        total_liquid_reserves += Decimal(str(liq.balance))

    total_liquid_reserves = total_liquid_reserves.quantize(_Q2, rounding=ROUND_HALF_UP)
    has_fresh_liquidity = fresh_eligible_liquidity_count > 0

    expense_coverage_ratio: Optional[Decimal] = None
    if has_recurring_expenses and total_monthly_expenses > 0:
        expense_coverage_ratio = (total_recurring / total_monthly_expenses).quantize(_Q4, rounding=ROUND_HALF_UP)

    obligation_ratio: Optional[Decimal] = None
    if total_recurring > 0 and has_recurring_expenses:
        obligation_ratio = (debt_monthly / total_recurring).quantize(_Q4, rounding=ROUND_HALF_UP)

    liquidity_buffer_months: Optional[Decimal] = None
    if has_fresh_liquidity and has_recurring_expenses and total_monthly_expenses > 0:
        liquidity_buffer_months = (total_liquid_reserves / total_monthly_expenses).quantize(_Q2, rounding=ROUND_HALF_UP)

    funding_concentration: Optional[Decimal] = None
    if total_recurring > 0 and active_source_monthly:
        hhi = sum(((m / total_recurring) ** 2 for _, m in active_source_monthly), Decimal("0"))
        funding_concentration = hhi.quantize(_Q4, rounding=ROUND_HALF_UP)

    continuity_score: Optional[Decimal] = None
    if total_recurring > 0 and active_source_monthly:
        weighted_sum = sum(
            (_estimate_continuity_score(rec, ref_date) * m for rec, m in active_source_monthly),
            Decimal("0"),
        )
        continuity_score = (weighted_sum / total_recurring).quantize(_Q4, rounding=ROUND_HALF_UP)

    # Category-specific verification flags
    funding_verified = verified_active_recurring_funding_count > 0
    expenses_verified = verified_recurring_expense_count > 0
    liquidity_verified = verified_fresh_liquidity_count > 0

    category_verification = {
        "funding": {
            "eligible_count": len(active_source_monthly),
            "verified_count": verified_active_recurring_funding_count,
            "is_verified": funding_verified,
        },
        "recurring_expenses": {
            "eligible_count": eligible_recurring_expense_count,
            "verified_count": verified_recurring_expense_count,
            "is_verified": expenses_verified,
        },
        "fresh_liquidity": {
            "eligible_count": fresh_eligible_liquidity_count,
            "verified_count": verified_fresh_liquidity_count,
            "is_verified": liquidity_verified,
        },
    }

    missing_info: List[str] = []
    completeness_points = 0
    total_points = 5

    has_academic_profile = bool(student_profile.institution_name and student_profile.course_or_programme)
    if has_academic_profile:
        completeness_points += 1
    else:
        missing_info.append("Academic institution and programme details")

    if active_source_monthly:
        completeness_points += 1
    else:
        missing_info.append("At least one eligible active recurring funding or income source")

    if has_recurring_expenses:
        completeness_points += 1
    else:
        missing_info.append("At least one eligible recurring monthly expense or obligation record (one-time expenses do not qualify)")

    if has_fresh_liquidity:
        completeness_points += 1
    else:
        missing_info.append(
            f"Current savings or liquid reserve balance dated within {max_liquidity_age_days} days (unavailable, not assumed zero)"
        )

    if stale_liquidity_count > 0:
        missing_info.append(
            f"{stale_liquidity_count} liquidity record(s) are older than {max_liquidity_age_days} days and were excluded as stale"
        )
    if missing_date_liquidity_count > 0:
        missing_info.append(
            f"{missing_date_liquidity_count} liquidity record(s) are missing as_of_date and were excluded from current reserves"
        )
    if future_dated_liquidity_count > 0:
        missing_info.append(
            f"{future_dated_liquidity_count} liquidity record(s) have future as_of_date values and were excluded from current reserves"
        )

    if eligible_records:
        weighted_prov = Decimal("0")
        for rec in eligible_records:
            p = rec.evidence_provenance or EvidenceProvenance.SELF_DECLARED
            if rec.verification_status == VerificationStatus.VERIFIED:
                p = EvidenceProvenance.INDEPENDENTLY_VERIFIED
            weighted_prov += _PROVENANCE_WEIGHT.get(p, Decimal("0.40"))
        avg_prov = weighted_prov / Decimal(str(len(eligible_records)))
    else:
        avg_prov = Decimal("0")

    # Strict category-specific verification requirement for full completeness point & SUFFICIENT_EVIDENCE
    all_categories_verified = funding_verified and expenses_verified and liquidity_verified
    if all_categories_verified:
        completeness_points += 1
    else:
        unverified_cats = []
        if not funding_verified:
            unverified_cats.append("active recurring funding")
        if not expenses_verified:
            unverified_cats.append("recurring expenses")
        if not liquidity_verified:
            unverified_cats.append("fresh liquidity")
        missing_info.append(
            f"Independent reviewer verification missing for: {', '.join(unverified_cats)}"
        )

    # Explicit Evidence Sufficiency State (independent of risk tier)
    if not has_academic_profile or not active_source_monthly or not has_recurring_expenses:
        evidence_sufficiency = EVIDENCE_INSUFFICIENT
    elif not has_fresh_liquidity or not all_categories_verified:
        evidence_sufficiency = EVIDENCE_LIMITED
    else:
        evidence_sufficiency = EVIDENCE_SUFFICIENT

    profile_completion_percent = int(round((completeness_points / total_points) * 100))
    evidence_completeness_score = (
        Decimal(str(completeness_points)) / Decimal(str(total_points)) * Decimal("0.7")
        + avg_prov * Decimal("0.3")
    ).quantize(_Q4, rounding=ROUND_HALF_UP)

    return {
        "student_profile_id": student_profile.id,
        "reference_date": ref_date.isoformat(),
        "max_liquidity_age_days": max_liquidity_age_days,
        "total_monthly_recurring_support": total_recurring,
        "earned_monthly_income": earned_monthly.quantize(_Q2, rounding=ROUND_HALF_UP),
        "scholarship_and_grant_monthly": scholarship_grant_monthly.quantize(_Q2, rounding=ROUND_HALF_UP),
        "recurring_family_support": family_support_monthly.quantize(_Q2, rounding=ROUND_HALF_UP),
        "other_recurring_support": other_recurring_monthly.quantize(_Q2, rounding=ROUND_HALF_UP),
        "one_time_funding_total": one_time_total.quantize(_Q2, rounding=ROUND_HALF_UP),
        "one_time_expense_total": one_time_expense_total.quantize(_Q2, rounding=ROUND_HALF_UP),
        "total_monthly_expenses": total_monthly_expenses,
        "monthly_living_expenses": living_monthly.quantize(_Q2, rounding=ROUND_HALF_UP),
        "monthly_education_expenses": education_monthly.quantize(_Q2, rounding=ROUND_HALF_UP),
        "monthly_debt_obligations": debt_monthly.quantize(_Q2, rounding=ROUND_HALF_UP),
        "monthly_disposable_funds": monthly_disposable if monthly_disposable is not None else Decimal("0.00"),
        "total_liquid_reserves": total_liquid_reserves,
        "eligible_expense_count": eligible_expense_count,
        "eligible_recurring_expense_count": eligible_recurring_expense_count,
        "has_eligible_expenses": has_recurring_expenses,
        "has_eligible_recurring_expenses": has_recurring_expenses,
        "has_eligible_liquidity": has_fresh_liquidity,
        "stale_liquidity_count": stale_liquidity_count,
        "missing_date_liquidity_count": missing_date_liquidity_count,
        "future_dated_liquidity_count": future_dated_liquidity_count,
        "expense_coverage_ratio": expense_coverage_ratio,
        "obligation_ratio": obligation_ratio,
        "liquidity_buffer_months": liquidity_buffer_months,
        "funding_source_concentration": funding_concentration,
        "funding_continuity_score": continuity_score,
        "active_funding_source_count": len(active_source_monthly),
        "evidence_completeness_score": evidence_completeness_score,
        "evidence_sufficiency": evidence_sufficiency,
        "category_verification": category_verification,
        "provenance_breakdown": provenance_breakdown,
        "verification_breakdown": verification_breakdown,
        "excluded_rejected_counts": {
            "funding": rejected_funding_count,
            "expenses": rejected_expense_count,
            "liquidity": rejected_liquidity_count,
            "total": rejected_funding_count + rejected_expense_count + rejected_liquidity_count,
        },
        "missing_information": missing_info,
        "profile_completion_percent": profile_completion_percent,
    }


def _serialize_summary_for_json(summary: Dict[str, Any]) -> Dict[str, Any]:
    return {
        k: (str(v) if isinstance(v, Decimal) or hasattr(v, "hex") else v)
        for k, v in summary.items()
    }


def assess_student_profile(
    student_profile: Optional[StudentProfile],
    funding_records: Sequence[StudentFundingRecord],
    expense_records: Sequence[StudentExpenseRecord],
    liquidity_records: Sequence[StudentLiquidityRecord],
    requested_loan_amount: Decimal,
    preferred_repayment_period: Optional[int] = None,
    as_of: Optional[date] = None,
    max_liquidity_age_days: int = MAX_LIQUIDITY_EVIDENCE_AGE_DAYS,
) -> AssessmentResult:
    """Run the deterministic experimental student assessment engine (v1.2.0)."""
    ref_date = as_of or datetime.now(timezone.utc).date()
    now_iso = datetime.now(timezone.utc).isoformat()
    estimated_repayment, repayment_months, repayment_note = compute_simple_repayment_estimate(
        requested_loan_amount=requested_loan_amount,
        preferred_repayment_period=preferred_repayment_period,
    )

    base_limitations = [
        f"Experimental internal rule-based assessment index (v{STUDENT_ENGINE_VERSION}), NOT a bureau credit score.",
        "Not statistically calibrated to predict default probability; no validated student outcome dataset exists.",
        "Missing conventional credit bureau history is treated neutrally and never penalized.",
        "Family support is kept distinct from earned income and is not assumed permanently guaranteed.",
        f"Only fresh liquidity balances dated within {max_liquidity_age_days} days are included in current reserves.",
        repayment_note,
        "This assessment is decision-support only and never constitutes a guaranteed loan approval.",
    ]

    if student_profile is None:
        return AssessmentResult(
            score=None,
            risk_level=RiskLevel.INSUFFICIENT,
            assessment_status="INSUFFICIENT_EVIDENCE",
            model_name=STUDENT_ENGINE_NAME,
            model_version=STUDENT_ENGINE_VERSION,
            explanation={
                "applicant_segment": "STUDENT",
                "engine": STUDENT_ENGINE_NAME,
                "methodology_version": STUDENT_ENGINE_VERSION,
                "score_label": "Experimental Assessment Index",
                "assessed_at": now_iso,
                "evidence_sufficiency": EVIDENCE_INSUFFICIENT,
                "missing_signals": ["Student academic profile not created"],
                "positive_factors": [],
                "risk_factors": [],
                "limitations": base_limitations,
                "recommendations": [
                    "Create your student academic profile.",
                    "Add at least one eligible active recurring funding or income source.",
                    "Add recurring monthly living/education expenses so repayment affordability can be evaluated.",
                ],
                "key_factors": [],
            },
        )

    summary = compute_student_financial_summary(
        student_profile=student_profile,
        funding_records=funding_records,
        expense_records=expense_records,
        liquidity_records=liquidity_records,
        as_of=ref_date,
        max_liquidity_age_days=max_liquidity_age_days,
    )

    evidence_sufficiency: str = summary["evidence_sufficiency"]
    total_recurring: Decimal = summary["total_monthly_recurring_support"]
    total_expenses: Decimal = summary["total_monthly_expenses"]
    has_recurring_expenses: bool = summary["has_eligible_recurring_expenses"]
    has_fresh_liquidity: bool = summary["has_eligible_liquidity"]
    disposable: Decimal = summary["monthly_disposable_funds"]
    coverage: Optional[Decimal] = summary["expense_coverage_ratio"]
    obligation_ratio: Optional[Decimal] = summary["obligation_ratio"]
    liquidity_months: Optional[Decimal] = summary["liquidity_buffer_months"]
    concentration: Optional[Decimal] = summary["funding_source_concentration"]
    continuity: Optional[Decimal] = summary["funding_continuity_score"]
    completeness: Decimal = summary["evidence_completeness_score"]
    active_sources: int = summary["active_funding_source_count"]
    missing_info: List[str] = list(summary["missing_information"])
    excluded_counts: Dict[str, int] = summary["excluded_rejected_counts"]

    # Strict sufficiency gate: NO score without academic profile, eligible active
    # recurring funding, AND eligible recurring expenses.
    if evidence_sufficiency == EVIDENCE_INSUFFICIENT:
        recs = list(missing_info)
        if excluded_counts["total"] > 0:
            recs.append(
                f"{excluded_counts['total']} rejected record(s) were excluded from calculations."
            )
        return AssessmentResult(
            score=None,
            risk_level=RiskLevel.INSUFFICIENT,
            assessment_status="INSUFFICIENT_EVIDENCE",
            model_name=STUDENT_ENGINE_NAME,
            model_version=STUDENT_ENGINE_VERSION,
            explanation={
                "applicant_segment": "STUDENT",
                "engine": STUDENT_ENGINE_NAME,
                "methodology_version": STUDENT_ENGINE_VERSION,
                "score_label": "Experimental Assessment Index",
                "assessed_at": now_iso,
                "evidence_sufficiency": EVIDENCE_INSUFFICIENT,
                "category_verification": summary["category_verification"],
                "stale_liquidity_count": summary["stale_liquidity_count"],
                "missing_date_liquidity_count": summary["missing_date_liquidity_count"],
                "future_dated_liquidity_count": summary["future_dated_liquidity_count"],
                "estimated_monthly_repayment": str(estimated_repayment) if estimated_repayment is not None else None,
                "repayment_period_months": repayment_months,
                "repayment_estimate_note": repayment_note,
                "summary": _serialize_summary_for_json(summary),
                "excluded_rejected_counts": excluded_counts,
                "missing_signals": missing_info,
                "positive_factors": [],
                "risk_factors": [],
                "limitations": base_limitations,
                "recommendations": recs or [
                    "Provide at least one active recurring funding source and recurring monthly expense details."
                ],
                "key_factors": [],
            },
        )

    # Component scores (0.0 to 1.0)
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
        coverage_component = Decimal("0.50")

    if estimated_repayment is not None and has_recurring_expenses:
        if disposable >= estimated_repayment * Decimal("1.5"):
            affordability_component = Decimal("0.92")
        elif disposable >= estimated_repayment:
            affordability_component = Decimal("0.74")
        elif disposable > 0:
            affordability_component = Decimal("0.48")
        else:
            affordability_component = Decimal("0.18")
    else:
        affordability_component = Decimal("0.50")

    continuity_component = continuity if continuity is not None else Decimal("0.50")

    # Missing, stale, missing-date, or future-dated liquidity is NOT treated as verified zero or boosted
    if has_fresh_liquidity and liquidity_months is not None:
        if liquidity_months >= Decimal("6"):
            liquidity_component = Decimal("0.95")
        elif liquidity_months >= Decimal("3"):
            liquidity_component = Decimal("0.78")
        elif liquidity_months >= Decimal("1"):
            liquidity_component = Decimal("0.55")
        else:
            liquidity_component = Decimal("0.30")
    else:
        liquidity_component = Decimal("0.50")

    diversification_component = (
        Decimal("0.85")
        if (concentration is not None and concentration <= Decimal("0.55"))
        else Decimal("0.58")
    )
    quality_component = (
        diversification_component * Decimal("0.45") + completeness * Decimal("0.55")
    ).quantize(_Q4, rounding=ROUND_HALF_UP)

    composite = (
        coverage_component * Decimal("0.30")
        + affordability_component * Decimal("0.20")
        + continuity_component * Decimal("0.20")
        + liquidity_component * Decimal("0.15")
        + quality_component * Decimal("0.15")
    ).quantize(_Q4, rounding=ROUND_HALF_UP)

    index_score = max(300, min(850, int(round(300 + float(composite) * 550))))

    if index_score >= 690:
        risk_level = RiskLevel.LOWER
    elif index_score >= 560:
        risk_level = RiskLevel.MODERATE
    else:
        risk_level = RiskLevel.HIGHER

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
            f"Eligible recurring scholarship/grant support of INR {summary['scholarship_and_grant_monthly']}/month."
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
            f"Eligible recurring family support of INR {summary['recurring_family_support']}/month (distinct from earned income)."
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
            positive_factors.append(f"Recurring support covers {coverage:.2f}x of eligible monthly recurring expenses.")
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

    if estimated_repayment is not None and has_recurring_expenses:
        if disposable < estimated_repayment:
            risk_factors.append(
                f"Simple principal-only estimate (INR {estimated_repayment}/mo) exceeds disposable funds (INR {disposable}/mo)."
            )
            recommendations.append("Consider a lower loan amount or a longer repayment tenure.")
        else:
            positive_factors.append(
                f"Simple principal-only estimate (INR {estimated_repayment}/mo) fits within disposable funds (INR {disposable}/mo)."
            )

    if obligation_ratio is not None and obligation_ratio > Decimal("0.35"):
        risk_factors.append(f"Existing debt obligations consume {obligation_ratio * 100:.1f}% of recurring funds.")
        recommendations.append("Avoid taking on overlapping repayment obligations until existing commitments reduce.")

    if has_fresh_liquidity and liquidity_months is not None:
        if liquidity_months >= Decimal("3"):
            positive_factors.append(f"Fresh liquid reserves cover approximately {liquidity_months:.1f} months of recurring expenses.")
        elif liquidity_months < Decimal("1"):
            risk_factors.append("Declared fresh liquid reserves cover less than 1 month of recurring expenses.")
            recommendations.append("Build a small liquid reserve buffer before borrowing.")
    else:
        recommendations.append(
            f"Provide a current savings or liquid reserve entry dated within {max_liquidity_age_days} days."
        )

    if summary["stale_liquidity_count"] > 0:
        recommendations.append(
            f"Update {summary['stale_liquidity_count']} stale liquidity record(s) older than {max_liquidity_age_days} days."
        )
    if summary["missing_date_liquidity_count"] > 0:
        recommendations.append(
            f"Add as_of_date to {summary['missing_date_liquidity_count']} liquidity record(s) so freshness can be verified."
        )
    if summary["future_dated_liquidity_count"] > 0:
        recommendations.append(
            f"Correct {summary['future_dated_liquidity_count']} future-dated liquidity record(s)."
        )

    if concentration is not None and concentration >= Decimal("0.85") and active_sources == 1:
        risk_factors.append("All recurring support depends on a single funding source (high concentration).")
        recommendations.append("Document secondary support, stipend, or reserve buffers to reduce concentration risk.")

    if excluded_counts["total"] > 0:
        recommendations.append(
            f"{excluded_counts['total']} rejected record(s) were excluded from all calculations."
        )

    funding_gap = max(Decimal("0.00"), total_expenses - total_recurring).quantize(_Q2, rounding=ROUND_HALF_UP)
    dti_val = obligation_ratio if obligation_ratio is not None else Decimal("0.0000")
    utilization_val = (
        min(Decimal("9.9999"), estimated_repayment / total_recurring).quantize(_Q4, rounding=ROUND_HALF_UP)
        if estimated_repayment is not None and total_recurring > 0
        else None
    )

    component_scores = {
        "expense_coverage": {"weight": 0.30, "score": float(coverage_component)},
        "repayment_affordability": {"weight": 0.20, "score": float(affordability_component)},
        "funding_continuity": {"weight": 0.20, "score": float(continuity_component)},
        "liquidity_buffer": {"weight": 0.15, "score": float(liquidity_component)},
        "diversification_and_evidence_quality": {"weight": 0.15, "score": float(quality_component)},
    }

    explanation_payload = {
        "applicant_segment": "STUDENT",
        "engine": STUDENT_ENGINE_NAME,
        "methodology_version": STUDENT_ENGINE_VERSION,
        "score_label": "Experimental Assessment Index (Rule-Based)",
        "is_experimental_index": True,
        "assessed_at": now_iso,
        "evidence_sufficiency": evidence_sufficiency,
        "category_verification": summary["category_verification"],
        "stale_liquidity_count": summary["stale_liquidity_count"],
        "missing_date_liquidity_count": summary["missing_date_liquidity_count"],
        "future_dated_liquidity_count": summary["future_dated_liquidity_count"],
        "component_scores": component_scores,
        "estimated_monthly_repayment": str(estimated_repayment) if estimated_repayment is not None else None,
        "repayment_period_months": repayment_months,
        "repayment_estimate_note": repayment_note,
        "funding_gap_monthly": str(funding_gap),
        "excluded_rejected_counts": excluded_counts,
        "summary": _serialize_summary_for_json(summary),
        "positive_factors": positive_factors,
        "risk_factors": risk_factors,
        "missing_signals": missing_info,
        "limitations": base_limitations,
        "recommendations": recommendations,
        "key_factors": key_factors,
    }

    return AssessmentResult(
        score=index_score,
        risk_probability=None,  # Explicitly uncalibrated — experimental rule-based index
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
