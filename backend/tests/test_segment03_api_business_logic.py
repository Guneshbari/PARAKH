"""Segment 03 API and business logic regression tests."""
from decimal import Decimal
from pathlib import Path
import uuid
from unittest.mock import MagicMock, patch

from pydantic import ValidationError as PydanticValidationError
import pytest

from app.assessment.mock import MockAssessmentEngine
from app.assessment.schemas import AssessmentInput
from app.core.config import settings
from app.models.application import ApplicationStatus
from app.models.assessment import RiskLevel
from app.models.student import ExpenseCategory, FundingSourceType, LiquidityType
from app.schemas.student import (
    MAX_MONETARY_AMOUNT,
    StudentExpenseRecordCreate,
    StudentExpenseRecordUpdate,
    StudentFundingRecordCreate,
    StudentFundingRecordUpdate,
    StudentLiquidityRecordCreate,
    StudentLiquidityRecordUpdate,
)
from app.services.application import VALID_STATUS_TRANSITIONS
from app.services.student import StudentService


def test_document_requests_pending_check_before_request_id_and_no_invalid_kwarg():
    """BE-02: /pending-check must be declared before /{request_id} and omit app_repo=."""
    path = Path(__file__).resolve().parent.parent / "app" / "api" / "v1" / "document_requests.py"
    source = path.read_text(encoding="utf-8")
    pending_idx = source.index("/applications/{application_id}/document-requests/pending-check")
    param_idx = source.index("/applications/{application_id}/document-requests/{request_id}")
    assert pending_idx < param_idx, "/pending-check is shadowed by /{request_id}"
    assert "app_repo=" not in source, "Invalid app_repo= kwarg passed to check_application_ownership"


def test_student_monetary_schemas_enforce_numeric_12_2_upper_bound():
    """ST-04: Monetary fields must reject values exceeding PostgreSQL Numeric(12, 2)."""
    too_large = MAX_MONETARY_AMOUNT + Decimal("0.01")

    with pytest.raises(PydanticValidationError):
        StudentFundingRecordCreate(
            source_type=FundingSourceType.SCHOLARSHIP,
            provider_or_source="State Grant",
            amount=too_large,
        )
    with pytest.raises(PydanticValidationError):
        StudentFundingRecordUpdate(amount=too_large)
    with pytest.raises(PydanticValidationError):
        StudentExpenseRecordCreate(
            category=ExpenseCategory.LIVING,
            description="Hostel",
            amount=too_large,
        )
    with pytest.raises(PydanticValidationError):
        StudentExpenseRecordUpdate(amount=too_large)
    with pytest.raises(PydanticValidationError):
        StudentLiquidityRecordCreate(
            reserve_type=LiquidityType.SAVINGS,
            description="Savings",
            balance=too_large,
        )
    with pytest.raises(PydanticValidationError):
        StudentLiquidityRecordUpdate(balance=too_large)

    # Exact max boundary succeeds
    ok = StudentFundingRecordCreate(
        source_type=FundingSourceType.SCHOLARSHIP,
        provider_or_source="State Grant",
        amount=MAX_MONETARY_AMOUNT,
    )
    assert ok.amount == MAX_MONETARY_AMOUNT


def test_student_service_forwards_max_liquidity_age_days_setting():
    """ST-05: StudentService must pass settings.MAX_LIQUIDITY_EVIDENCE_AGE_DAYS."""
    sp_id = uuid.uuid4()
    service = StudentService(db=MagicMock())
    service.get_student_profile = MagicMock(return_value=MagicMock(id=sp_id))
    service.list_funding_records = MagicMock(return_value=[])
    service.list_expense_records = MagicMock(return_value=[])
    service.list_liquidity_records = MagicMock(return_value=[])

    with patch.object(settings, "MAX_LIQUIDITY_EVIDENCE_AGE_DAYS", 45):
        with patch(
            "app.services.student.compute_student_financial_summary",
            wraps=__import__(
                "app.assessment.student_engine",
                fromlist=["compute_student_financial_summary"],
            ).compute_student_financial_summary,
        ) as mock_fn:
            service.get_financial_summary(sp_id)
            assert mock_fn.call_args.kwargs["max_liquidity_age_days"] == 45


def test_mock_engine_insufficient_evidence_sets_explanation_flag():
    """BE-04: Mock INSUFFICIENT result sets is_insufficient_evidence=True (keeps 0.5000 compat)."""
    engine = MockAssessmentEngine()
    inp = AssessmentInput(
        application_id=uuid.uuid4(),
        requested_loan_amount=Decimal("10000.00"),
    )
    result = engine.assess(inp)
    assert result.risk_level == RiskLevel.INSUFFICIENT
    assert result.score is None
    assert result.risk_probability == Decimal("0.5000")
    assert result.explanation["is_insufficient_evidence"] is True
    assert result.explanation["insufficient_evidence"] is True


def test_application_lifecycle_completed_is_terminal():
    """Phase 7: COMPLETED must be a terminal application status."""
    assert VALID_STATUS_TRANSITIONS[ApplicationStatus.COMPLETED] == set()
    assert ApplicationStatus.SUBMITTED in VALID_STATUS_TRANSITIONS[ApplicationStatus.DRAFT]
    assert ApplicationStatus.UNDER_REVIEW in VALID_STATUS_TRANSITIONS[ApplicationStatus.SUBMITTED]
    assert ApplicationStatus.ASSESSED in VALID_STATUS_TRANSITIONS[ApplicationStatus.UNDER_REVIEW]
    assert ApplicationStatus.MANUAL_REVIEW in VALID_STATUS_TRANSITIONS[ApplicationStatus.UNDER_REVIEW]
