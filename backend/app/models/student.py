"""Student profile and financial evidence models for CREDORA."""
import enum
import uuid
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.applicant import ApplicantProfile


class FundingSourceType(str, enum.Enum):
    """Supported student funding and income source categories."""

    SCHOLARSHIP = "SCHOLARSHIP"
    GRANT = "GRANT"
    INTERNSHIP_STIPEND = "INTERNSHIP_STIPEND"
    PART_TIME_INCOME = "PART_TIME_INCOME"
    FAMILY_SUPPORT = "FAMILY_SUPPORT"
    OTHER_RECURRING_SUPPORT = "OTHER_RECURRING_SUPPORT"


class FundingFrequency(str, enum.Enum):
    """Payment or expense recurrence frequency."""

    ONE_TIME = "ONE_TIME"
    WEEKLY = "WEEKLY"
    MONTHLY = "MONTHLY"
    QUARTERLY = "QUARTERLY"
    SEMESTER = "SEMESTER"
    ANNUAL = "ANNUAL"


class ExpenseCategory(str, enum.Enum):
    """Student recurring expense and obligation categories."""

    LIVING = "LIVING"
    EDUCATION = "EDUCATION"
    LOAN_REPAYMENT = "LOAN_REPAYMENT"
    OTHER_OBLIGATION = "OTHER_OBLIGATION"


class LiquidityType(str, enum.Enum):
    """Student savings and liquid reserve categories."""

    SAVINGS = "SAVINGS"
    LIQUID_RESERVE = "LIQUID_RESERVE"
    FIXED_DEPOSIT_ACCESSIBLE = "FIXED_DEPOSIT_ACCESSIBLE"
    OTHER_RESERVE = "OTHER_RESERVE"


class EvidenceProvenance(str, enum.Enum):
    """Origin/provenance of declared financial evidence."""

    SELF_DECLARED = "SELF_DECLARED"
    DOCUMENT_UPLOADED = "DOCUMENT_UPLOADED"
    INDEPENDENTLY_VERIFIED = "INDEPENDENTLY_VERIFIED"
    SYNTHETIC_TEST_DATA = "SYNTHETIC_TEST_DATA"


class VerificationStatus(str, enum.Enum):
    """Verification state distinct from upload/provenance state."""

    UNVERIFIED = "UNVERIFIED"
    PENDING_REVIEW = "PENDING_REVIEW"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"


class StudentProfile(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Academic and financial identity profile for student applicants."""

    __tablename__ = "student_profiles"

    applicant_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("applicant_profiles.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    institution_name: Mapped[str] = mapped_column(String(255), nullable=False)
    institution_type: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    course_or_programme: Mapped[str] = mapped_column(String(255), nullable=False)
    degree: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    academic_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    semester: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    enrolment_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="ENROLLED",
        server_default="ENROLLED",
    )
    expected_graduation_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    expected_repayment_source: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Relationships
    applicant_profile: Mapped["ApplicantProfile"] = relationship(
        "ApplicantProfile",
        back_populates="student_profile",
    )
    funding_records: Mapped[List["StudentFundingRecord"]] = relationship(
        "StudentFundingRecord",
        back_populates="student_profile",
        cascade="all, delete-orphan",
    )
    expense_records: Mapped[List["StudentExpenseRecord"]] = relationship(
        "StudentExpenseRecord",
        back_populates="student_profile",
        cascade="all, delete-orphan",
    )
    liquidity_records: Mapped[List["StudentLiquidityRecord"]] = relationship(
        "StudentLiquidityRecord",
        back_populates="student_profile",
        cascade="all, delete-orphan",
    )


class StudentFundingRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Scholarships, grants, stipends, part-time income, family or recurring support."""

    __tablename__ = "student_funding_records"
    __table_args__ = (
        CheckConstraint("amount > 0", name="check_student_funding_positive_amount"),
    )

    student_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_type: Mapped[FundingSourceType] = mapped_column(
        Enum(FundingSourceType, native_enum=False, length=50),
        nullable=False,
        index=True,
    )
    provider_or_source: Mapped[str] = mapped_column(String(255), nullable=False)
    support_category: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    frequency: Mapped[FundingFrequency] = mapped_column(
        Enum(FundingFrequency, native_enum=False, length=30),
        nullable=False,
        default=FundingFrequency.MONTHLY,
        server_default="MONTHLY",
    )
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    payment_status: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    payment_regularity: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    expected_continuity: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    evidence_reference: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    evidence_provenance: Mapped[EvidenceProvenance] = mapped_column(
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
    reviewer_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )

    student_profile: Mapped["StudentProfile"] = relationship(
        "StudentProfile",
        back_populates="funding_records",
    )


class StudentExpenseRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Student living expenses, education costs, and recurring financial obligations."""

    __tablename__ = "student_expense_records"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="check_student_expense_nonnegative_amount"),
    )

    student_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    category: Mapped[ExpenseCategory] = mapped_column(
        Enum(ExpenseCategory, native_enum=False, length=50),
        nullable=False,
        index=True,
    )
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    frequency: Mapped[FundingFrequency] = mapped_column(
        Enum(FundingFrequency, native_enum=False, length=30),
        nullable=False,
        default=FundingFrequency.MONTHLY,
        server_default="MONTHLY",
    )
    is_debt_obligation: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    evidence_reference: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    evidence_provenance: Mapped[EvidenceProvenance] = mapped_column(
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
    reviewer_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    student_profile: Mapped["StudentProfile"] = relationship(
        "StudentProfile",
        back_populates="expense_records",
    )


class StudentLiquidityRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Student savings and liquid financial reserves (never counted as recurring income)."""

    __tablename__ = "student_liquidity_records"
    __table_args__ = (
        CheckConstraint("balance >= 0", name="check_student_liquidity_nonnegative_balance"),
    )

    student_profile_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("student_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reserve_type: Mapped[LiquidityType] = mapped_column(
        Enum(LiquidityType, native_enum=False, length=50),
        nullable=False,
        default=LiquidityType.SAVINGS,
        server_default="SAVINGS",
    )
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    balance: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    as_of_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    evidence_reference: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    evidence_provenance: Mapped[EvidenceProvenance] = mapped_column(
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
    reviewer_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    student_profile: Mapped["StudentProfile"] = relationship(
        "StudentProfile",
        back_populates="liquidity_records",
    )
