"""Authenticated API routes for FlexiCredit Early-Warning Monitoring (Priority 7)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_active_user, get_monitoring_service
from app.core.audit_events import AuditAction, AuditOutcome
from app.flexicredit.monitoring.models import (
    SEVERITY_ORDER,
    SignalCode,
    WarningSeverity,
    WarningStatus,
)
from app.flexicredit.monitoring.policy import get_default_monitoring_policy
from app.models.monitoring import WarningNotification
from app.models.user import User, UserRole
from app.schemas.monitoring import (
    FinancialWarningEventResponse,
    FinancialWarningResponse,
    MonitoringEvaluationRequest,
    MonitoringEvaluationResponse,
    MonitoringPolicyMetaResponse,
    MonitoringSummaryResponse,
    WarningActionRequest,
    WarningNotificationResponse,
)
from app.services.exceptions import EntityNotFoundError
from app.services.monitoring import MonitoringService

router = APIRouter(prefix="/monitoring", tags=["monitoring"])


def _resolve_target_profile_id(
    current_user: User,
    service: MonitoringService,
    requested_applicant_profile_id: Optional[UUID] = None,
) -> UUID:
    if requested_applicant_profile_id is not None:
        if current_user.role in (UserRole.REVIEWER, UserRole.ADMIN):
            return requested_applicant_profile_id
        own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
        if not own or own.id != requested_applicant_profile_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access another applicant's financial monitoring.",
            )
        return own.id

    own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
    if not own:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Applicant profile not found for current user.",
        )
    return own.id


def _enforce_warning_access(
    current_user: User,
    service: MonitoringService,
    applicant_profile_id: UUID,
) -> None:
    if current_user.role in (UserRole.REVIEWER, UserRole.ADMIN):
        return
    own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
    if not own or own.id != applicant_profile_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access another applicant's financial warning.",
        )


@router.get(
    "/meta/policy",
    response_model=MonitoringPolicyMetaResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Early-Warning Monitoring Policy Metadata",
)
def get_monitoring_policy_meta(
    _: User = Depends(get_current_active_user),
) -> MonitoringPolicyMetaResponse:
    return MonitoringPolicyMetaResponse(**get_default_monitoring_policy().to_dict())


@router.post(
    "/evaluations",
    response_model=MonitoringEvaluationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Run Financial Stress Monitoring Evaluation",
)
def create_monitoring_evaluation(
    payload: MonitoringEvaluationRequest,
    current_user: User = Depends(get_current_active_user),
    service: MonitoringService = Depends(get_monitoring_service),
) -> MonitoringEvaluationResponse:
    target_id = _resolve_target_profile_id(current_user, service, payload.applicant_profile_id)
    is_reviewer = current_user.role in (UserRole.REVIEWER, UserRole.ADMIN)
    run = service.run_evaluation(
        applicant_profile_id=target_id,
        request=payload,
        actor_user_id=current_user.id,
        skip_consent_check=is_reviewer,
    )
    return MonitoringEvaluationResponse.model_validate(run)


@router.get(
    "/evaluations",
    response_model=List[MonitoringEvaluationResponse],
    status_code=status.HTTP_200_OK,
    summary="List Monitoring Evaluations",
)
def list_monitoring_evaluations(
    applicant_profile_id: Optional[UUID] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_active_user),
    service: MonitoringService = Depends(get_monitoring_service),
) -> List[MonitoringEvaluationResponse]:
    target_id = _resolve_target_profile_id(current_user, service, applicant_profile_id)
    runs = service.mon_repo.list_evaluations(target_id, limit=limit, offset=offset, db=service.db)
    service.audit_service.record_event(
        action=AuditAction.FINANCIAL_MONITORING_EVALUATION_ACCESSED,
        entity_type="MonitoringEvaluationRun",
        user_id=current_user.id,
        outcome=AuditOutcome.SUCCESS,
        metadata={"applicant_profile_id": str(target_id), "count": len(runs)},
        commit=True,
    )
    return [MonitoringEvaluationResponse.model_validate(r) for r in runs]


@router.get(
    "/warnings",
    response_model=List[FinancialWarningResponse],
    status_code=status.HTTP_200_OK,
    summary="List Financial Warnings",
)
def list_warnings(
    applicant_profile_id: Optional[UUID] = Query(None),
    signal_code: Optional[SignalCode] = Query(None),
    severity: Optional[WarningSeverity] = Query(None),
    status_filter: Optional[WarningStatus] = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_active_user),
    service: MonitoringService = Depends(get_monitoring_service),
) -> List[FinancialWarningResponse]:
    if applicant_profile_id is None and current_user.role in (UserRole.REVIEWER, UserRole.ADMIN):
        warnings = service.mon_repo.list_warnings(
            applicant_profile_id=None,
            signal_code=signal_code,
            severity=severity,
            status=status_filter,
            limit=limit,
            offset=offset,
            db=service.db,
        )
    else:
        target_id = _resolve_target_profile_id(current_user, service, applicant_profile_id)
        warnings = service.mon_repo.list_warnings(
            applicant_profile_id=target_id,
            signal_code=signal_code,
            severity=severity,
            status=status_filter,
            limit=limit,
            offset=offset,
            db=service.db,
        )
    return [FinancialWarningResponse.model_validate(w) for w in warnings]


@router.get(
    "/warnings/{warning_id}",
    response_model=FinancialWarningResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Financial Warning Detail",
)
def get_warning(
    warning_id: UUID,
    current_user: User = Depends(get_current_active_user),
    service: MonitoringService = Depends(get_monitoring_service),
) -> FinancialWarningResponse:
    w = service.mon_repo.get_warning_with_events(warning_id, db=service.db)
    if not w:
        raise EntityNotFoundError("Financial warning not found.")
    _enforce_warning_access(current_user, service, w.applicant_profile_id)
    service.audit_service.record_event(
        action=AuditAction.FINANCIAL_WARNING_ACCESSED,
        entity_type="FinancialWarning",
        entity_id=str(w.id),
        user_id=current_user.id,
        outcome=AuditOutcome.SUCCESS,
        commit=True,
    )
    return FinancialWarningResponse.model_validate(w)


@router.get(
    "/warnings/{warning_id}/history",
    response_model=List[FinancialWarningEventResponse],
    status_code=status.HTTP_200_OK,
    summary="Get Financial Warning Lifecycle History",
)
def get_warning_history(
    warning_id: UUID,
    current_user: User = Depends(get_current_active_user),
    service: MonitoringService = Depends(get_monitoring_service),
) -> List[FinancialWarningEventResponse]:
    w = service.mon_repo.get_warning_with_events(warning_id, db=service.db)
    if not w:
        raise EntityNotFoundError("Financial warning not found.")
    _enforce_warning_access(current_user, service, w.applicant_profile_id)
    return [FinancialWarningEventResponse.model_validate(e) for e in w.events]


@router.post(
    "/warnings/{warning_id}/acknowledge",
    response_model=FinancialWarningResponse,
    status_code=status.HTTP_200_OK,
    summary="Acknowledge Financial Warning",
)
def acknowledge_warning(
    warning_id: UUID,
    payload: Optional[WarningActionRequest] = None,
    current_user: User = Depends(get_current_active_user),
    service: MonitoringService = Depends(get_monitoring_service),
) -> FinancialWarningResponse:
    w = service.mon_repo.get_warning_with_events(warning_id, db=service.db)
    if not w:
        raise EntityNotFoundError("Financial warning not found.")
    _enforce_warning_access(current_user, service, w.applicant_profile_id)
    updated = service.acknowledge_warning(
        warning_id=warning_id,
        actor_user_id=current_user.id,
        note=payload.note if payload else None,
    )
    return FinancialWarningResponse.model_validate(updated)


@router.post(
    "/warnings/{warning_id}/resolve",
    response_model=FinancialWarningResponse,
    status_code=status.HTTP_200_OK,
    summary="Resolve Financial Warning (Reviewer/Admin)",
)
def resolve_warning(
    warning_id: UUID,
    payload: Optional[WarningActionRequest] = None,
    current_user: User = Depends(get_current_active_user),
    service: MonitoringService = Depends(get_monitoring_service),
) -> FinancialWarningResponse:
    if current_user.role not in (UserRole.REVIEWER, UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only authorized reviewers or admins can manually resolve warnings.",
        )
    updated = service.resolve_warning(
        warning_id=warning_id,
        actor_user_id=current_user.id,
        note=payload.note if payload else None,
    )
    return FinancialWarningResponse.model_validate(updated)


@router.get(
    "/summary",
    response_model=MonitoringSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Applicant Monitoring Summary",
)
def get_monitoring_summary(
    applicant_profile_id: Optional[UUID] = Query(None),
    current_user: User = Depends(get_current_active_user),
    service: MonitoringService = Depends(get_monitoring_service),
) -> MonitoringSummaryResponse:
    target_id = _resolve_target_profile_id(current_user, service, applicant_profile_id)
    profile = service.applicant_repo.get_by_id(target_id, db=service.db)
    if not profile:
        raise EntityNotFoundError("Applicant profile not found.")
    latest_eval = service.mon_repo.get_latest_evaluation(target_id, db=service.db)
    warnings = service.mon_repo.list_warnings(applicant_profile_id=target_id, limit=100, db=service.db)
    notifs = service.mon_repo.list_notifications(target_id, unread_only=True, db=service.db)

    active = [w for w in warnings if w.status == WarningStatus.ACTIVE]
    acked = [w for w in warnings if w.status == WarningStatus.ACKNOWLEDGED]
    resolved = [w for w in warnings if w.status == WarningStatus.RESOLVED]

    highest_sev: Optional[WarningSeverity] = None
    for w in active + acked:
        if highest_sev is None or SEVERITY_ORDER[w.severity] > SEVERITY_ORDER[highest_sev]:
            highest_sev = w.severity

    is_fresh = False
    if latest_eval and latest_eval.created_at:
        age_days = (datetime.now(timezone.utc) - latest_eval.created_at.replace(tzinfo=timezone.utc)).days
        is_fresh = age_days <= 30

    seg_val = profile.applicant_segment.value if hasattr(profile.applicant_segment, "value") else str(profile.applicant_segment)
    return MonitoringSummaryResponse(
        applicant_profile_id=target_id,
        applicant_segment=seg_val,
        last_evaluated_at=latest_eval.created_at if latest_eval else None,
        is_monitoring_fresh=is_fresh,
        active_warning_count=len(active),
        acknowledged_warning_count=len(acked),
        resolved_warning_count=len(resolved),
        unread_notification_count=len(notifs),
        highest_active_severity=highest_sev,
        insufficient_evidence_signals=latest_eval.insufficient_evidence_count if latest_eval else 0,
        informational_disclaimer=(
            "Financial stress warnings are informational indicators derived from observed records and "
            "provisional policy thresholds. They are NOT credit rejections, loan denials, or predictions."
        ),
    )


@router.get(
    "/notifications",
    response_model=List[WarningNotificationResponse],
    status_code=status.HTTP_200_OK,
    summary="List In-App Warning Notifications",
)
def list_notifications(
    applicant_profile_id: Optional[UUID] = Query(None),
    unread_only: bool = Query(False),
    current_user: User = Depends(get_current_active_user),
    service: MonitoringService = Depends(get_monitoring_service),
) -> List[WarningNotificationResponse]:
    target_id = _resolve_target_profile_id(current_user, service, applicant_profile_id)
    notifs = service.mon_repo.list_notifications(target_id, unread_only=unread_only, db=service.db)
    service.audit_service.record_event(
        action=AuditAction.FINANCIAL_WARNING_NOTIFICATION_ACCESSED,
        entity_type="WarningNotification",
        user_id=current_user.id,
        outcome=AuditOutcome.SUCCESS,
        metadata={"applicant_profile_id": str(target_id), "count": len(notifs)},
        commit=True,
    )
    return [WarningNotificationResponse.model_validate(n) for n in notifs]


@router.post(
    "/notifications/{notification_id}/read",
    response_model=WarningNotificationResponse,
    status_code=status.HTTP_200_OK,
    summary="Mark In-App Warning Notification as Read",
)
def mark_notification_read(
    notification_id: UUID,
    current_user: User = Depends(get_current_active_user),
    service: MonitoringService = Depends(get_monitoring_service),
) -> WarningNotificationResponse:
    notif = (
        service.db.query(WarningNotification)
        .filter(WarningNotification.id == notification_id)
        .first()
    )
    if not notif:
        raise EntityNotFoundError("Warning notification not found.")
    _enforce_warning_access(current_user, service, notif.applicant_profile_id)
    notif.is_read = True
    notif.read_at = datetime.now(timezone.utc)
    service.db.commit()
    service.db.refresh(notif)
    return WarningNotificationResponse.model_validate(notif)
