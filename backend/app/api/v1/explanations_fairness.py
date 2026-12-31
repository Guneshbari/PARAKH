"""Authenticated API routes for Priority 8 Multilingual Explanations & Worker-Type Fairness."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import (
    get_current_active_user,
    get_multilingual_explanation_service,
    get_worker_fairness_service,
    require_role,
)
from app.flexicredit.explanations.catalog import CATALOG_VERSIONS
from app.flexicredit.explanations.contracts import EXPLANATION_CONTRACT_VERSION, ExplanationDomain
from app.flexicredit.explanations.terminology import FINANCIAL_TERMINOLOGY, TERMINOLOGY_CATALOG_VERSION
from app.flexicredit.fairness.categories import (
    COHORT_DEFINITION_VERSION,
    DatasetOrigin,
    FAIRNESS_EVALUATION_VERSION,
    METRIC_CONTRACT_VERSION,
    WorkerCategory,
)
from app.models.user import User, UserRole
from app.services.explanations_fairness import (
    MultilingualExplanationService,
    WorkerFairnessService,
)

explanations_router = APIRouter(prefix="/explanations", tags=["explanations"])
fairness_router = APIRouter(prefix="/fairness", tags=["fairness"])


class FairnessEvaluationCreateRequest(BaseModel):
    dataset_origin: DatasetOrigin = DatasetOrigin.SYNTHETIC_BENCHMARK
    min_sample_size: int = Field(default=5, ge=2, le=50)


class FairnessEvaluationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    dataset_origin: DatasetOrigin
    fairness_evaluation_version: str
    cohort_definition_version: str
    metric_contract_version: str
    min_sample_size: int
    total_samples: int
    cohorts_payload: List[Dict[str, Any]]
    limitations: List[str]
    governance_disclaimer: str
    created_at: datetime


@explanations_router.get("/meta/locales", status_code=status.HTTP_200_OK)
def get_explanation_locales(
    _: User = Depends(get_current_active_user),
) -> Dict[str, Any]:
    return {
        "contract_version": EXPLANATION_CONTRACT_VERSION,
        "terminology_version": TERMINOLOGY_CATALOG_VERSION,
        "supported_locales": [
            {"locale": "en", "name": "English", "catalog_version": CATALOG_VERSIONS["en"]},
            {"locale": "hi", "name": "Hindi (हिन्दी)", "catalog_version": CATALOG_VERSIONS["hi"]},
        ],
        "domains": [d.value for d in ExplanationDomain],
    }


@explanations_router.get("/meta/terminology", status_code=status.HTTP_200_OK)
def get_explanation_terminology(
    _: User = Depends(get_current_active_user),
) -> Dict[str, Any]:
    return {
        "terminology_version": TERMINOLOGY_CATALOG_VERSION,
        "terms": FINANCIAL_TERMINOLOGY,
    }


@explanations_router.get("/{domain}/{source_id}", status_code=status.HTTP_200_OK)
def get_localized_explanation(
    domain: ExplanationDomain,
    source_id: UUID,
    locale: str = Query("en"),
    current_user: User = Depends(get_current_active_user),
    service: MultilingualExplanationService = Depends(get_multilingual_explanation_service),
) -> Dict[str, Any]:
    try:
        return service.get_localized_explanation(
            domain=domain,
            source_id=source_id,
            locale=locale,
            current_user=current_user,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@fairness_router.get("/meta/policy", status_code=status.HTTP_200_OK)
def get_fairness_policy_meta(
    _: User = Depends(require_role(UserRole.REVIEWER, UserRole.ADMIN)),
) -> Dict[str, Any]:
    return {
        "fairness_evaluation_version": FAIRNESS_EVALUATION_VERSION,
        "cohort_definition_version": COHORT_DEFINITION_VERSION,
        "metric_contract_version": METRIC_CONTRACT_VERSION,
        "worker_categories": [c.value for c in WorkerCategory],
        "dataset_origins": [d.value for d in DatasetOrigin],
        "governance_note": (
            "Read-only, non-interventional worker-category fairness evaluation. Never claims bias-free "
            "operation and never alters applicant scores or thresholds."
        ),
    }


@fairness_router.post(
    "/evaluations",
    response_model=FairnessEvaluationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_fairness_evaluation(
    payload: FairnessEvaluationCreateRequest,
    current_user: User = Depends(require_role(UserRole.REVIEWER, UserRole.ADMIN)),
    service: WorkerFairnessService = Depends(get_worker_fairness_service),
) -> FairnessEvaluationResponse:
    entity = service.create_evaluation(
        dataset_origin=payload.dataset_origin,
        min_sample_size=payload.min_sample_size,
        actor_user_id=current_user.id,
    )
    return FairnessEvaluationResponse.model_validate(entity)


@fairness_router.get(
    "/evaluations",
    response_model=List[FairnessEvaluationResponse],
    status_code=status.HTTP_200_OK,
)
def list_fairness_evaluations(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    _: User = Depends(require_role(UserRole.REVIEWER, UserRole.ADMIN)),
    service: WorkerFairnessService = Depends(get_worker_fairness_service),
) -> List[FairnessEvaluationResponse]:
    items = service.list_evaluations(limit=limit, offset=offset)
    return [FairnessEvaluationResponse.model_validate(i) for i in items]


@fairness_router.get(
    "/evaluations/{evaluation_id}",
    response_model=FairnessEvaluationResponse,
    status_code=status.HTTP_200_OK,
)
def get_fairness_evaluation(
    evaluation_id: UUID,
    current_user: User = Depends(require_role(UserRole.REVIEWER, UserRole.ADMIN)),
    service: WorkerFairnessService = Depends(get_worker_fairness_service),
) -> FairnessEvaluationResponse:
    entity = service.get_evaluation(evaluation_id, actor_user_id=current_user.id)
    return FairnessEvaluationResponse.model_validate(entity)


@fairness_router.get("/evaluations/{evaluation_id}/cohorts", status_code=status.HTTP_200_OK)
def get_fairness_cohorts(
    evaluation_id: UUID,
    current_user: User = Depends(require_role(UserRole.REVIEWER, UserRole.ADMIN)),
    service: WorkerFairnessService = Depends(get_worker_fairness_service),
) -> Dict[str, Any]:
    entity = service.get_evaluation(evaluation_id, actor_user_id=current_user.id)
    return {
        "evaluation_id": str(entity.id),
        "dataset_origin": entity.dataset_origin.value,
        "total_samples": entity.total_samples,
        "min_sample_size": entity.min_sample_size,
        "cohorts": entity.cohorts_payload,
    }


@fairness_router.get("/evaluations/{evaluation_id}/report", status_code=status.HTTP_200_OK)
def get_fairness_report(
    evaluation_id: UUID,
    current_user: User = Depends(require_role(UserRole.REVIEWER, UserRole.ADMIN)),
    service: WorkerFairnessService = Depends(get_worker_fairness_service),
) -> Dict[str, Any]:
    entity = service.get_evaluation(evaluation_id, actor_user_id=current_user.id)
    return {
        "evaluation_id": str(entity.id),
        "dataset_origin": entity.dataset_origin.value,
        "fairness_evaluation_version": entity.fairness_evaluation_version,
        "cohort_definition_version": entity.cohort_definition_version,
        "metric_contract_version": entity.metric_contract_version,
        "min_sample_size": entity.min_sample_size,
        "total_samples": entity.total_samples,
        "cohorts": entity.cohorts_payload,
        "limitations": entity.limitations,
        "governance_disclaimer": entity.governance_disclaimer,
        "generated_at": entity.created_at.isoformat(),
    }
