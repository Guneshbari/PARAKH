"""SQLAlchemy persistence models for FlexiCredit Early-Warning Monitoring (Priority 7)."""
from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.flexicredit.monitoring.models import (
    NotificationChannel,
    SignalCode,
    WarningEventType,
    WarningSeverity,
    WarningStatus,
)
from app.models.applicant import ApplicantSegment
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.applicant import ApplicantProfile


class MonitoringEvaluationRun(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Persisted record of a deterministic financial monitoring evaluation run."""

    __tablename__ = "monitoring_evaluation_runs"
    __table_args__ = (
        CheckConstraint("triggered_count >= 0", name="check_mon_eval_nonneg_triggered"),
        Index("ix_mon_eval_applicant_created", "applicant_profile_id", "created_at"),
    )

    applicant_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("applicant_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    applicant_segment: Mapped[ApplicantSegment] = mapped_column(
        Enum(ApplicantSegment, native_enum=False, length=30),
        nullable=False,
    )
    monitoring_policy_version: Mapped[str] = mapped_column(String(80), nullable=False)
    severity_policy_version: Mapped[str] = mapped_column(String(80), nullable=False)
    deduplication_policy_version: Mapped[str] = mapped_column(String(80), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    as_of_date: Mapped[date] = mapped_column(Date, nullable=False)
    execution_status: Mapped[str] = mapped_column(String(30), nullable=False, default="COMPLETED")

    triggered_count: Mapped[int] = mapped_column(Integer, nullable=False)
    normal_count: Mapped[int] = mapped_column(Integer, nullable=False)
    insufficient_evidence_count: Mapped[int] = mapped_column(Integer, nullable=False)

    signals_snapshot: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
    )
    policy_snapshot: Mapped[Dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)

    applicant_profile: Mapped["ApplicantProfile"] = relationship("ApplicantProfile")


class FinancialWarning(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Deduplicated persisted early-warning financial stress record."""

    __tablename__ = "financial_warnings"
    __table_args__ = (
        UniqueConstraint("applicant_profile_id", "deduplication_key", name="uq_fin_warning_dedup_key"),
        Index("ix_fin_warning_applicant_status", "applicant_profile_id", "status"),
        Index("ix_fin_warning_severity", "severity"),
    )

    applicant_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("applicant_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    latest_evaluation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("monitoring_evaluation_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    applicant_segment: Mapped[ApplicantSegment] = mapped_column(
        Enum(ApplicantSegment, native_enum=False, length=30),
        nullable=False,
    )
    signal_code: Mapped[SignalCode] = mapped_column(
        Enum(SignalCode, native_enum=False, length=50),
        nullable=False,
    )
    severity: Mapped[WarningSeverity] = mapped_column(
        Enum(WarningSeverity, native_enum=False, length=20),
        nullable=False,
    )
    status: Mapped[WarningStatus] = mapped_column(
        Enum(WarningStatus, native_enum=False, length=20),
        nullable=False,
        default=WarningStatus.ACTIVE,
    )

    deduplication_key: Mapped[str] = mapped_column(String(64), nullable=False)
    last_evidence_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    source_context: Mapped[str] = mapped_column(String(120), nullable=False)

    observed_value: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    baseline_value: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    threshold_value: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    percentage_change: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    window_start: Mapped[date] = mapped_column(Date, nullable=False)
    window_end: Mapped[date] = mapped_column(Date, nullable=False)
    evidence_fresh: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    monitoring_policy_version: Mapped[str] = mapped_column(String(80), nullable=False)
    source_identifiers: Mapped[List[str]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
        default=list,
    )
    explanation: Mapped[str] = mapped_column(Text, nullable=False)

    acknowledged_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    acknowledged_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    events: Mapped[List["FinancialWarningEvent"]] = relationship(
        "FinancialWarningEvent",
        back_populates="warning",
        cascade="all, delete-orphan",
        order_by="FinancialWarningEvent.created_at.asc()",
    )
    notifications: Mapped[List["WarningNotification"]] = relationship(
        "WarningNotification",
        back_populates="warning",
        cascade="all, delete-orphan",
    )


class FinancialWarningEvent(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable lifecycle transition and severity-change history for a FinancialWarning."""

    __tablename__ = "financial_warning_events"
    __table_args__ = (
        Index("ix_fin_warn_event_warning_created", "warning_id", "created_at"),
    )

    warning_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_warnings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_type: Mapped[WarningEventType] = mapped_column(
        Enum(WarningEventType, native_enum=False, length=30),
        nullable=False,
    )
    previous_severity: Mapped[Optional[WarningSeverity]] = mapped_column(
        Enum(WarningSeverity, native_enum=False, length=20),
        nullable=True,
    )
    new_severity: Mapped[WarningSeverity] = mapped_column(
        Enum(WarningSeverity, native_enum=False, length=20),
        nullable=False,
    )
    previous_status: Mapped[Optional[WarningStatus]] = mapped_column(
        Enum(WarningStatus, native_enum=False, length=20),
        nullable=True,
    )
    new_status: Mapped[WarningStatus] = mapped_column(
        Enum(WarningStatus, native_enum=False, length=20),
        nullable=False,
    )
    actor_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    evidence_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    note: Mapped[str] = mapped_column(Text, nullable=False)

    warning: Mapped["FinancialWarning"] = relationship("FinancialWarning", back_populates="events")


class WarningNotification(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Idempotent in-app notification record (IN_APP_ONLY) for a FinancialWarning."""

    __tablename__ = "warning_notifications"
    __table_args__ = (
        UniqueConstraint(
            "warning_id",
            "event_type",
            "evidence_fingerprint",
            name="uq_warning_notif_idemp",
        ),
        Index("ix_warn_notif_applicant_read", "applicant_profile_id", "is_read"),
    )

    warning_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("financial_warnings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    applicant_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("applicant_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    channel: Mapped[NotificationChannel] = mapped_column(
        Enum(NotificationChannel, native_enum=False, length=20),
        nullable=False,
        default=NotificationChannel.IN_APP_ONLY,
    )
    event_type: Mapped[WarningEventType] = mapped_column(
        Enum(WarningEventType, native_enum=False, length=30),
        nullable=False,
    )
    evidence_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    preview_message: Mapped[str] = mapped_column(String(280), nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    read_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_suppressed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    warning: Mapped["FinancialWarning"] = relationship("FinancialWarning", back_populates="notifications")
