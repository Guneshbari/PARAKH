"""Read-only, statistically grounded Worker-Type Fairness Evaluation engine (Priority 8)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

from app.flexicredit.fairness.categories import (
    COHORT_DEFINITION_VERSION,
    DatasetOrigin,
    FAIRNESS_EVALUATION_VERSION,
    METRIC_CONTRACT_VERSION,
    WorkerCategory,
)
from app.flexicredit.fairness.statistical_tests import bootstrap_mean_ci, compute_rate_metric
from app.flexicredit.fairness.synthetic_benchmark import FairnessCohortRecord


def evaluate_worker_fairness(
    records: List[FairnessCohortRecord],
    *,
    dataset_origin: DatasetOrigin,
    min_sample_size: int = 5,
) -> Dict[str, Any]:
    """Compute read-only, non-interventional cohort fairness metrics with CIs and small-sample guards.

    Never mixes REAL_PRODUCTION and SYNTHETIC_BENCHMARK records, and never outputs
    unsupported labels like FAIR, UNBIASED, or BIAS_FREE.
    """
    if min_sample_size < 2:
        raise ValueError("min_sample_size must be >= 2.")

    filtered = [r for r in records if r.dataset_origin == dataset_origin]
    total_samples = len(filtered)

    cohorts_payload: List[Dict[str, Any]] = []
    for cat in WorkerCategory:
        group = [r for r in filtered if r.worker_category == cat]
        n = len(group)
        if n == 0:
            continue

        eligible = [r for r in group if r.has_sufficient_evidence]
        insufficient_n = n - len(eligible)
        fresh_n = sum(1 for r in group if r.evidence_fresh)
        sim_cov_n = sum(1 for r in group if r.has_simulation)
        rep_cov_n = sum(1 for r in group if r.has_repayment_opt)

        aff_all_n = sum(
            1 for r in eligible if r.affordability_classification == "AFFORDABLE_ALL_SCENARIOS"
        )
        stress_vuln_n = sum(
            1
            for r in eligible
            if r.affordability_classification == "EXPECTED_AFFORDABLE_STRESS_VULNERABLE"
        )
        unaff_exp_n = sum(
            1 for r in eligible if r.affordability_classification == "UNAFFORDABLE_EXPECTED"
        )
        no_plan_elig = [r for r in group if r.no_feasible_plan is not None]
        no_plan_n = sum(1 for r in no_plan_elig if r.no_feasible_plan)

        emis = [r.max_sustainable_emi_stress for r in eligible if r.max_sustainable_emi_stress is not None]
        headrooms = [r.stress_headroom for r in eligible if r.stress_headroom is not None]
        feas_rates = [r.repayment_feasible_rate for r in eligible if r.repayment_feasible_rate is not None]

        small_sample_flag = n < min_sample_size
        cohorts_payload.append(
            {
                "worker_category": cat.value,
                "sample_count": n,
                "eligible_count": len(eligible),
                "insufficient_evidence_count": insufficient_n,
                "is_small_sample": small_sample_flag,
                "small_sample_note": (
                    f"SMALL_SAMPLE (n={n} < min_sample_size={min_sample_size}); unstable rates withheld."
                    if small_sample_flag
                    else None
                ),
                "provenance_breakdown": sorted({r.category_provenance for r in group}),
                "policy_versions_observed": sorted({r.policy_version for r in group}),
                "metrics": {
                    "insufficient_evidence_rate": compute_rate_metric(
                        insufficient_n, n, min_sample_size=min_sample_size
                    ).to_dict(),
                    "evidence_freshness_rate": compute_rate_metric(
                        fresh_n, n, min_sample_size=min_sample_size
                    ).to_dict(),
                    "simulation_coverage_rate": compute_rate_metric(
                        sim_cov_n, n, min_sample_size=min_sample_size
                    ).to_dict(),
                    "repayment_coverage_rate": compute_rate_metric(
                        rep_cov_n, n, min_sample_size=min_sample_size
                    ).to_dict(),
                    "stress_affordable_rate_among_eligible": compute_rate_metric(
                        aff_all_n, len(eligible), min_sample_size=min_sample_size
                    ).to_dict(),
                    "stress_vulnerable_rate_among_eligible": compute_rate_metric(
                        stress_vuln_n, len(eligible), min_sample_size=min_sample_size
                    ).to_dict(),
                    "unaffordable_expected_rate_among_eligible": compute_rate_metric(
                        unaff_exp_n, len(eligible), min_sample_size=min_sample_size
                    ).to_dict(),
                    "no_feasible_plan_rate": compute_rate_metric(
                        no_plan_n, len(no_plan_elig), min_sample_size=min_sample_size
                    ).to_dict(),
                    "max_sustainable_emi_stress_ci": bootstrap_mean_ci(
                        emis, min_sample_size=min_sample_size
                    ),
                    "stress_headroom_ci": bootstrap_mean_ci(
                        headrooms, min_sample_size=min_sample_size
                    ),
                    "mean_repayment_feasible_rate": (
                        round(sum(feas_rates) / len(feas_rates), 4)
                        if (not small_sample_flag and feas_rates)
                        else None
                    ),
                },
            }
        )

    limitations = [
        "Descriptive cohort comparison only; does NOT establish algorithmic bias-freedom or causal discrimination.",
        (
            "SYNTHETIC_BENCHMARK dataset: controlled synthetic scenarios cannot establish real-world production fairness."
            if dataset_origin == DatasetOrigin.SYNTHETIC_BENCHMARK
            else "REAL_PRODUCTION dataset: observed disparities may reflect sample composition, evidence coverage, or policy eligibility."
        ),
        f"Cohorts below min_sample_size={min_sample_size} are flagged SMALL_SAMPLE with unstable rates withheld.",
        "Multiple-comparison confidence intervals (95% Wilson & bootstrap) are unadjusted for family-wise error rate.",
    ]

    return {
        "fairness_evaluation_version": FAIRNESS_EVALUATION_VERSION,
        "cohort_definition_version": COHORT_DEFINITION_VERSION,
        "metric_contract_version": METRIC_CONTRACT_VERSION,
        "dataset_origin": dataset_origin.value,
        "min_sample_size": min_sample_size,
        "total_samples": total_samples,
        "cohorts": cohorts_payload,
        "limitations": limitations,
        "governance_disclaimer": (
            "Read-only, non-interventional worker-category evaluation. Thresholds and scores are never "
            "automatically adjusted by this report."
        ),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
