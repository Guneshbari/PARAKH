"""Applicant profile model supporting both Gig Worker and Student segments."""
import enum
import uuid
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional
from sqlalchemy import Enum, ForeignKey, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.affordability import AffordabilityAssessment
    from app.models.application import Application
    from app.models.consent import Consent
    from app.models.income import IncomeSource
    from app.models.repayment import RepaymentOptimizationRun
    from app.models.simulation import IncomeSimulationRun
    from app.models.student import StudentProfile
    from app.models.user import User


class ApplicantSegment(str, enum.Enum):
    """Supported applicant segments in CREDORA."""

    GIG_WORKER = "GIG_WORKER"
    STUDENT = "STUDENT"


class ApplicantProfile(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Applicant profile for gig workers and students seeking alternative credit assessment.

    Stores strictly non-sensitive profile information. Avoids contact books,
    GPS location history, or raw transaction logs.
    """

    __tablename__ = "applicant_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    applicant_segment: Mapped[ApplicantSegment] = mapped_column(
        Enum(ApplicantSegment, native_enum=False, length=30),
        nullable=False,
        default=ApplicantSegment.GIG_WORKER,
        server_default="GIG_WORKER",
        index=True,
    )
    gig_work_type: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )
    years_working: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(4, 1),
        nullable=True,
    )
    average_working_days: Mapped[Optional[int]] = mapped_column(
        nullable=True,
    )
    business_or_loan_purpose: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )

    # Relationships
    user: Mapped["User"] = relationship(
        "User",
        back_populates="applicant_profile",
    )
    applications: Mapped[List["Application"]] = relationship(
        "Application",
        back_populates="applicant_profile",
        cascade="all, delete-orphan",
    )
    consents: Mapped[List["Consent"]] = relationship(
        "Consent",
        back_populates="applicant_profile",
        cascade="all, delete-orphan",
    )
    student_profile: Mapped[Optional["StudentProfile"]] = relationship(
        "StudentProfile",
        back_populates="applicant_profile",
        uselist=False,
        cascade="all, delete-orphan",
    )
    income_sources: Mapped[List["IncomeSource"]] = relationship(
        "IncomeSource",
        back_populates="applicant_profile",
        cascade="all, delete-orphan",
    )
    simulation_runs: Mapped[List["IncomeSimulationRun"]] = relationship(
        "IncomeSimulationRun",
        back_populates="applicant_profile",
        cascade="all, delete-orphan",
    )
    affordability_assessments: Mapped[List["AffordabilityAssessment"]] = relationship(
        "AffordabilityAssessment",
        back_populates="applicant_profile",
        cascade="all, delete-orphan",
    )
    repayment_optimization_runs: Mapped[List["RepaymentOptimizationRun"]] = relationship(
        "RepaymentOptimizationRun",
        back_populates="applicant_profile",
        cascade="all, delete-orphan",
    )
