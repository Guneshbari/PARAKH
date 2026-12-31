"""Models package exposing all SQLAlchemy domain entities and enums."""
from app.models.affordability import AffordabilityAssessment
from app.models.applicant import ApplicantProfile, ApplicantSegment
from app.models.application import Application, ApplicationStatus
from app.models.assessment import CreditAssessment, RiskLevel
from app.models.audit import AuditLog
from app.models.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.consent import Consent, ConsentDataSource, ConsentPreference
from app.models.document_request import (
    AllowedFileType,
    DocumentRequest,
    DocumentRequestStatus,
    DocumentType,
)
from app.models.fairness import WorkerFairnessEvaluation
from app.models.financial_signal import FinancialSignal, SignalSource
from app.models.income import (
    IncomeEvent,
    IncomeEventStatus,
    IncomeEventType,
    IncomeRecurrenceClassification,
    IncomeSource,
    IncomeSourceCategory,
    IncomeSourceStatus,
)
from app.models.model_version import ModelVersion
from app.models.monitoring import (
    FinancialWarning,
    FinancialWarningEvent,
    MonitoringEvaluationRun,
    WarningNotification,
)
from app.models.repayment import (
    FeasibilityStatus,
    FeeTreatment,
    OptimizationOutcomeStatus,
    RepaymentFrequency,
    RepaymentOptimizationRun,
    RepaymentPlanCandidate,
)
from app.models.operational_alert import (
    OperationalAlert,
    OperationalAlertSeverity,
    OperationalAlertStatus,
    OperationalAlertType,
)
from app.models.review import ReviewOutcome, ReviewOutcomeType
from app.models.simulation import (
    DataSufficiencyTier,
    IncomeSimulationRun,
    ProjectionGranularity,
    ScenarioConfidenceLabel,
    SimulationHorizon,
    SimulationStatus,
)
from app.models.student import (
    EvidenceProvenance,
    ExpenseCategory,
    FundingFrequency,
    FundingSourceType,
    LiquidityType,
    StudentExpenseRecord,
    StudentFundingRecord,
    StudentLiquidityRecord,
    StudentProfile,
    VerificationStatus,
)
from app.models.submitted_document import SubmittedDocument
from app.models.user import User, UserRole

__all__ = [
    "Base",
    "TimestampMixin",
    "UUIDPrimaryKeyMixin",
    "AffordabilityAssessment",
    "User",
    "UserRole",
    "ApplicantProfile",
    "ApplicantSegment",
    "StudentProfile",
    "StudentFundingRecord",
    "StudentExpenseRecord",
    "StudentLiquidityRecord",
    "FundingSourceType",
    "FundingFrequency",
    "ExpenseCategory",
    "LiquidityType",
    "EvidenceProvenance",
    "VerificationStatus",
    "Application",
    "ApplicationStatus",
    "Consent",
    "ConsentDataSource",
    "ConsentPreference",
    "DocumentRequest",
    "DocumentType",
    "AllowedFileType",
    "DocumentRequestStatus",
    "SubmittedDocument",
    "FinancialSignal",
    "SignalSource",
    "IncomeSource",
    "IncomeEvent",
    "IncomeSourceCategory",
    "IncomeSourceStatus",
    "IncomeEventType",
    "IncomeEventStatus",
    "IncomeRecurrenceClassification",
    "ModelVersion",
    "OperationalAlert",
    "OperationalAlertType",
    "OperationalAlertSeverity",
    "OperationalAlertStatus",
    "CreditAssessment",
    "RiskLevel",
    "ReviewOutcome",
    "ReviewOutcomeType",
    "IncomeSimulationRun",
    "SimulationStatus",
    "SimulationHorizon",
    "ProjectionGranularity",
    "DataSufficiencyTier",
    "ScenarioConfidenceLabel",
    "AuditLog",
]
