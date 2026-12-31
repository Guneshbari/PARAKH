"""Service layer for FlexiCredit Income Scenario Simulation (Priority 3)."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import logging
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.audit_events import AuditAction, AuditOutcome
from app.flexicredit.simulation import run_income_simulation
from app.models.simulation import (
    DataSufficiencyTier,
    IncomeSimulationRun,
    ProjectionGranularity,
    ScenarioConfidenceLabel,
    SimulationHorizon,
    SimulationStatus,
)
from app.repositories.applicant import ApplicantRepository
from app.repositories.application import ApplicationRepository
from app.repositories.income import IncomeEventRepository, IncomeSourceRepository
from app.repositories.simulation import IncomeSimulationRepository
from app.schemas.simulation import SimulationRequest
from app.services.audit import AuditService
from app.services.exceptions import (
    ConsentRequiredError,
    EntityNotFoundError,
    ValidationError,
)

logger = logging.getLogger(__name__)


class IncomeSimulationService:
    """Orchestrates deterministic scenario simulation, persistence, consent, and audit logging."""

    def __init__(
        self,
        db: Session,
        sim_repo: Optional[IncomeSimulationRepository] = None,
        source_repo: Optional[IncomeSourceRepository] = None,
        event_repo: Optional[IncomeEventRepository] = None,
        applicant_repo: Optional[ApplicantRepository] = None,
        app_repo: Optional[ApplicationRepository] = None,
        consent_service: Optional[Any] = None,
        audit_service: Optional[AuditService] = None,
    ) -> None:
        self.db = db
        self.sim_repo = sim_repo or IncomeSimulationRepository(db=db)
        self.source_repo = source_repo or IncomeSourceRepository(db=db)
        self.event_repo = event_repo or IncomeEventRepository(db=db)
        self.applicant_repo = applicant_repo or ApplicantRepository(db=db)
        self.app_repo = app_repo or ApplicationRepository(db=db)
        self.consent_service = consent_service
        self.audit_service = audit_service or AuditService(db=db)

    def _require_consent(self, applicant_profile_id: UUID, application_id: Optional[UUID] = None) -> None:
        if self.consent_service is None:
            return
        active = self.consent_service.get_active_consents(
            application_id=application_id,
            applicant_profile_id=applicant_profile_id,
        )
        if not active:
            raise ConsentRequiredError(
                "Active DPDP consent is required before running or accessing income simulations."
            )

    def create_simulation(
        self,
        applicant_profile_id: UUID,
        request: SimulationRequest,
        enforce_consent: bool = True,
    ) -> IncomeSimulationRun:
        """Execute deterministic scenario simulation and persist an immutable run."""
        profile = self.applicant_repo.get_by_id(applicant_profile_id, db=self.db)
        if not profile:
            raise EntityNotFoundError(f"ApplicantProfile '{applicant_profile_id}' not found.")

        if request.application_id is not None:
            app = self.app_repo.get_by_id(request.application_id, db=self.db)
            if not app or app.applicant_profile_id != applicant_profile_id:
                raise ValidationError("application_id does not belong to this applicant profile.")

        if enforce_consent:
            self._require_consent(applicant_profile_id, request.application_id)

        we = request.observation_window_end or datetime.now(timezone.utc)
        ws = request.observation_window_start or (we - timedelta(days=90))
        if we <= ws:
            raise ValidationError("observation_window_end must be strictly greater than observation_window_start.")
        if (we - ws).days > 730:
            raise ValidationError("Observation window cannot exceed 730 days.")

        sources = self.source_repo.get_by_applicant(applicant_profile_id, limit=200, offset=0, db=self.db)
        events = self.event_repo.get_by_applicant_window(
            applicant_profile_id=applicant_profile_id,
            window_start=ws,
            window_end=we,
            limit=2000,
            db=self.db,
        )

        overrides_dict: Optional[Dict[str, Dict[str, Any]]] = None
        if request.assumption_overrides:
            overrides_dict = {
                k: v.model_dump(mode="json", exclude_none=True)
                for k, v in request.assumption_overrides.items()
            }

        included_ids = [str(uid) for uid in request.included_source_ids] if request.included_source_ids else None

        try:
            sim_result = run_income_simulation(
                sources=sources,
                events=events,
                observation_start=ws,
                observation_end=we,
                horizon=request.horizon.value,
                granularity=request.granularity.value,
                seed=request.seed,
                business_timezone=request.business_timezone,
                assumption_overrides=overrides_dict,
                fixed_baseline_monthly_override=request.fixed_baseline_monthly_override,
                included_source_ids=included_ids,
            )
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        run = IncomeSimulationRun(
            applicant_profile_id=applicant_profile_id,
            application_id=request.application_id,
            status=SimulationStatus.COMPLETED,
            horizon=SimulationHorizon(sim_result["horizon"]),
            granularity=ProjectionGranularity(sim_result["granularity"]),
            seed=sim_result["seed"],
            random_algorithm=sim_result["random_algorithm"],
            engine_version=sim_result["engine_version"],
            assumption_version=sim_result["assumption_version"],
            currency=sim_result["currency"],
            business_timezone=sim_result["business_timezone"],
            observation_window_start=ws,
            observation_window_end=we,
            data_sufficiency=DataSufficiencyTier(sim_result["data_sufficiency"]),
            confidence_label=ScenarioConfidenceLabel(sim_result["confidence_label"]),
            fixed_baseline_monthly=Decimal(sim_result["fixed_monthly_income_baseline"]["monthly_amount"]),
            optimistic_total_earned=Decimal(sim_result["scenarios"]["OPTIMISTIC"]["total_projected_earned"]),
            expected_total_earned=Decimal(sim_result["scenarios"]["EXPECTED"]["total_projected_earned"]),
            stress_total_earned=Decimal(sim_result["scenarios"]["STRESS"]["total_projected_earned"]),
            input_snapshot={
                "source_count": len(sources),
                "event_count": len(events),
                "included_source_ids": included_ids,
                "historical_summary": sim_result["historical_summary"],
            },
            assumptions_snapshot={
                "assumption_version": sim_result["assumption_version"],
                "overrides": overrides_dict,
            },
            result_payload=sim_result,
            limitations=sim_result["limitations"],
        )

        self.db.add(run)
        self.db.flush()
        self.audit_service.record_event(
            action=AuditAction.INCOME_SIMULATION_CREATED,
            entity_type="IncomeSimulationRun",
            entity_id=run.id,
            application_id=run.application_id,
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "horizon": run.horizon.value,
                "data_sufficiency": run.data_sufficiency.value,
                "seed": run.seed,
            },
            commit=False,
        )
        self.db.commit()
        self.db.refresh(run)
        return run

    def list_simulations(
        self,
        applicant_profile_id: UUID,
        limit: int = 50,
        offset: int = 0,
    ) -> List[IncomeSimulationRun]:
        return self.sim_repo.get_by_applicant(
            applicant_profile_id=applicant_profile_id,
            limit=limit,
            offset=offset,
            db=self.db,
        )

    def get_simulation(self, simulation_id: UUID) -> IncomeSimulationRun:
        run = self.sim_repo.get_by_id(simulation_id, db=self.db)
        if not run:
            raise EntityNotFoundError(f"IncomeSimulationRun '{simulation_id}' not found.")
        return run
