"""Authenticated API routes for FlexiCredit Income Scenario Simulation (Priority 3)."""
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_active_user, get_income_simulation_service
from app.flexicredit.scenario_assumptions import (
    DEFAULT_ASSUMPTION_VERSION,
    RANDOM_ALGORITHM_ID,
    SIMULATION_ENGINE_VERSION,
    get_default_assumption_profiles,
)
from app.models.user import User, UserRole
from app.schemas.simulation import (
    SimulationAssumptionsMetaResponse,
    SimulationRequest,
    SimulationRunResponse,
)
from app.services.simulation import IncomeSimulationService

router = APIRouter(prefix="/income/simulations", tags=["income-simulations"])


def _resolve_target_profile_id(
    current_user: User,
    service: IncomeSimulationService,
    requested_applicant_profile_id: Optional[UUID] = None,
) -> UUID:
    if requested_applicant_profile_id is not None:
        if current_user.role in (UserRole.REVIEWER, UserRole.ADMIN):
            return requested_applicant_profile_id
        own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
        if not own or own.id != requested_applicant_profile_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access another applicant's simulation runs.",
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
    response_model=SimulationAssumptionsMetaResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Default Scenario Assumptions & Engine Metadata",
)
def get_simulation_assumptions_meta(
    _: User = Depends(get_current_active_user),
) -> SimulationAssumptionsMetaResponse:
    profiles = get_default_assumption_profiles()
    return SimulationAssumptionsMetaResponse(
        engine_version=SIMULATION_ENGINE_VERSION,
        assumption_version=DEFAULT_ASSUMPTION_VERSION,
        random_algorithm=RANDOM_ALGORITHM_ID,
        scenarios={k: v.to_metadata_list() for k, v in profiles.items()},
    )


@router.post(
    "",
    response_model=SimulationRunResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Income Scenario Simulation",
    description="Run and persist deterministic OPTIMISTIC, EXPECTED, STRESS, and FIXED_MONTHLY_INCOME_BASELINE projections.",
)
def create_simulation(
    payload: SimulationRequest,
    current_user: User = Depends(get_current_active_user),
    service: IncomeSimulationService = Depends(get_income_simulation_service),
) -> SimulationRunResponse:
    if current_user.role != UserRole.APPLICANT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only applicants can trigger personal income simulations.",
        )
    profile_id = _resolve_target_profile_id(current_user, service)
    run = service.create_simulation(applicant_profile_id=profile_id, request=payload)
    return SimulationRunResponse.model_validate(run)


@router.get(
    "",
    response_model=List[SimulationRunResponse],
    status_code=status.HTTP_200_OK,
    summary="List Income Simulation Runs",
)
def list_simulations(
    applicant_profile_id: Optional[UUID] = Query(None),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_active_user),
    service: IncomeSimulationService = Depends(get_income_simulation_service),
) -> List[SimulationRunResponse]:
    target_id = _resolve_target_profile_id(current_user, service, applicant_profile_id)
    runs = service.list_simulations(target_id, limit=limit, offset=offset)
    return [SimulationRunResponse.model_validate(r) for r in runs]


@router.get(
    "/{simulation_id}",
    response_model=SimulationRunResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Persisted Income Simulation Run",
)
def get_simulation(
    simulation_id: UUID,
    current_user: User = Depends(get_current_active_user),
    service: IncomeSimulationService = Depends(get_income_simulation_service),
) -> SimulationRunResponse:
    run = service.get_simulation(simulation_id)
    if current_user.role not in (UserRole.REVIEWER, UserRole.ADMIN):
        own = service.applicant_repo.get_by_user_id(current_user.id, db=service.db)
        if not own or own.id != run.applicant_profile_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not authorized to access this simulation run.",
            )
    return SimulationRunResponse.model_validate(run)
