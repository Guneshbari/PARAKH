"""Comprehensive unit, benchmark (INC-BENCH-001..014), integration, and performance tests for Priority 2."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import os
import sys
import time
from typing import Optional, Tuple
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Ensure repo root is importable for src.data.synthetic.income_profiles
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from app.flexicredit import (
    aggregate_income_timeline,
    classify_income_recurrence,
    compute_event_idempotency_key,
    get_business_month_key,
    get_business_week_start,
    normalize_currency_amount,
    normalize_timestamp,
    quantize_money,
    validate_currency,
)
from app.models.applicant import ApplicantProfile, ApplicantSegment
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
from app.models.student import EvidenceProvenance, VerificationStatus
from app.models.user import User, UserRole
from app.schemas.income import IncomeEventCreate, IncomeSourceCreate, IncomeSourceUpdate
from app.services.consent import ConsentService
from app.services.exceptions import ConsentRequiredError
from app.services.income_aggregation import IncomeAggregationService
from src.data.synthetic.income_profiles import generate_synthetic_income_profiles


def _make_sqlite_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return SessionLocal()


def _seed_applicant(db, email: str = "gig@example.test", with_consent: bool = True) -> Tuple[User, ApplicantProfile]:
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
        consent = Consent(
            id=uuid.uuid4(),
            applicant_profile_id=profile.id,
            data_source=ConsentDataSource.PLATFORM,
            purpose="income_aggregation",
            granted=True,
        )
        db.add(consent)
    db.commit()
    return user, profile


# ---------------------------------------------------------------------------
# Pure Unit Tests: Normalization, Currency, Timezone, Idempotency
# ---------------------------------------------------------------------------


def test_money_and_currency_normalization_rejects_float_and_invalid_iso():
    assert quantize_money("1234.565") == Decimal("1234.57")
    assert validate_currency("inr") == "INR"
    with pytest.raises(ValueError):
        quantize_money(12.34)  # float disallowed
    with pytest.raises(ValueError):
        validate_currency("INVALID")

    amt, cur, rate, method = normalize_currency_amount(Decimal("100.00"), "USD", "INR", Decimal("84.50"))
    assert amt == Decimal("8450.00")
    assert cur == "INR"
    assert rate == Decimal("84.500000")
    assert method == "EXPLICIT_RATE"

    # Never invents exchange rates when explicit_rate is omitted
    amt2, cur2, _, _ = normalize_currency_amount(Decimal("100.00"), "USD", "INR", None)
    assert amt2 is None and cur2 is None


def test_timestamp_normalization_leap_day_and_month_boundary():
    # 2024-02-29 leap day in IST (+05:30) at 02:00 -> 2024-02-28 20:30 UTC
    utc_dt, offset = normalize_timestamp("2024-02-29T02:00:00+05:30")
    assert offset == "+05:30"
    assert utc_dt == datetime(2024, 2, 28, 20, 30, 0, tzinfo=timezone.utc)
    # In business timezone Asia/Kolkata, calendar month is still 2024-02
    assert get_business_month_key(utc_dt, "Asia/Kolkata") == "2024-02"
    assert get_business_week_start(utc_dt, "Asia/Kolkata") == date(2024, 2, 26)


# ---------------------------------------------------------------------------
# Required Benchmark Fixtures: INC-BENCH-001 through INC-BENCH-014
# ---------------------------------------------------------------------------


def test_inc_bench_001_single_settled_source_multiple_payouts():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db)
    svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    src = svc.create_source(
        profile.id,
        IncomeSourceCreate(
            display_name="Swiggy Delivery",
            source_identifier="swiggy-1",
            category=IncomeSourceCategory.DELIVERY_PLATFORM,
        ),
    )
    amounts = [Decimal("4200.00"), Decimal("3800.50"), Decimal("4500.25")]
    base = datetime(2026, 11, 2, 10, 0, tzinfo=timezone.utc)
    for idx, amt in enumerate(amounts):
        svc.ingest_event(
            src.id,
            IncomeEventCreate(
                external_event_id=f"ev-{idx}",
                gross_amount=amt,
                currency="INR",
                occurred_at=base + timedelta(days=idx * 7),
            ),
        )
    summary = svc.get_consolidated_summary(
        profile.id,
        window_start=datetime(2026, 11, 1, tzinfo=timezone.utc),
        window_end=datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    p = summary["primary_summary"]
    assert Decimal(p["total_settled_gross"]) == Decimal("12500.75")
    assert Decimal(p["net_settled_income"]) == Decimal("12500.75")
    assert len(p["weekly_totals"]) == 3
    assert len(p["monthly_totals"]) == 1


def test_inc_bench_002_two_independent_sources_and_contributions():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db)
    svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    s1 = svc.create_source(
        profile.id,
        IncomeSourceCreate(display_name="Source A", source_identifier="src-a", category=IncomeSourceCategory.DELIVERY_PLATFORM),
    )
    s2 = svc.create_source(
        profile.id,
        IncomeSourceCreate(display_name="Source B", source_identifier="src-b", category=IncomeSourceCategory.RIDE_HAILING),
    )
    dt = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)
    svc.ingest_event(s1.id, IncomeEventCreate(external_event_id="a1", gross_amount=Decimal("6000.00"), occurred_at=dt))
    svc.ingest_event(s2.id, IncomeEventCreate(external_event_id="b1", gross_amount=Decimal("4000.00"), occurred_at=dt))

    summary = svc.get_consolidated_summary(
        profile.id,
        window_start=datetime(2026, 12, 1, tzinfo=timezone.utc),
        window_end=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )
    p = summary["primary_summary"]
    assert Decimal(p["net_settled_income"]) == Decimal("10000.00")
    shares = {b["display_name"]: Decimal(b["contribution_percentage"]) for b in p["source_breakdown"]}
    assert shares["Source A"] == Decimal("60.00")
    assert shares["Source B"] == Decimal("40.00")


def test_inc_bench_003_and_004_idempotency_and_legitimate_equal_payouts():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db)
    svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    src = svc.create_source(
        profile.id,
        IncomeSourceCreate(display_name="Platform X", source_identifier="px", category=IncomeSourceCategory.DELIVERY_PLATFORM),
    )
    dt = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)
    ev1, dup1, _ = svc.ingest_event(
        src.id,
        IncomeEventCreate(external_event_id="ext-100", gross_amount=Decimal("1500.00"), occurred_at=dt),
    )
    ev2, dup2, _ = svc.ingest_event(
        src.id,
        IncomeEventCreate(external_event_id="ext-100", gross_amount=Decimal("1500.00"), occurred_at=dt),
    )
    assert dup1 is False and dup2 is True
    assert ev1.id == ev2.id

    # INC-BENCH-004: Two legitimate equal-amount payouts on same date with distinct identities
    ev3, dup3, _ = svc.ingest_event(
        src.id,
        IncomeEventCreate(
            external_event_id=None,
            sequence_discriminator="shift-morning",
            gross_amount=Decimal("1500.00"),
            occurred_at=dt,
        ),
    )
    ev4, dup4, _ = svc.ingest_event(
        src.id,
        IncomeEventCreate(
            external_event_id=None,
            sequence_discriminator="shift-evening",
            gross_amount=Decimal("1500.00"),
            occurred_at=dt,
        ),
    )
    assert dup3 is False and dup4 is False
    assert ev3.id != ev4.id
    assert len(svc.list_events(src.id)) == 3


def test_inc_bench_005_and_006_pending_delayed_reversals_and_refunds():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db)
    svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    src = svc.create_source(
        profile.id,
        IncomeSourceCreate(display_name="Payouts", source_identifier="p1", category=IncomeSourceCategory.FREELANCE),
    )
    dt = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)
    svc.ingest_event(src.id, IncomeEventCreate(external_event_id="s1", gross_amount=Decimal("5000.00"), status=IncomeEventStatus.SETTLED, occurred_at=dt))
    svc.ingest_event(src.id, IncomeEventCreate(external_event_id="p1", gross_amount=Decimal("2000.00"), status=IncomeEventStatus.PENDING, occurred_at=dt))
    svc.ingest_event(src.id, IncomeEventCreate(external_event_id="d1", gross_amount=Decimal("1200.00"), status=IncomeEventStatus.DELAYED, occurred_at=dt))
    svc.ingest_event(src.id, IncomeEventCreate(external_event_id="r1", event_type=IncomeEventType.REVERSAL, status=IncomeEventStatus.REVERSED, gross_amount=Decimal("500.00"), occurred_at=dt))
    svc.ingest_event(src.id, IncomeEventCreate(external_event_id="rf1", event_type=IncomeEventType.REFUND, status=IncomeEventStatus.REFUNDED, gross_amount=Decimal("250.00"), occurred_at=dt))

    summary = svc.get_consolidated_summary(
        profile.id,
        window_start=datetime(2026, 12, 1, tzinfo=timezone.utc),
        window_end=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )["primary_summary"]
    assert Decimal(summary["total_settled_gross"]) == Decimal("5000.00")
    assert Decimal(summary["total_reversals_and_refunds"]) == Decimal("750.00")
    assert Decimal(summary["net_settled_income"]) == Decimal("4250.00")
    assert Decimal(summary["pending_payout_amount"]) == Decimal("2000.00")
    assert Decimal(summary["delayed_payout_amount"]) == Decimal("1200.00")


def test_inc_bench_007_multiple_currencies_never_cross_added():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db)
    svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    s_inr = svc.create_source(profile.id, IncomeSourceCreate(display_name="Local", source_identifier="in", category=IncomeSourceCategory.DELIVERY_PLATFORM, currency="INR"))
    s_usd = svc.create_source(profile.id, IncomeSourceCreate(display_name="Remote", source_identifier="us", category=IncomeSourceCategory.FREELANCE, currency="USD"))
    dt = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)
    svc.ingest_event(s_inr.id, IncomeEventCreate(external_event_id="i1", gross_amount=Decimal("3000.00"), currency="INR", occurred_at=dt))
    svc.ingest_event(s_usd.id, IncomeEventCreate(external_event_id="u1", gross_amount=Decimal("200.00"), currency="USD", occurred_at=dt))

    summary = svc.get_consolidated_summary(
        profile.id,
        window_start=datetime(2026, 12, 1, tzinfo=timezone.utc),
        window_end=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )
    assert summary["currencies_present"] == ["INR", "USD"]
    assert summary["currency_limitation"] is not None
    assert Decimal(summary["currency_summaries"]["INR"]["net_settled_income"]) == Decimal("3000.00")
    assert Decimal(summary["currency_summaries"]["USD"]["net_settled_income"]) == Decimal("200.00")


def test_inc_bench_008_half_open_month_boundary_prevents_double_count():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db)
    svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    src = svc.create_source(profile.id, IncomeSourceCreate(display_name="Boundary", source_identifier="bnd-01", category=IncomeSourceCategory.DELIVERY_PLATFORM))
    # Exact boundary timestamp: 2026-12-01T00:00:00Z
    svc.ingest_event(
        src.id,
        IncomeEventCreate(external_event_id="bnd-1", gross_amount=Decimal("1000.00"), occurred_at=datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)),
    )
    nov = svc.get_consolidated_summary(
        profile.id,
        window_start=datetime(2026, 11, 1, tzinfo=timezone.utc),
        window_end=datetime(2026, 12, 1, tzinfo=timezone.utc),
    )["primary_summary"]
    dec = svc.get_consolidated_summary(
        profile.id,
        window_start=datetime(2026, 12, 1, tzinfo=timezone.utc),
        window_end=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )["primary_summary"]
    assert Decimal(nov["net_settled_income"]) == Decimal("0.00")
    assert Decimal(dec["net_settled_income"]) == Decimal("1000.00")


def test_inc_bench_009_010_011_classification_concentration_and_missing_periods():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db)
    svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    src = svc.create_source(
        profile.id,
        IncomeSourceCreate(
            display_name="Primary Delivery",
            source_identifier="pd",
            category=IncomeSourceCategory.DELIVERY_PLATFORM,
            expected_cadence_days=7,
        ),
    )
    # 5 regular weekly payouts + 1 missing 21-day gap
    offsets = [56, 49, 42, 35, 14, 7]
    for idx, d in enumerate(offsets):
        svc.ingest_event(
            src.id,
            IncomeEventCreate(
                external_event_id=f"reg-{idx}",
                gross_amount=Decimal("4000.00"),
                occurred_at=datetime(2026, 12, 31, tzinfo=timezone.utc) - timedelta(days=d),
            ),
        )
    summary = svc.get_consolidated_summary(
        profile.id,
        window_start=datetime(2026, 10, 1, tzinfo=timezone.utc),
        window_end=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )
    p = summary["primary_summary"]
    assert p["single_source_dependency_flag"] is True
    assert Decimal(p["largest_source_contribution_pct"]) == Decimal("100.00")
    assert any(w["code"] == "MISSING_OBSERVATION_PERIOD" for w in p["data_quality_warnings"])
    # Regularity should be IRREGULAR because of the 21-day gap (never inferred solely from equal amounts!)
    assert summary["recurrence_classification"] == IncomeRecurrenceClassification.IRREGULAR.value


def test_inc_bench_013_and_014_consent_isolation_and_invalid_inputs():
    db = _make_sqlite_session()
    _, profile_no_consent = _seed_applicant(db, email="noconsent@example.test", with_consent=False)
    svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    with pytest.raises(ConsentRequiredError):
        svc.create_source(
            profile_no_consent.id,
            IncomeSourceCreate(display_name="Blocked", source_identifier="blk", category=IncomeSourceCategory.DELIVERY_PLATFORM),
        )

    with pytest.raises(Exception):
        IncomeEventCreate(
            gross_amount=Decimal("-100.00"),
            currency="INR",
            occurred_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
        )


def test_synthetic_profiles_generation_and_aggregation_smoke():
    profiles = generate_synthetic_income_profiles(seed=42)
    assert len(profiles) == 7
    db = _make_sqlite_session()
    for idx, prof in enumerate(profiles):
        _, ap = _seed_applicant(db, email=f"syn{idx}@example.test", with_consent=True)
        svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
        for src_def in prof["sources"]:
            src = svc.create_source(
                ap.id,
                IncomeSourceCreate(
                    display_name=src_def["display_name"],
                    source_identifier=src_def["source_identifier"],
                    category=IncomeSourceCategory(src_def["category"]),
                    currency=src_def["currency"],
                    expected_cadence_days=src_def["expected_cadence_days"],
                    provenance=EvidenceProvenance(src_def["provenance"]),
                ),
            )
            for ev in src_def["events"]:
                svc.ingest_event(src.id, IncomeEventCreate(**ev))
        summary = svc.get_consolidated_summary(
            ap.id,
            window_start=datetime(2026, 9, 1, tzinfo=timezone.utc),
            window_end=datetime(2027, 1, 1, tzinfo=timezone.utc),
        )
        assert summary["contract_version"] == "flexicredit-income-aggregation/v1.0.0"


def test_performance_benchmark_multi_source_volume():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db, email="perf@example.test")
    svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    sources = [
        svc.create_source(
            profile.id,
            IncomeSourceCreate(display_name=f"Src-{i}", source_identifier=f"src-{i}", category=IncomeSourceCategory.DELIVERY_PLATFORM),
        )
        for i in range(3)
    ]
    base = datetime(2026, 10, 1, tzinfo=timezone.utc)
    t0 = time.perf_counter()
    for i in range(150):
        svc.ingest_event(
            sources[i % 3].id,
            IncomeEventCreate(
                external_event_id=f"perf-{i}",
                gross_amount=Decimal("1250.00"),
                occurred_at=base + timedelta(hours=i * 12),
            ),
        )
    ingest_ms = (time.perf_counter() - t0) * 1000.0
    t1 = time.perf_counter()
    summary = svc.get_consolidated_summary(
        profile.id,
        window_start=base,
        window_end=datetime(2027, 1, 1, tzinfo=timezone.utc),
    )
    agg_ms = (time.perf_counter() - t1) * 1000.0
    assert summary["primary_summary"]["income_event_count"] == 150
    assert ingest_ms < 5000.0
    assert agg_ms < 1000.0


# ---------------------------------------------------------------------------
# Live PostgreSQL 16 Tests (INC-BENCH-012 Concurrent Idempotency & Constraints)
# ---------------------------------------------------------------------------


def _pg_url() -> Optional[str]:
    url = os.environ.get("DATABASE_URL", "")
    return url if url.startswith("postgresql") else None


@pytest.mark.skipif(not _pg_url(), reason="Requires live PostgreSQL 16 DATABASE_URL")
def test_inc_bench_012_live_postgres_concurrent_duplicate_ingestion():
    url = _pg_url()
    engine = create_engine(url, pool_size=10)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = SessionLocal()
    try:
        _, profile = _seed_applicant(db, email=f"pg-conc-{uuid.uuid4()}@example.test", with_consent=True)
        svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
        src = svc.create_source(
            profile.id,
            IncomeSourceCreate(display_name="PG Concurrent", source_identifier="pg-c", category=IncomeSourceCategory.DELIVERY_PLATFORM),
        )
        src_id = src.id
    finally:
        db.close()

    dt = datetime(2026, 12, 15, 10, 0, tzinfo=timezone.utc)

    def _worker(_: int) -> bool:
        s = SessionLocal()
        try:
            worker_svc = IncomeAggregationService(db=s, consent_service=ConsentService(db=s))
            _, is_dup, _ = worker_svc.ingest_event(
                src_id,
                IncomeEventCreate(external_event_id="concurrent-ext-1", gross_amount=Decimal("2500.00"), occurred_at=dt),
            )
            return is_dup
        finally:
            s.close()

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(_worker, range(4)))

    assert results.count(False) == 1
    assert results.count(True) == 3

    verify_db = SessionLocal()
    try:
        cnt = verify_db.execute(
            text("SELECT COUNT(*) FROM income_events WHERE income_source_id = :sid"),
            {"sid": str(src_id)},
        ).scalar()
        assert cnt == 1
    finally:
        verify_db.close()
