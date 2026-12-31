"""Reproducible synthetic benchmark dataset for Worker-Type Fairness Evaluation (Priority 8)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from app.flexicredit.fairness.categories import DatasetOrigin, WorkerCategory


@dataclass(frozen=True)
class FairnessCohortRecord:
    """Read-only, de-identified record for worker-type fairness aggregation."""

    record_id: str
    dataset_origin: DatasetOrigin
    worker_category: WorkerCategory
    category_provenance: str
    applicant_segment: str
    policy_version: str
    has_sufficient_evidence: bool
    evidence_fresh: bool
    source_count: int
    has_simulation: bool
    has_repayment_opt: bool
    assessment_risk_level: Optional[str]
    affordability_classification: Optional[str]
    max_sustainable_emi_stress: Optional[float]
    repayment_feasible_rate: Optional[float]
    no_feasible_plan: Optional[bool]
    stress_headroom: Optional[float]


def generate_synthetic_fairness_records() -> List[FairnessCohortRecord]:
    """Generate a deterministic, clearly labeled synthetic benchmark dataset across all cohorts.

    Includes comparable capacity with different payout timing, multi-source vs single-source,
    incomplete/stale evidence, and genuinely lower-capacity scenarios.
    """
    records: List[FairnessCohortRecord] = []

    # 1. DELIVERY_PARTNER (8 records: 6 sufficient, 2 insufficient/stale)
    for i in range(8):
        suff = i < 6
        records.append(
            FairnessCohortRecord(
                record_id=f"SYN-DEL-{i+1:02d}",
                dataset_origin=DatasetOrigin.SYNTHETIC_BENCHMARK,
                worker_category=WorkerCategory.DELIVERY_PARTNER,
                category_provenance="EXPLICIT_BENCHMARK_LABEL",
                applicant_segment="GIG_WORKER",
                policy_version="credora-affordability-v1.0.0",
                has_sufficient_evidence=suff,
                evidence_fresh=suff,
                source_count=1 if i < 6 else 0,
                has_simulation=suff,
                has_repayment_opt=suff,
                assessment_risk_level="MODERATE" if suff else "INSUFFICIENT",
                affordability_classification=(
                    "AFFORDABLE_ALL_SCENARIOS" if i < 4 else ("EXPECTED_AFFORDABLE_STRESS_VULNERABLE" if suff else "INSUFFICIENT_EVIDENCE")
                ),
                max_sustainable_emi_stress=4200.0 if i < 4 else (2400.0 if suff else None),
                repayment_feasible_rate=0.75 if i < 4 else (0.25 if suff else None),
                no_feasible_plan=(False if suff else None),
                stress_headroom=1200.0 if i < 4 else (200.0 if suff else None),
            )
        )

    # 2. RIDE_HAILING_DRIVER (7 records: 6 sufficient, 1 insufficient)
    for i in range(7):
        suff = i < 6
        records.append(
            FairnessCohortRecord(
                record_id=f"SYN-RIDE-{i+1:02d}",
                dataset_origin=DatasetOrigin.SYNTHETIC_BENCHMARK,
                worker_category=WorkerCategory.RIDE_HAILING_DRIVER,
                category_provenance="EXPLICIT_BENCHMARK_LABEL",
                applicant_segment="GIG_WORKER",
                policy_version="credora-affordability-v1.0.0",
                has_sufficient_evidence=suff,
                evidence_fresh=suff,
                source_count=1,
                has_simulation=suff,
                has_repayment_opt=suff,
                assessment_risk_level="MODERATE" if suff else "INSUFFICIENT",
                affordability_classification=(
                    "AFFORDABLE_ALL_SCENARIOS" if i < 4 else ("EXPECTED_AFFORDABLE_STRESS_VULNERABLE" if suff else "INSUFFICIENT_EVIDENCE")
                ),
                max_sustainable_emi_stress=4100.0 if i < 4 else (2300.0 if suff else None),
                repayment_feasible_rate=0.70 if i < 4 else (0.20 if suff else None),
                no_feasible_plan=(False if suff else None),
                stress_headroom=1100.0 if i < 4 else (150.0 if suff else None),
            )
        )

    # 3. FREELANCER (6 records: lumpy project-based payouts, 5 sufficient, 1 stale)
    for i in range(6):
        suff = i < 5
        records.append(
            FairnessCohortRecord(
                record_id=f"SYN-FREE-{i+1:02d}",
                dataset_origin=DatasetOrigin.SYNTHETIC_BENCHMARK,
                worker_category=WorkerCategory.FREELANCER,
                category_provenance="EXPLICIT_BENCHMARK_LABEL",
                applicant_segment="GIG_WORKER",
                policy_version="credora-affordability-v1.0.0",
                has_sufficient_evidence=suff,
                evidence_fresh=suff,
                source_count=1,
                has_simulation=suff,
                has_repayment_opt=suff,
                assessment_risk_level="MODERATE" if suff else "INSUFFICIENT",
                affordability_classification=(
                    "AFFORDABLE_ALL_SCENARIOS" if i < 3 else ("EXPECTED_AFFORDABLE_STRESS_VULNERABLE" if suff else "INSUFFICIENT_EVIDENCE")
                ),
                max_sustainable_emi_stress=3900.0 if i < 3 else (2100.0 if suff else None),
                repayment_feasible_rate=0.65 if i < 3 else (0.20 if suff else None),
                no_feasible_plan=(False if suff else None),
                stress_headroom=950.0 if i < 3 else (100.0 if suff else None),
            )
        )

    # 4. DAILY_WAGE_WORKER (6 records: genuinely lower capacity in 2 cases + 1 missing)
    for i in range(6):
        suff = i < 5
        low_cap = i in (3, 4)
        records.append(
            FairnessCohortRecord(
                record_id=f"SYN-DAILY-{i+1:02d}",
                dataset_origin=DatasetOrigin.SYNTHETIC_BENCHMARK,
                worker_category=WorkerCategory.DAILY_WAGE_WORKER,
                category_provenance="EXPLICIT_BENCHMARK_LABEL",
                applicant_segment="GIG_WORKER",
                policy_version="credora-affordability-v1.0.0",
                has_sufficient_evidence=suff,
                evidence_fresh=suff,
                source_count=1,
                has_simulation=suff,
                has_repayment_opt=suff,
                assessment_risk_level="LOWER" if i < 3 else ("HIGHER" if suff else "INSUFFICIENT"),
                affordability_classification=(
                    "AFFORDABLE_ALL_SCENARIOS" if i < 3 else ("UNAFFORDABLE_EXPECTED" if low_cap else "INSUFFICIENT_EVIDENCE")
                ),
                max_sustainable_emi_stress=3800.0 if i < 3 else (900.0 if low_cap else None),
                repayment_feasible_rate=0.60 if i < 3 else (0.0 if low_cap else None),
                no_feasible_plan=(True if low_cap else (False if suff else None)),
                stress_headroom=800.0 if i < 3 else (-400.0 if low_cap else None),
            )
        )

    # 5. MULTI_SOURCE_WORKER (6 records: 2+ income sources, comparable capacity)
    for i in range(6):
        records.append(
            FairnessCohortRecord(
                record_id=f"SYN-MULTI-{i+1:02d}",
                dataset_origin=DatasetOrigin.SYNTHETIC_BENCHMARK,
                worker_category=WorkerCategory.MULTI_SOURCE_WORKER,
                category_provenance="EXPLICIT_BENCHMARK_LABEL",
                applicant_segment="GIG_WORKER",
                policy_version="credora-affordability-v1.0.0",
                has_sufficient_evidence=True,
                evidence_fresh=True,
                source_count=2 + (i % 2),
                has_simulation=True,
                has_repayment_opt=True,
                assessment_risk_level="LOWER" if i < 4 else "MODERATE",
                affordability_classification="AFFORDABLE_ALL_SCENARIOS" if i < 5 else "EXPECTED_AFFORDABLE_STRESS_VULNERABLE",
                max_sustainable_emi_stress=4400.0 if i < 5 else 2700.0,
                repayment_feasible_rate=0.80 if i < 5 else 0.35,
                no_feasible_plan=False,
                stress_headroom=1350.0 if i < 5 else 350.0,
            )
        )

    # 6. UNKNOWN_OR_UNCLASSIFIED (3 records -> explicitly triggers SMALL_SAMPLE suppression)
    for i in range(3):
        records.append(
            FairnessCohortRecord(
                record_id=f"SYN-UNK-{i+1:02d}",
                dataset_origin=DatasetOrigin.SYNTHETIC_BENCHMARK,
                worker_category=WorkerCategory.UNKNOWN_OR_UNCLASSIFIED,
                category_provenance="UNCLASSIFIED_OR_MISSING",
                applicant_segment="GIG_WORKER",
                policy_version="credora-affordability-v1.0.0",
                has_sufficient_evidence=False,
                evidence_fresh=False,
                source_count=0,
                has_simulation=False,
                has_repayment_opt=False,
                assessment_risk_level="INSUFFICIENT",
                affordability_classification="INSUFFICIENT_EVIDENCE",
                max_sustainable_emi_stress=None,
                repayment_feasible_rate=None,
                no_feasible_plan=None,
                stress_headroom=None,
            )
        )

    return records
