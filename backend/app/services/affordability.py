"""Service layer for FlexiCredit Dedicated Affordability Engine (Priority 4)."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import logging
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.assessment.student_engine import (
    classify_liquidity_freshness,
    is_evidence_eligible,
    is_funding_record_currently_active,
    normalize_to_monthly,
)
from app.core.audit_events import AuditAction, AuditOutcome
from app.flexicredit.affordability.engine import (
    AffordabilityClassification,
    evaluate_affordability,
)
from app.flexicredit.affordability.policy import get_default_affordability_assumptions
from app.flexicredit.simulation import run_income_simulation
from app.models.affordability import AffordabilityAssessment
from app.models.applicant import ApplicantProfile, ApplicantSegment
from app.models.student import (
    ExpenseCategory,
    FundingFrequency,
    FundingSourceType,
    StudentExpenseRecord,
    StudentFundingRecord,
    StudentLiquidityRecord,
    StudentProfile,
    VerificationStatus,
)
from app.repositories.affordability import AffordabilityAssessmentRepository
from app.repositories.applicant import ApplicantRepository
from app.repositories.application import ApplicationRepository
from app.repositories.income import IncomeEventRepository, IncomeSourceRepository
from app.repositories.simulation import IncomeSimulationRepository
from app.schemas.affordability import AffordabilityAssessmentRequest
from app.services.audit import AuditService
from app.services.exceptions import (
    ConsentRequiredError,
    EntityNotFoundError,
    ValidationError,
)

logger = logging.getLogger(__name__)
_ZERO = Decimal("0.00")
_Q2 = Decimal("0.01")


class AffordabilityService:
    """Orchestrates deterministic affordability evaluation, persistence, consent, and audit logging."""

    def __init__(
        self,
        db: Session,
        aff_repo: Optional[AffordabilityAssessmentRepository] = None,
        applicant_repo: Optional[ApplicantRepository] = None,
        app_repo: Optional[ApplicationRepository] = None,
        sim_repo: Optional[IncomeSimulationRepository] = None,
        source_repo: Optional[IncomeSourceRepository] = None,
        event_repo: Optional[IncomeEventRepository] = None,
        consent_service: Optional[Any] = None,
        audit_service: Optional[AuditService] = None,
    ) -> None:
        self.db = db
        self.aff_repo = aff_repo or AffordabilityAssessmentRepository(db=db)
        self.applicant_repo = applicant_repo or ApplicantRepository(db=db)
        self.app_repo = app_repo or ApplicationRepository(db=db)
        self.sim_repo = sim_repo or IncomeSimulationRepository(db=db)
        self.source_repo = source_repo or IncomeSourceRepository(db=db)
        self.event_repo = event_repo or IncomeEventRepository(db=db)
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
                "Active DPDP consent is required before executing or accessing affordability assessments."
            )

    def _gather_student_inputs(
        self,
        profile: ApplicantProfile,
        max_liquidity_age_days: int,
    ) -> Dict[str, Any]:
        """Extract Student funding, expense, and liquidity inputs without modifying student_engine v1.2.0."""
        ref_date = datetime.now(timezone.utc).date()
        sp = (
            self.db.query(StudentProfile)
            .filter(StudentProfile.applicant_profile_id == profile.id)
            .first()
        )
        if sp is None:
            return {
                "scenario_monthly_incomes": {"OPTIMISTIC": None, "EXPECTED": None, "STRESS": None},
                "essential_monthly_expenses": None,
                "discretionary_monthly_expenses": _ZERO,
                "existing_monthly_obligations": None,
                "eligible_liquid_reserves": None,
                "income_evidence_sufficient": False,
                "expense_evidence_sufficient": False,
                "liquidity_evidence_fresh": False,
                "all_critical_verified": False,
                "evidence_notes": ["Student academic profile not created."],
                "simulation_run_id": None,
            }

        funding = (
            self.db.query(StudentFundingRecord)
            .filter(StudentFundingRecord.student_profile_id == sp.id)
            .all()
        )
        expenses = (
            self.db.query(StudentExpenseRecord)
            .filter(StudentExpenseRecord.student_profile_id == sp.id)
            .all()
        )
        liquidity = (
            self.db.query(StudentLiquidityRecord)
            .filter(StudentLiquidityRecord.student_profile_id == sp.id)
            .all()
        )

        active_funding = [
            f
            for f in funding
            if is_funding_record_currently_active(f, as_of=ref_date) and f.frequency != FundingFrequency.ONE_TIME
        ]
        earned_monthly = _ZERO
        support_monthly = _ZERO
        for f in active_funding:
            m = normalize_to_monthly(f.amount, f.frequency)
            if f.source_type in (FundingSourceType.INTERNSHIP_STIPEND, FundingSourceType.PART_TIME_INCOME):
                earned_monthly += m
            else:
                support_monthly += m

        expected_monthly = (earned_monthly + support_monthly).quantize(_Q2, rounding=ROUND_HALF_UP)
        optimistic_monthly = (earned_monthly * Decimal("1.05") + support_monthly).quantize(_Q2, rounding=ROUND_HALF_UP)
        stress_monthly = (earned_monthly * Decimal("0.85") + support_monthly * Decimal("0.90")).quantize(
            _Q2, rounding=ROUND_HALF_UP
        )

        eligible_expenses = [
            e
            for e in expenses
            if is_evidence_eligible(e.verification_status) and e.frequency != FundingFrequency.ONE_TIME
        ]
        essential_exp = _ZERO
        obligations = _ZERO
        for e in eligible_expenses:
            m = normalize_to_monthly(e.amount, e.frequency)
            if e.is_debt_obligation or e.category in (ExpenseCategory.LOAN_REPAYMENT, ExpenseCategory.OTHER_OBLIGATION):
                obligations += m
            else:
                essential_exp += m

        fresh_liq = [
            l
            for l in liquidity
            if is_evidence_eligible(l.verification_status)
            and classify_liquidity_freshness(l.as_of_date, ref_date, max_age_days=max_liquidity_age_days) == "FRESH"
        ]
        total_liq = sum((Decimal(str(l.balance)) for l in fresh_liq), _ZERO).quantize(_Q2, rounding=ROUND_HALF_UP)

        all_verified = bool(
            any(f.verification_status == VerificationStatus.VERIFIED for f in active_funding)
            and any(e.verification_status == VerificationStatus.VERIFIED for e in eligible_expenses)
            and any(l.verification_status == VerificationStatus.VERIFIED for l in fresh_liq)
        )

        return {
            "scenario_monthly_incomes": {
                "OPTIMISTIC": optimistic_monthly if active_funding else None,
                "EXPECTED": expected_monthly if active_funding else None,
                "STRESS": stress_monthly if active_funding else None,
            },
            "essential_monthly_expenses": essential_exp if eligible_expenses else None,
            "discretionary_monthly_expenses": _ZERO,
            "existing_monthly_obligations": obligations if eligible_expenses else None,
            "eligible_liquid_reserves": total_liq if fresh_liq else None,
            "income_evidence_sufficient": len(active_funding) > 0 and expected_monthly > _ZERO,
            "expense_evidence_sufficient": len(eligible_expenses) > 0,
            "liquidity_evidence_fresh": len(fresh_liq) > 0,
            "all_critical_verified": all_verified,
            "evidence_notes": [],
            "simulation_run_id": None,
        }

    def _gather_gig_worker_inputs(
        self,
        profile: ApplicantProfile,
        request: AffordabilityAssessmentRequest,
        max_liquidity_age_days: int,
    ) -> Dict[str, Any]:
        """Consume Priority 3 simulation (or run read-only) + explicit expense/obligation/liquidity inputs."""
        sim_run_id: Optional[UUID] = request.simulation_run_id
        sim_payload: Optional[Dict[str, Any]] = None

        if sim_run_id is not None:
            run = self.sim_repo.get_by_id(sim_run_id, db=self.db)
            if not run or run.applicant_profile_id != profile.id:
                raise ValidationError("simulation_run_id not found or does not belong to this applicant.")
            sim_payload = run.result_payload
        else:
            runs = self.sim_repo.get_by_applicant(profile.id, limit=1, offset=0, db=self.db)
            if runs and runs[0].result_payload:
                sim_run_id = runs[0].id
                sim_payload = runs[0].result_payload
            else:
                we = datetime.now(timezone.utc)
                ws = we - timedelta(days=90)
                sources = self.source_repo.get_by_applicant(profile.id, limit=200, offset=0, db=self.db)
                events = self.event_repo.get_by_applicant_window(profile.id, ws, we, limit=2000, db=self.db)
                sim_payload = run_income_simulation(
                    sources=sources,
                    events=events,
                    observation_start=ws,
                    observation_end=we,
                )

        sufficiency = (sim_payload or {}).get("data_sufficiency", "INSUFFICIENT_DATA")
        scenarios = (sim_payload or {}).get("scenarios", {})
        income_sufficient = sufficiency != "INSUFFICIENT_DATA" and bool(scenarios)

        scenario_incomes: Dict[str, Optional[Decimal]] = {}
        for k in ("OPTIMISTIC", "EXPECTED", "STRESS"):
            val = scenarios.get(k, {}).get("average_monthly_projected_earned")
            scenario_incomes[k] = Decimal(str(val)) if val is not None else None

        ref_date = datetime.now(timezone.utc).date()
        liq_fresh = True
        if request.liquid_reserves is not None and request.liquidity_as_of_date is not None:
            liq_fresh = classify_liquidity_freshness(
                request.liquidity_as_of_date, ref_date, max_age_days=max_liquidity_age_days
            ) == "FRESH"
        elif request.liquid_reserves is None:
            liq_fresh = False

        return {
            "scenario_monthly_incomes": scenario_incomes,
            "essential_monthly_expenses": request.essential_monthly_expenses,
            "discretionary_monthly_expenses": request.discretionary_monthly_expenses or _ZERO,
            "existing_monthly_obligations": request.existing_monthly_obligations,
            "eligible_liquid_reserves": request.liquid_reserves,
            "income_evidence_sufficient": income_sufficient,
            "expense_evidence_sufficient": request.essential_monthly_expenses is not None,
            "liquidity_evidence_fresh": liq_fresh,
            "all_critical_verified": True,
            "evidence_notes": [] if income_sufficient else [f"Income simulation sufficiency is {sufficiency}."],
            "simulation_run_id": sim_run_id,
        }

    def create_assessment(
        self,
        applicant_profile_id: UUID,
        request: AffordabilityAssessmentRequest,
        enforce_consent: bool = True,
    ) -> AffordabilityAssessment:
        """Evaluate and persist an immutable AffordabilityAssessment."""
        profile = self.applicant_repo.get_by_id(applicant_profile_id, db=self.db)
        if not profile:
            raise EntityNotFoundError(f"ApplicantProfile '{applicant_profile_id}' not found.")

        if request.application_id is not None:
            app = self.app_repo.get_by_id(request.application_id, db=self.db)
            if not app or app.applicant_profile_id != applicant_profile_id:
                raise ValidationError("application_id does not belong to this applicant profile.")

        if enforce_consent:
            self._require_consent(applicant_profile_id, request.application_id)

        overrides_dict = (
            request.assumptions_overrides.model_dump(mode="json", exclude_none=True)
            if request.assumptions_overrides
            else None
        )
        try:
            assumptions = get_default_affordability_assumptions(overrides_dict)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        if profile.applicant_segment == ApplicantSegment.STUDENT:
            gathered = self._gather_student_inputs(profile, assumptions.max_liquidity_age_days)
        else:
            gathered = self._gather_gig_worker_inputs(profile, request, assumptions.max_liquidity_age_days)

        try:
            result = evaluate_affordability(
                applicant_segment=profile.applicant_segment.value,
                currency=request.currency,
                proposed_emi=request.proposed_emi,
                scenario_monthly_incomes=gathered["scenario_monthly_incomes"],
                essential_monthly_expenses=gathered["essential_monthly_expenses"],
                discretionary_monthly_expenses=gathered["discretionary_monthly_expenses"],
                existing_monthly_obligations=gathered["existing_monthly_obligations"],
                eligible_liquid_reserves=gathered["eligible_liquid_reserves"],
                income_evidence_sufficient=gathered["income_evidence_sufficient"],
                expense_evidence_sufficient=gathered["expense_evidence_sufficient"],
                liquidity_evidence_fresh=gathered["liquidity_evidence_fresh"],
                all_critical_verified=gathered["all_critical_verified"],
                evidence_notes=gathered["evidence_notes"],
                assumptions_overrides=overrides_dict,
            )
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        entity = AffordabilityAssessment(
            applicant_profile_id=applicant_profile_id,
            application_id=request.application_id,
            simulation_run_id=gathered["simulation_run_id"],
            applicant_segment=profile.applicant_segment,
            classification=AffordabilityClassification(result["classification"]),
            evidence_sufficient=result["evidence_sufficient"],
            policy_version=result["policy_version"],
            currency=result["currency"],
            proposed_emi=Decimal(result["proposed_emi"]),
            max_sustainable_emi_expected=(
                Decimal(result["max_sustainable_emi_expected"])
                if result["max_sustainable_emi_expected"] is not None
                else None
            ),
            max_sustainable_emi_stress=(
                Decimal(result["max_sustainable_emi_stress"])
                if result["max_sustainable_emi_stress"] is not None
                else None
            ),
            required_minimum_liquidity_reserve=(
                Decimal(result["required_minimum_liquidity_reserve"])
                if result["required_minimum_liquidity_reserve"] is not None
                else None
            ),
            eligible_liquid_reserves=(
                Decimal(result["eligible_liquid_reserves"])
                if result["eligible_liquid_reserves"] is not None
                else None
            ),
            input_snapshot={
                "scenario_monthly_incomes": {
                    k: str(v) if v is not None else None
                    for k, v in gathered["scenario_monthly_incomes"].items()
                },
                "essential_monthly_expenses": (
                    str(gathered["essential_monthly_expenses"])
                    if gathered["essential_monthly_expenses"] is not None
                    else None
                ),
                "existing_monthly_obligations": (
                    str(gathered["existing_monthly_obligations"])
                    if gathered["existing_monthly_obligations"] is not None
                    else None
                ),
                "eligible_liquid_reserves": result["eligible_liquid_reserves"],
                "missing_or_insufficient_reasons": result["missing_or_insufficient_reasons"],
            },
            assumptions_snapshot=result["assumptions"],
            scenario_breakdown=result["scenario_results"],
            explanation=result["explanation"],
            limitations=result["limitations"],
        )

        self.db.add(entity)
        self.db.flush()
        self.audit_service.record_event(
            action=AuditAction.AFFORDABILITY_ASSESSMENT_CREATED,
            entity_type="AffordabilityAssessment",
            entity_id=entity.id,
            application_id=entity.application_id,
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "classification": entity.classification.value,
                "segment": entity.applicant_segment.value,
                "policy_version": entity.policy_version,
            },
            commit=False,
        )
        self.db.commit()
        self.db.refresh(entity)
        return entity

    def list_assessments(
        self,
        applicant_profile_id: UUID,
        limit: int = 50,
        offset: int = 0,
    ) -> List[AffordabilityAssessment]:
        return self.aff_repo.get_by_applicant(
            applicant_profile_id=applicant_profile_id,
            limit=limit,
            offset=offset,
            db=self.db,
        )

    def get_assessment(self, assessment_id: UUID) -> AffordabilityAssessment:
        entity = self.aff_repo.get_by_id(assessment_id, db=self.db)
        if not entity:
            raise EntityNotFoundError(f"AffordabilityAssessment '{assessment_id}' not found.")
        return entity
