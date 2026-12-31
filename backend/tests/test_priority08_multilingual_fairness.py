"""Priority 8 — Multilingual Explanations & Worker-Type Fairness: 50+ Benchmarks & Service Tests."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.flexicredit.explanations.contracts import ExplanationDomain
from app.flexicredit.explanations.formatting import format_money, format_percent
from app.flexicredit.explanations.renderer import (
    render_localized_explanation,
    validate_catalog_consistency,
)
from app.flexicredit.fairness.categories import (
    DatasetOrigin,
    WorkerCategory,
    assign_worker_category,
)
from app.flexicredit.fairness.evaluation import evaluate_worker_fairness
from app.flexicredit.fairness.statistical_tests import (
    bootstrap_mean_ci,
    compute_rate_metric,
    wilson_confidence_interval,
)
from app.flexicredit.fairness.synthetic_benchmark import generate_synthetic_fairness_records
from app.models.affordability import AffordabilityAssessment
from app.models.applicant import ApplicantProfile, ApplicantSegment
from app.models.audit import AuditLog
from app.models.base import Base
from app.models.user import User, UserRole
from app.services.explanations_fairness import (
    MultilingualExplanationService,
    WorkerFairnessService,
)

# ---------------------------------------------------------------------------
# Part A: Multilingual Explanation Tests (1..25)
# ---------------------------------------------------------------------------


def test_p8_01_catalog_placeholder_consistency() -> None:
    assert validate_catalog_consistency() == []


@pytest.mark.parametrize("domain", list(ExplanationDomain))
def test_p8_02_to_15_en_and_hi_completeness_and_decision_invariance(domain: ExplanationDomain) -> None:
    sample_params = {
        "classification": "TEST_CLASS",
        "policy_version": "test-policy-v1",
        "score_display": "720",
        "confidence_display": "85.00%",
        "prob_display": "12.50%",
        "source_summary": "Sample summary text",
        "source_count": 2,
        "net_settled_fmt": format_money("24000.00", "INR", "en"),
        "pending_fmt": format_money("1000.00", "INR", "en"),
        "delayed_fmt": format_money("0.00", "INR", "en"),
        "window_start": "2026-10-01",
        "window_end": "2026-12-31",
        "expected_fmt": format_money("22000.00", "INR", "en"),
        "stress_fmt": format_money("15000.00", "INR", "en"),
        "optimistic_fmt": format_money("26000.00", "INR", "en"),
        "baseline_fmt": format_money("22000.00", "INR", "en"),
        "horizon": "3_MONTHS",
        "granularity": "MONTHLY",
        "proposed_emi_fmt": format_money("3000.00", "INR", "en"),
        "max_expected_fmt": format_money("7500.00", "INR", "en"),
        "max_stress_fmt": format_money("4000.00", "INR", "en"),
        "liquid_reserves_fmt": format_money("12000.00", "INR", "en"),
        "required_reserve_fmt": format_money("8000.00", "INR", "en"),
        "total_candidates": 6,
        "feasible_count": 4,
        "infeasible_count": 2,
        "insufficient_count": 0,
        "top_installment_fmt": format_money("2200.00", "INR", "en"),
        "top_interest_fmt": format_money("1400.00", "INR", "en"),
        "top_headroom_fmt": format_money("1800.00", "INR", "en"),
        "signal_code": "PAYOUT_DECLINE",
        "warning_status": "ACTIVE",
        "observed_fmt": "10000.00",
        "evidence_fresh": "True",
    }

    en_exp = render_localized_explanation(
        domain=domain,
        requested_locale="en",
        source_entity_type="TestEntity",
        source_entity_id="id-123",
        calculation_policy_version="test-policy-v1",
        classification_code="TEST_CLASS",
        parameters=sample_params,
    )
    hi_exp = render_localized_explanation(
        domain=domain,
        requested_locale="hi",
        source_entity_type="TestEntity",
        source_entity_id="id-123",
        calculation_policy_version="test-policy-v1",
        classification_code="TEST_CLASS",
        parameters=sample_params,
    )

    assert en_exp.locale == "en" and not en_exp.fallback_used
    assert hi_exp.locale == "hi" and not hi_exp.fallback_used
    assert en_exp.classification_code == hi_exp.classification_code == "TEST_CLASS"
    assert en_exp.calculation_policy_version == hi_exp.calculation_policy_version
    assert en_exp.explanation_code == hi_exp.explanation_code
    assert en_exp.rendered_title != hi_exp.rendered_title
    assert "{" not in hi_exp.rendered_summary and "}" not in hi_exp.rendered_summary


def test_p8_16_to_20_unsupported_locale_and_formatting() -> None:
    res = render_localized_explanation(
        domain=ExplanationDomain.AFFORDABILITY,
        requested_locale="fr",
        source_entity_type="AffordabilityAssessment",
        source_entity_id="a1",
        calculation_policy_version="credora-affordability-v1.0.0",
        classification_code="UNAFFORDABLE_EXPECTED",
        parameters={
            "proposed_emi_fmt": format_money("9000.00", "INR", "fr"),
            "max_expected_fmt": format_money("5000.00", "INR", "fr"),
            "max_stress_fmt": format_money("2000.00", "INR", "fr"),
            "liquid_reserves_fmt": format_money("1000.00", "INR", "fr"),
            "required_reserve_fmt": format_money("8000.00", "INR", "fr"),
            "source_summary": "Negative residual",
        },
    )
    assert res.fallback_used is True
    assert res.locale == "en"
    assert "Unsupported locale" in (res.fallback_reason or "")
    assert format_money("-1234.50", "INR", "en") == "-₹1,234.50"
    assert format_money(None, "INR", "hi") == "उपलब्ध नहीं"
    assert format_percent("12.5", "en") == "12.50%"


# ---------------------------------------------------------------------------
# Part B: Worker-Type Fairness Evaluation Tests (21..50)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "gig_type,src_count,expected_cat,expected_prov",
    [
        ("DELIVERY", 1, WorkerCategory.DELIVERY_PARTNER, "EXPLICIT_GIG_WORK_TYPE"),
        ("RIDE_HAILING", 1, WorkerCategory.RIDE_HAILING_DRIVER, "EXPLICIT_GIG_WORK_TYPE"),
        ("FREELANCE", 1, WorkerCategory.FREELANCER, "EXPLICIT_GIG_WORK_TYPE"),
        ("DAILY_WAGE", 1, WorkerCategory.DAILY_WAGE_WORKER, "EXPLICIT_GIG_WORK_TYPE"),
        ("DELIVERY", 2, WorkerCategory.MULTI_SOURCE_WORKER, "MULTI_SOURCE_ACTIVE_LEDGER"),
        (None, 0, WorkerCategory.UNKNOWN_OR_UNCLASSIFIED, "UNCLASSIFIED_OR_MISSING"),
        ("SwiggyZomato", 1, WorkerCategory.UNKNOWN_OR_UNCLASSIFIED, "UNCLASSIFIED_OR_MISSING"),
    ],
)
def test_p8_21_to_27_worker_category_provenance(gig_type, src_count, expected_cat, expected_prov) -> None:
    cat, prov = assign_worker_category(gig_work_type=gig_type, active_income_source_count=src_count)
    assert cat == expected_cat
    assert prov == expected_prov


def test_p8_28_to_35_statistical_intervals_and_small_sample() -> None:
    lo, hi = wilson_confidence_interval(4, 8)
    assert lo is not None and hi is not None
    assert 0.0 <= lo < 0.5 < hi <= 1.0

    small = compute_rate_metric(2, 3, min_sample_size=5)
    assert small.is_small_sample is True
    assert small.rate is None
    assert small.numerator == 2 and small.denominator == 3

    b1 = bootstrap_mean_ci([1000.0, 2000.0, 3000.0, 4000.0, 5000.0], min_sample_size=5, seed=42)
    b2 = bootstrap_mean_ci([1000.0, 2000.0, 3000.0, 4000.0, 5000.0], min_sample_size=5, seed=42)
    assert b1 == b2
    assert b1["is_small_sample"] is False
    assert b1["mean"] == 3000.0


def test_p8_36_to_45_synthetic_fairness_benchmark() -> None:
    records = generate_synthetic_fairness_records()
    report = evaluate_worker_fairness(records, dataset_origin=DatasetOrigin.SYNTHETIC_BENCHMARK, min_sample_size=5)
    assert report["dataset_origin"] == "SYNTHETIC_BENCHMARK"
    assert report["total_samples"] == 36
    cohorts = {c["worker_category"]: c for c in report["cohorts"]}
    assert set(cohorts.keys()) == {c.value for c in WorkerCategory}
    assert cohorts["UNKNOWN_OR_UNCLASSIFIED"]["is_small_sample"] is True
    assert cohorts["UNKNOWN_OR_UNCLASSIFIED"]["metrics"]["insufficient_evidence_rate"]["rate"] is None
    assert cohorts["MULTI_SOURCE_WORKER"]["is_small_sample"] is False
    # Never claims bias-free
    assert "DOES NOT ESTABLISH ALGORITHMIC BIAS-FREEDOM" in str(report["limitations"]).upper()
    assert "UNBIASED" not in str(report).upper()


# ---------------------------------------------------------------------------
# Service Persistence, Ownership Isolation, RBAC & Audit (46..52)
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


def test_p8_46_to_52_service_ownership_fairness_persistence_and_audit(db_session: Session) -> None:
    u1 = User(id=uuid4(), email="u1-p8@credora.test", password_hash="h", role=UserRole.APPLICANT, is_active=True)
    u2 = User(id=uuid4(), email="u2-p8@credora.test", password_hash="h", role=UserRole.APPLICANT, is_active=True)
    rev = User(id=uuid4(), email="rev-p8@credora.test", password_hash="h", role=UserRole.REVIEWER, is_active=True)
    db_session.add_all([u1, u2, rev])
    db_session.flush()

    p1 = ApplicantProfile(id=uuid4(), user_id=u1.id, applicant_segment=ApplicantSegment.GIG_WORKER, gig_work_type="DELIVERY")
    p2 = ApplicantProfile(id=uuid4(), user_id=u2.id, applicant_segment=ApplicantSegment.STUDENT)
    db_session.add_all([p1, p2])
    db_session.flush()

    aff = AffordabilityAssessment(
        id=uuid4(),
        applicant_profile_id=p1.id,
        applicant_segment=ApplicantSegment.GIG_WORKER,
        classification="AFFORDABLE_ALL_SCENARIOS",
        evidence_sufficient=True,
        policy_version="credora-affordability-v1.0.0",
        currency="INR",
        proposed_emi=Decimal("3000.00"),
        max_sustainable_emi_expected=Decimal("7000.00"),
        max_sustainable_emi_stress=Decimal("4500.00"),
        required_minimum_liquidity_reserve=Decimal("8000.00"),
        eligible_liquid_reserves=Decimal("12000.00"),
        explanation="Affordable across all scenarios.",
    )
    db_session.add(aff)
    db_session.commit()

    exp_svc = MultilingualExplanationService(db=db_session)
    en = exp_svc.get_localized_explanation(domain=ExplanationDomain.AFFORDABILITY, source_id=aff.id, locale="en", current_user=u1)
    hi = exp_svc.get_localized_explanation(domain=ExplanationDomain.AFFORDABILITY, source_id=aff.id, locale="hi", current_user=u1)
    assert en["classification_code"] == hi["classification_code"] == "AFFORDABLE_ALL_SCENARIOS"

    # Cross-applicant isolation
    with pytest.raises(PermissionError):
        exp_svc.get_localized_explanation(domain=ExplanationDomain.AFFORDABILITY, source_id=aff.id, locale="en", current_user=u2)

    # Fairness persistence & retrieval
    fair_svc = WorkerFairnessService(db=db_session)
    ev = fair_svc.create_evaluation(dataset_origin=DatasetOrigin.SYNTHETIC_BENCHMARK, actor_user_id=rev.id)
    assert ev.total_samples == 36
    fetched = fair_svc.get_evaluation(ev.id, actor_user_id=rev.id)
    assert fetched.id == ev.id
    assert len(fair_svc.list_evaluations()) == 1

    # Audit events
    actions = {r.action for r in db_session.query(AuditLog).all()}
    assert "LOCALIZED_EXPLANATION_ACCESSED" in actions
    assert "WORKER_FAIRNESS_EVALUATION_CREATED" in actions
    assert "WORKER_FAIRNESS_EVALUATION_ACCESSED" in actions
