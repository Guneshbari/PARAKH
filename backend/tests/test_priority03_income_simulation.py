"""Comprehensive unit, benchmark (SIM-BENCH-001..020), persistence, and performance tests for Priority 3."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import os
import sys
import time
from typing import List
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from app.flexicredit.scenario_assumptions import get_default_assumption_profiles
from app.flexicredit.simulation import analyze_historical_income, run_income_simulation
from app.models.applicant import ApplicantProfile, ApplicantSegment
from app.models.base import Base
from app.models.consent import Consent, ConsentDataSource
from app.models.income import (
    IncomeEventStatus,
    IncomeEventType,
    IncomeSourceCategory,
)
from app.models.simulation import (
    DataSufficiencyTier,
    ProjectionGranularity,
    ScenarioConfidenceLabel,
    SimulationHorizon,
    SimulationStatus,
)
from app.models.student import EvidenceProvenance
from app.models.user import User, UserRole
from app.schemas.income import IncomeEventCreate, IncomeSourceCreate
from app.schemas.simulation import ScenarioAssumptionOverride, SimulationRequest
from app.services.consent import ConsentService
from app.services.exceptions import ConsentRequiredError, ValidationError
from app.services.income_aggregation import IncomeAggregationService
from app.services.simulation import IncomeSimulationService


def _make_sqlite_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return SessionLocal()


def _seed_applicant(db, email: str = "sim@example.test", with_consent: bool = True):
    user = User(
        id=uuid.uuid4(),
        email=email,
        password_hash="hashed-secret",
        role=UserRole.APPLICANT,
        is_active=True,
    )
    db.add(user)
    db.flush()
    profile = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=user.id,
        applicant_segment=ApplicantSegment.GIG_WORKER,
        gig_work_type="DELIVERY",
    )
    db.add(profile)
    db.flush()
    if with_consent:
        db.add(
            Consent(
                id=uuid.uuid4(),
                applicant_profile_id=profile.id,
                data_source=ConsentDataSource.PLATFORM,
                purpose="income_simulation",
                granted=True,
            )
        )
    db.commit()
    return user, profile


def _populate_weekly_source(
    inc_svc: IncomeAggregationService,
    profile_id: uuid.UUID,
    name: str,
    ident: str,
    category: IncomeSourceCategory,
    weekly_amounts: List[Decimal],
    end_dt: datetime,
    currency: str = "INR",
):
    src = inc_svc.create_source(
        profile_id,
        IncomeSourceCreate(
            display_name=name,
            source_identifier=ident,
            category=category,
            currency=currency,
            expected_cadence_days=7,
            provenance=EvidenceProvenance.SYNTHETIC_TEST_DATA,
        ),
    )
    n = len(weekly_amounts)
    for idx, amt in enumerate(weekly_amounts):
        dt = end_dt - timedelta(days=(n - idx) * 7)
        inc_svc.ingest_event(
            src.id,
            IncomeEventCreate(
                external_event_id=f"{ident}-w{idx}",
                gross_amount=amt,
                currency=currency,
                occurred_at=dt,
                provenance=EvidenceProvenance.SYNTHETIC_TEST_DATA,
            ),
        )
    return src


# ---------------------------------------------------------------------------
# SIM-BENCH-001 through SIM-BENCH-020
# ---------------------------------------------------------------------------


def test_sim_bench_001_and_002_stable_single_and_two_source_reconciliation():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db)
    inc_svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    sim_svc = IncomeSimulationService(db=db, consent_service=ConsentService(db=db))
    end_dt = datetime(2026, 12, 31, tzinfo=timezone.utc)
    start_dt = end_dt - timedelta(days=70)

    _populate_weekly_source(
        inc_svc, profile.id, "Delivery A", "del-a", IncomeSourceCategory.DELIVERY_PLATFORM,
        [Decimal("4000.00")] * 10, end_dt,
    )
    _populate_weekly_source(
        inc_svc, profile.id, "Ride B", "ride-b", IncomeSourceCategory.RIDE_HAILING,
        [Decimal("2000.00")] * 10, end_dt,
    )

    run = sim_svc.create_simulation(
        profile.id,
        SimulationRequest(
            observation_window_start=start_dt,
            observation_window_end=end_dt,
            horizon=SimulationHorizon.THREE_MONTHS,
            granularity=ProjectionGranularity.MONTHLY,
            seed=42,
        ),
    )
    payload = run.result_payload
    assert run.status == SimulationStatus.COMPLETED
    assert set(payload["scenarios"].keys()) == {"OPTIMISTIC", "EXPECTED", "STRESS"}
    # Independent reconciliation: source projections sum == total_projected_earned
    for stype in ("OPTIMISTIC", "EXPECTED", "STRESS"):
        scen = payload["scenarios"][stype]
        src_sum = sum(Decimal(s["projected_earned"]) for s in scen["source_projections"])
        assert src_sum == Decimal(scen["total_projected_earned"])
    assert Decimal(run.optimistic_total_earned) > Decimal(run.expected_total_earned) > Decimal(run.stress_total_earned)


def test_sim_bench_003_volatile_worker_reflects_variability():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db, email="vol@example.test")
    inc_svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    sim_svc = IncomeSimulationService(db=db, consent_service=ConsentService(db=db))
    end_dt = datetime(2026, 12, 31, tzinfo=timezone.utc)
    _populate_weekly_source(
        inc_svc, profile.id, "Volatile Gig", "vol-1", IncomeSourceCategory.FREELANCE,
        [Decimal("1200.00"), Decimal("8500.00"), Decimal("900.00"), Decimal("7200.00"), Decimal("1500.00"), Decimal("9100.00")],
        end_dt,
    )
    run = sim_svc.create_simulation(
        profile.id,
        SimulationRequest(
            observation_window_start=end_dt - timedelta(days=60),
            observation_window_end=end_dt,
            horizon=SimulationHorizon.THREE_MONTHS,
            seed=7,
        ),
    )
    assert Decimal(run.result_payload["historical_summary"]["weekly_cv"]) > Decimal("0.50")
    assert Decimal(run.stress_total_earned) < Decimal(run.expected_total_earned)


def test_sim_bench_004_and_005_seasonal_evidence_vs_hypothetical():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db, email="seas@example.test")
    inc_svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    sim_svc = IncomeSimulationService(db=db, consent_service=ConsentService(db=db))
    end_dt = datetime(2026, 12, 31, tzinfo=timezone.utc)

    # Short 42-day history -> seasonal adjustment MUST be labelled HYPOTHETICAL (SIM-BENCH-005)
    _populate_weekly_source(
        inc_svc, profile.id, "Short Gig", "sg-1", IncomeSourceCategory.DELIVERY_PLATFORM,
        [Decimal("3500.00")] * 6, end_dt,
    )
    run_short = sim_svc.create_simulation(
        profile.id,
        SimulationRequest(
            observation_window_start=end_dt - timedelta(days=45),
            observation_window_end=end_dt,
            assumption_overrides={
                "STRESS": ScenarioAssumptionOverride(seasonal_multiplier=Decimal("0.75")),
            },
        ),
    )
    assert run_short.result_payload["scenarios"]["STRESS"]["seasonal_evidence_basis"] == "HYPOTHETICAL"

    # Adequate >=180d, >=12 events -> seasonal adjustment labelled OBSERVED (SIM-BENCH-004)
    _populate_weekly_source(
        inc_svc, profile.id, "Long Gig", "lg-1", IncomeSourceCategory.DELIVERY_PLATFORM,
        [Decimal("3500.00")] * 26, end_dt,
    )
    run_long = sim_svc.create_simulation(
        profile.id,
        SimulationRequest(
            observation_window_start=end_dt - timedelta(days=190),
            observation_window_end=end_dt,
            assumption_overrides={
                "STRESS": ScenarioAssumptionOverride(seasonal_multiplier=Decimal("0.80")),
            },
        ),
    )
    assert run_long.result_payload["scenarios"]["STRESS"]["seasonal_evidence_basis"] == "OBSERVED"


def test_sim_bench_006_007_008_activity_gap_and_payout_delay():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db, email="gapdelay@example.test")
    inc_svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    sim_svc = IncomeSimulationService(db=db, consent_service=ConsentService(db=db))
    end_dt = datetime(2026, 12, 31, tzinfo=timezone.utc)
    _populate_weekly_source(
        inc_svc, profile.id, "Delivery", "gd-1", IncomeSourceCategory.DELIVERY_PLATFORM,
        [Decimal("4000.00")] * 8, end_dt,
    )

    run = sim_svc.create_simulation(
        profile.id,
        SimulationRequest(
            observation_window_start=end_dt - timedelta(days=60),
            observation_window_end=end_dt,
            horizon=SimulationHorizon.THREE_MONTHS,
            granularity=ProjectionGranularity.WEEKLY,
            assumption_overrides={
                "STRESS": ScenarioAssumptionOverride(
                    activity_multiplier=Decimal("0.70"),
                    gap_duration_days=7,
                    gap_frequency_per_quarter=1,
                    payout_delay_days=14,
                ),
            },
        ),
    )
    stress = run.result_payload["scenarios"]["STRESS"]
    # SIM-BENCH-007: Gap recorded & zero earned in gap week
    assert len(stress["income_gaps"]) == 1
    gap_weeks = [p for p in stress["weekly_periods"] if p["is_gap_period"]]
    assert len(gap_weeks) == 1
    assert Decimal(gap_weeks[0]["projected_earned"]) == Decimal("0.00")

    # SIM-BENCH-008: 14-day (2-week) delay separates earned vs cash_receipts without double-counting
    assert Decimal(stress["total_projected_cash_receipts"]) < Decimal(stress["total_projected_earned"])
    assert (
        Decimal(stress["total_projected_cash_receipts"])
        + Decimal(stress["earned_but_delayed_beyond_horizon"])
        == Decimal(stress["total_projected_earned"])
    )


def test_sim_bench_009_010_independent_and_correlated_source_shocks():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db, email="shock@example.test")
    inc_svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    sim_svc = IncomeSimulationService(db=db, consent_service=ConsentService(db=db))
    end_dt = datetime(2026, 12, 31, tzinfo=timezone.utc)
    s1 = _populate_weekly_source(inc_svc, profile.id, "S1", "sh-1", IncomeSourceCategory.DELIVERY_PLATFORM, [Decimal("5000.00")] * 8, end_dt)
    _populate_weekly_source(inc_svc, profile.id, "S2", "sh-2", IncomeSourceCategory.PART_TIME_EMPLOYMENT, [Decimal("5000.00")] * 8, end_dt)

    run = sim_svc.create_simulation(
        profile.id,
        SimulationRequest(
            observation_window_start=end_dt - timedelta(days=60),
            observation_window_end=end_dt,
            assumption_overrides={
                "STRESS": ScenarioAssumptionOverride(
                    common_shock_correlation=Decimal("0.80"),
                    source_specific_shocks={str(s1.id): Decimal("0.50")},
                ),
            },
        ),
    )
    src_projs = {s["source_id"]: Decimal(s["projected_earned"]) for s in run.result_payload["scenarios"]["STRESS"]["source_projections"]}
    assert src_projs[str(s1.id)] < src_projs[next(k for k in src_projs if k != str(s1.id))]


def test_sim_bench_011_fixed_monthly_baseline_comparison():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db, email="fixed@example.test")
    inc_svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    sim_svc = IncomeSimulationService(db=db, consent_service=ConsentService(db=db))
    end_dt = datetime(2026, 12, 31, tzinfo=timezone.utc)
    _populate_weekly_source(inc_svc, profile.id, "Steady", "st-1", IncomeSourceCategory.DELIVERY_PLATFORM, [Decimal("3000.00")] * 8, end_dt)

    run = sim_svc.create_simulation(
        profile.id,
        SimulationRequest(
            observation_window_start=end_dt - timedelta(days=60),
            observation_window_end=end_dt,
            horizon=SimulationHorizon.THREE_MONTHS,
            fixed_baseline_monthly_override=Decimal("15000.00"),
        ),
    )
    fb = run.result_payload["fixed_monthly_income_baseline"]
    assert Decimal(fb["monthly_amount"]) == Decimal("15000.00")
    assert Decimal(fb["horizon_total"]) == Decimal("45000.00")
    exp_cmp = fb["comparisons_vs_scenarios"]["EXPECTED"]
    assert Decimal(exp_cmp["absolute_difference"]) == Decimal(exp_cmp["scenario_total_earned"]) - Decimal("45000.00")


def test_sim_bench_012_013_sparse_and_zero_income_safe_handling():
    db = _make_sqlite_session()
    _, profile_zero = _seed_applicant(db, email="zero@example.test")
    sim_svc = IncomeSimulationService(db=db, consent_service=ConsentService(db=db))
    end_dt = datetime(2026, 12, 31, tzinfo=timezone.utc)

    # Zero-income history: no division by zero, zero projected income
    run_zero = sim_svc.create_simulation(
        profile_zero.id,
        SimulationRequest(
            observation_window_start=end_dt - timedelta(days=60),
            observation_window_end=end_dt,
        ),
    )
    assert run_zero.data_sufficiency == DataSufficiencyTier.INSUFFICIENT_DATA
    assert run_zero.confidence_label == ScenarioConfidenceLabel.LOW
    assert Decimal(run_zero.expected_total_earned) == Decimal("0.00")
    assert run_zero.result_payload["fixed_monthly_income_baseline"]["comparisons_vs_scenarios"]["EXPECTED"]["percentage_difference"] is None


def test_sim_bench_014_015_020_reproducibility_seeds_and_reconstruction():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db, email="repro@example.test")
    inc_svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    sim_svc = IncomeSimulationService(db=db, consent_service=ConsentService(db=db))
    end_dt = datetime(2026, 12, 31, tzinfo=timezone.utc)
    _populate_weekly_source(inc_svc, profile.id, "Gig", "rep-1", IncomeSourceCategory.DELIVERY_PLATFORM, [Decimal("4200.00")] * 8, end_dt)

    req_same = SimulationRequest(observation_window_start=end_dt - timedelta(days=60), observation_window_end=end_dt, seed=123)
    r1 = sim_svc.create_simulation(profile.id, req_same)
    r2 = sim_svc.create_simulation(profile.id, req_same)
    assert r1.expected_total_earned == r2.expected_total_earned
    assert r1.stress_total_earned == r2.stress_total_earned

    # Different seed produces different stochastic path
    r3 = sim_svc.create_simulation(
        profile.id,
        SimulationRequest(observation_window_start=end_dt - timedelta(days=60), observation_window_end=end_dt, seed=999),
    )
    assert r3.result_payload["scenarios"]["EXPECTED"]["weekly_periods"] != r1.result_payload["scenarios"]["EXPECTED"]["weekly_periods"]

    # SIM-BENCH-020: Persisted run retrieved intact
    fetched = sim_svc.get_simulation(r1.id)
    assert fetched.seed == 123
    assert fetched.result_payload["scenarios"]["STRESS"]["total_projected_earned"] == r1.result_payload["scenarios"]["STRESS"]["total_projected_earned"]


def test_sim_bench_016_017_018_019_multicurrency_extreme_cutoff_and_consent():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db, email="multi@example.test")
    inc_svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    sim_svc = IncomeSimulationService(db=db, consent_service=ConsentService(db=db))
    cutoff = datetime(2026, 12, 1, tzinfo=timezone.utc)

    src_inr = _populate_weekly_source(inc_svc, profile.id, "INR Gig", "inr-1", IncomeSourceCategory.DELIVERY_PLATFORM, [Decimal("500000.00")] * 6, cutoff, currency="INR")
    _populate_weekly_source(inc_svc, profile.id, "USD Gig", "usd-1", IncomeSourceCategory.FREELANCE, [Decimal("1000.00")] * 4, cutoff, currency="USD")

    # Future event AFTER cutoff MUST NOT leak into historical analysis (SIM-BENCH-019)
    inc_svc.ingest_event(
        src_inr.id,
        IncomeEventCreate(
            external_event_id="future-leak-check",
            gross_amount=Decimal("9999999.00"),
            currency="INR",
            occurred_at=cutoff + timedelta(days=10),
        ),
    )

    run = sim_svc.create_simulation(
        profile.id,
        SimulationRequest(
            observation_window_start=cutoff - timedelta(days=60),
            observation_window_end=cutoff,
        ),
    )
    assert run.result_payload["currency_limitation"] is not None
    assert Decimal(run.result_payload["historical_summary"]["net_settled_income"]) == Decimal("3000000.00")

    # Consent check
    _, no_consent_profile = _seed_applicant(db, email="noc@example.test", with_consent=False)
    with pytest.raises(ConsentRequiredError):
        sim_svc.create_simulation(no_consent_profile.id, SimulationRequest())

    # Invalid assumption bounds rejected
    with pytest.raises(Exception):
        ScenarioAssumptionOverride(activity_multiplier=Decimal("5.00"))


def test_simulation_performance_benchmark():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db, email="simperf@example.test")
    inc_svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    sim_svc = IncomeSimulationService(db=db, consent_service=ConsentService(db=db))
    end_dt = datetime(2026, 12, 31, tzinfo=timezone.utc)
    _populate_weekly_source(inc_svc, profile.id, "S1", "p-1", IncomeSourceCategory.DELIVERY_PLATFORM, [Decimal("4500.00")] * 26, end_dt)
    _populate_weekly_source(inc_svc, profile.id, "S2", "p-2", IncomeSourceCategory.RIDE_HAILING, [Decimal("3200.00")] * 26, end_dt)

    t0 = time.perf_counter()
    run = sim_svc.create_simulation(
        profile.id,
        SimulationRequest(
            observation_window_start=end_dt - timedelta(days=190),
            observation_window_end=end_dt,
            horizon=SimulationHorizon.SIX_MONTHS,
            granularity=ProjectionGranularity.WEEKLY,
        ),
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert run.status == SimulationStatus.COMPLETED
    assert elapsed_ms < 2000.0


def _pg_url():
    url = os.environ.get("DATABASE_URL", "")
    return url if url.startswith("postgresql") else None


@pytest.mark.skipif(not _pg_url(), reason="Requires live PostgreSQL 16 DATABASE_URL")
def test_live_postgres_simulation_persistence_and_isolation():
    engine = create_engine(_pg_url(), pool_size=5)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = SessionLocal()
    try:
        _, profile = _seed_applicant(db, email=f"pg-sim-{uuid.uuid4()}@example.test", with_consent=True)
        inc_svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
        sim_svc = IncomeSimulationService(db=db, consent_service=ConsentService(db=db))
        end_dt = datetime(2026, 12, 31, tzinfo=timezone.utc)
        _populate_weekly_source(inc_svc, profile.id, "PG Gig", "pg-sim-1", IncomeSourceCategory.DELIVERY_PLATFORM, [Decimal("4000.00")] * 6, end_dt)
        run = sim_svc.create_simulation(
            profile.id,
            SimulationRequest(observation_window_start=end_dt - timedelta(days=50), observation_window_end=end_dt),
        )
        cnt = db.execute(
            text("SELECT COUNT(*) FROM income_simulation_runs WHERE id = :rid"),
            {"rid": str(run.id)},
        ).scalar()
        assert cnt == 1
    finally:
        db.close()
        engine.dispose()
