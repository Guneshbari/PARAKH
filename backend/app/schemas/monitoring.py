"""Pydantic v2 request and response schemas for FlexiCredit Early-Warning Monitoring (Priority 7)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.flexicredit.monitoring.models import (
    NotificationChannel,
    SignalCode,
    WarningEventType,
    WarningSeverity,
    WarningStatus,
)


class MonitoringEvaluationRequest(BaseModel):
    applicant_profile_id: Optional[UUID] = None
    as_of_date: Optional[date] = None
    currency: str = Field(default="INR", min_length=3, max_length=3)
    policy_overrides: Optional[Dict[str, Any]] = None


class MonitoringEvaluationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    applicant_profile_id: UUID
    applicant_segment: str
    monitoring_policy_version: str
    severity_policy_version: str
    deduplication_policy_version: str
    currency: str
    as_of_date: date
    execution_status: str
    triggered_count: int
    normal_count: int
    insufficient_evidence_count: int
    signals_snapshot: List[Dict[str, Any]]
    policy_snapshot: Dict[str, Any]
    summary: str
    created_at: datetime


class FinancialWarningEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    warning_id: UUID
    event_type: WarningEventType
    previous_severity: Optional[WarningSeverity] = None
    new_severity: WarningSeverity
    previous_status: Optional[WarningStatus] = None
    new_status: WarningStatus
    actor_user_id: Optional[UUID] = None
    evidence_fingerprint: str
    note: str
    created_at: datetime


class FinancialWarningResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    applicant_profile_id: UUID
    latest_evaluation_id: Optional[UUID] = None
    applicant_segment: str
    signal_code: SignalCode
    severity: WarningSeverity
    status: WarningStatus
    deduplication_key: str
    source_context: str
    observed_value: Optional[str] = None
    baseline_value: Optional[str] = None
    threshold_value: Optional[str] = None
    percentage_change: Optional[str] = None
    unit: str
    window_start: date
    window_end: date
    evidence_fresh: bool
    monitoring_policy_version: str
    source_identifiers: List[str]
    explanation: str
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    resolution_note: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class WarningActionRequest(BaseModel):
    note: Optional[str] = Field(default=None, max_length=500)


class WarningNotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    warning_id: UUID
    applicant_profile_id: UUID
    channel: NotificationChannel
    event_type: WarningEventType
    title: str
    preview_message: str
    is_read: bool
    read_at: Optional[datetime] = None
    created_at: datetime


class MonitoringSummaryResponse(BaseModel):
    applicant_profile_id: UUID
    applicant_segment: str
    last_evaluated_at: Optional[datetime] = None
    is_monitoring_fresh: bool
    active_warning_count: int
    acknowledged_warning_count: int
    resolved_warning_count: int
    unread_notification_count: int
    highest_active_severity: Optional[WarningSeverity] = None
    insufficient_evidence_signals: int
    informational_disclaimer: str


class MonitoringPolicyMetaResponse(BaseModel):
    monitoring_policy_version: str
    severity_policy_version: str
    deduplication_policy_version: str
    recent_window_days: int
    baseline_window_days: int
    max_evidence_age_days: int
    min_baseline_income_events: int
    min_recent_income_events: int
    min_gap_cadence_events: int
    thresholds: Dict[str, Any]
    governance_note: str
