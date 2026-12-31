"""Authenticated API routes for FlexiCredit Adaptive Repayment Optimization (Priority 6)."""
from __future__ import annotations

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_active_user, get_repayment_optimization_service
from app.flexicredit.repayment.policy import get_default_repayment_policy
from app.models.user import User, UserRole
from app.schemas.repayment import (
    RepaymentExplanationResponse,
    RepaymentOptimizationRequest,
    RepaymentOptimizationResponse,
    RepaymentPlanDetailResponse,
    RepaymentPolicyMetaResponse,
)
from app.services.repayment import RepaymentOptimizationService

router = APIRouter(prefix="/repayment", tags=["repayment"])


def _resolve_target_profile_id(
    current_user: User,
    service: RepaymentOptimizationService,
    requested_applicant_profile_id: Optional[UUID] = None,
) -> UUID:
    if requested_applicant_profile_id is not None:
        if current_user.role in (UserRole.REVIEWER, UserRole.ADMIN):
            return requested_applicant_profile_id
        own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
        if not own or own.id != requested_applicant_profile_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access another applicant's repayment optimizations.",
            )
        return own.id

    own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
    if not own:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Applicant profile not found for current user.",
        )
    return own.id


def _enforce_run_access(
    current_user: User,
    service: RepaymentOptimizationService,
    applicant_profile_id: UUID,
) -> None:
    if current_user.role in (UserRole.REVIEWER, UserRole.ADMIN):
        return
    own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
    if not own or own.id != applicant_profile_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to access another applicant's repayment optimization.",
        )


@router.get(
    "/meta/policy",
    response_model=RepaymentPolicyMetaResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Repayment Optimization Policy & Ranking Metadata",
)
def get_repayment_policy_meta(
    _: User = Depends(get_current_active_user),
) -> RepaymentPolicyMetaResponse:
    return RepaymentPolicyMetaResponse(**get_default_repayment_policy().to_dict())


@router.post(
    "/optimizations",
    response_model=RepaymentOptimizationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Run Adaptive Repayment Optimization",
    description="Evaluate hypothetical repayment configurations against persisted Priority 3 & 4 scenarios without making loan offers.",
)
def create_repayment_optimization(
    payload: RepaymentOptimizationRequest,
    current_user: User = Depends(get_current_active_user),
    service: RepaymentOptimizationService = Depends(get_repayment_optimization_service),
) -> RepaymentOptimizationResponse:
    target_profile_id = _resolve_target_profile_id(
        current_user, service, payload.applicant_profile_id
    )
    is_reviewer = current_user.role in (UserRole.REVIEWER, UserRole.ADMIN)
    run = service.create_optimization(
        applicant_profile_id=target_profile_id,
        request=payload,
        actor_user_id=current_user.id,
        skip_consent_check=is_reviewer,
    )
    return RepaymentOptimizationResponse.model_validate(run)


@router.get(
    "/optimizations",
    response_model=List[RepaymentOptimizationResponse],
    status_code=status.HTTP_200_OK,
    summary="List Repayment Optimization Runs",
)
def list_repayment_optimizations(
    applicant_profile_id: Optional[UUID] = Query(None),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_active_user),
    service: RepaymentOptimizationService = Depends(get_repayment_optimization_service),
) -> List[RepaymentOptimizationResponse]:
    target_id = _resolve_target_profile_id(current_user, service, applicant_profile_id)
    runs = service.list_optimizations(target_id, limit=limit, offset=offset)
    return [RepaymentOptimizationResponse.model_validate(r) for r in runs]


@router.get(
    "/optimizations/{optimization_id}",
    response_model=RepaymentOptimizationResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Repayment Optimization Run",
)
def get_repayment_optimization(
    optimization_id: UUID,
    current_user: User = Depends(get_current_active_user),
    service: RepaymentOptimizationService = Depends(get_repayment_optimization_service),
) -> RepaymentOptimizationResponse:
    run = service.get_optimization(optimization_id, actor_user_id=current_user.id)
    _enforce_run_access(current_user, service, run.applicant_profile_id)
    return RepaymentOptimizationResponse.model_validate(run)


@router.get(
    "/optimizations/{optimization_id}/plans/{plan_id}",
    response_model=RepaymentPlanDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Candidate Repayment Plan & Full Schedule",
)
def get_repayment_plan_detail(
    optimization_id: UUID,
    plan_id: UUID,
    current_user: User = Depends(get_current_active_user),
    service: RepaymentOptimizationService = Depends(get_repayment_optimization_service),
) -> RepaymentPlanDetailResponse:
    run = service.get_optimization(optimization_id, actor_user_id=current_user.id)
    _enforce_run_access(current_user, service, run.applicant_profile_id)
    plan = service.get_plan_detail(optimization_id, plan_id, actor_user_id=current_user.id)
    return RepaymentPlanDetailResponse.model_validate(plan)


@router.get(
    "/optimizations/{optimization_id}/explanation",
    response_model=RepaymentExplanationResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Repayment Optimization Explanation",
)
def get_repayment_optimization_explanation(
    optimization_id: UUID,
    current_user: User = Depends(get_current_active_user),
    service: RepaymentOptimizationService = Depends(get_repayment_optimization_service),
) -> RepaymentExplanationResponse:
    run = service.get_optimization(optimization_id, actor_user_id=current_user.id)
    _enforce_run_access(current_user, service, run.applicant_profile_id)
    return RepaymentExplanationResponse(
        optimization_id=run.id,
        outcome_status=run.outcome_status,
        policy_version=run.policy_version,
        ranking_policy_version=run.ranking_policy_version,
        summary=run.summary,
        feasible_plans_count=run.feasible_count,
        infeasible_plans_count=run.infeasible_count,
        insufficient_evidence_count=run.insufficient_evidence_count,
        disclaimer=(
            "These simulated repayment schedules are planning estimates based on configured hypothetical "
            "rates/fees and historical/simulated income scenarios. They do NOT constitute a loan offer, "
            "credit approval, or lender commitment."
        ),
        plan_explanations=[
            {
                "plan_id": str(p.id),
                "candidate_id": p.candidate_id,
                "feasibility_status": p.feasibility_status.value,
                "rank_position": p.rank_position,
                "explanation": p.explanation,
                "failed_constraints": [c for c in p.constraints_snapshot if not c.get("passed")],
            }
            for p in run.plans
        ],
    )
