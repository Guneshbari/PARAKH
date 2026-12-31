"""Authenticated API routes for FlexiCredit Comparison Dashboard & Explainable Reports (Priority 5)."""
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.api.deps import get_current_active_user, get_flexicredit_report_service
from app.flexicredit.normalization import DEFAULT_BUSINESS_TIMEZONE
from app.models.user import User, UserRole
from app.schemas.flexicredit_report import (
    FlexiCreditComparisonResponse,
    FlexiCreditDemoProfileSummary,
    FlexiCreditReviewerRunRequest,
    FlexiCreditReviewerRunResponse,
)
from app.services.flexicredit_report import FlexiCreditReportService

router = APIRouter(prefix="/flexicredit", tags=["flexicredit-reports"])


def _resolve_target_profile_id(
    current_user: User,
    service: FlexiCreditReportService,
    requested_applicant_profile_id: Optional[UUID] = None,
) -> UUID:
    if requested_applicant_profile_id is not None:
        if current_user.role in (UserRole.REVIEWER, UserRole.ADMIN):
            return requested_applicant_profile_id
        own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
        if not own or own.id != requested_applicant_profile_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access another applicant's comparison dashboard.",
            )
        return own.id

    own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
    if not own:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Applicant profile not found for current user.",
        )
    return own.id


def _require_reviewer_or_admin(current_user: User) -> None:
    if current_user.role not in (UserRole.REVIEWER, UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Reviewer or Admin privileges required.",
        )


@router.get(
    "/comparison",
    response_model=FlexiCreditComparisonResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Fixed-vs-Variable Income Comparison Dashboard",
)
def get_comparison_dashboard(
    applicant_profile_id: Optional[UUID] = Query(None),
    simulation_run_id: Optional[UUID] = Query(None),
    assessment_id: Optional[UUID] = Query(None),
    business_timezone: str = Query(DEFAULT_BUSINESS_TIMEZONE),
    current_user: User = Depends(get_current_active_user),
    service: FlexiCreditReportService = Depends(get_flexicredit_report_service),
) -> FlexiCreditComparisonResponse:
    target_id = _resolve_target_profile_id(current_user, service, applicant_profile_id)
    payload = service.get_comparison(
        applicant_profile_id=target_id,
        simulation_run_id=simulation_run_id,
        assessment_id=assessment_id,
        business_timezone=business_timezone,
    )
    return FlexiCreditComparisonResponse.model_validate(payload)


@router.get(
    "/reports/{assessment_id}",
    response_model=FlexiCreditComparisonResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Explainable Affordability Report",
)
def get_explainable_report(
    assessment_id: UUID,
    business_timezone: str = Query(DEFAULT_BUSINESS_TIMEZONE),
    current_user: User = Depends(get_current_active_user),
    service: FlexiCreditReportService = Depends(get_flexicredit_report_service),
) -> FlexiCreditComparisonResponse:
    entity = service.aff_repo.get_by_id(assessment_id, db=service.db)
    if entity and current_user.role not in (UserRole.REVIEWER, UserRole.ADMIN):
        own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
        if not own or own.id != entity.applicant_profile_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access this report.",
            )
    payload = service.get_report(assessment_id=assessment_id, business_timezone=business_timezone)
    return FlexiCreditComparisonResponse.model_validate(payload)


@router.get(
    "/reports/{assessment_id}/download",
    status_code=status.HTTP_200_OK,
    summary="Download Explainable Affordability Report (PDF)",
)
def download_explainable_report_pdf(
    assessment_id: UUID,
    current_user: User = Depends(get_current_active_user),
    service: FlexiCreditReportService = Depends(get_flexicredit_report_service),
) -> Response:
    entity = service.aff_repo.get_by_id(assessment_id, db=service.db)
    if entity and current_user.role not in (UserRole.REVIEWER, UserRole.ADMIN):
        own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
        if not own or own.id != entity.applicant_profile_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to download this report.",
            )
    pdf_bytes = service.download_report_pdf(assessment_id)
    filename = f"flexicredit-report-{assessment_id}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/demo-profiles",
    response_model=List[FlexiCreditDemoProfileSummary],
    status_code=status.HTTP_200_OK,
    summary="List Synthetic Demo Profiles (Reviewer/Admin)",
)
def list_demo_profiles(
    current_user: User = Depends(get_current_active_user),
    service: FlexiCreditReportService = Depends(get_flexicredit_report_service),
) -> List[FlexiCreditDemoProfileSummary]:
    _require_reviewer_or_admin(current_user)
    return [FlexiCreditDemoProfileSummary.model_validate(x) for x in service.list_demo_profiles()]


@router.post(
    "/demo-profiles/provision",
    response_model=List[FlexiCreditDemoProfileSummary],
    status_code=status.HTTP_200_OK,
    summary="Provision Synthetic Multi-Source Gig Worker Demo Profiles (Reviewer/Admin)",
)
def provision_demo_profiles(
    current_user: User = Depends(get_current_active_user),
    service: FlexiCreditReportService = Depends(get_flexicredit_report_service),
) -> List[FlexiCreditDemoProfileSummary]:
    _require_reviewer_or_admin(current_user)
    return [FlexiCreditDemoProfileSummary.model_validate(x) for x in service.provision_synthetic_demo_profiles()]


@router.post(
    "/demo-profiles/{applicant_profile_id}/run-analysis",
    response_model=FlexiCreditReviewerRunResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Execute FlexiCredit Simulation & Affordability for Synthetic Profile (Reviewer/Admin)",
)
def run_reviewer_demo_analysis(
    applicant_profile_id: UUID,
    payload: FlexiCreditReviewerRunRequest,
    current_user: User = Depends(get_current_active_user),
    service: FlexiCreditReportService = Depends(get_flexicredit_report_service),
) -> FlexiCreditReviewerRunResponse:
    _require_reviewer_or_admin(current_user)
    res = service.run_reviewer_demo_analysis(
        applicant_profile_id=applicant_profile_id,
        proposed_emi=payload.proposed_emi,
        essential_monthly_expenses=payload.essential_monthly_expenses,
        discretionary_monthly_expenses=payload.discretionary_monthly_expenses,
        existing_monthly_obligations=payload.existing_monthly_obligations,
        liquid_reserves=payload.liquid_reserves,
        liquidity_as_of_date=payload.liquidity_as_of_date,
        horizon=payload.horizon,
        granularity=payload.granularity,
        seed=payload.seed,
    )
    return FlexiCreditReviewerRunResponse.model_validate(res)
