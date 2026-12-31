"""Service layer for FlexiCredit Multi-Source Income Aggregation (Priority 2)."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import logging
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.audit_events import AuditAction, AuditOutcome
from app.flexicredit.aggregation import aggregate_income_timeline
from app.flexicredit.idempotency import compute_event_idempotency_key
from app.flexicredit.normalization import (
    DEFAULT_BUSINESS_TIMEZONE,
    normalize_currency_amount,
    normalize_timestamp,
)
from app.models.income import (
    IncomeEvent,
    IncomeEventStatus,
    IncomeSource,
)
from app.models.student import VerificationStatus
from app.repositories.applicant import ApplicantRepository
from app.repositories.application import ApplicationRepository
from app.repositories.income import IncomeEventRepository, IncomeSourceRepository
from app.schemas.income import (
    IncomeEventCreate,
    IncomeSourceCreate,
    IncomeSourceUpdate,
)
from app.services.audit import AuditService
from app.services.exceptions import (
    ConsentRequiredError,
    EntityNotFoundError,
    ValidationError,
)

logger = logging.getLogger(__name__)


class IncomeAggregationService:
    """Orchestrates multi-source income source management, idempotent ingestion, and aggregation."""

    def __init__(
        self,
        db: Session,
        source_repo: Optional[IncomeSourceRepository] = None,
        event_repo: Optional[IncomeEventRepository] = None,
        applicant_repo: Optional[ApplicantRepository] = None,
        app_repo: Optional[ApplicationRepository] = None,
        consent_service: Optional[Any] = None,
        audit_service: Optional[AuditService] = None,
    ) -> None:
        self.db = db
        self.source_repo = source_repo or IncomeSourceRepository(db=db)
        self.event_repo = event_repo or IncomeEventRepository(db=db)
        self.applicant_repo = applicant_repo or ApplicantRepository(db=db)
        self.app_repo = app_repo or ApplicationRepository(db=db)
        self.consent_service = consent_service
        self.audit_service = audit_service or AuditService(db=db)

    def _require_consent(
        self,
        applicant_profile_id: UUID,
        application_id: Optional[UUID] = None,
    ) -> None:
        if self.consent_service is None:
            return
        active = self.consent_service.get_active_consents(
            application_id=application_id,
            applicant_profile_id=applicant_profile_id,
        )
        if not active:
            raise ConsentRequiredError(
                "Active DPDP consent is required before ingesting or accessing income aggregation data."
            )

    def create_source(
        self,
        applicant_profile_id: UUID,
        payload: IncomeSourceCreate,
        enforce_consent: bool = True,
    ) -> IncomeSource:
        """Create a normalized income source for an authorized applicant profile."""
        profile = self.applicant_repo.get_by_id(applicant_profile_id, db=self.db)
        if not profile:
            raise EntityNotFoundError(f"ApplicantProfile '{applicant_profile_id}' not found.")

        if payload.application_id is not None:
            app = self.app_repo.get_by_id(payload.application_id, db=self.db)
            if not app or app.applicant_profile_id != applicant_profile_id:
                raise ValidationError("application_id does not belong to this applicant profile.")

        if enforce_consent:
            self._require_consent(applicant_profile_id, payload.application_id)

        source = IncomeSource(
            applicant_profile_id=applicant_profile_id,
            application_id=payload.application_id,
            display_name=payload.display_name.strip(),
            source_identifier=payload.source_identifier.strip(),
            category=payload.category,
            currency=payload.currency,
            provenance=payload.provenance,
            verification_status=VerificationStatus.UNVERIFIED,
            expected_cadence_days=payload.expected_cadence_days,
            evidence_reference=payload.evidence_reference,
            observation_metadata=payload.observation_metadata,
        )
        self.db.add(source)
        self.db.flush()
        self.audit_service.record_event(
            action=AuditAction.INCOME_SOURCE_CREATED,
            entity_type="IncomeSource",
            entity_id=source.id,
            application_id=source.application_id,
            outcome=AuditOutcome.SUCCESS,
            metadata={"category": source.category.value, "provenance": source.provenance.value},
            commit=False,
        )
        self.db.commit()
        self.db.refresh(source)
        return source

    def list_sources(
        self,
        applicant_profile_id: UUID,
        limit: int = 100,
        offset: int = 0,
    ) -> List[IncomeSource]:
        """List income sources owned by an applicant profile."""
        return self.source_repo.get_by_applicant(
            applicant_profile_id=applicant_profile_id,
            limit=limit,
            offset=offset,
            db=self.db,
        )

    def get_source(self, source_id: UUID) -> IncomeSource:
        """Fetch an income source by ID or raise EntityNotFoundError."""
        source = self.source_repo.get_by_id(source_id, db=self.db)
        if not source:
            raise EntityNotFoundError(f"IncomeSource '{source_id}' not found.")
        return source

    def update_source(
        self,
        source_id: UUID,
        payload: IncomeSourceUpdate,
    ) -> IncomeSource:
        """Update mutable fields on an income source without deleting events."""
        source = self.get_source(source_id)
        data = payload.model_dump(exclude_unset=True)
        for key, value in data.items():
            setattr(source, key, value)
        self.db.flush()
        self.audit_service.record_event(
            action=AuditAction.INCOME_SOURCE_UPDATED,
            entity_type="IncomeSource",
            entity_id=source.id,
            application_id=source.application_id,
            outcome=AuditOutcome.SUCCESS,
            metadata={"updated_fields": sorted(data.keys())},
            commit=False,
        )
        self.db.commit()
        self.db.refresh(source)
        return source

    def ingest_event(
        self,
        source_id: UUID,
        payload: IncomeEventCreate,
        enforce_consent: bool = True,
    ) -> Tuple[IncomeEvent, bool, str]:
        """Idempotently ingest an IncomeEvent for a given IncomeSource.

        Returns (event, is_duplicate, idempotency_key).
        """
        source = self.get_source(source_id)
        if enforce_consent:
            self._require_consent(source.applicant_profile_id, source.application_id)

        occurred_utc, orig_offset = normalize_timestamp(payload.occurred_at)
        settled_utc = None
        if payload.settled_at is not None:
            settled_utc, _ = normalize_timestamp(payload.settled_at)
        elif payload.status == IncomeEventStatus.SETTLED:
            settled_utc = occurred_utc

        idem_key = compute_event_idempotency_key(
            income_source_id=source.id,
            event_type=payload.event_type.value,
            gross_amount=payload.gross_amount,
            currency=payload.currency,
            occurred_at_utc=occurred_utc,
            external_event_id=payload.external_event_id,
            earning_period_start=payload.earning_period_start,
            earning_period_end=payload.earning_period_end,
            sequence_discriminator=payload.sequence_discriminator,
        )

        existing = self.event_repo.get_by_idempotency_key(source.id, idem_key, db=self.db)
        if existing is not None:
            self.audit_service.record_event(
                action=AuditAction.INCOME_EVENT_DUPLICATE,
                entity_type="IncomeEvent",
                entity_id=existing.id,
                application_id=source.application_id,
                outcome=AuditOutcome.SUCCESS,
                metadata={"idempotency_key": idem_key},
                commit=True,
            )
            return existing, True, idem_key

        norm_amt, norm_cur, conv_rate, norm_method = normalize_currency_amount(
            payload.gross_amount,
            payload.currency,
            target_currency=None,
        )

        quality_flags: List[str] = []
        now_utc = datetime.now(timezone.utc)
        if occurred_utc > now_utc + timedelta(days=1):
            quality_flags.append("FUTURE_DATED_EVENT")
        if payload.status == IncomeEventStatus.DELAYED:
            quality_flags.append("DELAYED_SETTLEMENT")

        event = IncomeEvent(
            income_source_id=source.id,
            applicant_profile_id=source.applicant_profile_id,
            external_event_id=payload.external_event_id.strip() if payload.external_event_id else None,
            idempotency_key=idem_key,
            event_type=payload.event_type,
            status=payload.status,
            gross_amount=payload.gross_amount,
            currency=payload.currency,
            normalized_amount=norm_amt,
            normalized_currency=norm_cur,
            conversion_rate=conv_rate,
            normalization_method=norm_method,
            earning_period_start=payload.earning_period_start,
            earning_period_end=payload.earning_period_end,
            occurred_at_utc=occurred_utc,
            settled_at_utc=settled_utc,
            original_timezone_offset=orig_offset,
            provenance=payload.provenance,
            verification_status=VerificationStatus.UNVERIFIED,
            data_quality_flags=quality_flags or None,
            event_metadata=payload.event_metadata,
        )

        try:
            self.db.add(event)
            self.db.flush()
            self.audit_service.record_event(
                action=AuditAction.INCOME_EVENT_INGESTED,
                entity_type="IncomeEvent",
                entity_id=event.id,
                application_id=source.application_id,
                outcome=AuditOutcome.SUCCESS,
                metadata={"event_type": event.event_type.value, "status": event.status.value},
                commit=False,
            )
            self.db.commit()
            self.db.refresh(event)
            return event, False, idem_key
        except IntegrityError:
            self.db.rollback()
            concurrent_existing = self.event_repo.get_by_idempotency_key(source_id, idem_key, db=self.db)
            if concurrent_existing is not None:
                return concurrent_existing, True, idem_key
            raise

    def list_events(
        self,
        source_id: UUID,
        window_start: Optional[datetime] = None,
        window_end: Optional[datetime] = None,
        limit: int = 200,
        offset: int = 0,
    ) -> List[IncomeEvent]:
        """List events for a specific IncomeSource with bounded pagination."""
        self.get_source(source_id)
        return self.event_repo.get_by_source(
            income_source_id=source_id,
            window_start=window_start,
            window_end=window_end,
            limit=limit,
            offset=offset,
            db=self.db,
        )

    def get_consolidated_summary(
        self,
        applicant_profile_id: UUID,
        window_start: Optional[datetime] = None,
        window_end: Optional[datetime] = None,
        business_timezone: str = DEFAULT_BUSINESS_TIMEZONE,
        target_currency: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Compute canonical multi-source weekly/monthly aggregation and classification."""
        we = window_end or datetime.now(timezone.utc)
        ws = window_start or (we - timedelta(days=90))
        if we <= ws:
            raise ValidationError("window_end must be strictly greater than window_start.")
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
        summary = aggregate_income_timeline(
            sources=sources,
            events=events,
            window_start=ws,
            window_end=we,
            business_timezone=business_timezone,
            target_currency=target_currency,
        )
        self.audit_service.record_event(
            action=AuditAction.INCOME_TIMELINE_ACCESSED,
            entity_type="ApplicantProfile",
            entity_id=applicant_profile_id,
            outcome=AuditOutcome.SUCCESS,
            metadata={"observation_days": summary["observation_days"], "source_count": len(sources)},
            commit=True,
        )
        return summary
