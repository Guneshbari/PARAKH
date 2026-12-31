"""Pure deterministic orchestration engine for Priority 7 Early-Warning Monitoring."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.flexicredit.monitoring.explanation import build_evaluation_summary
from app.flexicredit.monitoring.models import (
    MonitoringEvaluationOutput,
    MonitoringInputSnapshot,
    SignalEvaluationResult,
    SignalEvaluationStatus,
)
from app.flexicredit.monitoring.policy import MonitoringPolicy, get_default_monitoring_policy
from app.flexicredit.monitoring.signals import (
    evaluate_essential_expense_increase,
    evaluate_income_gap,
    evaluate_liquidity_buffer_decline,
    evaluate_obligation_increase,
    evaluate_payout_decline,
    evaluate_reduced_work_activity,
    evaluate_repeated_scenario_shortfall,
)


def evaluate_financial_monitoring(
    snapshot: MonitoringInputSnapshot,
    policy_overrides: Optional[Dict[str, Any]] = None,
) -> MonitoringEvaluationOutput:
    """Evaluate all 7 early-warning signal families deterministically."""
    policy: MonitoringPolicy = get_default_monitoring_policy(policy_overrides)

    signals: List[SignalEvaluationResult] = [
        evaluate_payout_decline(snapshot, policy),
        evaluate_income_gap(snapshot, policy),
        evaluate_reduced_work_activity(snapshot, policy),
        evaluate_essential_expense_increase(snapshot, policy),
        evaluate_obligation_increase(snapshot, policy),
        evaluate_liquidity_buffer_decline(snapshot, policy),
        evaluate_repeated_scenario_shortfall(snapshot, policy),
    ]

    triggered = sum(1 for s in signals if s.status == SignalEvaluationStatus.TRIGGERED)
    normal = sum(1 for s in signals if s.status == SignalEvaluationStatus.NORMAL)
    insufficient = sum(1 for s in signals if s.status == SignalEvaluationStatus.INSUFFICIENT_EVIDENCE)

    return MonitoringEvaluationOutput(
        monitoring_policy_version=policy.monitoring_policy_version,
        severity_policy_version=policy.severity_policy_version,
        deduplication_policy_version=policy.deduplication_policy_version,
        currency=snapshot.currency,
        as_of_date=snapshot.as_of_date,
        triggered_count=triggered,
        normal_count=normal,
        insufficient_evidence_count=insufficient,
        signals=signals,
        summary=build_evaluation_summary(
            triggered=triggered,
            normal=normal,
            insufficient=insufficient,
        ),
        policy_snapshot=policy.to_dict(),
    )
