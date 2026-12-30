"""Service layer for student profiles, financial records, verification, summaries, and dossiers.

Milestone 9 hardening:
- Material edit invalidation: modifying any financially material field on a funding,
  expense, or liquidity record resets verification_status to UNVERIFIED and reverts
  INDEPENDENTLY_VERIFIED provenance to DOCUMENT_UPLOADED (if evidence_reference exists)
  or SELF_DECLARED.
- Service-layer role enforcement: only REVIEWER or ADMIN may verify/reject records.
- Applicants can never submit INDEPENDENTLY_VERIFIED provenance.
- Verification actions emit full audit metadata (previous_status, new_status, reviewer_notes, timestamp).
- Reviewer notes are redacted when returning dossiers/records to APPLICANT users.
"""
from datetime import datetime, timezone
import uuid
from typing import Any, List, Optional, Set, Union

from sqlalchemy.orm import Session

from app.assessment.student_engine import compute_student_financial_summary
from app.core.audit_events import AuditAction, AuditOutcome
from app.core.config import settings
from app.models.applicant import ApplicantProfile, ApplicantSegment
from app.models.student import (
    EvidenceProvenance,
    StudentExpenseRecord,
    StudentFundingRecord,
    StudentLiquidityRecord,
    StudentProfile,
    VerificationStatus,
)
from app.models.user import UserRole
from app.schemas.student import (
    RecordVerificationUpdate,
    StudentDossierResponse,
    StudentExpenseRecordCreate,
    StudentExpenseRecordResponse,
    StudentExpenseRecordUpdate,
    StudentFinancialSummary,
    StudentFundingRecordCreate,
    StudentFundingRecordResponse,
    StudentFundingRecordUpdate,
    StudentLiquidityRecordCreate,
    StudentLiquidityRecordUpdate,
    StudentLiquidityRecordResponse,
    StudentProfileCreate,
    StudentProfileUpdate,
)
from app.services.audit import AuditService
from app.services.exceptions import (
    AuthorizationError,
    DuplicateEntityError,
    EntityNotFoundError,
    ValidationError,
)

# Material fields whose modification invalidates any prior verification status
FUNDING_MATERIAL_FIELDS: Set[str] = {
    "source_type",
    "provider_or_source",
    "support_category",
    "amount",
    "frequency",
    "start_date",
    "end_date",
    "payment_status",
    "payment_regularity",
    "expected_continuity",
    "evidence_reference",
    "evidence_provenance",
    "is_active",
}

EXPENSE_MATERIAL_FIELDS: Set[str] = {
    "category",
    "description",
    "amount",
    "frequency",
    "is_debt_obligation",
    "evidence_reference",
    "evidence_provenance",
}

LIQUIDITY_MATERIAL_FIELDS: Set[str] = {
    "reserve_type",
    "description",
    "balance",
    "as_of_date",
    "evidence_reference",
    "evidence_provenance",
}


class StudentService:
    """Business logic for student academic profiles and financial evidence."""

    def __init__(self, db: Session, audit_service: Optional[AuditService] = None) -> None:
        self.db = db
        self.audit_service = audit_service or AuditService(db=db)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def get_applicant_profile(self, applicant_profile_id: Union[uuid.UUID, str]) -> ApplicantProfile:
        profile = (
            self.db.query(ApplicantProfile)
            .filter(ApplicantProfile.id == uuid.UUID(str(applicant_profile_id)))
            .first()
        )
        if not profile:
            raise EntityNotFoundError(f"ApplicantProfile '{applicant_profile_id}' not found.")
        return profile

    def get_student_profile(self, student_profile_id: Union[uuid.UUID, str]) -> StudentProfile:
        sp = (
            self.db.query(StudentProfile)
            .filter(StudentProfile.id == uuid.UUID(str(student_profile_id)))
            .first()
        )
        if not sp:
            raise EntityNotFoundError(f"StudentProfile '{student_profile_id}' not found.")
        return sp

    def get_student_profile_by_applicant(
        self, applicant_profile_id: Union[uuid.UUID, str]
    ) -> Optional[StudentProfile]:
        return (
            self.db.query(StudentProfile)
            .filter(StudentProfile.applicant_profile_id == uuid.UUID(str(applicant_profile_id)))
            .first()
        )

    def get_student_profile_by_user_id(self, user_id: Union[uuid.UUID, str]) -> Optional[StudentProfile]:
        return (
            self.db.query(StudentProfile)
            .join(ApplicantProfile, ApplicantProfile.id == StudentProfile.applicant_profile_id)
            .filter(ApplicantProfile.user_id == uuid.UUID(str(user_id)))
            .first()
        )

    def _safe_audit(
        self,
        action: str,
        user_id: Optional[uuid.UUID],
        entity_type: str = "StudentProfile",
        entity_id: Optional[uuid.UUID] = None,
        details: Optional[dict] = None,
    ) -> None:
        try:
            self.audit_service.record_event(
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                user_id=user_id,
                outcome=AuditOutcome.SUCCESS,
                metadata=details or {},
                commit=False,
            )
        except Exception:
            pass

    def _sanitize_applicant_provenance(
        self, provenance: Optional[EvidenceProvenance]
    ) -> EvidenceProvenance:
        """Applicants cannot mark their own records as INDEPENDENTLY_VERIFIED."""
        if provenance is None:
            return EvidenceProvenance.SELF_DECLARED
        if provenance == EvidenceProvenance.INDEPENDENTLY_VERIFIED:
            raise ValidationError(
                "Self-submitted records cannot be marked INDEPENDENTLY_VERIFIED. "
                "Upload a document reference or await reviewer verification."
            )
        return provenance

    def _assert_reviewer_or_admin(self, actor_role: Optional[UserRole]) -> None:
        if not isinstance(actor_role, UserRole) or actor_role not in (UserRole.REVIEWER, UserRole.ADMIN):
            raise AuthorizationError(
                "Explicitly authenticated REVIEWER or ADMIN role is required to verify or reject student evidence."
            )

    def _has_material_change(
        self,
        record: Any,
        updates: dict,
        material_fields: Set[str],
    ) -> bool:
        for field in material_fields:
            if field in updates and getattr(record, field, None) != updates[field]:
                return True
        return False

    def _invalidate_verification(self, record: Any, updates: dict) -> bool:
        """Reset verification status and downgrade INDEPENDENTLY_VERIFIED provenance."""
        previous_status = record.verification_status
        was_verified = previous_status in (
            VerificationStatus.VERIFIED,
            VerificationStatus.REJECTED,
            VerificationStatus.PENDING_REVIEW,
        )
        record.verification_status = VerificationStatus.UNVERIFIED
        record.reviewer_notes = None
        # Never allow an edited record to retain INDEPENDENTLY_VERIFIED provenance
        if record.evidence_provenance == EvidenceProvenance.INDEPENDENTLY_VERIFIED and "evidence_provenance" not in updates:
            has_ref = bool(updates.get("evidence_reference", record.evidence_reference))
            record.evidence_provenance = (
                EvidenceProvenance.DOCUMENT_UPLOADED if has_ref else EvidenceProvenance.SELF_DECLARED
            )
        return was_verified

    def _apply_verification(
        self,
        record: Any,
        update: RecordVerificationUpdate,
        reviewer_user_id: uuid.UUID,
        reviewer_role: Optional[UserRole],
        kind: str,
    ) -> Any:
        self._assert_reviewer_or_admin(reviewer_role)
        previous_status = record.verification_status.value if record.verification_status else None
        record.verification_status = update.verification_status
        record.reviewer_notes = update.reviewer_notes

        if update.verification_status == VerificationStatus.VERIFIED:
            record.evidence_provenance = EvidenceProvenance.INDEPENDENTLY_VERIFIED
        elif (
            update.verification_status in (VerificationStatus.REJECTED, VerificationStatus.UNVERIFIED)
            and record.evidence_provenance == EvidenceProvenance.INDEPENDENTLY_VERIFIED
        ):
            record.evidence_provenance = (
                EvidenceProvenance.DOCUMENT_UPLOADED
                if record.evidence_reference
                else EvidenceProvenance.SELF_DECLARED
            )

        self.db.add(record)
        self._safe_audit(
            AuditAction.STUDENT_FINANCIAL_RECORD_UPDATED,
            user_id=reviewer_user_id,
            entity_type=f"Student{kind.capitalize()}Record",
            entity_id=record.id,
            details={
                "kind": f"{kind}_verify",
                "record_id": str(record.id),
                "previous_status": previous_status,
                "new_status": update.verification_status.value,
                "reviewer_notes": update.reviewer_notes,
                "reviewed_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        self.db.commit()
        self.db.refresh(record)
        return record

    # ------------------------------------------------------------------
    # Student Profile CRUD
    # ------------------------------------------------------------------

    def create_student_profile(
        self,
        data: StudentProfileCreate,
        user_id: uuid.UUID,
        applicant_profile_id: Optional[uuid.UUID] = None,
    ) -> StudentProfile:
        target_ap_id = applicant_profile_id or data.applicant_profile_id
        if target_ap_id:
            ap = self.get_applicant_profile(target_ap_id)
        else:
            ap = (
                self.db.query(ApplicantProfile)
                .filter(ApplicantProfile.user_id == user_id)
                .first()
            )
            if not ap:
                ap = ApplicantProfile(
                    user_id=user_id,
                    applicant_segment=ApplicantSegment.STUDENT,
                    gig_work_type=None,
                    business_or_loan_purpose="Student Credit Assessment",
                )
                self.db.add(ap)
                self.db.flush()

        if ap.applicant_segment != ApplicantSegment.STUDENT:
            ap.applicant_segment = ApplicantSegment.STUDENT
            self.db.add(ap)

        existing = self.get_student_profile_by_applicant(ap.id)
        if existing:
            raise DuplicateEntityError(f"StudentProfile already exists for applicant '{ap.id}'.")

        payload = data.model_dump(exclude={"applicant_profile_id"})
        sp = StudentProfile(applicant_profile_id=ap.id, **payload)
        self.db.add(sp)
        self._safe_audit(
            AuditAction.STUDENT_PROFILE_CREATED,
            user_id=user_id,
            entity_id=ap.id,
            details={"applicant_profile_id": str(ap.id), "institution": sp.institution_name},
        )
        self.db.commit()
        self.db.refresh(sp)
        return sp

    def update_student_profile(
        self,
        student_profile_id: Union[uuid.UUID, str],
        data: StudentProfileUpdate,
        actor_user_id: uuid.UUID,
    ) -> StudentProfile:
        sp = self.get_student_profile(student_profile_id)
        updates = data.model_dump(exclude_unset=True)
        for key, value in updates.items():
            setattr(sp, key, value)
        self.db.add(sp)
        self._safe_audit(
            AuditAction.STUDENT_PROFILE_UPDATED,
            user_id=actor_user_id,
            entity_id=sp.id,
            details={"student_profile_id": str(sp.id), "fields": sorted(updates.keys())},
        )
        self.db.commit()
        self.db.refresh(sp)
        return sp

    # ------------------------------------------------------------------
    # Funding Records CRUD + Reviewer Verification
    # ------------------------------------------------------------------

    def list_funding_records(self, student_profile_id: uuid.UUID) -> List[StudentFundingRecord]:
        return (
            self.db.query(StudentFundingRecord)
            .filter(StudentFundingRecord.student_profile_id == student_profile_id)
            .order_by(StudentFundingRecord.created_at.desc())
            .all()
        )

    def create_funding_record(
        self,
        student_profile_id: uuid.UUID,
        data: StudentFundingRecordCreate,
        actor_user_id: uuid.UUID,
    ) -> StudentFundingRecord:
        sp = self.get_student_profile(student_profile_id)
        payload = data.model_dump()
        payload["evidence_provenance"] = self._sanitize_applicant_provenance(
            payload.get("evidence_provenance")
        )
        rec = StudentFundingRecord(
            student_profile_id=sp.id,
            verification_status=VerificationStatus.UNVERIFIED,
            **payload,
        )
        self.db.add(rec)
        self._safe_audit(
            AuditAction.STUDENT_FINANCIAL_RECORD_CREATED,
            user_id=actor_user_id,
            entity_type="StudentFundingRecord",
            details={"kind": "funding", "source_type": rec.source_type.value},
        )
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def update_funding_record(
        self,
        record_id: uuid.UUID,
        data: StudentFundingRecordUpdate,
        actor_user_id: uuid.UUID,
    ) -> StudentFundingRecord:
        rec = self.db.query(StudentFundingRecord).filter(StudentFundingRecord.id == record_id).first()
        if not rec:
            raise EntityNotFoundError(f"StudentFundingRecord '{record_id}' not found.")
        updates = data.model_dump(exclude_unset=True)
        if "evidence_provenance" in updates:
            updates["evidence_provenance"] = self._sanitize_applicant_provenance(
                updates["evidence_provenance"]
            )
        start = updates.get("start_date", rec.start_date)
        end = updates.get("end_date", rec.end_date)
        if start and end and end < start:
            raise ValidationError("end_date cannot be earlier than start_date.")

        material_changed = self._has_material_change(rec, updates, FUNDING_MATERIAL_FIELDS)
        prev_status = rec.verification_status.value if rec.verification_status else None
        invalidated = False
        if material_changed:
            invalidated = self._invalidate_verification(rec, updates)

        for k, v in updates.items():
            setattr(rec, k, v)
        self.db.add(rec)
        self._safe_audit(
            AuditAction.STUDENT_FINANCIAL_RECORD_UPDATED,
            user_id=actor_user_id,
            entity_type="StudentFundingRecord",
            entity_id=rec.id,
            details={
                "kind": "funding",
                "record_id": str(rec.id),
                "changed_fields": sorted(updates.keys()),
                "verification_invalidated": invalidated,
                "previous_status": prev_status,
                "new_status": rec.verification_status.value,
            },
        )
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def delete_funding_record(self, record_id: uuid.UUID, actor_user_id: uuid.UUID) -> None:
        rec = self.db.query(StudentFundingRecord).filter(StudentFundingRecord.id == record_id).first()
        if not rec:
            raise EntityNotFoundError(f"StudentFundingRecord '{record_id}' not found.")
        self.db.delete(rec)
        self._safe_audit(
            AuditAction.STUDENT_FINANCIAL_RECORD_DELETED,
            user_id=actor_user_id,
            entity_type="StudentFundingRecord",
            entity_id=record_id,
            details={"kind": "funding", "record_id": str(record_id)},
        )
        self.db.commit()

    def verify_funding_record(
        self,
        record_id: uuid.UUID,
        update: RecordVerificationUpdate,
        reviewer_user_id: uuid.UUID,
        reviewer_role: Optional[UserRole] = None,
    ) -> StudentFundingRecord:
        self._assert_reviewer_or_admin(reviewer_role)
        rec = self.db.query(StudentFundingRecord).filter(StudentFundingRecord.id == record_id).first()
        if not rec:
            raise EntityNotFoundError(f"StudentFundingRecord '{record_id}' not found.")
        return self._apply_verification(rec, update, reviewer_user_id, reviewer_role, kind="funding")

    # ------------------------------------------------------------------
    # Expense & Obligation Records CRUD + Reviewer Verification
    # ------------------------------------------------------------------

    def list_expense_records(self, student_profile_id: uuid.UUID) -> List[StudentExpenseRecord]:
        return (
            self.db.query(StudentExpenseRecord)
            .filter(StudentExpenseRecord.student_profile_id == student_profile_id)
            .order_by(StudentExpenseRecord.created_at.desc())
            .all()
        )

    def create_expense_record(
        self,
        student_profile_id: uuid.UUID,
        data: StudentExpenseRecordCreate,
        actor_user_id: uuid.UUID,
    ) -> StudentExpenseRecord:
        sp = self.get_student_profile(student_profile_id)
        payload = data.model_dump()
        payload["evidence_provenance"] = self._sanitize_applicant_provenance(
            payload.get("evidence_provenance")
        )
        rec = StudentExpenseRecord(
            student_profile_id=sp.id,
            verification_status=VerificationStatus.UNVERIFIED,
            **payload,
        )
        self.db.add(rec)
        self._safe_audit(
            AuditAction.STUDENT_FINANCIAL_RECORD_CREATED,
            user_id=actor_user_id,
            entity_type="StudentExpenseRecord",
            details={"kind": "expense", "category": rec.category.value},
        )
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def update_expense_record(
        self,
        record_id: uuid.UUID,
        data: StudentExpenseRecordUpdate,
        actor_user_id: uuid.UUID,
    ) -> StudentExpenseRecord:
        rec = self.db.query(StudentExpenseRecord).filter(StudentExpenseRecord.id == record_id).first()
        if not rec:
            raise EntityNotFoundError(f"StudentExpenseRecord '{record_id}' not found.")
        updates = data.model_dump(exclude_unset=True)
        if "evidence_provenance" in updates:
            updates["evidence_provenance"] = self._sanitize_applicant_provenance(
                updates["evidence_provenance"]
            )
        material_changed = self._has_material_change(rec, updates, EXPENSE_MATERIAL_FIELDS)
        prev_status = rec.verification_status.value if rec.verification_status else None
        invalidated = False
        if material_changed:
            invalidated = self._invalidate_verification(rec, updates)

        for k, v in updates.items():
            setattr(rec, k, v)
        self.db.add(rec)
        self._safe_audit(
            AuditAction.STUDENT_FINANCIAL_RECORD_UPDATED,
            user_id=actor_user_id,
            entity_type="StudentExpenseRecord",
            entity_id=rec.id,
            details={
                "kind": "expense",
                "record_id": str(rec.id),
                "changed_fields": sorted(updates.keys()),
                "verification_invalidated": invalidated,
                "previous_status": prev_status,
                "new_status": rec.verification_status.value,
            },
        )
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def delete_expense_record(self, record_id: uuid.UUID, actor_user_id: uuid.UUID) -> None:
        rec = self.db.query(StudentExpenseRecord).filter(StudentExpenseRecord.id == record_id).first()
        if not rec:
            raise EntityNotFoundError(f"StudentExpenseRecord '{record_id}' not found.")
        self.db.delete(rec)
        self._safe_audit(
            AuditAction.STUDENT_FINANCIAL_RECORD_DELETED,
            user_id=actor_user_id,
            entity_type="StudentExpenseRecord",
            entity_id=record_id,
            details={"kind": "expense", "record_id": str(record_id)},
        )
        self.db.commit()

    def verify_expense_record(
        self,
        record_id: uuid.UUID,
        update: RecordVerificationUpdate,
        reviewer_user_id: uuid.UUID,
        reviewer_role: Optional[UserRole] = None,
    ) -> StudentExpenseRecord:
        self._assert_reviewer_or_admin(reviewer_role)
        rec = self.db.query(StudentExpenseRecord).filter(StudentExpenseRecord.id == record_id).first()
        if not rec:
            raise EntityNotFoundError(f"StudentExpenseRecord '{record_id}' not found.")
        return self._apply_verification(rec, update, reviewer_user_id, reviewer_role, kind="expense")

    # ------------------------------------------------------------------
    # Liquidity / Savings Records CRUD + Reviewer Verification
    # ------------------------------------------------------------------

    def list_liquidity_records(self, student_profile_id: uuid.UUID) -> List[StudentLiquidityRecord]:
        return (
            self.db.query(StudentLiquidityRecord)
            .filter(StudentLiquidityRecord.student_profile_id == student_profile_id)
            .order_by(StudentLiquidityRecord.created_at.desc())
            .all()
        )

    def create_liquidity_record(
        self,
        student_profile_id: uuid.UUID,
        data: StudentLiquidityRecordCreate,
        actor_user_id: uuid.UUID,
    ) -> StudentLiquidityRecord:
        sp = self.get_student_profile(student_profile_id)
        payload = data.model_dump()
        payload["evidence_provenance"] = self._sanitize_applicant_provenance(
            payload.get("evidence_provenance")
        )
        rec = StudentLiquidityRecord(
            student_profile_id=sp.id,
            verification_status=VerificationStatus.UNVERIFIED,
            **payload,
        )
        self.db.add(rec)
        self._safe_audit(
            AuditAction.STUDENT_FINANCIAL_RECORD_CREATED,
            user_id=actor_user_id,
            entity_type="StudentLiquidityRecord",
            details={"kind": "liquidity", "reserve_type": rec.reserve_type.value},
        )
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def update_liquidity_record(
        self,
        record_id: uuid.UUID,
        data: StudentLiquidityRecordUpdate,
        actor_user_id: uuid.UUID,
    ) -> StudentLiquidityRecord:
        rec = self.db.query(StudentLiquidityRecord).filter(StudentLiquidityRecord.id == record_id).first()
        if not rec:
            raise EntityNotFoundError(f"StudentLiquidityRecord '{record_id}' not found.")
        updates = data.model_dump(exclude_unset=True)
        if "evidence_provenance" in updates:
            updates["evidence_provenance"] = self._sanitize_applicant_provenance(
                updates["evidence_provenance"]
            )
        material_changed = self._has_material_change(rec, updates, LIQUIDITY_MATERIAL_FIELDS)
        prev_status = rec.verification_status.value if rec.verification_status else None
        invalidated = False
        if material_changed:
            invalidated = self._invalidate_verification(rec, updates)

        for k, v in updates.items():
            setattr(rec, k, v)
        self.db.add(rec)
        self._safe_audit(
            AuditAction.STUDENT_FINANCIAL_RECORD_UPDATED,
            user_id=actor_user_id,
            entity_type="StudentLiquidityRecord",
            entity_id=rec.id,
            details={
                "kind": "liquidity",
                "record_id": str(rec.id),
                "changed_fields": sorted(updates.keys()),
                "verification_invalidated": invalidated,
                "previous_status": prev_status,
                "new_status": rec.verification_status.value,
            },
        )
        self.db.commit()
        self.db.refresh(rec)
        return rec

    def delete_liquidity_record(self, record_id: uuid.UUID, actor_user_id: uuid.UUID) -> None:
        rec = self.db.query(StudentLiquidityRecord).filter(StudentLiquidityRecord.id == record_id).first()
        if not rec:
            raise EntityNotFoundError(f"StudentLiquidityRecord '{record_id}' not found.")
        self.db.delete(rec)
        self._safe_audit(
            AuditAction.STUDENT_FINANCIAL_RECORD_DELETED,
            user_id=actor_user_id,
            entity_type="StudentLiquidityRecord",
            entity_id=record_id,
            details={"kind": "liquidity", "record_id": str(record_id)},
        )
        self.db.commit()

    def verify_liquidity_record(
        self,
        record_id: uuid.UUID,
        update: RecordVerificationUpdate,
        reviewer_user_id: uuid.UUID,
        reviewer_role: Optional[UserRole] = None,
    ) -> StudentLiquidityRecord:
        self._assert_reviewer_or_admin(reviewer_role)
        rec = self.db.query(StudentLiquidityRecord).filter(StudentLiquidityRecord.id == record_id).first()
        if not rec:
            raise EntityNotFoundError(f"StudentLiquidityRecord '{record_id}' not found.")
        return self._apply_verification(rec, update, reviewer_user_id, reviewer_role, kind="liquidity")

    # ------------------------------------------------------------------
    # Financial Summary & Unified Dossier
    # ------------------------------------------------------------------

    def get_financial_summary(self, student_profile_id: uuid.UUID) -> StudentFinancialSummary:
        sp = self.get_student_profile(student_profile_id)
        funding = self.list_funding_records(sp.id)
        expenses = self.list_expense_records(sp.id)
        liquidity = self.list_liquidity_records(sp.id)
        raw = compute_student_financial_summary(
            sp,
            funding,
            expenses,
            liquidity,
            max_liquidity_age_days=settings.MAX_LIQUIDITY_EVIDENCE_AGE_DAYS,
        )
        raw.pop("funding_continuity_score", None)
        return StudentFinancialSummary(**raw)

    def get_dossier_by_applicant(
        self,
        applicant_profile_id: uuid.UUID,
        include_reviewer_notes: bool = True,
    ) -> StudentDossierResponse:
        ap = self.get_applicant_profile(applicant_profile_id)
        sp = self.get_student_profile_by_applicant(ap.id)
        if not sp:
            raise EntityNotFoundError(
                f"StudentProfile for applicant '{applicant_profile_id}' not found."
            )
        funding = self.list_funding_records(sp.id)
        expenses = self.list_expense_records(sp.id)
        liquidity = self.list_liquidity_records(sp.id)
        summary_raw = compute_student_financial_summary(
            sp,
            funding,
            expenses,
            liquidity,
            max_liquidity_age_days=settings.MAX_LIQUIDITY_EVIDENCE_AGE_DAYS,
        )
        summary_raw.pop("funding_continuity_score", None)

        f_resp = [StudentFundingRecordResponse.model_validate(r) for r in funding]
        e_resp = [StudentExpenseRecordResponse.model_validate(r) for r in expenses]
        l_resp = [StudentLiquidityRecordResponse.model_validate(r) for r in liquidity]

        if not include_reviewer_notes:
            for item in (*f_resp, *e_resp, *l_resp):
                item.reviewer_notes = None

        return StudentDossierResponse(
            applicant_profile_id=ap.id,
            user_id=ap.user_id,
            applicant_segment=ap.applicant_segment.value,
            student_profile=sp,
            funding_records=f_resp,
            expense_records=e_resp,
            liquidity_records=l_resp,
            financial_summary=StudentFinancialSummary(**summary_raw),
        )
