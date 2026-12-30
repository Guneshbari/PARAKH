"""Segment 04 regression tests for credora-student-deterministic v1.2.0."""
from datetime import date, timedelta
from decimal import Decimal
import uuid

from app.assessment.student_engine import (
    STUDENT_ENGINE_NAME,
    STUDENT_ENGINE_VERSION,
    assess_student_profile,
    compute_student_financial_summary,
)
from app.models.assessment import RiskLevel
from app.models.student import (
    EvidenceProvenance,
    ExpenseCategory,
    FundingFrequency,
    FundingSourceType,
    LiquidityType,
    StudentExpenseRecord,
    StudentFundingRecord,
    StudentLiquidityRecord,
    StudentProfile,
    VerificationStatus,
)


def _profile() -> StudentProfile:
    return StudentProfile(
        id=uuid.uuid4(),
        applicant_profile_id=uuid.uuid4(),
        institution_name="IIT Bombay",
        course_or_programme="Computer Science",
        academic_year=3,
        enrolment_status="ENROLLED",
    )


def _funding(
    amount: str = "15000.00",
    freq: FundingFrequency = FundingFrequency.MONTHLY,
    source: FundingSourceType = FundingSourceType.SCHOLARSHIP,
    prov: EvidenceProvenance = EvidenceProvenance.SELF_DECLARED,
    status: VerificationStatus = VerificationStatus.UNVERIFIED,
    is_active: bool = True,
    start_date: date = None,
    end_date: date = None,
) -> StudentFundingRecord:
    return StudentFundingRecord(
        id=uuid.uuid4(),
        student_profile_id=uuid.uuid4(),
        source_type=source,
        provider_or_source="Test Source",
        amount=Decimal(amount),
        frequency=freq,
        evidence_provenance=prov,
        verification_status=status,
        is_active=is_active,
        start_date=start_date,
        end_date=end_date,
    )


def _expense(
    amount: str = "5000.00",
    freq: FundingFrequency = FundingFrequency.MONTHLY,
    prov: EvidenceProvenance = EvidenceProvenance.SELF_DECLARED,
    status: VerificationStatus = VerificationStatus.UNVERIFIED,
) -> StudentExpenseRecord:
    return StudentExpenseRecord(
        id=uuid.uuid4(),
        student_profile_id=uuid.uuid4(),
        category=ExpenseCategory.LIVING,
        description="Hostel rent",
        amount=Decimal(amount),
        frequency=freq,
        evidence_provenance=prov,
        verification_status=status,
    )


def _liquidity(
    balance: str = "30000.00",
    as_of_date: date = None,
    prov: EvidenceProvenance = EvidenceProvenance.SELF_DECLARED,
    status: VerificationStatus = VerificationStatus.UNVERIFIED,
) -> StudentLiquidityRecord:
    return StudentLiquidityRecord(
        id=uuid.uuid4(),
        student_profile_id=uuid.uuid4(),
        reserve_type=LiquidityType.SAVINGS,
        description="Savings account",
        balance=Decimal(balance),
        as_of_date=as_of_date,
        evidence_provenance=prov,
        verification_status=status,
    )


def test_st01_one_time_and_inactive_records_do_not_affect_score():
    """ST-01: ONE_TIME and ended/inactive funding or ONE_TIME expenses must not shift score."""
    ref = date(2026, 6, 15)
    sp = _profile()
    base_f = [_funding("15000.00")]
    base_e = [_expense("5000.00")]
    base_l = [_liquidity("25000.00", as_of_date=ref - timedelta(days=10))]

    baseline = assess_student_profile(sp, base_f, base_e, base_l, Decimal("10000.00"), as_of=ref)

    polluted_f = base_f + [
        _funding(
            "50000.00",
            freq=FundingFrequency.ONE_TIME,
            prov=EvidenceProvenance.INDEPENDENTLY_VERIFIED,
            status=VerificationStatus.VERIFIED,
        ),
        _funding(
            "20000.00",
            freq=FundingFrequency.MONTHLY,
            is_active=False,
            prov=EvidenceProvenance.INDEPENDENTLY_VERIFIED,
            status=VerificationStatus.VERIFIED,
        ),
        _funding(
            "20000.00",
            freq=FundingFrequency.MONTHLY,
            end_date=ref - timedelta(days=1),
            prov=EvidenceProvenance.INDEPENDENTLY_VERIFIED,
            status=VerificationStatus.VERIFIED,
        ),
        _funding(
            "20000.00",
            freq=FundingFrequency.MONTHLY,
            start_date=ref + timedelta(days=5),
            prov=EvidenceProvenance.INDEPENDENTLY_VERIFIED,
            status=VerificationStatus.VERIFIED,
        ),
    ]
    polluted_e = base_e + [
        _expense(
            "40000.00",
            freq=FundingFrequency.ONE_TIME,
            prov=EvidenceProvenance.INDEPENDENTLY_VERIFIED,
            status=VerificationStatus.VERIFIED,
        )
    ]

    polluted = assess_student_profile(sp, polluted_f, polluted_e, base_l, Decimal("10000.00"), as_of=ref)
    assert polluted.score == baseline.score
    assert polluted.risk_level == baseline.risk_level
    assert polluted.explanation["evidence_sufficiency"] == baseline.explanation["evidence_sufficiency"]
    s_base = compute_student_financial_summary(sp, base_f, base_e, base_l, as_of=ref)
    s_poll = compute_student_financial_summary(sp, polluted_f, polluted_e, base_l, as_of=ref)
    assert s_poll["evidence_completeness_score"] == s_base["evidence_completeness_score"]


def test_st02_zero_recurring_expense_does_not_pass_sufficiency_gate():
    """ST-02: A ₹0.00 recurring expense must not satisfy the recurring expense gate."""
    ref = date(2026, 6, 15)
    sp = _profile()
    funding = [
        _funding(
            "15000.00",
            prov=EvidenceProvenance.INDEPENDENTLY_VERIFIED,
            status=VerificationStatus.VERIFIED,
        )
    ]
    zero_exp = [
        _expense(
            "0.00",
            freq=FundingFrequency.MONTHLY,
            prov=EvidenceProvenance.INDEPENDENTLY_VERIFIED,
            status=VerificationStatus.VERIFIED,
        )
    ]
    liq = [
        _liquidity(
            "30000.00",
            as_of_date=ref - timedelta(days=5),
            prov=EvidenceProvenance.INDEPENDENTLY_VERIFIED,
            status=VerificationStatus.VERIFIED,
        )
    ]

    summary = compute_student_financial_summary(sp, funding, zero_exp, liq, as_of=ref)
    assert summary["eligible_recurring_expense_count"] == 0
    assert summary["has_eligible_recurring_expenses"] is False
    assert summary["evidence_sufficiency"] == "INSUFFICIENT_EVIDENCE"

    result = assess_student_profile(sp, funding, zero_exp, liq, Decimal("10000.00"), as_of=ref)
    assert result.score is None
    assert result.risk_level == RiskLevel.INSUFFICIENT
    assert result.risk_probability is None


def test_policy_version_determinism_and_ordering_invariance():
    """Phase 2: Identical evidence in any order produces identical v1.2.0 results."""
    ref = date(2026, 6, 15)
    sp = _profile()
    f1 = _funding("12000.00", source=FundingSourceType.SCHOLARSHIP)
    f2 = _funding("8000.00", source=FundingSourceType.FAMILY_SUPPORT)
    e1 = _expense("4000.00")
    e2 = _expense("2500.00")
    l1 = _liquidity("20000.00", as_of_date=ref - timedelta(days=10))
    l2 = _liquidity("10000.00", as_of_date=ref - timedelta(days=20))

    r1 = assess_student_profile(sp, [f1, f2], [e1, e2], [l1, l2], Decimal("15000.00"), as_of=ref)
    r2 = assess_student_profile(sp, [f2, f1], [e2, e1], [l2, l1], Decimal("15000.00"), as_of=ref)

    assert r1.model_name == STUDENT_ENGINE_NAME
    assert r1.model_version == STUDENT_ENGINE_VERSION == "1.2.0"
    assert r1.score == r2.score
    assert r1.risk_level == r2.risk_level
    assert r1.risk_probability is None
    assert r1.explanation["evidence_sufficiency"] == r2.explanation["evidence_sufficiency"]


def test_liquidity_90_day_exact_boundary_and_sufficiency_tiers():
    """Phase 5 & 6: Day 90 is FRESH; day 91 is STALE; future & missing excluded."""
    ref = date(2026, 6, 15)
    sp = _profile()
    f = [_funding("15000.00", prov=EvidenceProvenance.INDEPENDENTLY_VERIFIED, status=VerificationStatus.VERIFIED)]
    e = [_expense("5000.00", prov=EvidenceProvenance.INDEPENDENTLY_VERIFIED, status=VerificationStatus.VERIFIED)]

    day_90 = assess_student_profile(
        sp, f, e,
        [_liquidity("30000.00", as_of_date=ref - timedelta(days=90), prov=EvidenceProvenance.INDEPENDENTLY_VERIFIED, status=VerificationStatus.VERIFIED)],
        Decimal("10000.00"),
        as_of=ref,
    )
    assert day_90.explanation["evidence_sufficiency"] == "SUFFICIENT_EVIDENCE"

    day_91 = assess_student_profile(
        sp, f, e,
        [_liquidity("30000.00", as_of_date=ref - timedelta(days=91), prov=EvidenceProvenance.INDEPENDENTLY_VERIFIED, status=VerificationStatus.VERIFIED)],
        Decimal("10000.00"),
        as_of=ref,
    )
    assert day_91.explanation["evidence_sufficiency"] == "LIMITED_EVIDENCE"
    assert day_91.score is not None


def test_st08_verification_preserves_original_evidence_provenance():
    """ST-08: Verifying a student record must not overwrite original evidence_provenance."""
    from unittest.mock import MagicMock
    from app.models.student import EvidenceProvenance, StudentFundingRecord, VerificationStatus
    from app.models.user import UserRole
    from app.schemas.student import RecordVerificationUpdate
    from app.services.student import StudentService

    db = MagicMock()
    svc = StudentService(db)
    svc._safe_audit = MagicMock()

    record = StudentFundingRecord(
        student_profile_id=uuid.uuid4(),
        source_type="SCHOLARSHIP",
        provider_or_source="State Merit Scholarship",
        amount=Decimal("24000.00"),
        frequency="SEMESTER",
        evidence_provenance=EvidenceProvenance.DOCUMENT_UPLOADED,
        verification_status=VerificationStatus.PENDING_REVIEW,
    )
    record.id = uuid.uuid4()

    updated = svc._apply_verification(
        record=record,
        update=RecordVerificationUpdate(
            verification_status=VerificationStatus.VERIFIED,
            reviewer_notes="Verified against award letter",
        ),
        reviewer_user_id=uuid.uuid4(),
        reviewer_role=UserRole.REVIEWER,
        kind="funding",
    )

    assert updated.verification_status == VerificationStatus.VERIFIED
    assert updated.evidence_provenance == EvidenceProvenance.DOCUMENT_UPLOADED
    assert updated.reviewer_notes == "Verified against award letter"
