"""Service layer for Priority 8 Multilingual Explanations & Worker-Type Fairness Evaluation."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.audit_events import AuditAction, AuditOutcome
from app.flexicredit.explanations.contracts import ExplanationDomain
from app.flexicredit.explanations.formatting import format_date_str, format_money, format_percent
from app.flexicredit.explanations.renderer import render_localized_explanation
from app.flexicredit.fairness.categories import (
    COHORT_DEFINITION_VERSION,
    DatasetOrigin,
    FAIRNESS_EVALUATION_VERSION,
    METRIC_CONTRACT_VERSION,
    assign_worker_category,
)
from app.flexicredit.fairness.evaluation import evaluate_worker_fairness
from app.flexicredit.fairness.synthetic_benchmark import (
    FairnessCohortRecord,
    generate_synthetic_fairness_records,
)
from app.models.affordability import AffordabilityAssessment
from app.models.applicant import ApplicantProfile, ApplicantSegment
from app.models.application import Application
from app.models.assessment import CreditAssessment
from app.models.fairness import WorkerFairnessEvaluation
from app.models.income import IncomeSource, IncomeSourceStatus
from app.models.monitoring import FinancialWarning
from app.models.repayment import FeasibilityStatus, OptimizationOutcomeStatus, RepaymentOptimizationRun
from app.models.simulation import IncomeSimulationRun
from app.models.user import User, UserRole
from app.repositories.applicant import ApplicantRepository
from app.services.audit import AuditService
from app.services.exceptions import EntityNotFoundError
from app.services.income_aggregation import IncomeAggregationService


class MultilingualExplanationService:
    """Renders deterministic EN/HI explanations from persisted P1-P7 records without mutating them."""

    def __init__(
        self,
        db: Session,
        applicant_repo: Optional[ApplicantRepository] = None,
        audit_service: Optional[AuditService] = None,
    ) -> None:
        self.db = db
        self.applicant_repo = applicant_repo or ApplicantRepository(db=db)
        self.audit_service = audit_service or AuditService(db=db)

    def _enforce_profile_ownership(self, user: User, applicant_profile_id: UUID) -> None:
        if user.role in (UserRole.REVIEWER, UserRole.ADMIN):
            return
        own = self.applicant_repo.get_by_user_id(user.id, db=self.db)
        if not own or own.id != applicant_profile_id:
            raise PermissionError("Not authorized to access another applicant's explanation.")

    def get_localized_explanation(
        self,
        *,
        domain: ExplanationDomain,
        source_id: UUID,
        locale: str,
        current_user: User,
    ) -> Dict[str, Any]:
        if domain in (ExplanationDomain.STUDENT_ASSESSMENT, ExplanationDomain.GIG_WORKER_ASSESSMENT):
            assessment = self.db.query(CreditAssessment).filter(CreditAssessment.id == source_id).first()
            if not assessment:
                raise EntityNotFoundError("Credit assessment not found.")
            app_obj = self.db.query(Application).filter(Application.id == assessment.application_id).first()
            if not app_obj:
                raise EntityNotFoundError("Application not found for assessment.")
            self._enforce_profile_ownership(current_user, app_obj.applicant_profile_id)
            risk_lvl = assessment.risk_level.value if hasattr(assessment.risk_level, "value") else str(assessment.risk_level)
            score_disp = str(assessment.credit_score) if assessment.credit_score is not None else "N/A"
            conf_disp = format_percent((assessment.confidence or Decimal("0")) * Decimal("100"), locale) if assessment.confidence is not None else "N/A"
            prob_disp = format_percent((assessment.risk_probability or Decimal("0")) * Decimal("100"), locale) if assessment.risk_probability is not None else "N/A"
            params = {
                "classification": risk_lvl,
                "policy_version": "credora-student-deterministic v1.2.0" if domain == ExplanationDomain.STUDENT_ASSESSMENT else "volatility-aware-risk-model v1.0.0",
                "score_display": score_disp,
                "confidence_display": conf_disp,
                "prob_display": prob_disp,
                "source_summary": assessment.explanation_summary or f"Risk level {risk_lvl}",
            }
            exp = render_localized_explanation(
                domain=domain,
                requested_locale=locale,
                source_entity_type="CreditAssessment",
                source_entity_id=str(assessment.id),
                calculation_policy_version=params["policy_version"],
                classification_code=risk_lvl,
                parameters=params,
            )

        elif domain == ExplanationDomain.INCOME_AGGREGATION:
            self._enforce_profile_ownership(current_user, source_id)
            agg = IncomeAggregationService(db=self.db).get_income_summary(applicant_profile_id=source_id)
            currency = agg.get("currency", "INR")
            rec = agg.get("recurrence_classification", "UNCLASSIFIED")
            params = {
                "classification": rec,
                "source_count": agg.get("distinct_active_source_count", 0),
                "net_settled_fmt": format_money(agg.get("net_settled_income", "0.00"), currency, locale),
                "pending_fmt": format_money(agg.get("pending_payout_amount", "0.00"), currency, locale),
                "delayed_fmt": format_money(agg.get("delayed_payout_amount", "0.00"), currency, locale),
                "window_start": format_date_str(agg.get("observation_start")),
                "window_end": format_date_str(agg.get("observation_end")),
            }
            exp = render_localized_explanation(
                domain=domain,
                requested_locale=locale,
                source_entity_type="ApplicantIncomeSummary",
                source_entity_id=str(source_id),
                calculation_policy_version="credora-income-agg-v1.0.0",
                classification_code=rec,
                parameters=params,
            )

        elif domain == ExplanationDomain.SCENARIO_SIMULATION:
            sim = self.db.query(IncomeSimulationRun).filter(IncomeSimulationRun.id == source_id).first()
            if not sim:
                raise EntityNotFoundError("Income simulation run not found.")
            self._enforce_profile_ownership(current_user, sim.applicant_profile_id)
            sc = (sim.result_payload or {}).get("scenarios") or {}
            suff = sim.data_sufficiency.value if hasattr(sim.data_sufficiency, "value") else str(sim.data_sufficiency)
            params = {
                "classification": suff,
                "expected_fmt": format_money((sc.get("EXPECTED") or {}).get("monthly_average"), sim.currency, locale),
                "stress_fmt": format_money((sc.get("STRESS") or {}).get("monthly_average"), sim.currency, locale),
                "optimistic_fmt": format_money((sc.get("OPTIMISTIC") or {}).get("monthly_average"), sim.currency, locale),
                "baseline_fmt": format_money(sim.fixed_baseline_monthly, sim.currency, locale),
                "horizon": sim.horizon.value if hasattr(sim.horizon, "value") else str(sim.horizon),
                "granularity": sim.granularity.value if hasattr(sim.granularity, "value") else str(sim.granularity),
            }
            exp = render_localized_explanation(
                domain=domain,
                requested_locale=locale,
                source_entity_type="IncomeSimulationRun",
                source_entity_id=str(sim.id),
                calculation_policy_version=sim.assumption_version,
                classification_code=suff,
                parameters=params,
                extra_limitations=sim.limitations or [],
            )

        elif domain == ExplanationDomain.AFFORDABILITY:
            aff = self.db.query(AffordabilityAssessment).filter(AffordabilityAssessment.id == source_id).first()
            if not aff:
                raise EntityNotFoundError("Affordability assessment not found.")
            self._enforce_profile_ownership(current_user, aff.applicant_profile_id)
            cls_code = aff.classification.value if hasattr(aff.classification, "value") else str(aff.classification)
            params = {
                "classification": cls_code,
                "proposed_emi_fmt": format_money(aff.proposed_emi, aff.currency, locale),
                "max_expected_fmt": format_money(aff.max_sustainable_emi_expected, aff.currency, locale),
                "max_stress_fmt": format_money(aff.max_sustainable_emi_stress, aff.currency, locale),
                "liquid_reserves_fmt": format_money(aff.eligible_liquid_reserves, aff.currency, locale),
                "required_reserve_fmt": format_money(aff.required_minimum_liquidity_reserve, aff.currency, locale),
                "source_summary": aff.explanation,
            }
            exp = render_localized_explanation(
                domain=domain,
                requested_locale=locale,
                source_entity_type="AffordabilityAssessment",
                source_entity_id=str(aff.id),
                calculation_policy_version=aff.policy_version,
                classification_code=cls_code,
                parameters=params,
                extra_limitations=aff.limitations or [],
            )

        elif domain == ExplanationDomain.REPAYMENT_OPTIMIZATION:
            run = self.db.query(RepaymentOptimizationRun).filter(RepaymentOptimizationRun.id == source_id).first()
            if not run:
                raise EntityNotFoundError("Repayment optimization run not found.")
            self._enforce_profile_ownership(current_user, run.applicant_profile_id)
            out_code = run.outcome_status.value if hasattr(run.outcome_status, "value") else str(run.outcome_status)
            feasible = [p for p in run.plans if p.feasibility_status == FeasibilityStatus.FEASIBLE]
            top = sorted(feasible, key=lambda p: p.rank_position or 999)[0] if feasible else None
            params = {
                "classification": out_code,
                "total_candidates": run.total_candidates,
                "feasible_count": run.feasible_count,
                "infeasible_count": run.infeasible_count,
                "insufficient_count": run.insufficient_evidence_count,
                "top_installment_fmt": format_money(top.periodic_installment, run.currency, locale) if top else "N/A",
                "top_interest_fmt": format_money(top.total_interest, run.currency, locale) if top else "N/A",
                "top_headroom_fmt": format_money(top.stress_headroom, run.currency, locale) if top else "N/A",
                "source_summary": run.summary,
            }
            exp = render_localized_explanation(
                domain=domain,
                requested_locale=locale,
                source_entity_type="RepaymentOptimizationRun",
                source_entity_id=str(run.id),
                calculation_policy_version=run.policy_version,
                classification_code=out_code,
                parameters=params,
            )

        else:  # FINANCIAL_MONITORING
            warn = self.db.query(FinancialWarning).filter(FinancialWarning.id == source_id).first()
            if not warn:
                raise EntityNotFoundError("Financial warning not found.")
            self._enforce_profile_ownership(current_user, warn.applicant_profile_id)
            sev_code = warn.severity.value if hasattr(warn.severity, "value") else str(warn.severity)
            sig_code = warn.signal_code.value if hasattr(warn.signal_code, "value") else str(warn.signal_code)
            stat_code = warn.status.value if hasattr(warn.status, "value") else str(warn.status)
            params = {
                "classification": sev_code,
                "signal_code": sig_code,
                "warning_status": stat_code,
                "observed_fmt": warn.observed_value or "N/A",
                "baseline_fmt": warn.baseline_value or "N/A",
                "window_start": warn.window_start.isoformat(),
                "window_end": warn.window_end.isoformat(),
                "evidence_fresh": str(warn.evidence_fresh),
                "source_summary": warn.explanation,
            }
            exp = render_localized_explanation(
                domain=domain,
                requested_locale=locale,
                source_entity_type="FinancialWarning",
                source_entity_id=str(warn.id),
                calculation_policy_version=warn.monitoring_policy_version,
                classification_code=sev_code,
                parameters=params,
            )

        self.audit_service.record_event(
            action=AuditAction.LOCALIZED_EXPLANATION_ACCESSED,
            entity_type=exp.source_entity_type,
            entity_id=exp.source_entity_id,
            user_id=current_user.id,
            outcome=AuditOutcome.SUCCESS,
            metadata={"domain": domain.value, "locale": exp.locale, "fallback_used": exp.fallback_used},
            commit=True,
        )
        return exp.to_dict()


class WorkerFairnessService:
    """Read-only service for executing and persisting versioned worker-type fairness evaluations."""

    def __init__(
        self,
        db: Session,
        audit_service: Optional[AuditService] = None,
    ) -> None:
        self.db = db
        self.audit_service = audit_service or AuditService(db=db)

    def _collect_real_records(self) -> List[FairnessCohortRecord]:
        profiles = (
            self.db.query(ApplicantProfile)
            .filter(ApplicantProfile.applicant_segment == ApplicantSegment.GIG_WORKER)
            .limit(500)
            .all()
        )
        records: List[FairnessCohortRecord] = []
        for p in profiles:
            user = self.db.query(User).filter(User.id == p.user_id).first()
            # Never merge synthetic demo profiles into REAL_PRODUCTION counts
            if user and user.email.endswith("@synthetic.credora.test"):
                continue

            active_sources = (
                self.db.query(IncomeSource)
                .filter(
                    IncomeSource.applicant_profile_id == p.id,
                    IncomeSource.status == IncomeSourceStatus.ACTIVE,
                )
                .count()
            )
            cat, prov = assign_worker_category(
                gig_work_type=p.gig_work_type,
                active_income_source_count=active_sources,
            )
            latest_aff = (
                self.db.query(AffordabilityAssessment)
                .filter(AffordabilityAssessment.applicant_profile_id == p.id)
                .order_by(AffordabilityAssessment.created_at.desc())
                .first()
            )
            has_sim = (
                self.db.query(IncomeSimulationRun)
                .filter(IncomeSimulationRun.applicant_profile_id == p.id)
                .count()
                > 0
            )
            latest_rep = (
                self.db.query(RepaymentOptimizationRun)
                .filter(RepaymentOptimizationRun.applicant_profile_id == p.id)
                .order_by(RepaymentOptimizationRun.created_at.desc())
                .first()
            )
            aff_cls = (
                latest_aff.classification.value
                if latest_aff and hasattr(latest_aff.classification, "value")
                else (str(latest_aff.classification) if latest_aff else None)
            )
            no_plan = (
                latest_rep.outcome_status == OptimizationOutcomeStatus.NO_FEASIBLE_PLAN
                if latest_rep
                else None
            )
            feas_rate = (
                round(latest_rep.feasible_count / latest_rep.total_candidates, 4)
                if latest_rep and latest_rep.total_candidates > 0
                else None
            )
            records.append(
                FairnessCohortRecord(
                    record_id=str(p.id),
                    dataset_origin=DatasetOrigin.REAL_PRODUCTION,
                    worker_category=cat,
                    category_provenance=prov,
                    applicant_segment="GIG_WORKER",
                    policy_version=latest_aff.policy_version if latest_aff else "N/A",
                    has_sufficient_evidence=bool(latest_aff.evidence_sufficient) if latest_aff else False,
                    evidence_fresh=bool(latest_aff.evidence_sufficient) if latest_aff else False,
                    source_count=active_sources,
                    has_simulation=has_sim,
                    has_repayment_opt=latest_rep is not None,
                    assessment_risk_level=None,
                    affordability_classification=aff_cls,
                    max_sustainable_emi_stress=(
                        float(latest_aff.max_sustainable_emi_stress)
                        if latest_aff and latest_aff.max_sustainable_emi_stress is not None
                        else None
                    ),
                    repayment_feasible_rate=feas_rate,
                    no_feasible_plan=no_plan,
                    stress_headroom=None,
                )
            )
        return records

    def create_evaluation(
        self,
        *,
        dataset_origin: DatasetOrigin,
        min_sample_size: int = 5,
        actor_user_id: UUID,
    ) -> WorkerFairnessEvaluation:
        if dataset_origin == DatasetOrigin.SYNTHETIC_BENCHMARK:
            records = generate_synthetic_fairness_records()
        else:
            records = self._collect_real_records()

        result = evaluate_worker_fairness(
            records,
            dataset_origin=dataset_origin,
            min_sample_size=min_sample_size,
        )

        entity = WorkerFairnessEvaluation(
            created_by_user_id=actor_user_id,
            dataset_origin=dataset_origin,
            fairness_evaluation_version=result["fairness_evaluation_version"],
            cohort_definition_version=result["cohort_definition_version"],
            metric_contract_version=result["metric_contract_version"],
            min_sample_size=result["min_sample_size"],
            total_samples=result["total_samples"],
            cohorts_payload=result["cohorts"],
            limitations=result["limitations"],
            governance_disclaimer=result["governance_disclaimer"],
        )
        self.db.add(entity)
        self.db.flush()
        self.db.refresh(entity)

        self.audit_service.record_event(
            action=AuditAction.WORKER_FAIRNESS_EVALUATION_CREATED,
            entity_type="WorkerFairnessEvaluation",
            entity_id=str(entity.id),
            user_id=actor_user_id,
            outcome=AuditOutcome.SUCCESS,
            metadata={"dataset_origin": dataset_origin.value, "total_samples": entity.total_samples},
            commit=True,
        )
        return entity

    def list_evaluations(self, *, limit: int = 20, offset: int = 0) -> List[WorkerFairnessEvaluation]:
        return (
            self.db.query(WorkerFairnessEvaluation)
            .order_by(WorkerFairnessEvaluation.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    def get_evaluation(self, evaluation_id: UUID, *, actor_user_id: UUID) -> WorkerFairnessEvaluation:
        entity = (
            self.db.query(WorkerFairnessEvaluation)
            .filter(WorkerFairnessEvaluation.id == evaluation_id)
            .first()
        )
        if not entity:
            raise EntityNotFoundError("Worker fairness evaluation not found.")
        self.audit_service.record_event(
            action=AuditAction.WORKER_FAIRNESS_EVALUATION_ACCESSED,
            entity_type="WorkerFairnessEvaluation",
            entity_id=str(entity.id),
            user_id=actor_user_id,
            outcome=AuditOutcome.SUCCESS,
            commit=True,
        )
        return entity
