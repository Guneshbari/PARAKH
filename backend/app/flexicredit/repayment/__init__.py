"""FlexiCredit Adaptive Repayment Optimization domain package (Priority 6)."""
from app.flexicredit.repayment.engine import OptimizationResult, run_repayment_optimization
from app.flexicredit.repayment.feasibility import UpstreamFinancialContext
from app.flexicredit.repayment.models import (
    AmortizationResult,
    CandidateSpec,
    ConstraintCheckResult,
    EvaluatedPlan,
    FeasibilityStatus,
    FeeTreatment,
    OptimizationOutcomeStatus,
    RepaymentFrequency,
    ScheduleEntry,
)
from app.flexicredit.repayment.policy import (
    REPAYMENT_OPTIMIZER_POLICY_VERSION,
    REPAYMENT_RANKING_POLICY_VERSION,
    RepaymentOptimizerPolicy,
    get_default_repayment_policy,
)

__all__ = [
    "AmortizationResult",
    "CandidateSpec",
    "ConstraintCheckResult",
    "EvaluatedPlan",
    "FeasibilityStatus",
    "FeeTreatment",
    "OptimizationOutcomeStatus",
    "OptimizationResult",
    "REPAYMENT_OPTIMIZER_POLICY_VERSION",
    "REPAYMENT_RANKING_POLICY_VERSION",
    "RepaymentFrequency",
    "RepaymentOptimizerPolicy",
    "ScheduleEntry",
    "UpstreamFinancialContext",
    "get_default_repayment_policy",
    "run_repayment_optimization",
]
