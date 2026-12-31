"""Repository layer for FlexiCredit Early-Warning Monitoring (Priority 7)."""
from __future__ import annotations

from typing import List, Optional
from uuid import UUID

from sqlalchemy.orm import Session, joinedload

from app.flexicredit.monitoring.models import SignalCode, WarningSeverity, WarningStatus
from app.models.monitoring import (
    FinancialWarning,
    FinancialWarningEvent,
    MonitoringEvaluationRun,
    WarningNotification,
)
from app.repositories.base import BaseRepository


class MonitoringRepository(BaseRepository[FinancialWarning]):
    """Data-access repository for monitoring evaluations, warnings, events, and in-app notifications."""

    def __init__(self, db: Optional[Session] = None) -> None:
        super().__init__(FinancialWarning, db=db)

    def get_latest_evaluation(
        self,
        applicant_profile_id: UUID,
        *,
        db: Optional[Session] = None,
    ) -> Optional[MonitoringEvaluationRun]:
        session = self._get_db(db)
        return (
            session.query(MonitoringEvaluationRun)
            .filter(MonitoringEvaluationRun.applicant_profile_id == applicant_profile_id)
            .order_by(MonitoringEvaluationRun.created_at.desc())
            .first()
        )

    def list_evaluations(
        self,
        applicant_profile_id: UUID,
        *,
        limit: int = 20,
        offset: int = 0,
        db: Optional[Session] = None,
    ) -> List[MonitoringEvaluationRun]:
        session = self._get_db(db)
        return (
            session.query(MonitoringEvaluationRun)
            .filter(MonitoringEvaluationRun.applicant_profile_id == applicant_profile_id)
            .order_by(MonitoringEvaluationRun.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )

    def get_by_dedup_key(
        self,
        applicant_profile_id: UUID,
        deduplication_key: str,
        *,
        db: Optional[Session] = None,
    ) -> Optional[FinancialWarning]:
        session = self._get_db(db)
        return (
            session.query(FinancialWarning)
            .filter(
                FinancialWarning.applicant_profile_id == applicant_profile_id,
                FinancialWarning.deduplication_key == deduplication_key,
            )
            .first()
        )

    def list_warnings(
        self,
        *,
        applicant_profile_id: Optional[UUID] = None,
        signal_code: Optional[SignalCode] = None,
        severity: Optional[WarningSeverity] = None,
        status: Optional[WarningStatus] = None,
        limit: int = 50,
        offset: int = 0,
        db: Optional[Session] = None,
    ) -> List[FinancialWarning]:
        session = self._get_db(db)
        q = session.query(FinancialWarning)
        if applicant_profile_id is not None:
            q = q.filter(FinancialWarning.applicant_profile_id == applicant_profile_id)
        if signal_code is not None:
            q = q.filter(FinancialWarning.signal_code == signal_code)
        if severity is not None:
            q = q.filter(FinancialWarning.severity == severity)
        if status is not None:
            q = q.filter(FinancialWarning.status == status)
        return q.order_by(FinancialWarning.updated_at.desc()).offset(offset).limit(limit).all()

    def get_warning_with_events(
        self,
        warning_id: UUID,
        *,
        db: Optional[Session] = None,
    ) -> Optional[FinancialWarning]:
        session = self._get_db(db)
        return (
            session.query(FinancialWarning)
            .options(joinedload(FinancialWarning.events))
            .filter(FinancialWarning.id == warning_id)
            .first()
        )

    def list_notifications(
        self,
        applicant_profile_id: UUID,
        *,
        unread_only: bool = False,
        limit: int = 50,
        db: Optional[Session] = None,
    ) -> List[WarningNotification]:
        session = self._get_db(db)
        q = session.query(WarningNotification).filter(
            WarningNotification.applicant_profile_id == applicant_profile_id,
            WarningNotification.is_suppressed.is_(False),
        )
        if unread_only:
            q = q.filter(WarningNotification.is_read.is_(False))
        return q.order_by(WarningNotification.created_at.desc()).limit(limit).all()
