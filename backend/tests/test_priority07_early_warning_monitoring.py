"""Priority 7 — Early-Warning & Financial Stress Monitoring: 40+ Benchmarks, FP Evaluation & Service/API Tests."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.flexicredit.monitoring.engine import evaluate_financial_monitoring
from app.flexicredit.monitoring.models import (
    AffordabilitySnapshotPoint,
    MonitoringInputSnapshot,
    NormalizedIncomeObservation,
    RepaymentShortfallPoint,
    SignalCode,
    SignalEvaluationStatus,
    WarningEventType,
    WarningSeverity,
    WarningStatus,
)
from app.models.affordability import AffordabilityAssessment
from app.models.applicant import ApplicantProfile, ApplicantSegment
from app.models.audit import AuditLog
from app.models.base import Base
from app.models.consent import Consent, ConsentDataSource
from app.models.income import (
    IncomeEvent,
    IncomeEventStatus,
    IncomeEventType,
    IncomeRecurrenceClassification,
    IncomeSource,
    IncomeSourceCategory,
    IncomeSourceStatus,
)
from app.models.monitoring import FinancialWarning, WarningNotification
from app.models.student import EvidenceProvenance, VerificationStatus
from app.models.user import User, UserRole
from app.schemas.monitoring import MonitoringEvaluationRequest
from app.services.exceptions import ConsentRequiredError
from app.services.monitoring import MonitoringService

AS_OF = date(2026, 12, 31)


def _obs(
    ev_id: str,
    days_ago: int,
    amt: str,
    *,
    status: str = "SETTLED",
    recurrence: str = "REGULAR",
    src: str = "QuickDeliver",
) -> NormalizedIncomeObservation:
    return NormalizedIncomeObservation(
        event_id=ev_id,
        source_id=f"src-{src}",
        source_name=src,
        net_amount=Decimal(amt),
        currency="INR",
        event_date=AS_OF - timedelta(days=days_ago),
        status=status,
        recurrence_classification=recurrence,
    )


def _aff_pt(
    aid: str,
    days_ago: int,
    *,
    essential: str = "8000.00",
    obligations: str = "1000.00",
    liq: str | None = "12000.00",
    req_liq: str = "8000.00",
    fresh: bool = True,
    cls: str = "AFFORDABLE_ALL_SCENARIOS",
) -> AffordabilitySnapshotPoint:
    return AffordabilitySnapshotPoint(
        assessment_id=aid,
        created_at=datetime(2026, 12, 31, tzinfo=timezone.utc) - timedelta(days=days_ago),
        currency="INR",
        classification=cls,
        evidence_sufficient=True,
        essential_monthly_expenses=Decimal(essential),
        existing_monthly_obligations=Decimal(obligations),
        eligible_liquid_reserves=Decimal(liq) if liq is not None else None,
        required_minimum_liquidity_reserve=Decimal(req_liq),
        liquidity_fresh=fresh,
    )


def _sig(res, code: SignalCode):
    return next(s for s in res.signals if s.signal_code == code)


# ---------------------------------------------------------------------------
# 1. PAYOUT_DECLINE Benchmarks (01..06)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "recent_amt,expected_status,expected_sev",
    [
        ("19000.00", SignalEvaluationStatus.NORMAL, WarningSeverity.INFO),      # 5% drop -> normal
        ("16000.00", SignalEvaluationStatus.TRIGGERED, WarningSeverity.LOW),    # 20% drop -> LOW
        ("14000.00", SignalEvaluationStatus.TRIGGERED, WarningSeverity.MODERATE),  # 30% drop -> MODERATE
        ("11000.00", SignalEvaluationStatus.TRIGGERED, WarningSeverity.HIGH),   # 45% drop -> HIGH
        ("8000.00", SignalEvaluationStatus.TRIGGERED, WarningSeverity.CRITICAL),  # 60% drop -> CRITICAL
    ],
)
def test_ew_01_to_05_payout_decline_severity_boundaries(recent_amt, expected_status, expected_sev) -> None:
    # Baseline 60d total = 40000 => normalized 30d = 20000
    snap = MonitoringInputSnapshot(
        applicant_profile_id="app-1",
        applicant_segment="GIG_WORKER",
        currency="INR",
        as_of_date=AS_OF,
        income_observations=[
            _obs("b1", 40, "20000.00"),
            _obs("b2", 55, "20000.00"),
            _obs("r1", 10, recent_amt),
        ],
    )
    s = _sig(evaluate_financial_monitoring(snap), SignalCode.PAYOUT_DECLINE)
    assert s.status == expected_status
    assert s.severity == expected_sev


def test_ew_06_payout_decline_excludes_reversed_and_insufficient_data() -> None:
    snap = MonitoringInputSnapshot(
        applicant_profile_id="app-1",
        applicant_segment="GIG_WORKER",
        currency="INR",
        as_of_date=AS_OF,
        income_observations=[
            _obs("b1", 40, "20000.00", status="REVERSED"),
            _obs("b2", 55, "20000.00"),
            _obs("r1", 10, "5000.00"),
        ],
    )
    s = _sig(evaluate_financial_monitoring(snap), SignalCode.PAYOUT_DECLINE)
    assert s.status == SignalEvaluationStatus.INSUFFICIENT_EVIDENCE


# ---------------------------------------------------------------------------
# 2. INCOME_GAP Benchmarks (07..11)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "days_since_last,expected_status,expected_sev",
    [
        (8, SignalEvaluationStatus.NORMAL, WarningSeverity.INFO),       # < 14d
        (14, SignalEvaluationStatus.TRIGGERED, WarningSeverity.MODERATE),  # 14/7 = 2.0x >= 1.75x
        (18, SignalEvaluationStatus.TRIGGERED, WarningSeverity.HIGH),   # 18/7 = 2.57x >= 2.5x
        (25, SignalEvaluationStatus.TRIGGERED, WarningSeverity.CRITICAL),  # 25/7 = 3.57x >= 3.5x
    ],
)
def test_ew_07_to_10_income_gap_thresholds(days_since_last, expected_status, expected_sev) -> None:
    snap = MonitoringInputSnapshot(
        applicant_profile_id="app-1",
        applicant_segment="GIG_WORKER",
        currency="INR",
        as_of_date=AS_OF,
        income_observations=[
            _obs("e1", days_since_last + 21, "5000.00"),
            _obs("e2", days_since_last + 14, "5000.00"),
            _obs("e3", days_since_last + 7, "5000.00"),
            _obs("e4", days_since_last, "5000.00"),
        ],
    )
    s = _sig(evaluate_financial_monitoring(snap), SignalCode.INCOME_GAP)
    assert s.status == expected_status
    assert s.severity == expected_sev


def test_ew_11_income_gap_insufficient_cadence() -> None:
    snap = MonitoringInputSnapshot(
        applicant_profile_id="app-1",
        applicant_segment="GIG_WORKER",
        currency="INR",
        as_of_date=AS_OF,
        income_observations=[_obs("e1", 25, "5000.00", recurrence="INSUFFICIENT_HISTORY")],
    )
    s = _sig(evaluate_financial_monitoring(snap), SignalCode.INCOME_GAP)
    assert s.status == SignalEvaluationStatus.INSUFFICIENT_EVIDENCE


# ---------------------------------------------------------------------------
# 3. REDUCED_WORK_ACTIVITY Benchmarks (12..15)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "recent_days,base_days,expected_status,expected_sev",
    [
        (None, None, SignalEvaluationStatus.INSUFFICIENT_EVIDENCE, WarningSeverity.INFO),
        (19, 20, SignalEvaluationStatus.NORMAL, WarningSeverity.INFO),
        (14, 20, SignalEvaluationStatus.TRIGGERED, WarningSeverity.LOW),       # 30% drop
        (8, 20, SignalEvaluationStatus.TRIGGERED, WarningSeverity.HIGH),       # 60% drop
    ],
)
def test_ew_12_to_15_reduced_work_activity(recent_days, base_days, expected_status, expected_sev) -> None:
    snap = MonitoringInputSnapshot(
        applicant_profile_id="app-1",
        applicant_segment="GIG_WORKER",
        currency="INR",
        as_of_date=AS_OF,
        recent_activity_days=recent_days,
        baseline_activity_days=base_days,
        activity_evidence_source="CONSENTED_PLATFORM_DAYS",
    )
    s = _sig(evaluate_financial_monitoring(snap), SignalCode.REDUCED_WORK_ACTIVITY)
    assert s.status == expected_status
    assert s.severity == expected_sev


# ---------------------------------------------------------------------------
# 4. ESSENTIAL_EXPENSE_INCREASE & OBLIGATION_INCREASE (16..23)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "curr_exp,expected_status,expected_sev",
    [
        ("8400.00", SignalEvaluationStatus.NORMAL, WarningSeverity.INFO),      # +5%
        ("9200.00", SignalEvaluationStatus.TRIGGERED, WarningSeverity.LOW),    # +15%
        ("10000.00", SignalEvaluationStatus.TRIGGERED, WarningSeverity.MODERATE),  # +25%
        ("11200.00", SignalEvaluationStatus.TRIGGERED, WarningSeverity.HIGH),   # +40%
    ],
)
def test_ew_16_to_19_essential_expense_increase(curr_exp, expected_status, expected_sev) -> None:
    snap = MonitoringInputSnapshot(
        applicant_profile_id="stu-1",
        applicant_segment="STUDENT",
        currency="INR",
        as_of_date=AS_OF,
        affordability_history=[
            _aff_pt("a2", 1, essential=curr_exp),
            _aff_pt("a1", 30, essential="8000.00"),
        ],
    )
    s = _sig(evaluate_financial_monitoring(snap), SignalCode.ESSENTIAL_EXPENSE_INCREASE)
    assert s.status == expected_status
    assert s.severity == expected_sev


@pytest.mark.parametrize(
    "curr_obl,expected_status,expected_sev",
    [
        ("1050.00", SignalEvaluationStatus.NORMAL, WarningSeverity.INFO),
        ("1250.00", SignalEvaluationStatus.TRIGGERED, WarningSeverity.MODERATE),  # +25%
        ("1600.00", SignalEvaluationStatus.TRIGGERED, WarningSeverity.CRITICAL),  # +60%
    ],
)
def test_ew_20_to_22_obligation_increase(curr_obl, expected_status, expected_sev) -> None:
    snap = MonitoringInputSnapshot(
        applicant_profile_id="app-1",
        applicant_segment="GIG_WORKER",
        currency="INR",
        as_of_date=AS_OF,
        affordability_history=[
            _aff_pt("a2", 1, obligations=curr_obl),
            _aff_pt("a1", 30, obligations="1000.00"),
        ],
    )
    s = _sig(evaluate_financial_monitoring(snap), SignalCode.OBLIGATION_INCREASE)
    assert s.status == expected_status
    assert s.severity == expected_sev


def test_ew_23_single_affordability_snapshot_yields_insufficient_evidence() -> None:
    snap = MonitoringInputSnapshot(
        applicant_profile_id="stu-1",
        applicant_segment="STUDENT",
        currency="INR",
        as_of_date=AS_OF,
        affordability_history=[_aff_pt("a1", 1)],
    )
    s = _sig(evaluate_financial_monitoring(snap), SignalCode.ESSENTIAL_EXPENSE_INCREASE)
    assert s.status == SignalEvaluationStatus.INSUFFICIENT_EVIDENCE


# ---------------------------------------------------------------------------
# 5. LIQUIDITY_BUFFER_DECLINE (24..27)
# ---------------------------------------------------------------------------


def test_ew_24_to_27_liquidity_decline_and_stale_handling() -> None:
    # Stale liquidity -> INSUFFICIENT_EVIDENCE (never treated as zero)
    stale_snap = MonitoringInputSnapshot(
        applicant_profile_id="stu-1",
        applicant_segment="STUDENT",
        currency="INR",
        as_of_date=AS_OF,
        affordability_history=[_aff_pt("a1", 100, liq="10000.00", fresh=False)],
    )
    assert _sig(evaluate_financial_monitoring(stale_snap), SignalCode.LIQUIDITY_BUFFER_DECLINE).status == SignalEvaluationStatus.INSUFFICIENT_EVIDENCE

    # 25% drop (16000 -> 12000) above 8000 reserve => LOW
    low_snap = MonitoringInputSnapshot(
        applicant_profile_id="stu-1",
        applicant_segment="STUDENT",
        currency="INR",
        as_of_date=AS_OF,
        affordability_history=[
            _aff_pt("a2", 1, liq="12000.00", req_liq="8000.00"),
            _aff_pt("a1", 30, liq="16000.00", req_liq="8000.00"),
        ],
    )
    s_low = _sig(evaluate_financial_monitoring(low_snap), SignalCode.LIQUIDITY_BUFFER_DECLINE)
    assert s_low.status == SignalEvaluationStatus.TRIGGERED
    assert s_low.severity == WarningSeverity.LOW

    # Below 50% of required reserve => CRITICAL
    crit_snap = MonitoringInputSnapshot(
        applicant_profile_id="stu-1",
        applicant_segment="STUDENT",
        currency="INR",
        as_of_date=AS_OF,
        affordability_history=[
            _aff_pt("a2", 1, liq="3000.00", req_liq="8000.00"),
            _aff_pt("a1", 30, liq="12000.00", req_liq="8000.00"),
        ],
    )
    s_crit = _sig(evaluate_financial_monitoring(crit_snap), SignalCode.LIQUIDITY_BUFFER_DECLINE)
    assert s_crit.status == SignalEvaluationStatus.TRIGGERED
    assert s_crit.severity == WarningSeverity.CRITICAL


# ---------------------------------------------------------------------------
# 6. REPEATED_SCENARIO_SHORTFALL (28..31)
# ---------------------------------------------------------------------------


def test_ew_28_to_31_repeated_scenario_shortfall_and_dedup() -> None:
    now = datetime(2026, 12, 31, tzinfo=timezone.utc)
    # Duplicate reads of the same run_id must NOT count twice
    dup_snap = MonitoringInputSnapshot(
        applicant_profile_id="app-1",
        applicant_segment="GIG_WORKER",
        currency="INR",
        as_of_date=AS_OF,
        shortfall_points=[
            RepaymentShortfallPoint("P4_AFFORDABILITY", "same-id", now, True, False),
            RepaymentShortfallPoint("P4_AFFORDABILITY", "same-id", now, True, False),
        ],
    )
    assert _sig(evaluate_financial_monitoring(dup_snap), SignalCode.REPEATED_SCENARIO_SHORTFALL).status == SignalEvaluationStatus.INSUFFICIENT_EVIDENCE

    # 2 distinct stress-only shortfalls => MODERATE
    stress_snap = MonitoringInputSnapshot(
        applicant_profile_id="app-1",
        applicant_segment="GIG_WORKER",
        currency="INR",
        as_of_date=AS_OF,
        shortfall_points=[
            RepaymentShortfallPoint("P4_AFFORDABILITY", "id-1", now, False, True),
            RepaymentShortfallPoint("P6_REPAYMENT", "id-2", now, False, True),
        ],
    )
    s_mod = _sig(evaluate_financial_monitoring(stress_snap), SignalCode.REPEATED_SCENARIO_SHORTFALL)
    assert s_mod.status == SignalEvaluationStatus.TRIGGERED
    assert s_mod.severity == WarningSeverity.MODERATE

    # 2 distinct expected shortfalls => HIGH
    exp_snap = MonitoringInputSnapshot(
        applicant_profile_id="app-1",
        applicant_segment="GIG_WORKER",
        currency="INR",
        as_of_date=AS_OF,
        shortfall_points=[
            RepaymentShortfallPoint("P4_AFFORDABILITY", "id-1", now, True, False),
            RepaymentShortfallPoint("P4_AFFORDABILITY", "id-2", now, True, False),
        ],
    )
    s_high = _sig(evaluate_financial_monitoring(exp_snap), SignalCode.REPEATED_SCENARIO_SHORTFALL)
    assert s_high.status == SignalEvaluationStatus.TRIGGERED
    assert s_high.severity == WarningSeverity.HIGH


# ---------------------------------------------------------------------------
# 7. Synthetic False-Positive & Detection Coverage Evaluation (32..38)
# ---------------------------------------------------------------------------


def test_ew_32_to_38_synthetic_false_positive_and_detection_evaluation() -> None:
    now = datetime(2026, 12, 31, tzinfo=timezone.utc)
    benign_streams = [
        # 1. Stable weekly income + stable expenses/liquidity
        MonitoringInputSnapshot(
            applicant_profile_id="fp-stable",
            applicant_segment="GIG_WORKER",
            currency="INR",
            as_of_date=AS_OF,
            income_observations=[
                _obs("s1", 55, "5000"), _obs("s2", 48, "5000"), _obs("s3", 41, "5000"),
                _obs("s4", 34, "5000"), _obs("s5", 21, "5000"), _obs("s6", 14, "5000"),
                _obs("s7", 7, "5000"),
            ],
            affordability_history=[_aff_pt("a2", 1), _aff_pt("a1", 30)],
            recent_activity_days=20,
            baseline_activity_days=20,
        ),
        # 2. Normal timing jitter (8-10 days)
        MonitoringInputSnapshot(
            applicant_profile_id="fp-jitter",
            applicant_segment="GIG_WORKER",
            currency="INR",
            as_of_date=AS_OF,
            income_observations=[
                _obs("j1", 52, "6000"), _obs("j2", 43, "6200"), _obs("j3", 33, "5800"),
                _obs("j4", 22, "6100"), _obs("j5", 10, "5900"),
            ],
        ),
        # 3. Mild seasonal variation (-10% < 20% threshold)
        MonitoringInputSnapshot(
            applicant_profile_id="fp-seasonal",
            applicant_segment="GIG_WORKER",
            currency="INR",
            as_of_date=AS_OF,
            income_observations=[
                _obs("se1", 50, "10000"), _obs("se2", 40, "10000"),
                _obs("se3", 15, "9000"),
            ],
        ),
        # 4. Missing telemetry & stale liquidity (must NOT trigger warnings)
        MonitoringInputSnapshot(
            applicant_profile_id="fp-missing",
            applicant_segment="STUDENT",
            currency="INR",
            as_of_date=AS_OF,
            affordability_history=[_aff_pt("m1", 120, liq=None, fresh=False)],
        ),
        # 5. Delayed payout within normal interval
        MonitoringInputSnapshot(
            applicant_profile_id="fp-delayed",
            applicant_segment="GIG_WORKER",
            currency="INR",
            as_of_date=AS_OF,
            income_observations=[
                _obs("d1", 45, "7000"), _obs("d2", 38, "7000"), _obs("d3", 10, "7000"),
                _obs("d4", 3, "7000", status="DELAYED"),
            ],
        ),
    ]

    total_benign_evals = 0
    false_positives = 0
    for snap in benign_streams:
        out = evaluate_financial_monitoring(snap)
        total_benign_evals += len(out.signals)
        false_positives += out.triggered_count

    assert total_benign_evals == 35
    assert false_positives == 0

    # Genuine multi-signal deterioration stream (6 injected deteriorations)
    det_snap = MonitoringInputSnapshot(
        applicant_profile_id="det-1",
        applicant_segment="GIG_WORKER",
        currency="INR",
        as_of_date=AS_OF,
        income_observations=[
            _obs("b1", 55, "15000"), _obs("b2", 48, "15000"), _obs("b3", 41, "15000"),
            _obs("r1", 25, "8000"),  # both payout drop and 25d gap
        ],
        affordability_history=[
            _aff_pt("a2", 1, essential="12000", obligations="1800", liq="4000", req_liq="8000", cls="UNAFFORDABLE_EXPECTED"),
            _aff_pt("a1", 30, essential="8000", obligations="1000", liq="12000", req_liq="8000", cls="UNAFFORDABLE_EXPECTED"),
        ],
        shortfall_points=[
            RepaymentShortfallPoint("P4_AFFORDABILITY", "a1", now, True, False),
            RepaymentShortfallPoint("P4_AFFORDABILITY", "a2", now, True, False),
        ],
        recent_activity_days=8,
        baseline_activity_days=20,
    )
    det_out = evaluate_financial_monitoring(det_snap)
    assert det_out.triggered_count == 7  # all 7 injected/derived stress signals detected


# ---------------------------------------------------------------------------
# 8. Service Persistence, Deduplication, Lifecycle, Consent & Audit (39..45)
# ---------------------------------------------------------------------------


@pytest.fixture()
def db_session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


def test_ew_39_to_45_service_lifecycle_dedup_consent_and_notifications(db_session: Session) -> None:
    user = User(
        id=uuid4(),
        email="p7-gig@credora.test",
        password_hash="hash",
        role=UserRole.APPLICANT,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()

    profile = ApplicantProfile(
        id=uuid4(),
        user_id=user.id,
        applicant_segment=ApplicantSegment.GIG_WORKER,
        gig_work_type="DELIVERY",
    )
    db_session.add(profile)
    db_session.flush()

    svc = MonitoringService(db=db_session)

    # Without consent -> ConsentRequiredError
    with pytest.raises(ConsentRequiredError):
        svc.run_evaluation(
            applicant_profile_id=profile.id,
            request=MonitoringEvaluationRequest(as_of_date=AS_OF),
        )

    # Grant consent
    consent = Consent(
        id=uuid4(),
        applicant_profile_id=profile.id,
        data_source=ConsentDataSource.FINANCIAL_ACTIVITY,
        purpose="Monitoring",
        granted=True,
        granted_at=datetime.now(timezone.utc),
    )
    db_session.add(consent)

    # Seed multi-source P2 income with a 50% payout decline
    src = IncomeSource(
        id=uuid4(),
        applicant_profile_id=profile.id,
        display_name="QuickDeliver",
        source_identifier="qd-1",
        category=IncomeSourceCategory.DELIVERY_PLATFORM,
        currency="INR",
        status=IncomeSourceStatus.ACTIVE,
        provenance=EvidenceProvenance.SYNTHETIC_TEST_DATA,
        verification_status=VerificationStatus.VERIFIED,
    )
    db_session.add(src)
    db_session.flush()

    for idx, (days_ago, amt) in enumerate([(55, "15000.00"), (45, "15000.00"), (35, "15000.00"), (10, "7000.00")]):
        ev_dt = datetime(2026, 12, 31, tzinfo=timezone.utc) - timedelta(days=days_ago)
        db_session.add(
            IncomeEvent(
                id=uuid4(),
                income_source_id=src.id,
                applicant_profile_id=profile.id,
                event_type=IncomeEventType.PAYOUT,
                status=IncomeEventStatus.SETTLED,
                gross_amount=Decimal(amt),
                normalized_amount=Decimal(amt),
                currency="INR",
                occurred_at_utc=ev_dt,
                idempotency_key=f"p7-ev-{idx}",
                provenance=EvidenceProvenance.SYNTHETIC_TEST_DATA,
                verification_status=VerificationStatus.VERIFIED,
            )
        )
    db_session.commit()

    # Run 1 -> creates warning + 1 in-app notification
    eval1 = svc.run_evaluation(
        applicant_profile_id=profile.id,
        request=MonitoringEvaluationRequest(as_of_date=AS_OF),
        actor_user_id=user.id,
    )
    assert eval1.triggered_count >= 1
    warnings_after_1 = db_session.query(FinancialWarning).filter(FinancialWarning.applicant_profile_id == profile.id).all()
    notifs_after_1 = db_session.query(WarningNotification).filter(WarningNotification.applicant_profile_id == profile.id).all()
    assert len(warnings_after_1) >= 1
    assert len(notifs_after_1) == len(warnings_after_1)

    # Run 2 (unchanged evidence) -> NO duplicate warnings, NO duplicate notifications
    svc.run_evaluation(
        applicant_profile_id=profile.id,
        request=MonitoringEvaluationRequest(as_of_date=AS_OF),
        actor_user_id=user.id,
    )
    warnings_after_2 = db_session.query(FinancialWarning).filter(FinancialWarning.applicant_profile_id == profile.id).all()
    notifs_after_2 = db_session.query(WarningNotification).filter(WarningNotification.applicant_profile_id == profile.id).all()
    assert len(warnings_after_2) == len(warnings_after_1)
    assert len(notifs_after_2) == len(notifs_after_1)

    # Acknowledge & Resolve lifecycle
    w_id = warnings_after_2[0].id
    acked = svc.acknowledge_warning(warning_id=w_id, actor_user_id=user.id, note="Noted")
    assert acked.status == WarningStatus.ACKNOWLEDGED
    resolved = svc.resolve_warning(warning_id=w_id, actor_user_id=user.id, note="Reviewed")
    assert resolved.status == WarningStatus.RESOLVED
    assert any(e.event_type == WarningEventType.RESOLVED for e in resolved.events)

    # Audit events persisted
    audit_actions = {row.action for row in db_session.query(AuditLog).all()}
    assert "FINANCIAL_MONITORING_EVALUATION_CREATED" in audit_actions
    assert "FINANCIAL_WARNING_ACKNOWLEDGED" in audit_actions
    assert "FINANCIAL_WARNING_RESOLVED" in audit_actions
    assert "FINANCIAL_WARNING_NOTIFICATION_CREATED" in audit_actions
