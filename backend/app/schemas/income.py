"""Pydantic v2 schemas for FlexiCredit Multi-Source Income Aggregation (Priority 2)."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.flexicredit.normalization import quantize_money, validate_currency
from app.models.income import (
    IncomeEventStatus,
    IncomeEventType,
    IncomeSourceCategory,
    IncomeSourceStatus,
)
from app.models.student import EvidenceProvenance, VerificationStatus


class IncomeSourceCreate(BaseModel):
    """Schema for creating a normalized income source."""

    model_config = ConfigDict(extra="forbid")

    application_id: Optional[UUID] = None
    display_name: str = Field(..., min_length=2, max_length=120)
    source_identifier: str = Field(..., min_length=2, max_length=120)
    category: IncomeSourceCategory
    currency: str = Field(default="INR", min_length=3, max_length=3)
    provenance: EvidenceProvenance = Field(default=EvidenceProvenance.SELF_DECLARED)
    expected_cadence_days: Optional[int] = Field(default=None, ge=1, le=365)
    evidence_reference: Optional[str] = Field(default=None, max_length=500)
    observation_metadata: Optional[Dict[str, Any]] = None

    @field_validator("currency")
    @classmethod
    def _check_currency(cls, v: str) -> str:
        return validate_currency(v)


class IncomeSourceUpdate(BaseModel):
    """Schema for updating allowed mutable fields on an income source."""

    model_config = ConfigDict(extra="forbid")

    display_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    status: Optional[IncomeSourceStatus] = None
    expected_cadence_days: Optional[int] = Field(default=None, ge=1, le=365)
    evidence_reference: Optional[str] = Field(default=None, max_length=500)


class IncomeSourceResponse(BaseModel):
    """Response schema for an IncomeSource entity."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    applicant_profile_id: UUID
    application_id: Optional[UUID]
    display_name: str
    source_identifier: str
    category: IncomeSourceCategory
    currency: str
    status: IncomeSourceStatus
    provenance: EvidenceProvenance
    verification_status: VerificationStatus
    expected_cadence_days: Optional[int]
    evidence_reference: Optional[str]
    observation_metadata: Optional[Dict[str, Any]]
    created_at: datetime
    updated_at: datetime


class IncomeEventCreate(BaseModel):
    """Schema for ingesting a single normalized income event."""

    model_config = ConfigDict(extra="forbid")

    external_event_id: Optional[str] = Field(default=None, max_length=160)
    sequence_discriminator: Optional[str] = Field(default=None, max_length=64)
    event_type: IncomeEventType = Field(default=IncomeEventType.PAYOUT)
    status: IncomeEventStatus = Field(default=IncomeEventStatus.SETTLED)
    gross_amount: Decimal = Field(..., gt=Decimal("0"), le=Decimal("100000000.00"))
    currency: str = Field(default="INR", min_length=3, max_length=3)
    occurred_at: datetime
    settled_at: Optional[datetime] = None
    earning_period_start: Optional[date] = None
    earning_period_end: Optional[date] = None
    provenance: EvidenceProvenance = Field(default=EvidenceProvenance.SELF_DECLARED)
    event_metadata: Optional[Dict[str, Any]] = None

    @field_validator("currency")
    @classmethod
    def _check_currency(cls, v: str) -> str:
        return validate_currency(v)

    @field_validator("gross_amount")
    @classmethod
    def _check_amount(cls, v: Decimal) -> Decimal:
        return quantize_money(v)

    @model_validator(mode="after")
    def _check_period(self) -> "IncomeEventCreate":
        if (
            self.earning_period_start is not None
            and self.earning_period_end is not None
            and self.earning_period_end < self.earning_period_start
        ):
            raise ValueError("earning_period_end cannot be earlier than earning_period_start.")
        return self


class IncomeEventBatchCreate(BaseModel):
    """Bounded batch ingestion payload (max 100 events per request)."""

    model_config = ConfigDict(extra="forbid")

    events: List[IncomeEventCreate] = Field(..., min_length=1, max_length=100)


class IncomeEventResponse(BaseModel):
    """Response schema for an IncomeEvent entity."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    income_source_id: UUID
    applicant_profile_id: UUID
    external_event_id: Optional[str]
    idempotency_key: str
    event_type: IncomeEventType
    status: IncomeEventStatus
    gross_amount: Decimal
    currency: str
    normalized_amount: Optional[Decimal]
    normalized_currency: Optional[str]
    conversion_rate: Optional[Decimal]
    normalization_method: Optional[str]
    earning_period_start: Optional[date]
    earning_period_end: Optional[date]
    occurred_at_utc: datetime
    settled_at_utc: Optional[datetime]
    original_timezone_offset: Optional[str]
    provenance: EvidenceProvenance
    verification_status: VerificationStatus
    data_quality_flags: Optional[List[str]]
    event_metadata: Optional[Dict[str, Any]]
    created_at: datetime


class IncomeEventIngestResult(BaseModel):
    """Explicit idempotent ingestion result distinguishing insert vs duplicate."""

    event: IncomeEventResponse
    is_duplicate: bool
    idempotency_key: str


class IncomeEventBatchIngestResponse(BaseModel):
    """Batch ingestion summary."""

    inserted_count: int
    duplicate_count: int
    results: List[IncomeEventIngestResult]


class IncomeSummaryResponse(BaseModel):
    """Canonical multi-source income aggregation response."""

    contract_version: str
    observation_window_start: str
    observation_window_end: str
    observation_days: int
    business_timezone: str
    primary_currency: str
    currencies_present: List[str]
    currency_limitation: Optional[str]
    distinct_active_source_count: int
    total_source_count: int
    verified_source_count: int
    recurrence_classification: str
    recurrence_confidence: Optional[str]
    recurrence_rationale: str
    recurrence_evidence_basis: Dict[str, Any]
    primary_summary: Dict[str, Any]
    currency_summaries: Dict[str, Dict[str, Any]]
