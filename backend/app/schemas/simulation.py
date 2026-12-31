"""Pydantic v2 schemas for FlexiCredit Income Scenario Simulation (Priority 3)."""
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.flexicredit.normalization import DEFAULT_BUSINESS_TIMEZONE
from app.models.simulation import (
    DataSufficiencyTier,
    ProjectionGranularity,
    ScenarioConfidenceLabel,
    SimulationHorizon,
    SimulationStatus,
)


class ScenarioAssumptionOverride(BaseModel):
    """Validated per-scenario assumption override (bounds enforced by domain)."""

    model_config = ConfigDict(extra="forbid")

    activity_multiplier: Optional[Decimal] = Field(default=None, ge=Decimal("0.20"), le=Decimal("1.50"))
    income_adjustment_factor: Optional[Decimal] = Field(default=None, ge=Decimal("0.25"), le=Decimal("1.50"))
    payout_delay_days: Optional[int] = Field(default=None, ge=0, le=60)
    gap_duration_days: Optional[int] = Field(default=None, ge=0, le=45)
    gap_frequency_per_quarter: Optional[int] = Field(default=None, ge=0, le=6)
    seasonal_multiplier: Optional[Decimal] = Field(default=None, ge=Decimal("0.40"), le=Decimal("1.60"))
    common_shock_correlation: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), le=Decimal("1.00"))
    volatility_shock_scale: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), le=Decimal("0.60"))
    source_specific_shocks: Optional[Dict[str, Decimal]] = None


class SimulationRequest(BaseModel):
    """Canonical versioned simulation request."""

    model_config = ConfigDict(extra="forbid")

    application_id: Optional[UUID] = None
    observation_window_start: Optional[datetime] = None
    observation_window_end: Optional[datetime] = None
    horizon: SimulationHorizon = Field(default=SimulationHorizon.THREE_MONTHS)
    granularity: ProjectionGranularity = Field(default=ProjectionGranularity.MONTHLY)
    seed: int = Field(default=42, ge=0, le=2147483647)
    business_timezone: str = Field(default=DEFAULT_BUSINESS_TIMEZONE, min_length=2, max_length=64)
    included_source_ids: Optional[List[UUID]] = None
    fixed_baseline_monthly_override: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), le=Decimal("100000000.00"))
    assumption_overrides: Optional[Dict[str, ScenarioAssumptionOverride]] = None

    @model_validator(mode="after")
    def _validate_window_and_scenarios(self) -> "SimulationRequest":
        if (
            self.observation_window_start is not None
            and self.observation_window_end is not None
            and self.observation_window_end <= self.observation_window_start
        ):
            raise ValueError("observation_window_end must be strictly greater than observation_window_start.")
        if self.assumption_overrides:
            invalid_keys = set(self.assumption_overrides.keys()) - {"OPTIMISTIC", "EXPECTED", "STRESS"}
            if invalid_keys:
                raise ValueError(f"Invalid scenario override keys: {sorted(invalid_keys)}.")
        return self


class SimulationRunResponse(BaseModel):
    """Persisted simulation run response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    applicant_profile_id: UUID
    application_id: Optional[UUID]
    status: SimulationStatus
    horizon: SimulationHorizon
    granularity: ProjectionGranularity
    seed: int
    random_algorithm: str
    engine_version: str
    assumption_version: str
    currency: str
    business_timezone: str
    observation_window_start: datetime
    observation_window_end: datetime
    data_sufficiency: DataSufficiencyTier
    confidence_label: ScenarioConfidenceLabel
    fixed_baseline_monthly: Optional[Decimal]
    optimistic_total_earned: Optional[Decimal]
    expected_total_earned: Optional[Decimal]
    stress_total_earned: Optional[Decimal]
    result_payload: Optional[Dict[str, Any]]
    limitations: Optional[List[str]]
    error_message: Optional[str]
    created_at: datetime


class SimulationAssumptionsMetaResponse(BaseModel):
    """Metadata describing default scenario assumptions and engine version."""

    engine_version: str
    assumption_version: str
    random_algorithm: str
    scenarios: Dict[str, List[Dict[str, Any]]]
