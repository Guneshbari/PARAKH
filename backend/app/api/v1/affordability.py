"""Authenticated API routes for FlexiCredit Dedicated Affordability Engine (Priority 4)."""
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_affordability_service, get_current_active_user
from app.flexicredit.affordability.policy import get_default_affordability_assumptions
from app.models.user import User, UserRole
from app.schemas.affordability import (
    AffordabilityAssessmentRequest,
    AffordabilityAssessmentResponse,
    AffordabilityAssumptionsMetaResponse,
    AffordabilityExplanationResponse,
)
from app.services.affordability import AffordabilityService

router = APIRouter(prefix="/affordability", tags=["affordability"])


def _resolve_target_profile_id(
    current_user: User,
    service: AffordabilityService,
    requested_applicant_profile_id: Optional[UUID] = None,
) -> UUID:
    if requested_applicant_profile_id is not None:
        if current_user.role in (UserRole.REVIEWER, UserRole.ADMIN):
            return requested_applicant_profile_id
        own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
        if not own or own.id != requested_applicant_profile_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access another applicant's affordability assessments.",
            )
        return own.id

    own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
    if not own:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Applicant profile not found for current user.",
        )
    return own.id


@router.get(
    "/meta/assumptions",
    response_model=AffordabilityAssumptionsMetaResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Affordability Policy Assumptions",
)
def get_affordability_assumptions_meta(
    _: User = Depends(get_current_active_user),
) -> AffordabilityAssumptionsMetaResponse:
    return AffordabilityAssumptionsMetaResponse(**get_default_affordability_assumptions().to_dict())


@router.post(
    "/assessments",
    response_model=AffordabilityAssessmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Affordability Assessment",
    description="Evaluate and persist deterministic repayment affordability across Optimistic, Expected, and Stress scenarios.",
)
def create_affordability_assessment(
    payload: AffordabilityAssessmentRequest,
    current_user: User = Depends(get_current_active_user),
    service: AffordabilityService = Depends(get_affordability_service),
) -> AffordabilityAssessmentResponse:
    if current_user.role != UserRole.APPLICANT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only applicants can trigger personal affordability assessments.",
        )
    profile_id = _resolve_target_profile_id(current_user, service)
    entity = service.create_assessment(applicant_profile_id=profile_id, request=payload)
    return AffordabilityAssessmentResponse.model_validate(entity)


@router.get(
    "/assessments",
    response_model=List[AffordabilityAssessmentResponse],
    status_code=status.HTTP_200_OK,
    summary="List Affordability Assessments",
)
def list_affordability_assessments(
    applicant_profile_id: Optional[UUID] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_active_user),
    service: AffordabilityService = Depends(get_affordability_service),
) -> List[AffordabilityAssessmentResponse]:
    target_id = _resolve_target_profile_id(current_user, service, applicant_profile_id)
    entities = service.list_assessments(target_id, limit=limit, offset=offset)
    return [AffordabilityAssessmentResponse.model_validate(e) for e in entities]


@router.get(
    "/assessments/{assessment_id}",
    response_model=AffordabilityAssessmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Affordability Assessment by ID",
)
def get_affordability_assessment(
    assessment_id: UUID,
    current_user: User = Depends(get_current_active_user),
    service: AffordabilityService = Depends(get_affordability_service),
) -> AffordabilityAssessmentResponse:
    entity = service.get_assessment(assessment_id)
    if current_user.role not in (UserRole.REVIEWER, UserRole.ADMIN):
        own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
        if not own or own.id != entity.applicant_profile_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access this affordability assessment.",
            )
    return AffordabilityAssessmentResponse.model_validate(entity)


@router.get(
    "/assessments/{assessment_id}/explanation",
    response_model=AffordabilityExplanationResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Affordability Assessment Explanation",
)
def get_affordability_explanation(
    assessment_id: UUID,
    current_user: User = Depends(get_current_active_user),
    service: AffordabilityService = Depends(get_affordability_service),
) -> AffordabilityExplanationResponse:
    entity = service.get_assessment(assessment_id)
    if current_user.role not in (UserRole.REVIEWER, UserRole.ADMIN):
        own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
        if not own or own.id != entity.applicant_profile_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access this affordability explanation.",
            )
    return AffordabilityExplanationResponse(
        assessment_id=entity.id,
        classification=entity.classification,
        policy_version=entity.policy_version,
        explanation=entity.explanation,
        scenario_breakdown=entity.scenario_breakdown or {},
        assumptions_snapshot=entity.assumptions_snapshot or {},
        limitations=entity.limitations or [],
    )
