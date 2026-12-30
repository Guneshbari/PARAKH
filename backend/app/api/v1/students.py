"""Student profile, financial records, summary, and dossier API routes."""
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user, get_db
from app.core.audit_events import AuditAction, AuditOutcome
from app.services.audit import AuditService
from app.models.student import (
    StudentExpenseRecord,
    StudentFundingRecord,
    StudentLiquidityRecord,
    StudentProfile,
)
from app.models.user import User, UserRole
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
    StudentLiquidityRecordResponse,
    StudentLiquidityRecordUpdate,
    StudentProfileCreate,
    StudentProfileResponse,
    StudentProfileUpdate,
)
from app.services.exceptions import EntityNotFoundError
from app.services.student import StudentService

router = APIRouter(prefix="/students", tags=["students"])


def get_student_service(db: Session = Depends(get_db)) -> StudentService:
    return StudentService(db=db)


def _record_student_access_denied(
    student_service: StudentService,
    student_profile: StudentProfile,
    current_user: User,
    action: AuditAction,
    reason: str,
) -> None:
    try:
        AuditService(db=student_service.db).record_event(
            action=action,
            entity_type="StudentProfile",
            entity_id=str(student_profile.id),
            user_id=current_user.id,
            actor_role=current_user.role,
            outcome=AuditOutcome.DENIED,
            metadata={"reason": reason},
            commit=True,
        )
    except Exception:
        pass


def _assert_student_owner_or_staff(
    student_service: StudentService,
    student_profile: StudentProfile,
    current_user: User,
    allow_reviewers: bool = True,
) -> None:
    if current_user.role == UserRole.ADMIN:
        return
    if current_user.role == UserRole.REVIEWER:
        if allow_reviewers:
            return
        _record_student_access_denied(
            student_service,
            student_profile,
            current_user,
            AuditAction.ACCESS_DENIED,
            "Reviewers cannot modify applicant student records.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: reviewers cannot modify applicant student records.",
        )
    ap = student_service.get_applicant_profile(student_profile.applicant_profile_id)
    if ap.user_id != current_user.id:
        _record_student_access_denied(
            student_service,
            student_profile,
            current_user,
            AuditAction.OWNERSHIP_VIOLATION,
            "Cannot access another student's profile or records.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: cannot access another student's profile or records.",
        )


# ---------------------------------------------------------------------------
# Student Academic Profile Endpoints
# ---------------------------------------------------------------------------

@router.post(
    "/profile",
    response_model=StudentProfileResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Student Profile",
)
def create_student_profile(
    profile_in: StudentProfileCreate,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> StudentProfileResponse:
    if current_user.role == UserRole.REVIEWER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Reviewers cannot create student profiles.",
        )
    if profile_in.applicant_profile_id and current_user.role == UserRole.APPLICANT:
        ap = student_service.get_applicant_profile(profile_in.applicant_profile_id)
        if ap.user_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: cannot create student profile for another applicant.",
            )
    sp = student_service.create_student_profile(profile_in, user_id=current_user.id)
    return StudentProfileResponse.model_validate(sp)


@router.get(
    "/profile/me",
    response_model=StudentProfileResponse,
    summary="Get Current User's Student Profile",
)
def get_my_student_profile(
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> StudentProfileResponse:
    sp = student_service.get_student_profile_by_user_id(current_user.id)
    if not sp:
        raise EntityNotFoundError("StudentProfile not found for the current user.")
    return StudentProfileResponse.model_validate(sp)


@router.get(
    "/profile/{student_profile_id}",
    response_model=StudentProfileResponse,
    summary="Get Student Profile by ID",
)
def get_student_profile(
    student_profile_id: UUID,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> StudentProfileResponse:
    sp = student_service.get_student_profile(student_profile_id)
    _assert_student_owner_or_staff(student_service, sp, current_user, allow_reviewers=True)
    return StudentProfileResponse.model_validate(sp)


@router.patch(
    "/profile/{student_profile_id}",
    response_model=StudentProfileResponse,
    summary="Update Student Profile",
)
def update_student_profile(
    student_profile_id: UUID,
    profile_update: StudentProfileUpdate,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> StudentProfileResponse:
    sp = student_service.get_student_profile(student_profile_id)
    _assert_student_owner_or_staff(student_service, sp, current_user, allow_reviewers=False)
    updated = student_service.update_student_profile(student_profile_id, profile_update, current_user.id)
    return StudentProfileResponse.model_validate(updated)


# ---------------------------------------------------------------------------
# Financial Summary & Unified Dossier
# ---------------------------------------------------------------------------

@router.get(
    "/profile/{student_profile_id}/summary",
    response_model=StudentFinancialSummary,
    summary="Get Student Financial Summary",
)
def get_student_financial_summary(
    student_profile_id: UUID,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> StudentFinancialSummary:
    sp = student_service.get_student_profile(student_profile_id)
    _assert_student_owner_or_staff(student_service, sp, current_user, allow_reviewers=True)
    return student_service.get_financial_summary(student_profile_id)


@router.get(
    "/dossier/{applicant_profile_id}",
    response_model=StudentDossierResponse,
    summary="Get Student Dossier by Applicant Profile ID",
)
def get_student_dossier(
    applicant_profile_id: UUID,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> StudentDossierResponse:
    ap = student_service.get_applicant_profile(applicant_profile_id)
    if current_user.role == UserRole.APPLICANT and ap.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: cannot view another student's dossier.",
        )
    return student_service.get_dossier_by_applicant(
        applicant_profile_id,
        include_reviewer_notes=(current_user.role in (UserRole.REVIEWER, UserRole.ADMIN)),
    )


# ---------------------------------------------------------------------------
# Funding Records CRUD + Reviewer Verification
# ---------------------------------------------------------------------------

@router.get(
    "/profile/{student_profile_id}/funding",
    response_model=List[StudentFundingRecordResponse],
    summary="List Student Funding Records",
)
def list_funding_records(
    student_profile_id: UUID,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> List[StudentFundingRecordResponse]:
    sp = student_service.get_student_profile(student_profile_id)
    _assert_student_owner_or_staff(student_service, sp, current_user, allow_reviewers=True)
    items = [StudentFundingRecordResponse.model_validate(r) for r in student_service.list_funding_records(sp.id)]
    if current_user.role == UserRole.APPLICANT:
        for item in items:
            item.reviewer_notes = None
    return items


@router.post(
    "/profile/{student_profile_id}/funding",
    response_model=StudentFundingRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Student Funding Record",
)
def create_funding_record(
    student_profile_id: UUID,
    payload: StudentFundingRecordCreate,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> StudentFundingRecordResponse:
    sp = student_service.get_student_profile(student_profile_id)
    _assert_student_owner_or_staff(student_service, sp, current_user, allow_reviewers=False)
    rec = student_service.create_funding_record(sp.id, payload, current_user.id)
    return StudentFundingRecordResponse.model_validate(rec)


@router.patch(
    "/funding/{record_id}",
    response_model=StudentFundingRecordResponse,
    summary="Update Student Funding Record",
)
def update_funding_record(
    record_id: UUID,
    payload: StudentFundingRecordUpdate,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> StudentFundingRecordResponse:
    rec = student_service.db.query(StudentFundingRecord).filter(StudentFundingRecord.id == record_id).first()
    if not rec:
        raise EntityNotFoundError(f"StudentFundingRecord '{record_id}' not found.")
    sp = student_service.get_student_profile(rec.student_profile_id)
    _assert_student_owner_or_staff(student_service, sp, current_user, allow_reviewers=False)
    updated = student_service.update_funding_record(record_id, payload, current_user.id)
    resp = StudentFundingRecordResponse.model_validate(updated)
    if current_user.role == UserRole.APPLICANT:
        resp.reviewer_notes = None
    return resp


@router.delete(
    "/funding/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Student Funding Record",
)
def delete_funding_record(
    record_id: UUID,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> None:
    rec = student_service.db.query(StudentFundingRecord).filter(StudentFundingRecord.id == record_id).first()
    if not rec:
        raise EntityNotFoundError(f"StudentFundingRecord '{record_id}' not found.")
    sp = student_service.get_student_profile(rec.student_profile_id)
    _assert_student_owner_or_staff(student_service, sp, current_user, allow_reviewers=False)
    student_service.delete_funding_record(record_id, current_user.id)


@router.patch(
    "/funding/{record_id}/verify",
    response_model=StudentFundingRecordResponse,
    summary="Verify Student Funding Record (Reviewer/Admin)",
)
def verify_funding_record(
    record_id: UUID,
    payload: RecordVerificationUpdate,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> StudentFundingRecordResponse:
    if current_user.role not in (UserRole.REVIEWER, UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only reviewers and administrators can verify financial records.",
        )
    updated = student_service.verify_funding_record(
        record_id, payload, current_user.id, reviewer_role=current_user.role
    )
    return StudentFundingRecordResponse.model_validate(updated)


# ---------------------------------------------------------------------------
# Expense & Obligation Records CRUD
# ---------------------------------------------------------------------------

@router.get(
    "/profile/{student_profile_id}/expenses",
    response_model=List[StudentExpenseRecordResponse],
    summary="List Student Expense Records",
)
def list_expense_records(
    student_profile_id: UUID,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> List[StudentExpenseRecordResponse]:
    sp = student_service.get_student_profile(student_profile_id)
    _assert_student_owner_or_staff(student_service, sp, current_user, allow_reviewers=True)
    items = [StudentExpenseRecordResponse.model_validate(r) for r in student_service.list_expense_records(sp.id)]
    if current_user.role == UserRole.APPLICANT:
        for item in items:
            item.reviewer_notes = None
    return items


@router.post(
    "/profile/{student_profile_id}/expenses",
    response_model=StudentExpenseRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Student Expense Record",
)
def create_expense_record(
    student_profile_id: UUID,
    payload: StudentExpenseRecordCreate,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> StudentExpenseRecordResponse:
    sp = student_service.get_student_profile(student_profile_id)
    _assert_student_owner_or_staff(student_service, sp, current_user, allow_reviewers=False)
    rec = student_service.create_expense_record(sp.id, payload, current_user.id)
    return StudentExpenseRecordResponse.model_validate(rec)


@router.patch(
    "/expenses/{record_id}",
    response_model=StudentExpenseRecordResponse,
    summary="Update Student Expense Record",
)
def update_expense_record(
    record_id: UUID,
    payload: StudentExpenseRecordUpdate,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> StudentExpenseRecordResponse:
    rec = student_service.db.query(StudentExpenseRecord).filter(StudentExpenseRecord.id == record_id).first()
    if not rec:
        raise EntityNotFoundError(f"StudentExpenseRecord '{record_id}' not found.")
    sp = student_service.get_student_profile(rec.student_profile_id)
    _assert_student_owner_or_staff(student_service, sp, current_user, allow_reviewers=False)
    updated = student_service.update_expense_record(record_id, payload, current_user.id)
    resp = StudentExpenseRecordResponse.model_validate(updated)
    if current_user.role == UserRole.APPLICANT:
        resp.reviewer_notes = None
    return resp


@router.delete(
    "/expenses/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Student Expense Record",
)
def delete_expense_record(
    record_id: UUID,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> None:
    rec = student_service.db.query(StudentExpenseRecord).filter(StudentExpenseRecord.id == record_id).first()
    if not rec:
        raise EntityNotFoundError(f"StudentExpenseRecord '{record_id}' not found.")
    sp = student_service.get_student_profile(rec.student_profile_id)
    _assert_student_owner_or_staff(student_service, sp, current_user, allow_reviewers=False)
    student_service.delete_expense_record(record_id, current_user.id)


@router.patch(
    "/expenses/{record_id}/verify",
    response_model=StudentExpenseRecordResponse,
    summary="Verify Student Expense Record (Reviewer/Admin)",
)
def verify_expense_record(
    record_id: UUID,
    payload: RecordVerificationUpdate,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> StudentExpenseRecordResponse:
    if current_user.role not in (UserRole.REVIEWER, UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only reviewers and administrators can verify financial records.",
        )
    updated = student_service.verify_expense_record(
        record_id, payload, current_user.id, reviewer_role=current_user.role
    )
    return StudentExpenseRecordResponse.model_validate(updated)


# ---------------------------------------------------------------------------
# Liquidity / Savings Records CRUD
# ---------------------------------------------------------------------------

@router.get(
    "/profile/{student_profile_id}/liquidity",
    response_model=List[StudentLiquidityRecordResponse],
    summary="List Student Liquidity Records",
)
def list_liquidity_records(
    student_profile_id: UUID,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> List[StudentLiquidityRecordResponse]:
    sp = student_service.get_student_profile(student_profile_id)
    _assert_student_owner_or_staff(student_service, sp, current_user, allow_reviewers=True)
    items = [StudentLiquidityRecordResponse.model_validate(r) for r in student_service.list_liquidity_records(sp.id)]
    if current_user.role == UserRole.APPLICANT:
        for item in items:
            item.reviewer_notes = None
    return items


@router.post(
    "/profile/{student_profile_id}/liquidity",
    response_model=StudentLiquidityRecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Student Liquidity Record",
)
def create_liquidity_record(
    student_profile_id: UUID,
    payload: StudentLiquidityRecordCreate,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> StudentLiquidityRecordResponse:
    sp = student_service.get_student_profile(student_profile_id)
    _assert_student_owner_or_staff(student_service, sp, current_user, allow_reviewers=False)
    rec = student_service.create_liquidity_record(sp.id, payload, current_user.id)
    return StudentLiquidityRecordResponse.model_validate(rec)


@router.patch(
    "/liquidity/{record_id}",
    response_model=StudentLiquidityRecordResponse,
    summary="Update Student Liquidity Record",
)
def update_liquidity_record(
    record_id: UUID,
    payload: StudentLiquidityRecordUpdate,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> StudentLiquidityRecordResponse:
    rec = student_service.db.query(StudentLiquidityRecord).filter(StudentLiquidityRecord.id == record_id).first()
    if not rec:
        raise EntityNotFoundError(f"StudentLiquidityRecord '{record_id}' not found.")
    sp = student_service.get_student_profile(rec.student_profile_id)
    _assert_student_owner_or_staff(student_service, sp, current_user, allow_reviewers=False)
    updated = student_service.update_liquidity_record(record_id, payload, current_user.id)
    resp = StudentLiquidityRecordResponse.model_validate(updated)
    if current_user.role == UserRole.APPLICANT:
        resp.reviewer_notes = None
    return resp


@router.delete(
    "/liquidity/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Student Liquidity Record",
)
def delete_liquidity_record(
    record_id: UUID,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> None:
    rec = student_service.db.query(StudentLiquidityRecord).filter(StudentLiquidityRecord.id == record_id).first()
    if not rec:
        raise EntityNotFoundError(f"StudentLiquidityRecord '{record_id}' not found.")
    sp = student_service.get_student_profile(rec.student_profile_id)
    _assert_student_owner_or_staff(student_service, sp, current_user, allow_reviewers=False)
    student_service.delete_liquidity_record(record_id, current_user.id)


@router.patch(
    "/liquidity/{record_id}/verify",
    response_model=StudentLiquidityRecordResponse,
    summary="Verify Student Liquidity Record (Reviewer/Admin)",
)
def verify_liquidity_record(
    record_id: UUID,
    payload: RecordVerificationUpdate,
    current_user: User = Depends(get_current_active_user),
    student_service: StudentService = Depends(get_student_service),
) -> StudentLiquidityRecordResponse:
    if current_user.role not in (UserRole.REVIEWER, UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only reviewers and administrators can verify financial records.",
        )
    updated = student_service.verify_liquidity_record(
        record_id, payload, current_user.id, reviewer_role=current_user.role
    )
    return StudentLiquidityRecordResponse.model_validate(updated)
