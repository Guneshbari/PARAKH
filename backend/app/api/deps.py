from typing import Callable, Optional, Sequence
from uuid import UUID
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
import jwt
from sqlalchemy.orm import Session

from app.assessment.base import AssessmentEngine
from app.assessment.factory import create_assessment_engine
from app.core.audit_events import AuditAction, AuditOutcome
from app.core.config import settings
from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import User, UserRole
from app.repositories.user import UserRepository
from app.services.affordability import AffordabilityService
from app.services.applicant import ApplicantService
from app.services.application import ApplicationService
from app.services.assessment import AssessmentService
from app.services.audit import AuditService
from app.services.consent import ConsentService
from app.services.document_request import DocumentRequestService
from app.services.explanations_fairness import (
    MultilingualExplanationService,
    WorkerFairnessService,
)
from app.services.financial_signal import FinancialSignalService
from app.services.flexicredit_report import FlexiCreditReportService
from app.services.income_aggregation import IncomeAggregationService
from app.services.simulation import IncomeSimulationService
from app.services.model_version import ModelVersionService
from app.services.monitoring import MonitoringService
from app.services.operational_alert import OperationalAlertService
from app.services.repayment import RepaymentOptimizationService
from app.services.review import ReviewService
from app.services.storage import DocumentStorageService
from app.services.user import UserService

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.API_V1_PREFIX}/auth/login",
    auto_error=False,
)

# Re-export get_db and dependencies for unified access
__all__ = [
    "get_db",
    "oauth2_scheme",
    "get_current_user",
    "get_current_active_user",
    "require_authenticated_user",
    "require_role",
    "require_any_role",
    "check_application_ownership",
    "get_assessment_engine",
    "get_user_service",
    "get_affordability_service",
    "get_applicant_service",
    "get_application_service",
    "get_consent_service",
    "get_financial_signal_service",
    "get_flexicredit_report_service",
    "get_monitoring_service",
    "get_multilingual_explanation_service",
    "get_repayment_optimization_service",
    "get_worker_fairness_service",
    "get_income_aggregation_service",
    "get_income_simulation_service",
    "get_assessment_service",
    "get_model_version_service",
    "get_review_service",
    "get_document_request_service",
    "get_document_storage_service",
    "get_audit_service",
    "get_operational_alert_service",
]


def get_assessment_engine() -> AssessmentEngine:
    """Dependency returning the configured AssessmentEngine instance based on configuration."""
    return create_assessment_engine()


def get_user_service(db: Session = Depends(get_db)) -> UserService:
    """Dependency providing a UserService instance bound to the request database session."""
    return UserService(db=db)


def get_applicant_service(db: Session = Depends(get_db)) -> ApplicantService:
    """Dependency providing an ApplicantService instance bound to the request database session."""
    return ApplicantService(db=db)


def get_application_service(db: Session = Depends(get_db)) -> ApplicationService:
    """Dependency providing an ApplicationService instance bound to the request database session."""
    return ApplicationService(db=db)


def get_consent_service(db: Session = Depends(get_db)) -> ConsentService:
    """Dependency providing a ConsentService instance bound to the request database session."""
    return ConsentService(db=db)


def get_financial_signal_service(
    db: Session = Depends(get_db),
    consent_service: ConsentService = Depends(get_consent_service),
) -> FinancialSignalService:
    """Dependency providing a FinancialSignalService instance with consent verification capability."""
    return FinancialSignalService(db=db, consent_service=consent_service)


def get_income_aggregation_service(
    db: Session = Depends(get_db),
    consent_service: ConsentService = Depends(get_consent_service),
) -> IncomeAggregationService:
    """Dependency providing an IncomeAggregationService instance with consent verification."""
    return IncomeAggregationService(db=db, consent_service=consent_service)


def get_income_simulation_service(
    db: Session = Depends(get_db),
    consent_service: ConsentService = Depends(get_consent_service),
) -> IncomeSimulationService:
    """Dependency providing an IncomeSimulationService instance with consent verification."""
    return IncomeSimulationService(db=db, consent_service=consent_service)


def get_affordability_service(
    db: Session = Depends(get_db),
    consent_service: ConsentService = Depends(get_consent_service),
) -> AffordabilityService:
    """Dependency providing an AffordabilityService instance with consent verification."""
    return AffordabilityService(db=db, consent_service=consent_service)


def get_flexicredit_report_service(
    db: Session = Depends(get_db),
) -> FlexiCreditReportService:
    """Dependency providing a FlexiCreditReportService instance."""
    return FlexiCreditReportService(db=db)


def get_repayment_optimization_service(
    db: Session = Depends(get_db),
    consent_service: ConsentService = Depends(get_consent_service),
) -> RepaymentOptimizationService:
    """Dependency providing a RepaymentOptimizationService instance."""
    return RepaymentOptimizationService(db=db, consent_service=consent_service)


def get_monitoring_service(
    db: Session = Depends(get_db),
    consent_service: ConsentService = Depends(get_consent_service),
) -> MonitoringService:
    """Dependency providing a MonitoringService instance."""
    return MonitoringService(db=db, consent_service=consent_service)


def get_multilingual_explanation_service(
    db: Session = Depends(get_db),
) -> MultilingualExplanationService:
    """Dependency providing a MultilingualExplanationService instance."""
    return MultilingualExplanationService(db=db)


def get_worker_fairness_service(
    db: Session = Depends(get_db),
) -> WorkerFairnessService:
    """Dependency providing a WorkerFairnessService instance."""
    return WorkerFairnessService(db=db)


def get_assessment_service(
    db: Session = Depends(get_db),
    engine: AssessmentEngine = Depends(get_assessment_engine),
) -> AssessmentService:
    """Dependency providing an AssessmentService instance with injected assessment engine."""
    return AssessmentService(db=db, engine=engine)


def get_model_version_service(
    db: Session = Depends(get_db),
) -> ModelVersionService:
    """Dependency providing a ModelVersionService instance bound to the request database session."""
    return ModelVersionService(db=db)


def get_review_service(db: Session = Depends(get_db)) -> ReviewService:
    """Dependency providing a ReviewService instance bound to the request database session."""
    return ReviewService(db=db)


def get_document_storage_service() -> DocumentStorageService:
    """Dependency providing a DocumentStorageService instance for file operations."""
    return DocumentStorageService()


def get_document_request_service(
    db: Session = Depends(get_db),
    storage_service: DocumentStorageService = Depends(get_document_storage_service),
) -> DocumentRequestService:
    """Dependency providing a DocumentRequestService instance bound to the request database session."""
    return DocumentRequestService(db=db, storage_service=storage_service)


def get_audit_service(db: Session = Depends(get_db)) -> AuditService:
    """Dependency providing an AuditService instance bound to the request database session."""
    return AuditService(db=db)


def get_operational_alert_service(
    db: Session = Depends(get_db),
) -> OperationalAlertService:
    """Dependency providing an OperationalAlertService instance bound to the request database session."""
    return OperationalAlertService(db=db)


def get_current_user(
    token: Optional[str] = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve and validate the currently authenticated user from Bearer JWT."""
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        payload = decode_access_token(token)
        user_id_str = payload.get("sub")
        if not user_id_str:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
                headers={"WWW-Authenticate": "Bearer"},
            )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = UserRepository(db=db).get_by_id(user_id_str, db=db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Verify that the resolved user is active."""
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account",
        )
    return current_user


require_authenticated_user = get_current_active_user


def require_role(*allowed_roles: UserRole) -> Callable[..., User]:
    """Dependency factory restricting route access to specified roles."""

    def role_checker(
        current_user: User = Depends(get_current_active_user),
        db: Session = Depends(get_db),
    ) -> User:
        if current_user.role not in allowed_roles:
            try:
                audit_service = AuditService(db=db)
                audit_service.record_event(
                    action=AuditAction.ACCESS_DENIED,
                    entity_type="Security",
                    entity_id=None,
                    user_id=current_user.id,
                    actor_role=current_user.role,
                    outcome=AuditOutcome.DENIED,
                    metadata={"required_roles": [r.value for r in allowed_roles]},
                    commit=True,
                )
            except Exception:
                pass
            role_names = ", ".join(r.value for r in allowed_roles)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Operation not permitted. Required role: {role_names}",
            )
        return current_user

    return role_checker


def require_any_role(allowed_roles: Sequence[UserRole]) -> Callable[..., User]:
    """Dependency factory restricting route access to any of the specified roles."""
    return require_role(*allowed_roles)


def check_application_ownership(
    db: Session,
    application_id: UUID,
    current_user: User,
    allow_reviewers: bool = False,
) -> None:
    """Verify that current_user has access to the specified application."""
    if current_user.role == UserRole.ADMIN:
        return
    if allow_reviewers and current_user.role == UserRole.REVIEWER:
        return
    if current_user.role == UserRole.APPLICANT:
        app_service = ApplicationService(db=db)
        app = app_service.get_application(application_id)
        applicant_service = ApplicantService(db=db)
        profile = applicant_service.get_profile(app.applicant_profile_id)
        if profile.user_id != current_user.id:
            try:
                AuditService(db=db).record_event(
                    action=AuditAction.OWNERSHIP_VIOLATION,
                    entity_type="Application",
                    entity_id=str(application_id),
                    user_id=current_user.id,
                    application_id=application_id,
                    actor_role=current_user.role,
                    outcome=AuditOutcome.DENIED,
                    metadata={"reason": "Cannot access another applicant's data."},
                    commit=True,
                )
            except Exception:
                pass
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: cannot access another applicant's data.",
            )
        return
    try:
        AuditService(db=db).record_event(
            action=AuditAction.ACCESS_DENIED,
            entity_type="Application",
            entity_id=str(application_id),
            user_id=current_user.id,
            application_id=application_id,
            actor_role=current_user.role,
            outcome=AuditOutcome.DENIED,
            metadata={"reason": "Operation not permitted for current user role."},
            commit=True,
        )
    except Exception:
        pass
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Operation not permitted for current user role.",
    )

