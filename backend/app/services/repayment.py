"""Service layer for FlexiCredit Adaptive Repayment Optimization (Priority 6)."""
from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.audit_events import AuditAction, AuditOutcome
from app.flexicredit.repayment.engine import run_repayment_optimization
from app.flexicredit.repayment.feasibility import UpstreamFinancialContext
from app.models.affordability import AffordabilityAssessment
from app.models.consent import ConsentDataSource
from app.models.repayment import RepaymentOptimizationRun, RepaymentPlanCandidate
from app.models.simulation import IncomeSimulationRun
from app.repositories.affordability import AffordabilityAssessmentRepository
from app.repositories.applicant import ApplicantRepository
from app.repositories.repayment import RepaymentOptimizationRepository
from app.repositories.simulation import IncomeSimulationRepository
from app.schemas.repayment import RepaymentOptimizationRequest
from app.services.audit import AuditService
from app.services.consent import ConsentService
from app.services.exceptions import ConsentRequiredError, EntityNotFoundError, ValidationError


def _opt_dec(val: Any) -> Optional[Decimal]:
    if val is None:
        return None
    return Decimal(str(val))


class RepaymentOptimizationService:
    """Orchestrates upstream P3/P4 validation, deterministic repayment optimization, and persistence."""

    def __init__(
        self,
        db: Session,
        applicant_repo: Optional[ApplicantRepository] = None,
        aff_repo: Optional[AffordabilityAssessmentRepository] = None,
        sim_repo: Optional[IncomeSimulationRepository] = None,
        rep_repo: Optional[RepaymentOptimizationRepository] = None,
        consent_service: Optional[ConsentService] = None,
        audit_service: Optional[AuditService] = None,
    ) -> None:
        self.db = db
        self.applicant_repo = applicant_repo or ApplicantRepository(db=db)
        self.aff_repo = aff_repo or AffordabilityAssessmentRepository(db=db)
        self.sim_repo = sim_repo or IncomeSimulationRepository(db=db)
        self.rep_repo = rep_repo or RepaymentOptimizationRepository(db=db)
        self.consent_service = consent_service or ConsentService(db=db)
        self.audit_service = audit_service or AuditService(db=db)

    def _resolve_affordability_and_simulation(
        self,
        *,
        applicant_profile_id: UUID,
        affordability_assessment_id: Optional[UUID],
        simulation_run_id: Optional[UUID],
    ) -> tuple[AffordabilityAssessment, Optional[IncomeSimulationRun]]:
        if affordability_assessment_id is not None:
            aff = self.aff_repo.get_by_id(affordability_assessment_id, db=self.db)
            if not aff or aff.applicant_profile_id != applicant_profile_id:
                raise EntityNotFoundError("Affordability assessment not found for applicant.")
        else:
            affs = self.aff_repo.get_by_applicant(applicant_profile_id, limit=1, db=self.db)
            if not affs:
                raise ValidationError(
                    "No persisted Priority 4 affordability assessment found. Run affordability assessment first."
                )
            aff = affs[0]

        sim: Optional[IncomeSimulationRun] = None
        target_sim_id = simulation_run_id or aff.simulation_run_id
        if target_sim_id is not None:
            sim = self.sim_repo.get_by_id(target_sim_id, db=self.db)
            if not sim or sim.applicant_profile_id != applicant_profile_id:
                raise EntityNotFoundError("Income simulation run not found for applicant.")
        else:
            sims = self.sim_repo.get_by_applicant(applicant_profile_id, limit=1, db=self.db)
            if sims:
                sim = sims[0]

        return aff, sim

    def _extract_upstream_context(
        self,
        aff: AffordabilityAssessment,
        sim: Optional[IncomeSimulationRun],
    ) -> UpstreamFinancialContext:
        sb = aff.scenario_breakdown or {}
        scenarios = sb.get("scenarios") or {}
        exp_sc = scenarios.get("EXPECTED") or {}
        str_sc = scenarios.get("STRESS") or {}
        opt_sc = scenarios.get("OPTIMISTIC") or {}

        exp_income = _opt_dec(exp_sc.get("monthly_income"))
        str_income = _opt_dec(str_sc.get("monthly_income"))
        opt_income = _opt_dec(opt_sc.get("monthly_income"))

        # Fallback to Priority 3 simulation run monthly averages if breakdown lacks them
        if sim is not None and sim.result_payload:
            sim_scenarios = sim.result_payload.get("scenarios") or {}
            if exp_income is None and "EXPECTED" in sim_scenarios:
                exp_income = _opt_dec(sim_scenarios["EXPECTED"].get("monthly_average"))
            if str_income is None and "STRESS" in sim_scenarios:
                str_income = _opt_dec(sim_scenarios["STRESS"].get("monthly_average"))
            if opt_income is None and "OPTIMISTIC" in sim_scenarios:
                opt_income = _opt_dec(sim_scenarios["OPTIMISTIC"].get("monthly_average"))

        essential = _opt_dec(exp_sc.get("essential_monthly_expenses") or str_sc.get("essential_monthly_expenses"))
        obligations = _opt_dec(exp_sc.get("existing_monthly_obligations") or str_sc.get("existing_monthly_obligations"))
        replenish = _opt_dec(exp_sc.get("reserve_replenishment_deduction") or str_sc.get("reserve_replenishment_deduction"))

        segment_val = aff.applicant_segment.value if hasattr(aff.applicant_segment, "value") else str(aff.applicant_segment)
        cls_val = aff.classification.value if hasattr(aff.classification, "value") else str(aff.classification)

        return UpstreamFinancialContext(
            applicant_segment=segment_val,
            currency=aff.currency,
            p4_classification=cls_val,
            p4_evidence_sufficient=bool(aff.evidence_sufficient),
            p4_max_sustainable_emi_expected=aff.max_sustainable_emi_expected,
            p4_max_sustainable_emi_stress=aff.max_sustainable_emi_stress,
            p4_required_minimum_liquidity_reserve=aff.required_minimum_liquidity_reserve,
            p4_eligible_liquid_reserves=aff.eligible_liquid_reserves,
            essential_monthly_expenses=essential,
            existing_monthly_obligations=obligations,
            reserve_replenishment_deduction=replenish,
            expected_monthly_income=exp_income,
            stress_monthly_income=str_income,
            optimistic_monthly_income=opt_income,
            income_timing_available=sim is not None,
            all_critical_verified=True,
        )

    def create_optimization(
        self,
        *,
        applicant_profile_id: UUID,
        request: RepaymentOptimizationRequest,
        actor_user_id: Optional[UUID] = None,
        skip_consent_check: bool = False,
    ) -> RepaymentOptimizationRun:
        profile = self.applicant_repo.get_by_id(applicant_profile_id, db=self.db)
        if not profile:
            raise EntityNotFoundError(f"Applicant profile {applicant_profile_id} not found.")

        if not skip_consent_check:
            active = self.consent_service.get_active_consents(
                applicant_profile_id=applicant_profile_id,
            )
            if not active:
                raise ConsentRequiredError(
                    "Active DPDP consent is required before executing repayment optimization."
                )

        aff, sim = self._resolve_affordability_and_simulation(
            applicant_profile_id=applicant_profile_id,
            affordability_assessment_id=request.affordability_assessment_id,
            simulation_run_id=request.simulation_run_id,
        )

        if request.currency != aff.currency:
            raise ValidationError(
                f"Requested currency ({request.currency}) does not match upstream affordability currency ({aff.currency})."
            )

        ctx = self._extract_upstream_context(aff, sim)

        try:
            opt_result = run_repayment_optimization(
                ctx=ctx,
                principals=request.principals,
                annual_interest_rates_pct=request.annual_interest_rates_pct,
                flat_fee=request.flat_fee,
                percentage_fee_pct=request.percentage_fee_pct,
                fee_treatments=request.fee_treatments,
                tenures_months=request.tenures_months,
                frequencies=request.frequencies,
                start_dates=request.start_dates,
                preferred_tenure_months=request.preferred_tenure_months,
                preferred_frequency=request.preferred_frequency,
                preferred_start_date=request.preferred_start_date,
                max_acceptable_total_repayment=request.max_acceptable_total_repayment,
                max_acceptable_total_interest=request.max_acceptable_total_interest,
                preferred_max_installment=request.preferred_max_installment,
                policy_overrides=request.policy_overrides,
            )
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        search_space_snapshot: Dict[str, Any] = {
            "principals": [str(p) for p in request.principals],
            "annual_interest_rates_pct": [str(r) for r in request.annual_interest_rates_pct],
            "flat_fee": str(request.flat_fee),
            "percentage_fee_pct": str(request.percentage_fee_pct),
            "fee_treatments": [f.value for f in request.fee_treatments],
            "tenures_months": list(request.tenures_months),
            "frequencies": [f.value for f in request.frequencies],
            "start_dates": [d.isoformat() for d in request.start_dates],
            "preferred_tenure_months": request.preferred_tenure_months,
            "preferred_frequency": request.preferred_frequency.value if request.preferred_frequency else None,
            "preferred_start_date": request.preferred_start_date.isoformat() if request.preferred_start_date else None,
        }

        run_entity = RepaymentOptimizationRun(
            applicant_profile_id=applicant_profile_id,
            application_id=aff.application_id,
            affordability_assessment_id=aff.id,
            simulation_run_id=sim.id if sim else None,
            applicant_segment=profile.applicant_segment,
            outcome_status=opt_result.outcome_status,
            policy_version=opt_result.policy_version,
            ranking_policy_version=opt_result.ranking_policy_version,
            currency=opt_result.currency,
            total_candidates=opt_result.total_candidates,
            feasible_count=opt_result.feasible_count,
            infeasible_count=opt_result.infeasible_count,
            insufficient_evidence_count=opt_result.insufficient_evidence_count,
            search_space_snapshot=search_space_snapshot,
            policy_snapshot=opt_result.policy_snapshot,
            summary=opt_result.summary,
        )
        self.db.add(run_entity)
        self.db.flush()

        for plan in opt_result.plans:
            cand = RepaymentPlanCandidate(
                optimization_run_id=run_entity.id,
                candidate_id=plan.spec.candidate_id,
                feasibility_status=plan.feasibility_status,
                rank_position=plan.rank_position,
                ranking_score=plan.ranking_score,
                is_user_preferred=plan.spec.is_user_preferred,
                principal=plan.spec.principal,
                annual_interest_rate_pct=plan.spec.annual_interest_rate_pct,
                effective_annual_rate_pct=plan.amortization.effective_annual_rate_pct,
                flat_fee=plan.spec.flat_fee,
                percentage_fee_pct=plan.spec.percentage_fee_pct,
                fee_treatment=plan.spec.fee_treatment,
                total_fees=plan.amortization.total_fees,
                tenure_months=plan.spec.tenure_months,
                tenure_periods=plan.amortization.tenure_periods,
                repayment_frequency=plan.spec.repayment_frequency,
                start_date=plan.spec.start_date,
                periodic_installment=plan.amortization.periodic_installment,
                monthly_equivalent_installment=plan.amortization.monthly_equivalent_installment,
                total_interest=plan.amortization.total_interest,
                total_repayment=plan.amortization.total_repayment,
                expected_installment_to_income=plan.expected_installment_to_income,
                stress_installment_to_income=plan.stress_installment_to_income,
                expected_total_dti=plan.expected_total_dti,
                stress_total_dti=plan.stress_total_dti,
                expected_headroom=plan.expected_headroom,
                stress_headroom=plan.stress_headroom,
                liquidity_reserve_headroom=plan.liquidity_reserve_headroom,
                constraints_snapshot=[c.to_dict() for c in plan.constraints],
                ranking_breakdown=plan.ranking_breakdown,
                schedule_entries=[e.to_dict() for e in plan.amortization.schedule],
                explanation=plan.explanation,
            )
            self.db.add(cand)

        self.db.flush()
        self.db.refresh(run_entity)

        self.audit_service.record_event(
            action=AuditAction.REPAYMENT_OPTIMIZATION_CREATED,
            entity_type="RepaymentOptimizationRun",
            entity_id=str(run_entity.id),
            user_id=actor_user_id or profile.user_id,
            application_id=aff.application_id,
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "applicant_profile_id": str(applicant_profile_id),
                "outcome_status": opt_result.outcome_status.value,
                "feasible_count": opt_result.feasible_count,
                "total_candidates": opt_result.total_candidates,
            },
            commit=True,
        )
        return self.rep_repo.get_with_plans(run_entity.id, db=self.db) or run_entity

    def list_optimizations(
        self,
        applicant_profile_id: UUID,
        *,
        limit: int = 20,
        offset: int = 0,
    ) -> List[RepaymentOptimizationRun]:
        return self.rep_repo.get_by_applicant(
            applicant_profile_id, limit=limit, offset=offset, db=self.db
        )

    def get_optimization(
        self,
        optimization_id: UUID,
        *,
        actor_user_id: Optional[UUID] = None,
    ) -> RepaymentOptimizationRun:
        run = self.rep_repo.get_with_plans(optimization_id, db=self.db)
        if not run:
            raise EntityNotFoundError(f"Repayment optimization run {optimization_id} not found.")
        self.audit_service.record_event(
            action=AuditAction.REPAYMENT_OPTIMIZATION_ACCESSED,
            entity_type="RepaymentOptimizationRun",
            entity_id=str(run.id),
            user_id=actor_user_id,
            application_id=run.application_id,
            outcome=AuditOutcome.SUCCESS,
            commit=True,
        )
        return run

    def get_plan_detail(
        self,
        optimization_id: UUID,
        plan_id: UUID,
        *,
        actor_user_id: Optional[UUID] = None,
    ) -> RepaymentPlanCandidate:
        plan = self.rep_repo.get_plan_for_run(optimization_id, plan_id, db=self.db)
        if not plan:
            raise EntityNotFoundError("Repayment plan candidate not found.")
        self.audit_service.record_event(
            action=AuditAction.REPAYMENT_PLAN_ACCESSED,
            entity_type="RepaymentPlanCandidate",
            entity_id=str(plan.id),
            user_id=actor_user_id,
            outcome=AuditOutcome.SUCCESS,
            commit=True,
        )
        return plan
