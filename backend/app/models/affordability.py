"""SQLAlchemy persistence model for FlexiCredit Affordability Assessments (Priority 4)."""
import uuid
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.flexicredit.affordability.engine import AffordabilityClassification
from app.models.applicant import ApplicantSegment
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.applicant import ApplicantProfile
    from app.models.application import Application
    from app.models.simulation import IncomeSimulationRun


class AffordabilityAssessment(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable persisted record of a deterministic FlexiCredit affordability assessment."""

    __tablename__ = "affordability_assessments"
    __table_args__ = (
        CheckConstraint("proposed_emi > 0", name="check_affordability_positive_emi"),
        Index("ix_affordability_applicant_created", "applicant_profile_id", "created_at"),
        Index("ix_affordability_application_created", "application_id", "created_at"),
        Index("ix_affordability_classification", "classification"),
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
    simulation_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("income_simulation_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    applicant_segment: Mapped[ApplicantSegment] = mapped_column(
        Enum(ApplicantSegment, native_enum=False, length=30),
        nullable=False,
    )
    classification: Mapped[AffordabilityClassification] = mapped_column(
        Enum(AffordabilityClassification, native_enum=False, length=60),
        nullable=False,
    )
    evidence_sufficient: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    policy_version: Mapped[str] = mapped_column(String(80), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")

    proposed_emi: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    max_sustainable_emi_expected: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    max_sustainable_emi_stress: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    required_minimum_liquidity_reserve: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    eligible_liquid_reserves: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)

    input_snapshot: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    assumptions_snapshot: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    scenario_breakdown: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    limitations: Mapped[Optional[List[str]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )

    # Relationships
    applicant_profile: Mapped["ApplicantProfile"] = relationship(
        "ApplicantProfile", back_populates="affordability_assessments"
    )
    application: Mapped[Optional["Application"]] = relationship("Application")
    simulation_run: Mapped[Optional["IncomeSimulationRun"]] = relationship("IncomeSimulationRun")
