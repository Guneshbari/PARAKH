"""Authenticated API routes for FlexiCredit Multi-Source Income Aggregation (Priority 2)."""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.api.deps import get_current_active_user, get_income_aggregation_service
from app.flexicredit.normalization import DEFAULT_BUSINESS_TIMEZONE
from app.models.user import User, UserRole
from app.schemas.income import (
    IncomeEventBatchCreate,
    IncomeEventBatchIngestResponse,
    IncomeEventCreate,
    IncomeEventIngestResult,
    IncomeEventResponse,
    IncomeSourceCreate,
    IncomeSourceResponse,
    IncomeSourceUpdate,
    IncomeSummaryResponse,
)
from app.services.income_aggregation import IncomeAggregationService

router = APIRouter(prefix="/income", tags=["income-aggregation"])


def _resolve_target_profile_id(
    current_user: User,
    service: IncomeAggregationService,
    requested_applicant_profile_id: Optional[UUID] = None,
) -> UUID:
    """Enforce applicant ownership while allowing Reviewer/Admin read access."""
    if requested_applicant_profile_id is not None:
        if current_user.role in (UserRole.REVIEWER, UserRole.ADMIN):
            return requested_applicant_profile_id
        own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
        if not own or own.id != requested_applicant_profile_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access another applicant's income records.",
            )
        return own.id

    own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
    if not own:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Applicant profile not found for current user.",
        )
    return own.id


def _authorize_source_access(
    source_applicant_profile_id: UUID,
    current_user: User,
    service: IncomeAggregationService,
    allow_reviewers: bool = True,
) -> None:
    if allow_reviewers and current_user.role in (UserRole.REVIEWER, UserRole.ADMIN):
        return
    if not allow_reviewers and current_user.role == UserRole.ADMIN:
        return
    own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
    if not own or own.id != source_applicant_profile_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access or modify this income source.",
        )


@router.post(
    "/sources",
    response_model=IncomeSourceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Income Source",
    description="Register a normalized income source for the authenticated applicant profile.",
)
def create_income_source(
    payload: IncomeSourceCreate,
    current_user: User = Depends(get_current_active_user),
    service: IncomeAggregationService = Depends(get_income_aggregation_service),
) -> IncomeSourceResponse:
    if current_user.role != UserRole.APPLICANT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only applicants can create personal income sources.",
        )
    profile_id = _resolve_target_profile_id(current_user, service)
    source = service.create_source(applicant_profile_id=profile_id, payload=payload)
    return IncomeSourceResponse.model_validate(source)


@router.get(
    "/sources",
    response_model=List[IncomeSourceResponse],
    status_code=status.HTTP_200_OK,
    summary="List Income Sources",
    description="List income sources for the authenticated applicant, or for a specified applicant_profile_id (Reviewer/Admin).",
)
def list_income_sources(
    applicant_profile_id: Optional[UUID] = Query(None),
    limit: int = Query(100, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_active_user),
    service: IncomeAggregationService = Depends(get_income_aggregation_service),
) -> List[IncomeSourceResponse]:
    target_id = _resolve_target_profile_id(current_user, service, applicant_profile_id)
    sources = service.list_sources(target_id, limit=limit, offset=offset)
    return [IncomeSourceResponse.model_validate(s) for s in sources]


@router.get(
    "/sources/{source_id}",
    response_model=IncomeSourceResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Income Source",
)
def get_income_source(
    source_id: UUID,
    current_user: User = Depends(get_current_active_user),
    service: IncomeAggregationService = Depends(get_income_aggregation_service),
) -> IncomeSourceResponse:
    source = service.get_source(source_id)
    _authorize_source_access(source.applicant_profile_id, current_user, service, allow_reviewers=True)
    return IncomeSourceResponse.model_validate(source)


@router.patch(
    "/sources/{source_id}",
    response_model=IncomeSourceResponse,
    status_code=status.HTTP_200_OK,
    summary="Update Income Source",
    description="Update display name, active/inactive status, or cadence without deleting historical events.",
)
def update_income_source(
    source_id: UUID,
    payload: IncomeSourceUpdate,
    current_user: User = Depends(get_current_active_user),
    service: IncomeAggregationService = Depends(get_income_aggregation_service),
) -> IncomeSourceResponse:
    source = service.get_source(source_id)
    _authorize_source_access(source.applicant_profile_id, current_user, service, allow_reviewers=False)
    updated = service.update_source(source_id, payload)
    return IncomeSourceResponse.model_validate(updated)


@router.post(
    "/sources/{source_id}/events",
    response_model=IncomeEventIngestResult,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest Income Event (Idempotent)",
    description="Ingest a single income event for a source. Returns HTTP 201 on insert and HTTP 200 with is_duplicate=true if already ingested.",
)
def ingest_income_event(
    source_id: UUID,
    payload: IncomeEventCreate,
    response: Response,
    current_user: User = Depends(get_current_active_user),
    service: IncomeAggregationService = Depends(get_income_aggregation_service),
) -> IncomeEventIngestResult:
    source = service.get_source(source_id)
    _authorize_source_access(source.applicant_profile_id, current_user, service, allow_reviewers=False)
    event, is_duplicate, idem_key = service.ingest_event(source_id=source_id, payload=payload)
    if is_duplicate:
        response.status_code = status.HTTP_200_OK
    return IncomeEventIngestResult(
        event=IncomeEventResponse.model_validate(event),
        is_duplicate=is_duplicate,
        idempotency_key=idem_key,
    )


@router.post(
    "/sources/{source_id}/events/batch",
    response_model=IncomeEventBatchIngestResponse,
    status_code=status.HTTP_200_OK,
    summary="Batch Ingest Income Events (Idempotent)",
)
def ingest_income_events_batch(
    source_id: UUID,
    payload: IncomeEventBatchCreate,
    current_user: User = Depends(get_current_active_user),
    service: IncomeAggregationService = Depends(get_income_aggregation_service),
) -> IncomeEventBatchIngestResponse:
    source = service.get_source(source_id)
    _authorize_source_access(source.applicant_profile_id, current_user, service, allow_reviewers=False)
    results: List[IncomeEventIngestResult] = []
    inserted = 0
    duplicates = 0
    for item in payload.events:
        ev, is_dup, key = service.ingest_event(source_id=source_id, payload=item)
        if is_dup:
            duplicates += 1
        else:
            inserted += 1
        results.append(
            IncomeEventIngestResult(
                event=IncomeEventResponse.model_validate(ev),
                is_duplicate=is_dup,
                idempotency_key=key,
            )
        )
    return IncomeEventBatchIngestResponse(
        inserted_count=inserted,
        duplicate_count=duplicates,
        results=results,
    )


@router.get(
    "/sources/{source_id}/events",
    response_model=List[IncomeEventResponse],
    status_code=status.HTTP_200_OK,
    summary="List Source Income Events",
)
def list_income_events(
    source_id: UUID,
    window_start: Optional[datetime] = Query(None),
    window_end: Optional[datetime] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_active_user),
    service: IncomeAggregationService = Depends(get_income_aggregation_service),
) -> List[IncomeEventResponse]:
    source = service.get_source(source_id)
    _authorize_source_access(source.applicant_profile_id, current_user, service, allow_reviewers=True)
    events = service.list_events(
        source_id=source_id,
        window_start=window_start,
        window_end=window_end,
        limit=limit,
        offset=offset,
    )
    return [IncomeEventResponse.model_validate(e) for e in events]


@router.get(
    "/summary",
    response_model=IncomeSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Consolidated Multi-Source Income Summary",
    description=(
        "Compute canonical weekly/monthly totals, source contribution percentages, "
        "concentration metrics, recurrence classification, and data-quality warnings."
    ),
)
def get_income_summary(
    applicant_profile_id: Optional[UUID] = Query(None),
    window_start: Optional[datetime] = Query(None),
    window_end: Optional[datetime] = Query(None),
    business_timezone: str = Query(DEFAULT_BUSINESS_TIMEZONE),
    target_currency: Optional[str] = Query(None, min_length=3, max_length=3),
    current_user: User = Depends(get_current_active_user),
    service: IncomeAggregationService = Depends(get_income_aggregation_service),
) -> IncomeSummaryResponse:
    target_id = _resolve_target_profile_id(current_user, service, applicant_profile_id)
    summary = service.get_consolidated_summary(
        applicant_profile_id=target_id,
        window_start=window_start,
        window_end=window_end,
        business_timezone=business_timezone,
        target_currency=target_currency,
    )
    return IncomeSummaryResponse.model_validate(summary)
