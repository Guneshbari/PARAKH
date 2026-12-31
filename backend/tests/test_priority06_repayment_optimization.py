"""Priority 6 — Adaptive Repayment Optimization: Benchmarks (REP-OPT-BENCH-001..035), Property & API Tests."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.models.base import Base
from app.schemas.repayment import RepaymentOptimizationRequest
from app.services.repayment import RepaymentOptimizationService

from app.core.security import create_access_token, hash_password
from app.flexicredit.repayment.candidate_generator import generate_candidate_plans
from app.flexicredit.repayment.engine import run_repayment_optimization
from app.flexicredit.repayment.feasibility import UpstreamFinancialContext
from app.flexicredit.repayment.models import (
    CandidateSpec,
    FeasibilityStatus,
    FeeTreatment,
    OptimizationOutcomeStatus,
    RepaymentFrequency,
)
from app.flexicredit.repayment.schedule import build_amortization_schedule
from app.models.affordability import AffordabilityAssessment
from app.models.applicant import ApplicantProfile, ApplicantSegment
from app.models.audit import AuditLog
from app.models.consent import Consent, ConsentDataSource
from app.models.simulation import (
    DataSufficiencyTier,
    IncomeSimulationRun,
    ProjectionGranularity,
    ScenarioConfidenceLabel,
    SimulationHorizon,
    SimulationStatus,
)
from app.models.user import User, UserRole


def _ctx(
    *,
    segment: str = "GIG_WORKER",
    currency: str = "INR",
    p4_cls: str = "AFFORDABLE_ALL_SCENARIOS",
    p4_ok: bool = True,
    max_exp: Decimal = Decimal("8000.00"),
    max_str: Decimal = Decimal("5000.00"),
    req_liq: Decimal = Decimal("8000.00"),
    elig_liq: Decimal = Decimal("12000.00"),
    essential: Decimal = Decimal("8000.00"),
    obligations: Decimal = Decimal("1000.00"),
    replenish: Decimal = Decimal("0.00"),
    exp_inc: Decimal | None = Decimal("22000.00"),
    str_inc: Decimal | None = Decimal("15000.00"),
    all_verified: bool = True,
) -> UpstreamFinancialContext:
    return UpstreamFinancialContext(
        applicant_segment=segment,
        currency=currency,
        p4_classification=p4_cls,
        p4_evidence_sufficient=p4_ok,
        p4_max_sustainable_emi_expected=max_exp,
        p4_max_sustainable_emi_stress=max_str,
        p4_required_minimum_liquidity_reserve=req_liq,
        p4_eligible_liquid_reserves=elig_liq,
        essential_monthly_expenses=essential,
        existing_monthly_obligations=obligations,
        reserve_replenishment_deduction=replenish,
        expected_monthly_income=exp_inc,
        stress_monthly_income=str_inc,
        all_critical_verified=all_verified,
    )


# ---------------------------------------------------------------------------
# Independent Oracle & Benchmark Suite (REP-OPT-BENCH-001 .. 035)
# ---------------------------------------------------------------------------


def test_rep_opt_bench_001_zero_interest_amortization() -> None:
    spec = CandidateSpec("P1", Decimal("12000.00"), Decimal("0.0000"), Decimal("0.00"), Decimal("0.0000"), FeeTreatment.UPFRONT, 12, RepaymentFrequency.MONTHLY, date(2027, 1, 5))
    res = build_amortization_schedule(spec)
    assert res.periodic_installment == Decimal("1000.00")
    assert res.total_interest == Decimal("0.00")
    assert res.total_repayment == Decimal("12000.00")
    assert res.reconciled is True
    assert res.schedule[-1].closing_principal == Decimal("0.00")


def test_rep_opt_bench_002_positive_fixed_interest_independent_oracle() -> None:
    # Independent oracle: P=10000, r=0.01, n=12 => 10000*0.01*(1.01^12)/(1.01^12 - 1) = 888.49
    p = Decimal("10000.00")
    r = Decimal("0.01")
    n = 12
    oracle_emi = (p * r * ((1 + r) ** n) / (((1 + r) ** n) - 1)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    assert oracle_emi == Decimal("888.49")

    spec = CandidateSpec("P2", p, Decimal("12.0000"), Decimal("0.00"), Decimal("0.0000"), FeeTreatment.UPFRONT, 12, RepaymentFrequency.MONTHLY, date(2027, 1, 5))
    res = build_amortization_schedule(spec)
    assert res.periodic_installment == oracle_emi
    assert res.reconciled is True
    assert sum((e.principal_repaid for e in res.schedule), Decimal("0.00")) == p


def test_rep_opt_bench_003_very_low_positive_interest() -> None:
    spec = CandidateSpec("P3", Decimal("10000.00"), Decimal("0.5000"), Decimal("0.00"), Decimal("0.0000"), FeeTreatment.UPFRONT, 12, RepaymentFrequency.MONTHLY, date(2027, 1, 5))
    res = build_amortization_schedule(spec)
    assert res.total_interest > Decimal("0.00")
    assert res.total_interest < Decimal("50.00")
    assert res.reconciled is True


def test_rep_opt_bench_004_high_configured_interest() -> None:
    spec = CandidateSpec("P4", Decimal("10000.00"), Decimal("36.0000"), Decimal("0.00"), Decimal("0.0000"), FeeTreatment.UPFRONT, 12, RepaymentFrequency.MONTHLY, date(2027, 1, 5))
    res = build_amortization_schedule(spec)
    assert res.periodic_installment > Decimal("1000.00")
    assert res.effective_annual_rate_pct > Decimal("36.0000")
    assert res.reconciled is True


def test_rep_opt_bench_005_zero_principal_boundary() -> None:
    spec = CandidateSpec("P5", Decimal("0.00"), Decimal("12.0000"), Decimal("0.00"), Decimal("0.0000"), FeeTreatment.UPFRONT, 6, RepaymentFrequency.MONTHLY, date(2027, 1, 5))
    res = build_amortization_schedule(spec)
    assert res.periodic_installment == Decimal("0.00")
    assert res.total_repayment == Decimal("0.00")
    assert res.reconciled is True


def test_rep_opt_bench_006_to_008_negative_inputs_rejected() -> None:
    with pytest.raises(ValueError):
        generate_candidate_plans(principals=[Decimal("-100.00")], annual_interest_rates_pct=[Decimal("10")], flat_fee=Decimal("0"), percentage_fee_pct=Decimal("0"), fee_treatments=[FeeTreatment.UPFRONT], tenures_months=[6], frequencies=[RepaymentFrequency.MONTHLY], start_dates=[date(2027, 1, 5)])
    with pytest.raises(ValueError):
        generate_candidate_plans(principals=[Decimal("1000.00")], annual_interest_rates_pct=[Decimal("-1")], flat_fee=Decimal("0"), percentage_fee_pct=Decimal("0"), fee_treatments=[FeeTreatment.UPFRONT], tenures_months=[6], frequencies=[RepaymentFrequency.MONTHLY], start_dates=[date(2027, 1, 5)])
    with pytest.raises(ValueError):
        generate_candidate_plans(principals=[Decimal("1000.00")], annual_interest_rates_pct=[Decimal("10")], flat_fee=Decimal("-5"), percentage_fee_pct=Decimal("0"), fee_treatments=[FeeTreatment.UPFRONT], tenures_months=[6], frequencies=[RepaymentFrequency.MONTHLY], start_dates=[date(2027, 1, 5)])


def test_rep_opt_bench_009_to_011_fees_zero_upfront_financed() -> None:
    s_zero = build_amortization_schedule(CandidateSpec("F0", Decimal("10000"), Decimal("0"), Decimal("0"), Decimal("0"), FeeTreatment.UPFRONT, 10, RepaymentFrequency.MONTHLY, date(2027, 1, 5)))
    assert s_zero.total_fees == Decimal("0.00")

    s_up = build_amortization_schedule(CandidateSpec("FU", Decimal("10000"), Decimal("0"), Decimal("200"), Decimal("1.00"), FeeTreatment.UPFRONT, 10, RepaymentFrequency.MONTHLY, date(2027, 1, 5)))
    assert s_up.total_fees == Decimal("300.00")
    assert s_up.financed_principal == Decimal("10000.00")
    assert s_up.schedule[0].fees_due == Decimal("300.00")
    assert s_up.total_repayment == Decimal("10300.00")

    s_fin = build_amortization_schedule(CandidateSpec("FF", Decimal("10000"), Decimal("0"), Decimal("200"), Decimal("1.00"), FeeTreatment.FINANCED, 10, RepaymentFrequency.MONTHLY, date(2027, 1, 5)))
    assert s_fin.total_fees == Decimal("300.00")
    assert s_fin.financed_principal == Decimal("10300.00")
    assert s_fin.upfront_fee == Decimal("0.00")
    assert s_fin.periodic_installment == Decimal("1030.00")
    assert s_fin.total_repayment == Decimal("10300.00")


def test_rep_opt_bench_012_to_016_tenures_and_frequencies() -> None:
    # Short (3m) & Long (36m)
    s3 = build_amortization_schedule(CandidateSpec("S3", Decimal("12000"), Decimal("12"), Decimal("0"), Decimal("0"), FeeTreatment.UPFRONT, 3, RepaymentFrequency.MONTHLY, date(2027, 1, 31)))
    assert len(s3.schedule) == 3
    # Jan 31 -> Feb 28 clamping
    assert s3.schedule[1].repayment_date == date(2027, 2, 28)

    s36 = build_amortization_schedule(CandidateSpec("S36", Decimal("12000"), Decimal("12"), Decimal("0"), Decimal("0"), FeeTreatment.UPFRONT, 36, RepaymentFrequency.MONTHLY, date(2027, 1, 5)))
    assert len(s36.schedule) == 36

    # Weekly (52/yr) & Biweekly (26/yr)
    sw = build_amortization_schedule(CandidateSpec("SW", Decimal("12000"), Decimal("12"), Decimal("0"), Decimal("0"), FeeTreatment.UPFRONT, 6, RepaymentFrequency.WEEKLY, date(2027, 1, 5)))
    assert sw.periods_per_year == 52
    assert (sw.schedule[1].repayment_date - sw.schedule[0].repayment_date).days == 7

    sb = build_amortization_schedule(CandidateSpec("SB", Decimal("12000"), Decimal("12"), Decimal("0"), Decimal("0"), FeeTreatment.UPFRONT, 6, RepaymentFrequency.BIWEEKLY, date(2027, 1, 5)))
    assert sb.periods_per_year == 26
    assert (sb.schedule[1].repayment_date - sb.schedule[0].repayment_date).days == 14


def test_rep_opt_bench_017_to_018_invalid_tenure_and_bounds() -> None:
    with pytest.raises(ValueError):
        generate_candidate_plans(principals=[Decimal("1000")], annual_interest_rates_pct=[Decimal("10")], flat_fee=Decimal("0"), percentage_fee_pct=Decimal("0"), fee_treatments=[FeeTreatment.UPFRONT], tenures_months=[0], frequencies=[RepaymentFrequency.MONTHLY], start_dates=[date(2027, 1, 5)])
    with pytest.raises(ValueError):
        generate_candidate_plans(principals=[Decimal("1000")], annual_interest_rates_pct=[Decimal("10")], flat_fee=Decimal("0"), percentage_fee_pct=Decimal("0"), fee_treatments=[FeeTreatment.UPFRONT], tenures_months=[61], frequencies=[RepaymentFrequency.MONTHLY], start_dates=[date(2027, 1, 5)])


def test_rep_opt_bench_019_expected_feasible_stress_infeasible() -> None:
    # Expected cap=7000, Stress cap=2500. Installment ~4221 => expected passes, stress fails => INFEASIBLE
    ctx = _ctx(max_exp=Decimal("7000.00"), max_str=Decimal("2500.00"))
    res = run_repayment_optimization(ctx=ctx, principals=[Decimal("24000")], annual_interest_rates_pct=[Decimal("12")], tenures_months=[6], frequencies=[RepaymentFrequency.MONTHLY], start_dates=[date(2027, 1, 5)])
    assert res.outcome_status == OptimizationOutcomeStatus.NO_FEASIBLE_PLAN
    assert res.feasible_count == 0
    assert res.plans[0].feasibility_status == FeasibilityStatus.INFEASIBLE
    assert res.plans[0].rank_position is None


def test_rep_opt_bench_020_both_scenarios_feasible() -> None:
    ctx = _ctx(max_exp=Decimal("7000.00"), max_str=Decimal("5000.00"))
    res = run_repayment_optimization(ctx=ctx, principals=[Decimal("24000")], annual_interest_rates_pct=[Decimal("12")], tenures_months=[6, 12], frequencies=[RepaymentFrequency.MONTHLY], start_dates=[date(2027, 1, 5)])
    assert res.outcome_status == OptimizationOutcomeStatus.FEASIBLE_PLANS_FOUND
    assert res.feasible_count == 2
    assert [p.rank_position for p in res.plans] == [1, 2]


def test_rep_opt_bench_021_liquidity_reserve_violation() -> None:
    ctx = _ctx(req_liq=Decimal("15000.00"), elig_liq=Decimal("10000.00"))
    res = run_repayment_optimization(
        ctx=ctx,
        principals=[Decimal("12000")],
        annual_interest_rates_pct=[Decimal("10")],
        tenures_months=[12],
        frequencies=[RepaymentFrequency.MONTHLY],
        start_dates=[date(2027, 1, 5)],
        policy_overrides={"require_strict_reserve_coverage": True},
    )
    assert res.outcome_status == OptimizationOutcomeStatus.NO_FEASIBLE_PLAN
    assert res.plans[0].feasibility_status == FeasibilityStatus.INFEASIBLE


def test_rep_opt_bench_022_to_027_insufficient_evidence_and_caps() -> None:
    # 022: P4 insufficient evidence
    res22 = run_repayment_optimization(ctx=_ctx(p4_cls="INSUFFICIENT_EVIDENCE", p4_ok=False), principals=[Decimal("12000")], annual_interest_rates_pct=[Decimal("10")], tenures_months=[12], frequencies=[RepaymentFrequency.MONTHLY], start_dates=[date(2027, 1, 5)])
    assert res22.outcome_status == OptimizationOutcomeStatus.INSUFFICIENT_EVIDENCE
    assert res22.plans[0].feasibility_status == FeasibilityStatus.INSUFFICIENT_EVIDENCE

    # 023 & 024: Insufficient capacity / installment above cap
    res23 = run_repayment_optimization(ctx=_ctx(max_str=Decimal("500.00")), principals=[Decimal("12000")], annual_interest_rates_pct=[Decimal("10")], tenures_months=[12], frequencies=[RepaymentFrequency.MONTHLY], start_dates=[date(2027, 1, 5)])
    assert res23.plans[0].feasibility_status == FeasibilityStatus.INFEASIBLE

    # 025: Within cap
    res25 = run_repayment_optimization(ctx=_ctx(max_str=Decimal("2000.00")), principals=[Decimal("12000")], annual_interest_rates_pct=[Decimal("10")], tenures_months=[12], frequencies=[RepaymentFrequency.MONTHLY], start_dates=[date(2027, 1, 5)])
    assert res25.plans[0].feasibility_status == FeasibilityStatus.FEASIBLE

    # 026: Missing stress income
    res26 = run_repayment_optimization(ctx=_ctx(str_inc=None), principals=[Decimal("12000")], annual_interest_rates_pct=[Decimal("10")], tenures_months=[12], frequencies=[RepaymentFrequency.MONTHLY], start_dates=[date(2027, 1, 5)])
    assert res26.plans[0].feasibility_status == FeasibilityStatus.INSUFFICIENT_EVIDENCE

    # 027: Missing expected income
    res27 = run_repayment_optimization(ctx=_ctx(exp_inc=None), principals=[Decimal("12000")], annual_interest_rates_pct=[Decimal("10")], tenures_months=[12], frequencies=[RepaymentFrequency.MONTHLY], start_dates=[date(2027, 1, 5)])
    assert res27.plans[0].feasibility_status == FeasibilityStatus.INSUFFICIENT_EVIDENCE


def test_rep_opt_bench_028_to_030_gig_worker_and_student_segments() -> None:
    # 028: Variable gig worker
    gig_res = run_repayment_optimization(ctx=_ctx(segment="GIG_WORKER", max_exp=Decimal("9000"), max_str=Decimal("3200")), principals=[Decimal("24000")], annual_interest_rates_pct=[Decimal("12")], tenures_months=[6, 12], frequencies=[RepaymentFrequency.MONTHLY], start_dates=[date(2027, 1, 5)])
    assert gig_res.feasible_count == 1  # 12m (~2132) passes, 6m (~4141) fails stress
    assert gig_res.infeasible_count == 1

    # 029: Student with eligible support/stipend
    stu_ok = run_repayment_optimization(ctx=_ctx(segment="STUDENT", max_exp=Decimal("3500"), max_str=Decimal("2800"), exp_inc=Decimal("14000"), str_inc=Decimal("11000")), principals=[Decimal("15000")], annual_interest_rates_pct=[Decimal("8")], tenures_months=[12], frequencies=[RepaymentFrequency.MONTHLY], start_dates=[date(2027, 1, 5)])
    assert stu_ok.feasible_count == 1

    # 030: Student with stale/unverified evidence
    stu_stale = run_repayment_optimization(ctx=_ctx(segment="STUDENT", p4_cls="INSUFFICIENT_EVIDENCE", p4_ok=False, all_verified=False), principals=[Decimal("15000")], annual_interest_rates_pct=[Decimal("8")], tenures_months=[12], frequencies=[RepaymentFrequency.MONTHLY], start_dates=[date(2027, 1, 5)])
    assert stu_stale.outcome_status == OptimizationOutcomeStatus.INSUFFICIENT_EVIDENCE


def test_rep_opt_bench_031_to_035_reconciliation_limits_dedup_determinism() -> None:
    # 031: Odd rounding reconciliation (10000 / 3 at 0%)
    s_odd = build_amortization_schedule(CandidateSpec("ODD", Decimal("10000"), Decimal("0"), Decimal("0"), Decimal("0"), FeeTreatment.UPFRONT, 3, RepaymentFrequency.MONTHLY, date(2027, 1, 5)))
    assert s_odd.reconciled is True
    assert s_odd.schedule[-1].closing_principal == Decimal("0.00")
    assert sum((e.principal_repaid for e in s_odd.schedule), Decimal("0.00")) == Decimal("10000.00")

    # 032: No feasible plan
    res_none = run_repayment_optimization(ctx=_ctx(max_str=Decimal("100")), principals=[Decimal("50000")], annual_interest_rates_pct=[Decimal("18")], tenures_months=[6], frequencies=[RepaymentFrequency.MONTHLY], start_dates=[date(2027, 1, 5)])
    assert res_none.outcome_status == OptimizationOutcomeStatus.NO_FEASIBLE_PLAN

    # 033: Candidate limit exceeded (> 64)
    with pytest.raises(ValueError, match="exceeds maximum allowed candidates"):
        generate_candidate_plans(
            principals=[Decimal("10000"), Decimal("20000"), Decimal("30000"), Decimal("40000"), Decimal("50000")],
            annual_interest_rates_pct=[Decimal("10"), Decimal("12"), Decimal("14"), Decimal("16")],
            flat_fee=Decimal("0"),
            percentage_fee_pct=Decimal("0"),
            fee_treatments=[FeeTreatment.UPFRONT],
            tenures_months=[6, 12, 18, 24],
            frequencies=[RepaymentFrequency.MONTHLY],
            start_dates=[date(2027, 1, 5)],
        )

    # 034: Duplicate candidate prevention
    cands = generate_candidate_plans(
        principals=[Decimal("10000"), Decimal("10000.00")],
        annual_interest_rates_pct=[Decimal("12"), Decimal("12.0")],
        flat_fee=Decimal("0"),
        percentage_fee_pct=Decimal("0"),
        fee_treatments=[FeeTreatment.UPFRONT],
        tenures_months=[12, 12],
        frequencies=[RepaymentFrequency.MONTHLY],
        start_dates=[date(2027, 1, 5)],
    )
    assert len(cands) == 1

    # 035: Deterministic ranking
    r1 = run_repayment_optimization(ctx=_ctx(), principals=[Decimal("20000")], annual_interest_rates_pct=[Decimal("10"), Decimal("14")], tenures_months=[6, 12, 18], frequencies=[RepaymentFrequency.MONTHLY, RepaymentFrequency.BIWEEKLY], start_dates=[date(2027, 1, 5)])
    r2 = run_repayment_optimization(ctx=_ctx(), principals=[Decimal("20000")], annual_interest_rates_pct=[Decimal("10"), Decimal("14")], tenures_months=[6, 12, 18], frequencies=[RepaymentFrequency.MONTHLY, RepaymentFrequency.BIWEEKLY], start_dates=[date(2027, 1, 5)])
    assert [p.spec.candidate_id for p in r1.plans] == [p.spec.candidate_id for p in r2.plans]
    assert all(p.rank_position is not None for p in r1.plans if p.feasibility_status == FeasibilityStatus.FEASIBLE)
    assert all(p.rank_position is None for p in r1.plans if p.feasibility_status != FeasibilityStatus.FEASIBLE)


# ---------------------------------------------------------------------------
# Property Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("principal", [Decimal("5000"), Decimal("25000"), Decimal("75000")])
@pytest.mark.parametrize("rate", [Decimal("0"), Decimal("9.5"), Decimal("24")])
def test_property_monotonicity_and_reconciliation(principal: Decimal, rate: Decimal) -> None:
    s_base = build_amortization_schedule(CandidateSpec("B", principal, rate, Decimal("0"), Decimal("0"), FeeTreatment.UPFRONT, 12, RepaymentFrequency.MONTHLY, date(2027, 1, 5)))
    s_higher_p = build_amortization_schedule(CandidateSpec("HP", principal + Decimal("1000"), rate, Decimal("0"), Decimal("0"), FeeTreatment.UPFRONT, 12, RepaymentFrequency.MONTHLY, date(2027, 1, 5)))
    s_higher_r = build_amortization_schedule(CandidateSpec("HR", principal, rate + Decimal("2"), Decimal("0"), Decimal("0"), FeeTreatment.UPFRONT, 12, RepaymentFrequency.MONTHLY, date(2027, 1, 5)))

    assert s_base.reconciled is True
    assert all(e.closing_principal >= Decimal("0.00") for e in s_base.schedule)
    assert s_higher_p.total_repayment >= s_base.total_repayment
    assert s_higher_r.total_interest >= s_base.total_interest


# ---------------------------------------------------------------------------
# API, Persistence, RBAC, Audit & Consent Integration Tests
# ---------------------------------------------------------------------------


def _seed_applicant_with_p3_p4(
    db: Session,
    *,
    segment: ApplicantSegment = ApplicantSegment.GIG_WORKER,
) -> tuple[User, ApplicantProfile, IncomeSimulationRun, AffordabilityAssessment, str]:
    user = User(
        id=uuid4(),
        email=f"p6-{segment.value.lower()}-{uuid4().hex[:6]}@credora.test",
        password_hash=hash_password("TestPass123!"),
        role=UserRole.APPLICANT,
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = ApplicantProfile(
        id=uuid4(),
        user_id=user.id,
        applicant_segment=segment,
        gig_work_type="DELIVERY" if segment == ApplicantSegment.GIG_WORKER else None,
    )
    db.add(profile)
    db.flush()

    consent = Consent(
        id=uuid4(),
        applicant_profile_id=profile.id,
        data_source=ConsentDataSource.FINANCIAL_ACTIVITY,
        purpose="Repayment planning simulation",
        granted=True,
        granted_at=datetime.now(timezone.utc),
    )
    db.add(consent)

    sim = IncomeSimulationRun(
        id=uuid4(),
        applicant_profile_id=profile.id,
        status=SimulationStatus.COMPLETED,
        horizon=SimulationHorizon.THREE_MONTHS,
        granularity=ProjectionGranularity.MONTHLY,
        seed=42,
        random_algorithm="PCG64",
        engine_version="credora-sim-v1.0.0",
        assumption_version="credora-assump-v1.0.0",
        currency="INR",
        business_timezone="Asia/Kolkata",
        observation_window_start=datetime(2026, 7, 1, tzinfo=timezone.utc),
        observation_window_end=datetime(2026, 10, 1, tzinfo=timezone.utc),
        data_sufficiency=DataSufficiencyTier.ADEQUATE_DATA,
        confidence_label=ScenarioConfidenceLabel.MODERATE,
        fixed_baseline_monthly=Decimal("22000.00"),
        result_payload={
            "scenarios": {
                "OPTIMISTIC": {"monthly_average": "26000.00"},
                "EXPECTED": {"monthly_average": "22000.00"},
                "STRESS": {"monthly_average": "15500.00"},
            }
        },
    )
    db.add(sim)
    db.flush()

    aff = AffordabilityAssessment(
        id=uuid4(),
        applicant_profile_id=profile.id,
        simulation_run_id=sim.id,
        applicant_segment=segment,
        classification="AFFORDABLE_ALL_SCENARIOS",
        evidence_sufficient=True,
        policy_version="credora-affordability-v1.0.0",
        currency="INR",
        proposed_emi=Decimal("3000.00"),
        max_sustainable_emi_expected=Decimal("7800.00"),
        max_sustainable_emi_stress=Decimal("3900.00"),
        required_minimum_liquidity_reserve=Decimal("8000.00"),
        eligible_liquid_reserves=Decimal("12000.00"),
        scenario_breakdown={
            "scenarios": {
                "EXPECTED": {
                    "monthly_income": "22000.00",
                    "essential_monthly_expenses": "8000.00",
                    "existing_monthly_obligations": "1000.00",
                    "reserve_replenishment_deduction": "0.00",
                },
                "STRESS": {
                    "monthly_income": "15500.00",
                    "essential_monthly_expenses": "8000.00",
                    "existing_monthly_obligations": "1000.00",
                    "reserve_replenishment_deduction": "0.00",
                },
            }
        },
        explanation="Affordable across expected and stress scenarios.",
    )
    db.add(aff)
    db.commit()

    token = create_access_token(subject=str(user.id), role=user.role.value)
    return user, profile, sim, aff, token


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


@pytest.fixture()
def client(db_session: Session):
    pytest.importorskip("multipart")
    from fastapi.testclient import TestClient
    from app.main import app

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_service_repayment_optimization_persistence_and_audit(db_session: Session) -> None:
    user1, profile1, sim1, aff1, _ = _seed_applicant_with_p3_p4(db_session, segment=ApplicantSegment.GIG_WORKER)
    _, profile2, _, _, _ = _seed_applicant_with_p3_p4(db_session, segment=ApplicantSegment.STUDENT)

    svc = RepaymentOptimizationService(db=db_session)
    req = RepaymentOptimizationRequest(
        affordability_assessment_id=aff1.id,
        simulation_run_id=sim1.id,
        currency="INR",
        principals=[Decimal("24000")],
        annual_interest_rates_pct=[Decimal("0"), Decimal("12")],
        flat_fee=Decimal("200"),
        fee_treatments=[FeeTreatment.UPFRONT],
        tenures_months=[6, 12],
        frequencies=[RepaymentFrequency.MONTHLY, RepaymentFrequency.BIWEEKLY],
        start_dates=[date(2027, 1, 5)],
    )
    run = svc.create_optimization(
        applicant_profile_id=profile1.id,
        request=req,
        actor_user_id=user1.id,
    )
    assert run.total_candidates == 8
    assert run.feasible_count > 0

    fetched = svc.get_optimization(run.id, actor_user_id=user1.id)
    assert len(fetched.plans) == 8

    plan_detail = svc.get_plan_detail(run.id, fetched.plans[0].id, actor_user_id=user1.id)
    assert len(plan_detail.schedule_entries) >= 6

    audit_actions = {row.action for row in db_session.query(AuditLog).all()}
    assert "REPAYMENT_OPTIMIZATION_CREATED" in audit_actions
    assert "REPAYMENT_OPTIMIZATION_ACCESSED" in audit_actions
    assert "REPAYMENT_PLAN_ACCESSED" in audit_actions

    stu_run = svc.create_optimization(
        applicant_profile_id=profile2.id,
        request=RepaymentOptimizationRequest(
            currency="INR",
            principals=[Decimal("18000")],
            annual_interest_rates_pct=[Decimal("10")],
            tenures_months=[12],
            frequencies=[RepaymentFrequency.MONTHLY],
            start_dates=[date(2027, 1, 5)],
        ),
        skip_consent_check=True,
    )
    assert stu_run.applicant_segment == ApplicantSegment.STUDENT


def test_api_repayment_optimization_e2e_and_security(client, db_session: Session) -> None:
    user1, profile1, sim1, aff1, token1 = _seed_applicant_with_p3_p4(db_session, segment=ApplicantSegment.GIG_WORKER)
    _, profile2, _, _, token2 = _seed_applicant_with_p3_p4(db_session, segment=ApplicantSegment.STUDENT)

    # Unauthenticated -> 401
    unauth = client.get("/api/v1/repayment/meta/policy")
    assert unauth.status_code == 401

    # Policy meta
    meta = client.get("/api/v1/repayment/meta/policy", headers={"Authorization": f"Bearer {token1}"})
    assert meta.status_code == 200
    assert meta.json()["policy_version"] == "credora-repayment-optimizer-v1.0.0"

    # Create optimization as Gig Worker applicant
    create_res = client.post(
        "/api/v1/repayment/optimizations",
        headers={"Authorization": f"Bearer {token1}"},
        json={
            "affordability_assessment_id": str(aff1.id),
            "simulation_run_id": str(sim1.id),
            "currency": "INR",
            "principals": ["24000"],
            "annual_interest_rates_pct": ["0", "12"],
            "flat_fee": "200",
            "fee_treatments": ["UPFRONT"],
            "tenures_months": [6, 12],
            "frequencies": ["MONTHLY", "BIWEEKLY"],
            "start_dates": ["2027-01-05"],
        },
    )
    assert create_res.status_code == 201, create_res.text
    body = create_res.json()
    assert body["total_candidates"] == 8
    assert body["feasible_count"] > 0
    opt_id = body["id"]
    first_plan_id = body["plans"][0]["id"]

    # Retrieve run, plan detail with schedule, and explanation
    get_res = client.get(f"/api/v1/repayment/optimizations/{opt_id}", headers={"Authorization": f"Bearer {token1}"})
    assert get_res.status_code == 200

    plan_res = client.get(
        f"/api/v1/repayment/optimizations/{opt_id}/plans/{first_plan_id}",
        headers={"Authorization": f"Bearer {token1}"},
    )
    assert plan_res.status_code == 200
    assert len(plan_res.json()["schedule_entries"]) >= 6

    exp_res = client.get(
        f"/api/v1/repayment/optimizations/{opt_id}/explanation",
        headers={"Authorization": f"Bearer {token1}"},
    )
    assert exp_res.status_code == 200
    assert "do NOT constitute a loan offer" in exp_res.json()["disclaimer"]

    # Cross-applicant isolation -> 403
    cross_res = client.get(f"/api/v1/repayment/optimizations/{opt_id}", headers={"Authorization": f"Bearer {token2}"})
    assert cross_res.status_code == 403

    # Audit events persisted
    audit_actions = {row.action for row in db_session.query(AuditLog).all()}
    assert "REPAYMENT_OPTIMIZATION_CREATED" in audit_actions
    assert "REPAYMENT_OPTIMIZATION_ACCESSED" in audit_actions
    assert "REPAYMENT_PLAN_ACCESSED" in audit_actions

    # Reviewer RBAC can run optimization for Student profile
    reviewer = User(
        id=uuid4(),
        email=f"reviewer-p6-{uuid4().hex[:6]}@credora.test",
        password_hash=hash_password("TestPass123!"),
        role=UserRole.REVIEWER,
        is_active=True,
    )
    db_session.add(reviewer)
    db_session.commit()
    rev_token = create_access_token(subject=str(reviewer.id), role=reviewer.role.value)

    rev_res = client.post(
        "/api/v1/repayment/optimizations",
        headers={"Authorization": f"Bearer {rev_token}"},
        json={
            "applicant_profile_id": str(profile2.id),
            "currency": "INR",
            "principals": ["18000"],
            "annual_interest_rates_pct": ["10"],
            "tenures_months": [12],
            "frequencies": ["MONTHLY"],
            "start_dates": ["2027-01-05"],
        },
    )
    assert rev_res.status_code == 201, rev_res.text
    assert rev_res.json()["applicant_segment"] == "STUDENT"
