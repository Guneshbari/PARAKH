"""SQLAlchemy persistence model for FlexiCredit Income Scenario Simulation Runs (Priority 3)."""
import enum
import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.applicant import ApplicantProfile
    from app.models.application import Application


class SimulationStatus(str, enum.Enum):
    """Execution status of a persisted simulation run."""

    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class SimulationHorizon(str, enum.Enum):
    """Supported bounded projection horizons."""

    ONE_MONTH = "1_MONTH"
    THREE_MONTHS = "3_MONTHS"
    SIX_MONTHS = "6_MONTHS"


class ProjectionGranularity(str, enum.Enum):
    """Supported projection time granularities."""

    WEEKLY = "WEEKLY"
    MONTHLY = "MONTHLY"


class DataSufficiencyTier(str, enum.Enum):
    """Historical data sufficiency classification for scenario simulation."""

    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    LIMITED_DATA = "LIMITED_DATA"
    ADEQUATE_DATA = "ADEQUATE_DATA"
    STRONG_DATA = "STRONG_DATA"


class ScenarioConfidenceLabel(str, enum.Enum):
    """Qualitative confidence in calculation (distinct from occurrence probability)."""

    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"


class IncomeSimulationRun(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable persisted record of a deterministic FlexiCredit scenario simulation run."""

    __tablename__ = "income_simulation_runs"
    __table_args__ = (
        CheckConstraint("seed >= 0", name="check_simulation_nonnegative_seed"),
        CheckConstraint(
            "observation_window_end > observation_window_start",
            name="check_simulation_valid_obs_window",
        ),
        Index("ix_sim_runs_applicant_created", "applicant_profile_id", "created_at"),
        Index("ix_sim_runs_application_created", "application_id", "created_at"),
        Index("ix_sim_runs_status", "status"),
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
    status: Mapped[SimulationStatus] = mapped_column(
        Enum(SimulationStatus, native_enum=False, length=30),
        nullable=False,
        default=SimulationStatus.COMPLETED,
    )
    horizon: Mapped[SimulationHorizon] = mapped_column(
        Enum(SimulationHorizon, native_enum=False, length=20),
        nullable=False,
    )
    granularity: Mapped[ProjectionGranularity] = mapped_column(
        Enum(ProjectionGranularity, native_enum=False, length=20),
        nullable=False,
    )
    seed: Mapped[int] = mapped_column(Integer, nullable=False, default=42)
    random_algorithm: Mapped[str] = mapped_column(String(80), nullable=False)
    engine_version: Mapped[str] = mapped_column(String(80), nullable=False)
    assumption_version: Mapped[str] = mapped_column(String(80), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")
    business_timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Kolkata")

    observation_window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    observation_window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    data_sufficiency: Mapped[DataSufficiencyTier] = mapped_column(
        Enum(DataSufficiencyTier, native_enum=False, length=30),
        nullable=False,
    )
    confidence_label: Mapped[ScenarioConfidenceLabel] = mapped_column(
        Enum(ScenarioConfidenceLabel, native_enum=False, length=20),
        nullable=False,
    )

    fixed_baseline_monthly: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    optimistic_total_earned: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    expected_total_earned: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    stress_total_earned: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)

    input_snapshot: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    assumptions_snapshot: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    result_payload: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    limitations: Mapped[Optional[List[str]]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=True,
    )
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    applicant_profile: Mapped["ApplicantProfile"] = relationship("ApplicantProfile", back_populates="simulation_runs")
    application: Mapped[Optional["Application"]] = relationship("Application")
