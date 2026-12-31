"""Service layer for FlexiCredit Comparison Dashboard & Explainable Reports (Priority 5)."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import logging
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.audit_events import AuditAction, AuditOutcome
from app.flexicredit.normalization import DEFAULT_BUSINESS_TIMEZONE
from app.flexicredit.report_pdf import render_report_pdf
from app.flexicredit.reporting import build_comparison_report_payload
from app.models.applicant import ApplicantProfile, ApplicantSegment
from app.models.consent import Consent, ConsentDataSource
from app.models.income import IncomeSourceCategory
from app.models.simulation import ProjectionGranularity, SimulationHorizon
from app.models.student import EvidenceProvenance
from app.models.user import User, UserRole
from app.repositories.affordability import AffordabilityAssessmentRepository
from app.repositories.applicant import ApplicantRepository
from app.repositories.income import IncomeEventRepository, IncomeSourceRepository
from app.repositories.simulation import IncomeSimulationRepository
from app.schemas.affordability import AffordabilityAssessmentRequest
from app.schemas.income import IncomeEventCreate, IncomeSourceCreate
from app.schemas.simulation import SimulationRequest
from app.services.affordability import AffordabilityService
from app.services.audit import AuditService
from app.services.exceptions import EntityNotFoundError
from app.services.income_aggregation import IncomeAggregationService
from app.services.simulation import IncomeSimulationService

logger = logging.getLogger(__name__)


def _serialize_sim_run(run: Any) -> Optional[Dict[str, Any]]:
    if run is None:
        return None
    return {
        "id": str(run.id),
        "horizon": run.horizon.value if hasattr(run.horizon, "value") else str(run.horizon),
        "granularity": run.granularity.value if hasattr(run.granularity, "value") else str(run.granularity),
        "seed": run.seed,
        "engine_version": run.engine_version,
        "assumption_version": run.assumption_version,
        "currency": run.currency,
        "data_sufficiency": run.data_sufficiency.value if hasattr(run.data_sufficiency, "value") else str(run.data_sufficiency),
        "confidence_label": run.confidence_label.value if hasattr(run.confidence_label, "value") else str(run.confidence_label),
        "fixed_baseline_monthly": str(run.fixed_baseline_monthly) if run.fixed_baseline_monthly is not None else None,
        "result_payload": run.result_payload,
        "created_at": run.created_at.isoformat() if run.created_at else None,
    }


def _serialize_affordability(entity: Any) -> Optional[Dict[str, Any]]:
    if entity is None:
        return None
    return {
        "id": str(entity.id),
        "applicant_profile_id": str(entity.applicant_profile_id),
        "simulation_run_id": str(entity.simulation_run_id) if entity.simulation_run_id else None,
        "applicant_segment": entity.applicant_segment.value if hasattr(entity.applicant_segment, "value") else str(entity.applicant_segment),
        "classification": entity.classification.value if hasattr(entity.classification, "value") else str(entity.classification),
        "evidence_sufficient": bool(entity.evidence_sufficient),
        "policy_version": entity.policy_version,
        "currency": entity.currency,
        "proposed_emi": str(entity.proposed_emi),
        "max_sustainable_emi_expected": str(entity.max_sustainable_emi_expected) if entity.max_sustainable_emi_expected is not None else None,
        "max_sustainable_emi_stress": str(entity.max_sustainable_emi_stress) if entity.max_sustainable_emi_stress is not None else None,
        "required_minimum_liquidity_reserve": str(entity.required_minimum_liquidity_reserve) if entity.required_minimum_liquidity_reserve is not None else None,
        "eligible_liquid_reserves": str(entity.eligible_liquid_reserves) if entity.eligible_liquid_reserves is not None else None,
        "scenario_breakdown": entity.scenario_breakdown,
        "assumptions_snapshot": entity.assumptions_snapshot,
        "explanation": entity.explanation,
        "limitations": entity.limitations,
        "created_at": entity.created_at.isoformat() if entity.created_at else None,
    }


class FlexiCreditReportService:
    """Composes comparison dashboards and explainable PDF/HTML reports from persisted P2/P3/P4 records."""

    def __init__(
        self,
        db: Session,
        applicant_repo: Optional[ApplicantRepository] = None,
        source_repo: Optional[IncomeSourceRepository] = None,
        event_repo: Optional[IncomeEventRepository] = None,
        sim_repo: Optional[IncomeSimulationRepository] = None,
        aff_repo: Optional[AffordabilityAssessmentRepository] = None,
        income_svc: Optional[IncomeAggregationService] = None,
        sim_svc: Optional[IncomeSimulationService] = None,
        aff_svc: Optional[AffordabilityService] = None,
        audit_service: Optional[AuditService] = None,
    ) -> None:
        self.db = db
        self.applicant_repo = applicant_repo or ApplicantRepository(db=db)
        self.source_repo = source_repo or IncomeSourceRepository(db=db)
        self.event_repo = event_repo or IncomeEventRepository(db=db)
        self.sim_repo = sim_repo or IncomeSimulationRepository(db=db)
        self.aff_repo = aff_repo or AffordabilityAssessmentRepository(db=db)
        self.income_svc = income_svc or IncomeAggregationService(db=db)
        self.sim_svc = sim_svc or IncomeSimulationService(db=db)
        self.aff_svc = aff_svc or AffordabilityService(db=db)
        self.audit_service = audit_service or AuditService(db=db)

    def _is_synthetic_profile(self, profile: ApplicantProfile) -> bool:
        user = self.db.query(User).filter(User.id == profile.user_id).first()
        if user and user.email.endswith("@synthetic.credora.test"):
            return True
        sources = self.source_repo.get_by_applicant(profile.id, limit=5, db=self.db)
        return any(s.provenance == EvidenceProvenance.SYNTHETIC_TEST_DATA for s in sources)

    def get_comparison(
        self,
        applicant_profile_id: UUID,
        simulation_run_id: Optional[UUID] = None,
        assessment_id: Optional[UUID] = None,
        business_timezone: str = DEFAULT_BUSINESS_TIMEZONE,
    ) -> Dict[str, Any]:
        """Compose comparison dashboard payload from existing persisted P2/P3/P4 records."""
        profile = self.applicant_repo.get_by_id(applicant_profile_id, db=self.db)
        if not profile:
            raise EntityNotFoundError(f"ApplicantProfile '{applicant_profile_id}' not found.")

        sources = self.source_repo.get_by_applicant(profile.id, limit=100, db=self.db)
        income_summary: Optional[Dict[str, Any]] = None
        if sources:
            we = datetime.now(timezone.utc)
            ws = we - timedelta(days=90)
            income_summary = self.income_svc.get_consolidated_summary(
                applicant_profile_id=profile.id,
                window_start=ws,
                window_end=we,
                business_timezone=business_timezone,
            )

        aff_entity = (
            self.aff_repo.get_by_id(assessment_id, db=self.db)
            if assessment_id
            else (self.aff_repo.get_by_applicant(profile.id, limit=1, db=self.db) or [None])[0]
        )
        if aff_entity and aff_entity.applicant_profile_id != profile.id:
            raise EntityNotFoundError(f"AffordabilityAssessment '{assessment_id}' not found for applicant.")

        resolved_sim_id = simulation_run_id or (aff_entity.simulation_run_id if aff_entity else None)
        sim_run = (
            self.sim_repo.get_by_id(resolved_sim_id, db=self.db)
            if resolved_sim_id
            else (self.sim_repo.get_by_applicant(profile.id, limit=1, db=self.db) or [None])[0]
        )
        if sim_run and sim_run.applicant_profile_id != profile.id:
            sim_run = None

        payload = build_comparison_report_payload(
            applicant_profile_id=str(profile.id),
            applicant_segment=profile.applicant_segment.value,
            is_synthetic=self._is_synthetic_profile(profile),
            income_summary=income_summary,
            simulation_run=_serialize_sim_run(sim_run),
            affordability_assessment=_serialize_affordability(aff_entity),
            business_timezone=business_timezone,
        )
        self.audit_service.record_event(
            action=AuditAction.FLEXICREDIT_COMPARISON_ACCESSED,
            entity_type="ApplicantProfile",
            entity_id=profile.id,
            outcome=AuditOutcome.SUCCESS,
            commit=True,
        )
        return payload

    def get_report(
        self,
        assessment_id: UUID,
        business_timezone: str = DEFAULT_BUSINESS_TIMEZONE,
    ) -> Dict[str, Any]:
        """Return explainable report strictly for an existing persisted AffordabilityAssessment (never mutates)."""
        aff_entity = self.aff_repo.get_by_id(assessment_id, db=self.db)
        if not aff_entity:
            raise EntityNotFoundError(f"AffordabilityAssessment '{assessment_id}' not found.")

        payload = self.get_comparison(
            applicant_profile_id=aff_entity.applicant_profile_id,
            simulation_run_id=aff_entity.simulation_run_id,
            assessment_id=aff_entity.id,
            business_timezone=business_timezone,
        )
        self.audit_service.record_event(
            action=AuditAction.FLEXICREDIT_REPORT_ACCESSED,
            entity_type="AffordabilityAssessment",
            entity_id=aff_entity.id,
            outcome=AuditOutcome.SUCCESS,
            commit=True,
        )
        return payload

    def download_report_pdf(self, assessment_id: UUID) -> bytes:
        """Render deterministic PDF bytes from the exact persisted AffordabilityAssessment."""
        report = self.get_report(assessment_id)
        pdf_bytes = render_report_pdf(report)
        self.audit_service.record_event(
            action=AuditAction.FLEXICREDIT_REPORT_DOWNLOADED,
            entity_type="AffordabilityAssessment",
            entity_id=assessment_id,
            outcome=AuditOutcome.SUCCESS,
            commit=True,
        )
        return pdf_bytes

    def list_demo_profiles(self) -> List[Dict[str, Any]]:
        """List synthetic Gig Worker demo profiles for Reviewer demonstration."""
        users = (
            self.db.query(User)
            .filter(User.email.like("%@synthetic.credora.test"))
            .order_by(User.created_at.desc())
            .limit(20)
            .all()
        )
        items: List[Dict[str, Any]] = []
        for u in users:
            prof = self.applicant_repo.get_by_user_id(u.id, db=self.db)
            if not prof:
                continue
            sources = self.source_repo.get_by_applicant(prof.id, limit=20, db=self.db)
            sims = self.sim_repo.get_by_applicant(prof.id, limit=1, db=self.db)
            affs = self.aff_repo.get_by_applicant(prof.id, limit=1, db=self.db)
            items.append({
                "applicant_profile_id": prof.id,
                "email": u.email,
                "applicant_segment": prof.applicant_segment.value,
                "gig_work_type": prof.gig_work_type,
                "source_count": len(sources),
                "latest_simulation_id": sims[0].id if sims else None,
                "latest_affordability_id": affs[0].id if affs else None,
                "is_synthetic_demo": True,
            })
        return items

    def provision_synthetic_demo_profiles(self) -> List[Dict[str, Any]]:
        """Idempotently provision synthetic multi-source Gig Worker profiles into @synthetic.credora.test."""
        from src.data.synthetic.income_profiles import generate_synthetic_income_profiles

        profiles_data = generate_synthetic_income_profiles(seed=42)
        target_archetypes = [
            p for p in profiles_data if p["archetype"] in ("dual_delivery_worker", "ride_and_delivery_worker")
        ]
        for arch in target_archetypes:
            email = f"{arch['archetype']}@synthetic.credora.test"
            existing_user = self.db.query(User).filter(User.email == email).first()
            if existing_user:
                continue
            user = User(
                email=email,
                password_hash="synthetic-demo-disabled-login",
                role=UserRole.APPLICANT,
                is_active=True,
            )
            self.db.add(user)
            self.db.flush()
            profile = ApplicantProfile(
                user_id=user.id,
                applicant_segment=ApplicantSegment.GIG_WORKER,
                gig_work_type="DELIVERY",
                business_or_loan_purpose=f"Synthetic Demo ({arch['label']})",
            )
            self.db.add(profile)
            self.db.flush()
            self.db.add(
                Consent(
                    applicant_profile_id=profile.id,
                    data_source=ConsentDataSource.PLATFORM,
                    purpose="flexicredit_synthetic_demo",
                    granted=True,
                )
            )
            self.db.commit()

            for src_def in arch["sources"]:
                src = self.income_svc.create_source(
                    profile.id,
                    IncomeSourceCreate(
                        display_name=src_def["display_name"],
                        source_identifier=src_def["source_identifier"],
                        category=IncomeSourceCategory(src_def["category"]),
                        currency=src_def["currency"],
                        expected_cadence_days=src_def["expected_cadence_days"],
                        provenance=EvidenceProvenance.SYNTHETIC_TEST_DATA,
                    ),
                    enforce_consent=False,
                )
                for ev in src_def["events"]:
                    self.income_svc.ingest_event(src.id, IncomeEventCreate(**ev), enforce_consent=False)

        self.audit_service.record_event(
            action=AuditAction.FLEXICREDIT_DEMO_PROVISIONED,
            entity_type="ApplicantProfile",
            outcome=AuditOutcome.SUCCESS,
            commit=True,
        )
        return self.list_demo_profiles()

    def run_reviewer_demo_analysis(
        self,
        applicant_profile_id: UUID,
        *,
        proposed_emi: Decimal,
        essential_monthly_expenses: Optional[Decimal],
        discretionary_monthly_expenses: Optional[Decimal],
        existing_monthly_obligations: Optional[Decimal],
        liquid_reserves: Optional[Decimal],
        liquidity_as_of_date: Optional[date],
        horizon: str,
        granularity: str,
        seed: int,
    ) -> Dict[str, Any]:
        """Execute P3 simulation + P4 affordability for a selected synthetic profile and return P5 comparison."""
        we = datetime(2026, 12, 31, 0, 0, 0, tzinfo=timezone.utc)
        ws = we - timedelta(days=90)
        sim_run = self.sim_svc.create_simulation(
            applicant_profile_id=applicant_profile_id,
            request=SimulationRequest(
                observation_window_start=ws,
                observation_window_end=we,
                horizon=SimulationHorizon(horizon),
                granularity=ProjectionGranularity(granularity),
                seed=seed,
            ),
            enforce_consent=False,
        )
        aff_entity = self.aff_svc.create_assessment(
            applicant_profile_id=applicant_profile_id,
            request=AffordabilityAssessmentRequest(
                simulation_run_id=sim_run.id,
                proposed_emi=proposed_emi,
                essential_monthly_expenses=essential_monthly_expenses,
                discretionary_monthly_expenses=discretionary_monthly_expenses,
                existing_monthly_obligations=existing_monthly_obligations,
                liquid_reserves=liquid_reserves,
                liquidity_as_of_date=liquidity_as_of_date or date.today(),
            ),
            enforce_consent=False,
        )
        comparison = self.get_comparison(
            applicant_profile_id=applicant_profile_id,
            simulation_run_id=sim_run.id,
            assessment_id=aff_entity.id,
        )
        return {
            "was_newly_generated": True,
            "simulation_run_id": sim_run.id,
            "affordability_assessment_id": aff_entity.id,
            "comparison": comparison,
        }
