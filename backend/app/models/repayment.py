"""SQLAlchemy persistence models for FlexiCredit Adaptive Repayment Optimization (Priority 6)."""
from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.flexicredit.repayment.models import (
    FeasibilityStatus,
    FeeTreatment,
    OptimizationOutcomeStatus,
    RepaymentFrequency,
)
from app.models.applicant import ApplicantSegment
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.affordability import AffordabilityAssessment
    from app.models.applicant import ApplicantProfile
    from app.models.application import Application
    from app.models.simulation import IncomeSimulationRun


class RepaymentOptimizationRun(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable persisted record of a FlexiCredit adaptive repayment optimization run."""

    __tablename__ = "repayment_optimization_runs"
    __table_args__ = (
        CheckConstraint("total_candidates >= 0", name="check_rep_opt_nonneg_candidates"),
        CheckConstraint("feasible_count >= 0", name="check_rep_opt_nonneg_feasible"),
        Index("ix_rep_opt_applicant_created", "applicant_profile_id", "created_at"),
        Index("ix_rep_opt_affordability", "affordability_assessment_id"),
        Index("ix_rep_opt_simulation", "simulation_run_id"),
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
    affordability_assessment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("affordability_assessments.id", ondelete="CASCADE"),
        nullable=False,
    )
    simulation_run_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("income_simulation_runs.id", ondelete="SET NULL"),
        nullable=True,
    )

    applicant_segment: Mapped[ApplicantSegment] = mapped_column(
        Enum(ApplicantSegment, native_enum=False, length=30),
        nullable=False,
    )
    outcome_status: Mapped[OptimizationOutcomeStatus] = mapped_column(
        Enum(OptimizationOutcomeStatus, native_enum=False, length=40),
        nullable=False,
    )
    policy_version: Mapped[str] = mapped_column(String(80), nullable=False)
    ranking_policy_version: Mapped[str] = mapped_column(String(80), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")

    total_candidates: Mapped[int] = mapped_column(Integer, nullable=False)
    feasible_count: Mapped[int] = mapped_column(Integer, nullable=False)
    infeasible_count: Mapped[int] = mapped_column(Integer, nullable=False)
    insufficient_evidence_count: Mapped[int] = mapped_column(Integer, nullable=False)

    search_space_snapshot: Mapped[Dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
    )
    policy_snapshot: Mapped[Dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)

    # Relationships
    applicant_profile: Mapped["ApplicantProfile"] = relationship(
        "ApplicantProfile", back_populates="repayment_optimization_runs"
    )
    application: Mapped[Optional["Application"]] = relationship("Application")
    affordability_assessment: Mapped["AffordabilityAssessment"] = relationship("AffordabilityAssessment")
    simulation_run: Mapped[Optional["IncomeSimulationRun"]] = relationship("IncomeSimulationRun")
    plans: Mapped[List["RepaymentPlanCandidate"]] = relationship(
        "RepaymentPlanCandidate",
        back_populates="optimization_run",
        cascade="all, delete-orphan",
        order_by="RepaymentPlanCandidate.candidate_id",
    )


class RepaymentPlanCandidate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Persisted candidate repayment plan with feasibility checks and schedule snapshot."""

    __tablename__ = "repayment_plan_candidates"
    __table_args__ = (
        UniqueConstraint("optimization_run_id", "candidate_id", name="uq_rep_plan_run_candidate"),
        CheckConstraint("principal >= 0", name="check_rep_plan_nonneg_principal"),
        CheckConstraint("tenure_months >= 1", name="check_rep_plan_pos_tenure"),
        Index(
            "ix_rep_plan_run_status_rank",
            "optimization_run_id",
            "feasibility_status",
            "rank_position",
        ),
    )

    optimization_run_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("repayment_optimization_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    candidate_id: Mapped[str] = mapped_column(String(32), nullable=False)
    feasibility_status: Mapped[FeasibilityStatus] = mapped_column(
        Enum(FeasibilityStatus, native_enum=False, length=30),
        nullable=False,
    )
    rank_position: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    ranking_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    is_user_preferred: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    principal: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    annual_interest_rate_pct: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    effective_annual_rate_pct: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    flat_fee: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    percentage_fee_pct: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    fee_treatment: Mapped[FeeTreatment] = mapped_column(
        Enum(FeeTreatment, native_enum=False, length=20),
        nullable=False,
    )
    total_fees: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    tenure_months: Mapped[int] = mapped_column(Integer, nullable=False)
    tenure_periods: Mapped[int] = mapped_column(Integer, nullable=False)
    repayment_frequency: Mapped[RepaymentFrequency] = mapped_column(
        Enum(RepaymentFrequency, native_enum=False, length=20),
        nullable=False,
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)

    periodic_installment: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    monthly_equivalent_installment: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_interest: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_repayment: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)

    expected_installment_to_income: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    stress_installment_to_income: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    expected_total_dti: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    stress_total_dti: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    expected_headroom: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    stress_headroom: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    liquidity_reserve_headroom: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)

    constraints_snapshot: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
    )
    ranking_breakdown: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    schedule_entries: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
    )
    explanation: Mapped[str] = mapped_column(Text, nullable=False)

    optimization_run: Mapped["RepaymentOptimizationRun"] = relationship(
        "RepaymentOptimizationRun", back_populates="plans"
    )
