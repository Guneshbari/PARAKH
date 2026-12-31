"""Service layer for FlexiCredit Early-Warning & Stress Monitoring (Priority 7)."""
from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.audit_events import AuditAction, AuditOutcome
from app.flexicredit.monitoring.engine import evaluate_financial_monitoring
from app.flexicredit.monitoring.models import (
    AffordabilitySnapshotPoint,
    MonitoringInputSnapshot,
    NormalizedIncomeObservation,
    NotificationChannel,
    RepaymentShortfallPoint,
    SEVERITY_ORDER,
    SignalCode,
    SignalEvaluationStatus,
    WarningEventType,
    WarningSeverity,
    WarningStatus,
)
from app.flexicredit.repayment.models import OptimizationOutcomeStatus
from app.models.affordability import AffordabilityAssessment
from app.models.applicant import ApplicantProfile
from app.models.income import IncomeEvent, IncomeSource
from app.models.monitoring import (
    FinancialWarning,
    FinancialWarningEvent,
    MonitoringEvaluationRun,
    WarningNotification,
)
from app.models.repayment import RepaymentOptimizationRun
from app.repositories.applicant import ApplicantRepository
from app.repositories.monitoring import MonitoringRepository
from app.schemas.monitoring import MonitoringEvaluationRequest
from app.services.audit import AuditService
from app.services.consent import ConsentService
from app.services.exceptions import ConsentRequiredError, EntityNotFoundError, ValidationError


def _opt_dec(val: Any) -> Optional[Decimal]:
    if val is None:
        return None
    return Decimal(str(val))


class MonitoringService:
    """Orchestrates upstream P2/P3/P4/P6 evidence extraction, deduplicated warning lifecycle, and in-app notifications."""

    def __init__(
        self,
        db: Session,
        applicant_repo: Optional[ApplicantRepository] = None,
        mon_repo: Optional[MonitoringRepository] = None,
        consent_service: Optional[ConsentService] = None,
        audit_service: Optional[AuditService] = None,
    ) -> None:
        self.db = db
        self.applicant_repo = applicant_repo or ApplicantRepository(db=db)
        self.mon_repo = mon_repo or MonitoringRepository(db=db)
        self.consent_service = consent_service or ConsentService(db=db)
        self.audit_service = audit_service or AuditService(db=db)

    def _require_consent(self, applicant_profile_id: UUID) -> None:
        active = self.consent_service.get_active_consents(applicant_profile_id=applicant_profile_id)
        if not active:
            raise ConsentRequiredError(
                "Active DPDP consent is required before running financial stress monitoring."
            )

    def _build_snapshot(
        self,
        profile: ApplicantProfile,
        *,
        as_of_date: date,
        currency: str,
    ) -> MonitoringInputSnapshot:
        sources = (
            self.db.query(IncomeSource)
            .filter(IncomeSource.applicant_profile_id == profile.id)
            .all()
        )
        source_map = {s.id: s for s in sources}

        events = (
            self.db.query(IncomeEvent)
            .filter(IncomeEvent.applicant_profile_id == profile.id)
            .order_by(IncomeEvent.occurred_at_utc.asc())
            .limit(500)
            .all()
        )
        income_obs: List[NormalizedIncomeObservation] = []
        for ev in events:
            src = source_map.get(ev.income_source_id)
            ev_date = (ev.occurred_at_utc or ev.created_at).date()
            rec_attr = getattr(src, "recurrence_classification", None) if src else None
            rec_val = rec_attr.value if hasattr(rec_attr, "value") else "UNCLASSIFIED"
            income_obs.append(
                NormalizedIncomeObservation(
                    event_id=str(ev.id),
                    source_id=str(ev.income_source_id),
                    source_name=src.display_name if src else "Source",
                    net_amount=Decimal(str(ev.normalized_amount or ev.gross_amount)),
                    currency=ev.currency,
                    event_date=ev_date,
                    status=ev.status.value if hasattr(ev.status, "value") else str(ev.status),
                    recurrence_classification=rec_val,
                )
            )

        affs = (
            self.db.query(AffordabilityAssessment)
            .filter(AffordabilityAssessment.applicant_profile_id == profile.id)
            .order_by(AffordabilityAssessment.created_at.desc())
            .limit(20)
            .all()
        )
        aff_points: List[AffordabilitySnapshotPoint] = []
        shortfalls: List[RepaymentShortfallPoint] = []
        for a in affs:
            sb = a.scenario_breakdown or {}
            sc_exp = (sb.get("scenarios") or {}).get("EXPECTED") or {}
            cls_str = a.classification.value if hasattr(a.classification, "value") else str(a.classification)
            age_days = (as_of_date - a.created_at.date()).days if a.created_at else 0
            aff_points.append(
                AffordabilitySnapshotPoint(
                    assessment_id=str(a.id),
                    created_at=a.created_at,
                    currency=a.currency,
                    classification=cls_str,
                    evidence_sufficient=bool(a.evidence_sufficient),
                    essential_monthly_expenses=_opt_dec(sc_exp.get("essential_monthly_expenses")),
                    existing_monthly_obligations=_opt_dec(sc_exp.get("existing_monthly_obligations")),
                    eligible_liquid_reserves=a.eligible_liquid_reserves,
                    required_minimum_liquidity_reserve=a.required_minimum_liquidity_reserve,
                    liquidity_fresh=age_days <= 90 and a.eligible_liquid_reserves is not None,
                )
            )
            shortfalls.append(
                RepaymentShortfallPoint(
                    source_type="P4_AFFORDABILITY",
                    source_id=str(a.id),
                    created_at=a.created_at,
                    is_expected_shortfall=(cls_str == "UNAFFORDABLE_EXPECTED"),
                    is_stress_only_shortfall=(cls_str == "EXPECTED_AFFORDABLE_STRESS_VULNERABLE"),
                )
            )

        rep_runs = (
            self.db.query(RepaymentOptimizationRun)
            .filter(RepaymentOptimizationRun.applicant_profile_id == profile.id)
            .order_by(RepaymentOptimizationRun.created_at.desc())
            .limit(20)
            .all()
        )
        for r in rep_runs:
            out_str = r.outcome_status.value if hasattr(r.outcome_status, "value") else str(r.outcome_status)
            shortfalls.append(
                RepaymentShortfallPoint(
                    source_type="P6_REPAYMENT",
                    source_id=str(r.id),
                    created_at=r.created_at,
                    is_expected_shortfall=False,
                    is_stress_only_shortfall=(out_str == OptimizationOutcomeStatus.NO_FEASIBLE_PLAN.value),
                )
            )

        seg_val = profile.applicant_segment.value if hasattr(profile.applicant_segment, "value") else str(profile.applicant_segment)
        return MonitoringInputSnapshot(
            applicant_profile_id=str(profile.id),
            applicant_segment=seg_val,
            currency=currency,
            as_of_date=as_of_date,
            income_observations=income_obs,
            affordability_history=aff_points,
            shortfall_points=shortfalls,
        )

    def _create_notification_idempotent(
        self,
        *,
        warning: FinancialWarning,
        event_type: WarningEventType,
        fingerprint: str,
        title: str,
        preview: str,
    ) -> None:
        notif = WarningNotification(
            warning_id=warning.id,
            applicant_profile_id=warning.applicant_profile_id,
            channel=NotificationChannel.IN_APP_ONLY,
            event_type=event_type,
            evidence_fingerprint=fingerprint,
            title=title[:160],
            preview_message=preview[:280],
        )
        try:
            with self.db.begin_nested():
                self.db.add(notif)
                self.db.flush()
            self.audit_service.record_event(
                action=AuditAction.FINANCIAL_WARNING_NOTIFICATION_CREATED,
                entity_type="WarningNotification",
                entity_id=str(notif.id),
                user_id=None,
                outcome=AuditOutcome.SUCCESS,
                metadata={"warning_id": str(warning.id), "channel": NotificationChannel.IN_APP_ONLY.value},
            )
        except IntegrityError:
            # Idempotent duplicate notification suppressed by unique constraint
            pass

    def run_evaluation(
        self,
        *,
        applicant_profile_id: UUID,
        request: MonitoringEvaluationRequest,
        actor_user_id: Optional[UUID] = None,
        skip_consent_check: bool = False,
    ) -> MonitoringEvaluationRun:
        profile = self.applicant_repo.get_by_id(applicant_profile_id, db=self.db)
        if not profile:
            raise EntityNotFoundError(f"Applicant profile {applicant_profile_id} not found.")

        if not skip_consent_check:
            self._require_consent(applicant_profile_id)

        as_of = request.as_of_date or datetime.now(timezone.utc).date()
        snapshot = self._build_snapshot(profile, as_of_date=as_of, currency=request.currency)

        try:
            output = evaluate_financial_monitoring(snapshot, policy_overrides=request.policy_overrides)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

        signals_json: List[Dict[str, Any]] = [
            {
                "signal_code": s.signal_code.value,
                "status": s.status.value,
                "severity": s.severity.value,
                "observed_value": s.observed_value,
                "baseline_value": s.baseline_value,
                "threshold_value": s.threshold_value,
                "percentage_change": s.percentage_change,
                "unit": s.unit,
                "window_start": s.window_start.isoformat(),
                "window_end": s.window_end.isoformat(),
                "source_context": s.source_context,
                "source_identifiers": s.source_identifiers,
                "evidence_fresh": s.evidence_fresh,
                "explanation": s.explanation,
                "deduplication_key": s.deduplication_key,
            }
            for s in output.signals
        ]

        eval_run = MonitoringEvaluationRun(
            applicant_profile_id=applicant_profile_id,
            applicant_segment=profile.applicant_segment,
            monitoring_policy_version=output.monitoring_policy_version,
            severity_policy_version=output.severity_policy_version,
            deduplication_policy_version=output.deduplication_policy_version,
            currency=output.currency,
            as_of_date=output.as_of_date,
            execution_status="COMPLETED",
            triggered_count=output.triggered_count,
            normal_count=output.normal_count,
            insufficient_evidence_count=output.insufficient_evidence_count,
            signals_snapshot=signals_json,
            policy_snapshot=output.policy_snapshot,
            summary=output.summary,
        )
        self.db.add(eval_run)
        self.db.flush()

        # Lifecycle & Deduplication updates
        for sig in output.signals:
            existing = self.mon_repo.get_by_dedup_key(
                applicant_profile_id, sig.deduplication_key, db=self.db
            )
            if sig.status == SignalEvaluationStatus.TRIGGERED:
                if existing is None:
                    warning = FinancialWarning(
                        applicant_profile_id=applicant_profile_id,
                        latest_evaluation_id=eval_run.id,
                        applicant_segment=profile.applicant_segment,
                        signal_code=sig.signal_code,
                        severity=sig.severity,
                        status=WarningStatus.ACTIVE,
                        deduplication_key=sig.deduplication_key,
                        last_evidence_fingerprint=sig.evidence_fingerprint,
                        source_context=sig.source_context,
                        observed_value=sig.observed_value,
                        baseline_value=sig.baseline_value,
                        threshold_value=sig.threshold_value,
                        percentage_change=sig.percentage_change,
                        unit=sig.unit,
                        window_start=sig.window_start,
                        window_end=sig.window_end,
                        evidence_fresh=sig.evidence_fresh,
                        monitoring_policy_version=output.monitoring_policy_version,
                        source_identifiers=sig.source_identifiers,
                        explanation=sig.explanation,
                    )
                    try:
                        with self.db.begin_nested():
                            self.db.add(warning)
                            self.db.flush()
                    except IntegrityError:
                        existing = self.mon_repo.get_by_dedup_key(
                            applicant_profile_id, sig.deduplication_key, db=self.db
                        )
                    else:
                        self.db.add(
                            FinancialWarningEvent(
                                warning_id=warning.id,
                                event_type=WarningEventType.CREATED,
                                previous_severity=None,
                                new_severity=sig.severity,
                                previous_status=None,
                                new_status=WarningStatus.ACTIVE,
                                actor_user_id=actor_user_id,
                                evidence_fingerprint=sig.evidence_fingerprint,
                                note=sig.explanation,
                            )
                        )
                        self._create_notification_idempotent(
                            warning=warning,
                            event_type=WarningEventType.CREATED,
                            fingerprint=sig.evidence_fingerprint,
                            title=f"Financial Stress Notice: {sig.signal_code.value.replace('_', ' ').title()}",
                            preview=f"Severity {sig.severity.value}: {sig.explanation[:200]}",
                        )
                        continue

                if existing is not None:
                    # Unchanged evidence -> no duplicate event
                    if existing.last_evidence_fingerprint == sig.evidence_fingerprint and existing.status in (
                        WarningStatus.ACTIVE,
                        WarningStatus.ACKNOWLEDGED,
                    ):
                        existing.latest_evaluation_id = eval_run.id
                        continue

                    prev_sev = existing.severity
                    prev_stat = existing.status
                    sev_changed = SEVERITY_ORDER[sig.severity] != SEVERITY_ORDER[prev_sev]
                    reopened = prev_stat == WarningStatus.RESOLVED

                    existing.latest_evaluation_id = eval_run.id
                    existing.last_evidence_fingerprint = sig.evidence_fingerprint
                    existing.observed_value = sig.observed_value
                    existing.baseline_value = sig.baseline_value
                    existing.percentage_change = sig.percentage_change
                    existing.explanation = sig.explanation
                    existing.source_identifiers = sig.source_identifiers
                    if SEVERITY_ORDER[sig.severity] > SEVERITY_ORDER[prev_sev] or reopened:
                        existing.severity = sig.severity
                    if reopened:
                        existing.status = WarningStatus.ACTIVE

                    ev_type = WarningEventType.SEVERITY_CHANGED if sev_changed else WarningEventType.EVIDENCE_UPDATED
                    self.db.add(
                        FinancialWarningEvent(
                            warning_id=existing.id,
                            event_type=ev_type,
                            previous_severity=prev_sev,
                            new_severity=existing.severity,
                            previous_status=prev_stat,
                            new_status=existing.status,
                            actor_user_id=actor_user_id,
                            evidence_fingerprint=sig.evidence_fingerprint,
                            note=sig.explanation,
                        )
                    )
                    if sev_changed and SEVERITY_ORDER[existing.severity] > SEVERITY_ORDER[prev_sev]:
                        self.audit_service.record_event(
                            action=AuditAction.FINANCIAL_WARNING_SEVERITY_CHANGED,
                            entity_type="FinancialWarning",
                            entity_id=str(existing.id),
                            user_id=actor_user_id,
                            outcome=AuditOutcome.SUCCESS,
                            metadata={"previous": prev_sev.value, "new": existing.severity.value},
                        )
                        self._create_notification_idempotent(
                            warning=existing,
                            event_type=WarningEventType.SEVERITY_CHANGED,
                            fingerprint=sig.evidence_fingerprint,
                            title=f"Warning Escalated: {sig.signal_code.value.replace('_', ' ').title()}",
                            preview=f"Severity changed from {prev_sev.value} to {existing.severity.value}.",
                        )

            elif sig.status == SignalEvaluationStatus.NORMAL and existing is not None:
                # Material improvement supported by fresh eligible evidence -> auto-resolve
                if existing.status in (WarningStatus.ACTIVE, WarningStatus.ACKNOWLEDGED) and sig.evidence_fresh:
                    prev_stat = existing.status
                    existing.status = WarningStatus.RESOLVED
                    existing.resolved_at = datetime.now(timezone.utc)
                    existing.resolved_by_user_id = actor_user_id
                    existing.resolution_note = "Resolved by eligible fresh evidence returning within thresholds."
                    existing.last_evidence_fingerprint = sig.evidence_fingerprint
                    self.db.add(
                        FinancialWarningEvent(
                            warning_id=existing.id,
                            event_type=WarningEventType.RESOLVED,
                            previous_severity=existing.severity,
                            new_severity=existing.severity,
                            previous_status=prev_stat,
                            new_status=WarningStatus.RESOLVED,
                            actor_user_id=actor_user_id,
                            evidence_fingerprint=sig.evidence_fingerprint,
                            note=sig.explanation,
                        )
                    )
            # Note: INSUFFICIENT_EVIDENCE never resolves an active warning and never creates a warning.

        self.audit_service.record_event(
            action=AuditAction.FINANCIAL_MONITORING_EVALUATION_CREATED,
            entity_type="MonitoringEvaluationRun",
            entity_id=str(eval_run.id),
            user_id=actor_user_id or profile.user_id,
            outcome=AuditOutcome.SUCCESS,
            metadata={
                "applicant_profile_id": str(applicant_profile_id),
                "triggered_count": output.triggered_count,
                "insufficient_evidence_count": output.insufficient_evidence_count,
            },
            commit=True,
        )
        return eval_run

    def acknowledge_warning(
        self,
        *,
        warning_id: UUID,
        actor_user_id: UUID,
        note: Optional[str] = None,
    ) -> FinancialWarning:
        w = self.mon_repo.get_warning_with_events(warning_id, db=self.db)
        if not w:
            raise EntityNotFoundError("Financial warning not found.")
        if w.status == WarningStatus.RESOLVED:
            raise ValidationError("Cannot acknowledge an already resolved warning.")
        prev = w.status
        w.status = WarningStatus.ACKNOWLEDGED
        w.acknowledged_by_user_id = actor_user_id
        w.acknowledged_at = datetime.now(timezone.utc)
        self.db.add(
            FinancialWarningEvent(
                warning_id=w.id,
                event_type=WarningEventType.ACKNOWLEDGED,
                previous_severity=w.severity,
                new_severity=w.severity,
                previous_status=prev,
                new_status=WarningStatus.ACKNOWLEDGED,
                actor_user_id=actor_user_id,
                evidence_fingerprint=w.last_evidence_fingerprint,
                note=note or "Acknowledged by user.",
            )
        )
        self.audit_service.record_event(
            action=AuditAction.FINANCIAL_WARNING_ACKNOWLEDGED,
            entity_type="FinancialWarning",
            entity_id=str(w.id),
            user_id=actor_user_id,
            outcome=AuditOutcome.SUCCESS,
            commit=True,
        )
        return self.mon_repo.get_warning_with_events(w.id, db=self.db) or w

    def resolve_warning(
        self,
        *,
        warning_id: UUID,
        actor_user_id: UUID,
        note: Optional[str] = None,
    ) -> FinancialWarning:
        w = self.mon_repo.get_warning_with_events(warning_id, db=self.db)
        if not w:
            raise EntityNotFoundError("Financial warning not found.")
        prev = w.status
        w.status = WarningStatus.RESOLVED
        w.resolved_by_user_id = actor_user_id
        w.resolved_at = datetime.now(timezone.utc)
        w.resolution_note = note or "Resolved by authorized reviewer."
        self.db.add(
            FinancialWarningEvent(
                warning_id=w.id,
                event_type=WarningEventType.RESOLVED,
                previous_severity=w.severity,
                new_severity=w.severity,
                previous_status=prev,
                new_status=WarningStatus.RESOLVED,
                actor_user_id=actor_user_id,
                evidence_fingerprint=w.last_evidence_fingerprint,
                note=w.resolution_note,
            )
        )
        self.audit_service.record_event(
            action=AuditAction.FINANCIAL_WARNING_RESOLVED,
            entity_type="FinancialWarning",
            entity_id=str(w.id),
            user_id=actor_user_id,
            outcome=AuditOutcome.SUCCESS,
            commit=True,
        )
        return self.mon_repo.get_warning_with_events(w.id, db=self.db) or w
