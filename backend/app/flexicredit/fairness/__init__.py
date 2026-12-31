"""FlexiCredit Worker-Type Fairness Evaluation package (Priority 8)."""
from app.flexicredit.fairness.categories import (
    COHORT_DEFINITION_VERSION,
    DatasetOrigin,
    FAIRNESS_EVALUATION_VERSION,
    METRIC_CONTRACT_VERSION,
    WorkerCategory,
    assign_worker_category,
)
from app.flexicredit.fairness.evaluation import evaluate_worker_fairness
from app.flexicredit.fairness.statistical_tests import (
    MetricRate,
    bootstrap_mean_ci,
    compute_rate_metric,
    wilson_confidence_interval,
)
from app.flexicredit.fairness.synthetic_benchmark import (
    FairnessCohortRecord,
    generate_synthetic_fairness_records,
)

__all__ = [
    "COHORT_DEFINITION_VERSION",
    "DatasetOrigin",
    "FAIRNESS_EVALUATION_VERSION",
    "FairnessCohortRecord",
    "METRIC_CONTRACT_VERSION",
    "MetricRate",
    "WorkerCategory",
    "assign_worker_category",
    "bootstrap_mean_ci",
    "compute_rate_metric",
    "evaluate_worker_fairness",
    "generate_synthetic_fairness_records",
    "wilson_confidence_interval",
]
