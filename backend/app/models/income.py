"""Normalized multi-source income aggregation models for FlexiCredit (Priority 2)."""
import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.student import EvidenceProvenance, VerificationStatus

if TYPE_CHECKING:
    from app.models.applicant import ApplicantProfile
    from app.models.application import Application


class IncomeSourceCategory(str, enum.Enum):
    """Supported multi-source income categories for Gig Workers."""

    DELIVERY_PLATFORM = "DELIVERY_PLATFORM"
    RIDE_HAILING = "RIDE_HAILING"
    FREELANCE = "FREELANCE"
    DAILY_WAGE = "DAILY_WAGE"
    PART_TIME_EMPLOYMENT = "PART_TIME_EMPLOYMENT"
    OTHER_PLATFORM = "OTHER_PLATFORM"
    OTHER = "OTHER"


class IncomeSourceStatus(str, enum.Enum):
    """Operational lifecycle status of an income source (distinct from verification)."""

    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"


class IncomeEventType(str, enum.Enum):
    """Financial event classification within an income source."""

    PAYOUT = "PAYOUT"
    BONUS = "BONUS"
    INCENTIVE = "INCENTIVE"
    ADJUSTMENT = "ADJUSTMENT"
    REVERSAL = "REVERSAL"
    REFUND = "REFUND"


class IncomeEventStatus(str, enum.Enum):
    """Settlement lifecycle status of an income event."""

    PENDING = "PENDING"
    SETTLED = "SETTLED"
    DELAYED = "DELAYED"
    FAILED = "FAILED"
    REVERSED = "REVERSED"
    REFUNDED = "REFUNDED"


class IncomeRecurrenceClassification(str, enum.Enum):
    """Deterministic regularity classification for an income source or timeline."""

    REGULAR = "REGULAR"
    IRREGULAR = "IRREGULAR"
    SEASONAL_PATTERN = "SEASONAL_PATTERN"
    INSUFFICIENT_HISTORY = "INSUFFICIENT_HISTORY"
    UNCLASSIFIED = "UNCLASSIFIED"


class IncomeSource(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Normalized earning source belonging to an applicant (and optionally linked to an application).

    Stores non-sensitive source metadata only — never credentials, raw UPI logs,
    GPS history, or bank account numbers.
    """

    __tablename__ = "income_sources"
    __table_args__ = (
        Index("ix_income_sources_applicant_status", "applicant_profile_id", "status"),
        Index("ix_income_sources_category", "category"),
    )

    applicant_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("applicant_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    application_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("applications.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    source_identifier: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[IncomeSourceCategory] = mapped_column(
        Enum(IncomeSourceCategory, native_enum=False, length=50),
        nullable=False,
    )
    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="INR",
        server_default="INR",
    )
    status: Mapped[IncomeSourceStatus] = mapped_column(
        Enum(IncomeSourceStatus, native_enum=False, length=30),
        nullable=False,
        default=IncomeSourceStatus.ACTIVE,
        server_default="ACTIVE",
    )
    provenance: Mapped[EvidenceProvenance] = mapped_column(
        Enum(EvidenceProvenance, native_enum=False, length=50),
        nullable=False,
        default=EvidenceProvenance.SELF_DECLARED,
        server_default="SELF_DECLARED",
    )
    verification_status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus, native_enum=False, length=50),
        nullable=False,
        default=VerificationStatus.UNVERIFIED,
        server_default="UNVERIFIED",
    )
    expected_cadence_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    evidence_reference: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    observation_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )

    # Relationships
    applicant_profile: Mapped["ApplicantProfile"] = relationship(
        "ApplicantProfile",
        back_populates="income_sources",
    )
    application: Mapped[Optional["Application"]] = relationship(
        "Application",
        back_populates="income_sources",
    )
    events: Mapped[List["IncomeEvent"]] = relationship(
        "IncomeEvent",
        back_populates="income_source",
        cascade="all, delete-orphan",
    )


class IncomeEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Normalized earning, payout, reversal, or refund event linked to one IncomeSource."""

    __tablename__ = "income_events"
    __table_args__ = (
        CheckConstraint("gross_amount > 0", name="check_income_event_positive_gross"),
        CheckConstraint(
            "normalized_amount IS NULL OR normalized_amount >= 0",
            name="check_income_event_nonnegative_normalized",
        ),
        CheckConstraint(
            "earning_period_end IS NULL OR earning_period_start IS NULL OR earning_period_end >= earning_period_start",
            name="check_income_event_valid_period",
        ),
        UniqueConstraint(
            "income_source_id",
            "idempotency_key",
            name="uq_income_event_source_idempotency",
        ),
        Index("ix_income_events_source_occurred", "income_source_id", "occurred_at_utc"),
        Index("ix_income_events_applicant_occurred", "applicant_profile_id", "occurred_at_utc"),
        Index("ix_income_events_status", "status"),
    )

    income_source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("income_sources.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    applicant_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("applicant_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    external_event_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)

    event_type: Mapped[IncomeEventType] = mapped_column(
        Enum(IncomeEventType, native_enum=False, length=30),
        nullable=False,
        default=IncomeEventType.PAYOUT,
        server_default="PAYOUT",
    )
    status: Mapped[IncomeEventStatus] = mapped_column(
        Enum(IncomeEventStatus, native_enum=False, length=30),
        nullable=False,
        default=IncomeEventStatus.SETTLED,
        server_default="SETTLED",
    )

    # Monetary fields (Decimal only; never binary float)
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="INR",
        server_default="INR",
    )
    normalized_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    normalized_currency: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)
    conversion_rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6), nullable=True)
    normalization_method: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)

    # Temporal fields (UTC canonical + original offset + earning period)
    earning_period_start: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    earning_period_end: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    occurred_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    settled_at_utc: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    original_timezone_offset: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)

    # Provenance & Verification (strictly separate from settlement status)
    provenance: Mapped[EvidenceProvenance] = mapped_column(
        Enum(EvidenceProvenance, native_enum=False, length=50),
        nullable=False,
        default=EvidenceProvenance.SELF_DECLARED,
        server_default="SELF_DECLARED",
    )
    verification_status: Mapped[VerificationStatus] = mapped_column(
        Enum(VerificationStatus, native_enum=False, length=50),
        nullable=False,
        default=VerificationStatus.UNVERIFIED,
        server_default="UNVERIFIED",
    )
    data_quality_flags: Mapped[Optional[List[str]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    event_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )

    # Relationships
    income_source: Mapped["IncomeSource"] = relationship(
        "IncomeSource",
        back_populates="events",
    )
