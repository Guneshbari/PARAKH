"""Service layer for student profiles, financial records, summaries, and dossiers."""
import uuid
from typing import List, Optional, Union

from sqlalchemy.orm import Session

from app.assessment.student_engine import compute_student_financial_summary
from app.core.audit_events import AuditAction, AuditOutcome
from app.models.applicant import ApplicantProfile, ApplicantSegment
from app.models.student import (
    EvidenceProvenance,
    StudentExpenseRecord,
    StudentFundingRecord,
    StudentLiquidityRecord,
    StudentProfile,
    VerificationStatus,
)
from app.schemas.student import (
    RecordVerificationUpdate,
    StudentDossierResponse,
    StudentExpenseRecordCreate,
    StudentExpenseRecordUpdate,
    StudentFinancialSummary,
    StudentFundingRecordCreate,
    StudentFundingRecordUpdate,
    StudentLiquidityRecordCreate,
    StudentLiquidityRecordUpdate,
    StudentProfileCreate,
    StudentProfileUpdate,
)
from app.services.audit import AuditService
from app.services.exceptions import DuplicateEntityError, EntityNotFoundError, ValidationError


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

        # Mark applicant profile as STUDENT if creating a student profile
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
            details={"student_profile_id": str(sp.id), "fields": sorted(updates.keys())},
        )
        self.db.commit()
        self.db.refresh(sp)
        return sp

    # ------------------------------------------------------------------
    # Funding Records CRUD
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
            # Reset verification when evidence changes
            rec.verification_status = VerificationStatus.UNVERIFIED
        if updates.get("start_date") or updates.get("end_date"):
            start = updates.get("start_date", rec.start_date)
            end = updates.get("end_date", rec.end_date)
            if start and end and end < start:
                raise ValidationError("end_date cannot be earlier than start_date.")
        for k, v in updates.items():
            setattr(rec, k, v)
        self.db.add(rec)
        self._safe_audit(
            AuditAction.STUDENT_FINANCIAL_RECORD_UPDATED,
            user_id=actor_user_id,
            details={"kind": "funding", "record_id": str(rec.id)},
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
            details={"kind": "funding", "record_id": str(record_id)},
        )
        self.db.commit()

    def verify_funding_record(
        self,
        record_id: uuid.UUID,
        update: RecordVerificationUpdate,
        reviewer_user_id: uuid.UUID,
    ) -> StudentFundingRecord:
        rec = self.db.query(StudentFundingRecord).filter(StudentFundingRecord.id == record_id).first()
        if not rec:
            raise EntityNotFoundError(f"StudentFundingRecord '{record_id}' not found.")
        rec.verification_status = update.verification_status
        rec.reviewer_notes = update.reviewer_notes
        if update.verification_status == VerificationStatus.VERIFIED:
            rec.evidence_provenance = EvidenceProvenance.INDEPENDENTLY_VERIFIED
        self.db.add(rec)
        self._safe_audit(
            AuditAction.STUDENT_FINANCIAL_RECORD_UPDATED,
            user_id=reviewer_user_id,
            details={"kind": "funding_verify", "record_id": str(rec.id), "status": update.verification_status.value},
        )
        self.db.commit()
        self.db.refresh(rec)
        return rec

    # ------------------------------------------------------------------
    # Expense & Obligation Records CRUD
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
            rec.verification_status = VerificationStatus.UNVERIFIED
        for k, v in updates.items():
            setattr(rec, k, v)
        self.db.add(rec)
        self._safe_audit(
            AuditAction.STUDENT_FINANCIAL_RECORD_UPDATED,
            user_id=actor_user_id,
            details={"kind": "expense", "record_id": str(rec.id)},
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
            details={"kind": "expense", "record_id": str(record_id)},
        )
        self.db.commit()

    # ------------------------------------------------------------------
    # Liquidity / Savings Records CRUD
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
            rec.verification_status = VerificationStatus.UNVERIFIED
        for k, v in updates.items():
            setattr(rec, k, v)
        self.db.add(rec)
        self._safe_audit(
            AuditAction.STUDENT_FINANCIAL_RECORD_UPDATED,
            user_id=actor_user_id,
            details={"kind": "liquidity", "record_id": str(rec.id)},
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
            details={"kind": "liquidity", "record_id": str(record_id)},
        )
        self.db.commit()

    # ------------------------------------------------------------------
    # Financial Summary & Dossier
    # ------------------------------------------------------------------

    def get_financial_summary(self, student_profile_id: uuid.UUID) -> StudentFinancialSummary:
        sp = self.get_student_profile(student_profile_id)
        funding = self.list_funding_records(sp.id)
        expenses = self.list_expense_records(sp.id)
        liquidity = self.list_liquidity_records(sp.id)
        raw = compute_student_financial_summary(sp, funding, expenses, liquidity)
        raw.pop("funding_continuity_score", None)
        return StudentFinancialSummary(**raw)

    def get_dossier_by_applicant(self, applicant_profile_id: uuid.UUID) -> StudentDossierResponse:
        ap = self.get_applicant_profile(applicant_profile_id)
        sp = self.get_student_profile_by_applicant(ap.id)
        if not sp:
            raise EntityNotFoundError(
                f"StudentProfile for applicant '{applicant_profile_id}' not found."
            )
        funding = self.list_funding_records(sp.id)
        expenses = self.list_expense_records(sp.id)
        liquidity = self.list_liquidity_records(sp.id)
        summary_raw = compute_student_financial_summary(sp, funding, expenses, liquidity)
        summary_raw.pop("funding_continuity_score", None)

        return StudentDossierResponse(
            applicant_profile_id=ap.id,
            user_id=ap.user_id,
            applicant_segment=ap.applicant_segment.value,
            student_profile=sp,
            funding_records=funding,
            expense_records=expenses,
            liquidity_records=liquidity,
            financial_summary=StudentFinancialSummary(**summary_raw),
        )
