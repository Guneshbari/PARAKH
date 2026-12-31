"""Deterministic evaluators for all 7 Priority 7 financial monitoring signal families."""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from statistics import median
from typing import Any, Dict, List

from app.flexicredit.monitoring.deduplication import (
    compute_deduplication_key,
    compute_evidence_fingerprint,
)
from app.flexicredit.monitoring.explanation import (
    build_insufficient_explanation,
    build_normal_explanation,
    build_triggered_explanation,
)
from app.flexicredit.monitoring.models import (
    MonitoringInputSnapshot,
    SignalCode,
    SignalEvaluationResult,
    SignalEvaluationStatus,
    WarningSeverity,
)
from app.flexicredit.monitoring.policy import MonitoringPolicy
from app.flexicredit.monitoring.severity import map_decline_severity, map_income_gap_severity

_ZERO = Decimal("0.00")
_Q2 = Decimal("0.01")
_Q4 = Decimal("0.0001")


def _q2(val: Decimal) -> Decimal:
    return val.quantize(_Q2, rounding=ROUND_HALF_UP)


def _q4(val: Decimal) -> Decimal:
    return val.quantize(_Q4, rounding=ROUND_HALF_UP)


def _make_result(
    *,
    snapshot: MonitoringInputSnapshot,
    signal_code: SignalCode,
    status: SignalEvaluationStatus,
    severity: WarningSeverity,
    observed_value: str | None,
    baseline_value: str | None,
    threshold_value: str | None,
    percentage_change: str | None,
    unit: str,
    window_start: date,
    window_end: date,
    source_context: str,
    source_identifiers: List[str],
    evidence_fresh: bool,
    explanation: str,
    metadata: Dict[str, Any] | None = None,
) -> SignalEvaluationResult:
    window_key = f"{window_start.isoformat()}_{window_end.isoformat()}"
    dedup_key = compute_deduplication_key(
        applicant_profile_id=snapshot.applicant_profile_id,
        signal_code=signal_code,
        source_context=source_context,
        window_key=window_key,
    )
    fp = compute_evidence_fingerprint(
        {
            "signal": signal_code.value,
            "status": status.value,
            "severity": severity.value,
            "observed": observed_value,
            "baseline": baseline_value,
            "threshold": threshold_value,
            "sources": sorted(source_identifiers),
        }
    )
    return SignalEvaluationResult(
        signal_code=signal_code,
        status=status,
        severity=severity,
        observed_value=observed_value,
        baseline_value=baseline_value,
        threshold_value=threshold_value,
        percentage_change=percentage_change,
        unit=unit,
        window_start=window_start,
        window_end=window_end,
        source_context=source_context,
        source_identifiers=source_identifiers,
        evidence_fresh=evidence_fresh,
        explanation=explanation,
        deduplication_key=dedup_key,
        evidence_fingerprint=fp,
        metadata=metadata or {},
    )


def evaluate_payout_decline(
    snapshot: MonitoringInputSnapshot,
    policy: MonitoringPolicy,
) -> SignalEvaluationResult:
    end = snapshot.as_of_date
    recent_start = end - timedelta(days=policy.recent_window_days)
    baseline_start = recent_start - timedelta(days=policy.baseline_window_days)

    settled = [
        o
        for o in snapshot.income_observations
        if o.status == "SETTLED"
        and o.currency == snapshot.currency
        and o.event_date <= end
        and o.net_amount > _ZERO
    ]
    recent_events = [o for o in settled if recent_start < o.event_date <= end]
    baseline_events = [o for o in settled if baseline_start <= o.event_date <= recent_start]
    src_ids = sorted({o.event_id for o in recent_events + baseline_events})

    if len(baseline_events) < policy.min_baseline_income_events or len(recent_events) < policy.min_recent_income_events:
        return _make_result(
            snapshot=snapshot,
            signal_code=SignalCode.PAYOUT_DECLINE,
            status=SignalEvaluationStatus.INSUFFICIENT_EVIDENCE,
            severity=WarningSeverity.INFO,
            observed_value=None,
            baseline_value=None,
            threshold_value=str(policy.payout_decline_low_pct),
            percentage_change=None,
            unit=snapshot.currency,
            window_start=baseline_start,
            window_end=end,
            source_context="ALL_SETTLED_SOURCES",
            source_identifiers=src_ids,
            evidence_fresh=snapshot.evidence_fresh,
            explanation=build_insufficient_explanation(
                SignalCode.PAYOUT_DECLINE,
                f"need >= {policy.min_baseline_income_events} baseline and >= {policy.min_recent_income_events} recent settled payouts",
            ),
        )

    recent_total = _q2(sum((o.net_amount for o in recent_events), _ZERO))
    baseline_raw = sum((o.net_amount for o in baseline_events), _ZERO)
    # Normalize baseline to recent_window_days equivalent
    scale = Decimal(policy.recent_window_days) / Decimal(policy.baseline_window_days)
    baseline_norm = _q2(baseline_raw * scale)

    if baseline_norm <= _ZERO:
        return _make_result(
            snapshot=snapshot,
            signal_code=SignalCode.PAYOUT_DECLINE,
            status=SignalEvaluationStatus.INSUFFICIENT_EVIDENCE,
            severity=WarningSeverity.INFO,
            observed_value=str(recent_total),
            baseline_value=str(baseline_norm),
            threshold_value=str(policy.payout_decline_low_pct),
            percentage_change=None,
            unit=snapshot.currency,
            window_start=baseline_start,
            window_end=end,
            source_context="ALL_SETTLED_SOURCES",
            source_identifiers=src_ids,
            evidence_fresh=snapshot.evidence_fresh,
            explanation=build_insufficient_explanation(SignalCode.PAYOUT_DECLINE, "non-positive normalized baseline"),
        )

    drop_ratio = _q4((baseline_norm - recent_total) / baseline_norm)
    sev = map_decline_severity(
        drop_ratio,
        policy.payout_decline_low_pct,
        policy.payout_decline_moderate_pct,
        policy.payout_decline_high_pct,
        policy.payout_decline_critical_pct,
    )
    pct_str = str(_q2(-drop_ratio * Decimal("100")))
    if sev is None:
        return _make_result(
            snapshot=snapshot,
            signal_code=SignalCode.PAYOUT_DECLINE,
            status=SignalEvaluationStatus.NORMAL,
            severity=WarningSeverity.INFO,
            observed_value=str(recent_total),
            baseline_value=str(baseline_norm),
            threshold_value=str(policy.payout_decline_low_pct),
            percentage_change=pct_str,
            unit=snapshot.currency,
            window_start=recent_start,
            window_end=end,
            source_context="ALL_SETTLED_SOURCES",
            source_identifiers=src_ids,
            evidence_fresh=True,
            explanation=build_normal_explanation(
                SignalCode.PAYOUT_DECLINE,
                f"recent {policy.recent_window_days}d settled income {recent_total} vs {baseline_norm} baseline",
            ),
        )

    affected_sources = sorted({o.source_name for o in baseline_events})
    return _make_result(
        snapshot=snapshot,
        signal_code=SignalCode.PAYOUT_DECLINE,
        status=SignalEvaluationStatus.TRIGGERED,
        severity=sev,
        observed_value=str(recent_total),
        baseline_value=str(baseline_norm),
        threshold_value=str(policy.payout_decline_low_pct),
        percentage_change=pct_str,
        unit=snapshot.currency,
        window_start=recent_start,
        window_end=end,
        source_context="ALL_SETTLED_SOURCES",
        source_identifiers=src_ids,
        evidence_fresh=True,
        explanation=build_triggered_explanation(
            SignalCode.PAYOUT_DECLINE,
            sev,
            f"Settled income over the last {policy.recent_window_days} days was {recent_total} {snapshot.currency} "
            f"versus a normalized {policy.recent_window_days}-day baseline of {baseline_norm} {snapshot.currency} "
            f"({pct_str}% change across {', '.join(affected_sources)}).",
        ),
        metadata={"affected_sources": affected_sources},
    )


def evaluate_income_gap(
    snapshot: MonitoringInputSnapshot,
    policy: MonitoringPolicy,
) -> SignalEvaluationResult:
    end = snapshot.as_of_date
    settled = sorted(
        [
            o
            for o in snapshot.income_observations
            if o.status == "SETTLED" and o.currency == snapshot.currency and o.event_date <= end and o.net_amount > _ZERO
        ],
        key=lambda x: x.event_date,
    )
    delayed = [o for o in snapshot.income_observations if o.status == "DELAYED" and o.event_date <= end]
    src_ids = sorted({o.event_id for o in settled + delayed})

    has_recurrence = any(
        o.recurrence_classification in ("REGULAR", "SEASONAL_PATTERN") for o in settled
    )
    if len(settled) < policy.min_gap_cadence_events or (not has_recurrence and len(settled) < 4):
        return _make_result(
            snapshot=snapshot,
            signal_code=SignalCode.INCOME_GAP,
            status=SignalEvaluationStatus.INSUFFICIENT_EVIDENCE,
            severity=WarningSeverity.INFO,
            observed_value=None,
            baseline_value=None,
            threshold_value=str(policy.income_gap_min_days),
            percentage_change=None,
            unit="days",
            window_start=end - timedelta(days=policy.baseline_window_days),
            window_end=end,
            source_context="INCOME_CADENCE",
            source_identifiers=src_ids,
            evidence_fresh=snapshot.evidence_fresh,
            explanation=build_insufficient_explanation(
                SignalCode.INCOME_GAP,
                "insufficient recurring payout cadence to establish an expected receipt interval",
            ),
        )

    intervals = [
        (settled[i].event_date - settled[i - 1].event_date).days
        for i in range(1, len(settled))
        if (settled[i].event_date - settled[i - 1].event_date).days > 0
    ]
    if not intervals:
        med_interval = Decimal("7.00")
    else:
        med_interval = Decimal(str(median(intervals))).quantize(_Q2, rounding=ROUND_HALF_UP)
        if med_interval < Decimal("1.00"):
            med_interval = Decimal("1.00")

    last_date = settled[-1].event_date
    gap_days = (end - last_date).days
    ratio = _q4(Decimal(gap_days) / med_interval)
    sev = map_income_gap_severity(gap_days, ratio, policy)

    # Distinguish delayed payout from silent gap
    delayed_note = f" ({len(delayed)} delayed payout(s) recorded)" if delayed else ""
    if sev is None:
        return _make_result(
            snapshot=snapshot,
            signal_code=SignalCode.INCOME_GAP,
            status=SignalEvaluationStatus.NORMAL,
            severity=WarningSeverity.INFO,
            observed_value=str(gap_days),
            baseline_value=str(med_interval),
            threshold_value=str(policy.income_gap_moderate_mult),
            percentage_change=None,
            unit="days",
            window_start=last_date,
            window_end=end,
            source_context="INCOME_CADENCE",
            source_identifiers=src_ids,
            evidence_fresh=True,
            explanation=build_normal_explanation(
                SignalCode.INCOME_GAP,
                f"{gap_days} days since last settled payout ({last_date.isoformat()}) vs median interval {med_interval} days{delayed_note}",
            ),
        )

    return _make_result(
        snapshot=snapshot,
        signal_code=SignalCode.INCOME_GAP,
        status=SignalEvaluationStatus.TRIGGERED,
        severity=sev,
        observed_value=str(gap_days),
        baseline_value=str(med_interval),
        threshold_value=str(policy.income_gap_moderate_mult),
        percentage_change=None,
        unit="days",
        window_start=last_date,
        window_end=end,
        source_context="INCOME_CADENCE",
        source_identifiers=src_ids,
        evidence_fresh=True,
        explanation=build_triggered_explanation(
            SignalCode.INCOME_GAP,
            sev,
            f"{gap_days} days have elapsed since the last settled payout on {last_date.isoformat()} "
            f"(median historical interval: {med_interval} days, ratio {ratio}x){delayed_note}.",
        ),
        metadata={"last_settled_date": last_date.isoformat(), "delayed_payout_count": len(delayed)},
    )


def evaluate_reduced_work_activity(
    snapshot: MonitoringInputSnapshot,
    policy: MonitoringPolicy,
) -> SignalEvaluationResult:
    end = snapshot.as_of_date
    recent_start = end - timedelta(days=policy.recent_window_days)

    recent_act = snapshot.recent_activity_days
    base_act = snapshot.baseline_activity_days
    act_source = snapshot.activity_evidence_source or "DECLARED_ACTIVITY"

    # Fallback to settled income event day counts only if explicit activity days unavailable AND >=2 baseline events exist
    if recent_act is None or base_act is None:
        settled = [
            o
            for o in snapshot.income_observations
            if o.status == "SETTLED" and o.event_date <= end and o.net_amount > _ZERO
        ]
        base_start = recent_start - timedelta(days=policy.baseline_window_days)
        r_days = len({o.event_date for o in settled if recent_start < o.event_date <= end})
        b_days_raw = len({o.event_date for o in settled if base_start <= o.event_date <= recent_start})
        if b_days_raw >= 2:
            scale = Decimal(policy.recent_window_days) / Decimal(policy.baseline_window_days)
            base_act_dec = _q2(Decimal(b_days_raw) * scale)
            recent_act_dec = Decimal(r_days)
            act_source = "SETTLED_PAYOUT_EVENT_DAYS"
        else:
            return _make_result(
                snapshot=snapshot,
                signal_code=SignalCode.REDUCED_WORK_ACTIVITY,
                status=SignalEvaluationStatus.INSUFFICIENT_EVIDENCE,
                severity=WarningSeverity.INFO,
                observed_value=None,
                baseline_value=None,
                threshold_value=str(policy.activity_decline_low_pct),
                percentage_change=None,
                unit="active_days",
                window_start=recent_start,
                window_end=end,
                source_context=act_source,
                source_identifiers=[],
                evidence_fresh=snapshot.evidence_fresh,
                explanation=build_insufficient_explanation(
                    SignalCode.REDUCED_WORK_ACTIVITY,
                    "no consented work-activity telemetry or sufficient payout-day baseline available",
                ),
            )
    else:
        recent_act_dec = Decimal(recent_act)
        base_act_dec = Decimal(base_act)

    if base_act_dec <= _ZERO:
        return _make_result(
            snapshot=snapshot,
            signal_code=SignalCode.REDUCED_WORK_ACTIVITY,
            status=SignalEvaluationStatus.INSUFFICIENT_EVIDENCE,
            severity=WarningSeverity.INFO,
            observed_value=str(recent_act_dec),
            baseline_value=str(base_act_dec),
            threshold_value=str(policy.activity_decline_low_pct),
            percentage_change=None,
            unit="active_days",
            window_start=recent_start,
            window_end=end,
            source_context=act_source,
            source_identifiers=[],
            evidence_fresh=snapshot.evidence_fresh,
            explanation=build_insufficient_explanation(SignalCode.REDUCED_WORK_ACTIVITY, "non-positive baseline activity"),
        )

    drop_ratio = _q4((base_act_dec - recent_act_dec) / base_act_dec)
    sev = map_decline_severity(
        drop_ratio,
        policy.activity_decline_low_pct,
        policy.activity_decline_moderate_pct,
        policy.activity_decline_high_pct,
    )
    pct_str = str(_q2(-drop_ratio * Decimal("100")))
    if sev is None:
        return _make_result(
            snapshot=snapshot,
            signal_code=SignalCode.REDUCED_WORK_ACTIVITY,
            status=SignalEvaluationStatus.NORMAL,
            severity=WarningSeverity.INFO,
            observed_value=str(recent_act_dec),
            baseline_value=str(base_act_dec),
            threshold_value=str(policy.activity_decline_low_pct),
            percentage_change=pct_str,
            unit="active_days",
            window_start=recent_start,
            window_end=end,
            source_context=act_source,
            source_identifiers=[],
            evidence_fresh=True,
            explanation=build_normal_explanation(
                SignalCode.REDUCED_WORK_ACTIVITY,
                f"observed {recent_act_dec} active days vs {base_act_dec} baseline ({act_source})",
            ),
        )

    return _make_result(
        snapshot=snapshot,
        signal_code=SignalCode.REDUCED_WORK_ACTIVITY,
        status=SignalEvaluationStatus.TRIGGERED,
        severity=sev,
        observed_value=str(recent_act_dec),
        baseline_value=str(base_act_dec),
        threshold_value=str(policy.activity_decline_low_pct),
        percentage_change=pct_str,
        unit="active_days",
        window_start=recent_start,
        window_end=end,
        source_context=act_source,
        source_identifiers=[],
        evidence_fresh=True,
        explanation=build_triggered_explanation(
            SignalCode.REDUCED_WORK_ACTIVITY,
            sev,
            f"Observable earning activity declined to {recent_act_dec} days vs {base_act_dec} baseline days "
            f"({pct_str}%, source: {act_source}).",
        ),
    )


def _evaluate_monotonic_increase(
    *,
    snapshot: MonitoringInputSnapshot,
    policy: MonitoringPolicy,
    signal_code: SignalCode,
    values: List[tuple[str, Decimal]],
    low: Decimal,
    moderate: Decimal,
    high: Decimal,
    critical: Decimal,
    label: str,
) -> SignalEvaluationResult:
    end = snapshot.as_of_date
    start = end - timedelta(days=policy.recent_window_days)
    src_ids = [aid for aid, _ in values]

    if len(values) < 2:
        return _make_result(
            snapshot=snapshot,
            signal_code=signal_code,
            status=SignalEvaluationStatus.INSUFFICIENT_EVIDENCE,
            severity=WarningSeverity.INFO,
            observed_value=str(values[0][1]) if values else None,
            baseline_value=None,
            threshold_value=str(low),
            percentage_change=None,
            unit=f"{snapshot.currency}/month",
            window_start=start,
            window_end=end,
            source_context="AFFORDABILITY_HISTORY",
            source_identifiers=src_ids,
            evidence_fresh=snapshot.evidence_fresh,
            explanation=build_insufficient_explanation(
                signal_code,
                f"need at least 2 distinct {label} snapshots to measure a change",
            ),
        )

    # values ordered newest first
    current_val = values[0][1]
    baseline_val = values[-1][1]
    if baseline_val <= _ZERO:
        return _make_result(
            snapshot=snapshot,
            signal_code=signal_code,
            status=SignalEvaluationStatus.INSUFFICIENT_EVIDENCE,
            severity=WarningSeverity.INFO,
            observed_value=str(current_val),
            baseline_value=str(baseline_val),
            threshold_value=str(low),
            percentage_change=None,
            unit=f"{snapshot.currency}/month",
            window_start=start,
            window_end=end,
            source_context="AFFORDABILITY_HISTORY",
            source_identifiers=src_ids,
            evidence_fresh=snapshot.evidence_fresh,
            explanation=build_insufficient_explanation(signal_code, f"non-positive {label} baseline"),
        )

    inc_ratio = _q4((current_val - baseline_val) / baseline_val)
    sev = map_decline_severity(inc_ratio, low, moderate, high, critical)
    pct_str = str(_q2(inc_ratio * Decimal("100")))
    if sev is None:
        return _make_result(
            snapshot=snapshot,
            signal_code=signal_code,
            status=SignalEvaluationStatus.NORMAL,
            severity=WarningSeverity.INFO,
            observed_value=str(current_val),
            baseline_value=str(baseline_val),
            threshold_value=str(low),
            percentage_change=pct_str,
            unit=f"{snapshot.currency}/month",
            window_start=start,
            window_end=end,
            source_context="AFFORDABILITY_HISTORY",
            source_identifiers=src_ids,
            evidence_fresh=True,
            explanation=build_normal_explanation(
                signal_code,
                f"current {label} {current_val} vs baseline {baseline_val} ({pct_str}% change)",
            ),
        )

    return _make_result(
        snapshot=snapshot,
        signal_code=signal_code,
        status=SignalEvaluationStatus.TRIGGERED,
        severity=sev,
        observed_value=str(current_val),
        baseline_value=str(baseline_val),
        threshold_value=str(low),
        percentage_change=pct_str,
        unit=f"{snapshot.currency}/month",
        window_start=start,
        window_end=end,
        source_context="AFFORDABILITY_HISTORY",
        source_identifiers=src_ids,
        evidence_fresh=True,
        explanation=build_triggered_explanation(
            signal_code,
            sev,
            f"Recurring {label} increased from {baseline_val} to {current_val} {snapshot.currency}/month "
            f"(+{pct_str}%, provenance: {snapshot.expense_provenance}; one-time items excluded).",
        ),
    )


def evaluate_essential_expense_increase(
    snapshot: MonitoringInputSnapshot,
    policy: MonitoringPolicy,
) -> SignalEvaluationResult:
    vals = [
        (a.assessment_id, a.essential_monthly_expenses)
        for a in snapshot.affordability_history
        if a.essential_monthly_expenses is not None and a.currency == snapshot.currency
    ]
    return _evaluate_monotonic_increase(
        snapshot=snapshot,
        policy=policy,
        signal_code=SignalCode.ESSENTIAL_EXPENSE_INCREASE,
        values=vals,
        low=policy.expense_increase_low_pct,
        moderate=policy.expense_increase_moderate_pct,
        high=policy.expense_increase_high_pct,
        critical=policy.expense_increase_critical_pct,
        label="essential monthly expenses",
    )


def evaluate_obligation_increase(
    snapshot: MonitoringInputSnapshot,
    policy: MonitoringPolicy,
) -> SignalEvaluationResult:
    vals = [
        (a.assessment_id, a.existing_monthly_obligations)
        for a in snapshot.affordability_history
        if a.existing_monthly_obligations is not None and a.currency == snapshot.currency
    ]
    return _evaluate_monotonic_increase(
        snapshot=snapshot,
        policy=policy,
        signal_code=SignalCode.OBLIGATION_INCREASE,
        values=vals,
        low=policy.obligation_increase_low_pct,
        moderate=policy.obligation_increase_moderate_pct,
        high=policy.obligation_increase_high_pct,
        critical=policy.obligation_increase_critical_pct,
        label="existing monthly obligations",
    )


def evaluate_liquidity_buffer_decline(
    snapshot: MonitoringInputSnapshot,
    policy: MonitoringPolicy,
) -> SignalEvaluationResult:
    end = snapshot.as_of_date
    start = end - timedelta(days=policy.recent_window_days)
    fresh_pts = [
        a
        for a in snapshot.affordability_history
        if a.eligible_liquid_reserves is not None and a.liquidity_fresh and a.currency == snapshot.currency
    ]
    src_ids = [a.assessment_id for a in fresh_pts]

    if not fresh_pts:
        return _make_result(
            snapshot=snapshot,
            signal_code=SignalCode.LIQUIDITY_BUFFER_DECLINE,
            status=SignalEvaluationStatus.INSUFFICIENT_EVIDENCE,
            severity=WarningSeverity.INFO,
            observed_value=None,
            baseline_value=None,
            threshold_value=str(policy.liquidity_decline_low_pct),
            percentage_change=None,
            unit=snapshot.currency,
            window_start=start,
            window_end=end,
            source_context="LIQUIDITY_RESERVES",
            source_identifiers=[],
            evidence_fresh=False,
            explanation=build_insufficient_explanation(
                SignalCode.LIQUIDITY_BUFFER_DECLINE,
                "no fresh eligible liquid-reserve evidence available (missing/stale balances are never treated as zero)",
            ),
        )

    latest = fresh_pts[0]
    current_liq = latest.eligible_liquid_reserves or _ZERO
    req_reserve = latest.required_minimum_liquidity_reserve

    # Check both reserve coverage breach AND historical decline
    sev: WarningSeverity | None = None
    baseline_liq = fresh_pts[-1].eligible_liquid_reserves if len(fresh_pts) >= 2 else None
    pct_str: str | None = None

    if baseline_liq is not None and baseline_liq > _ZERO:
        drop_ratio = _q4((baseline_liq - current_liq) / baseline_liq)
        pct_str = str(_q2(-drop_ratio * Decimal("100")))
        sev = map_decline_severity(
            drop_ratio,
            policy.liquidity_decline_low_pct,
            policy.liquidity_decline_moderate_pct,
            policy.liquidity_decline_high_pct,
        )

    if req_reserve is not None and req_reserve > _ZERO and current_liq < req_reserve:
        cov_sev = WarningSeverity.CRITICAL if current_liq < (req_reserve * Decimal("0.50")) else WarningSeverity.HIGH
        if sev is None or (cov_sev == WarningSeverity.CRITICAL):
            sev = cov_sev

    if sev is None:
        return _make_result(
            snapshot=snapshot,
            signal_code=SignalCode.LIQUIDITY_BUFFER_DECLINE,
            status=SignalEvaluationStatus.NORMAL,
            severity=WarningSeverity.INFO,
            observed_value=str(current_liq),
            baseline_value=str(baseline_liq) if baseline_liq is not None else str(req_reserve or _ZERO),
            threshold_value=str(req_reserve or policy.liquidity_decline_low_pct),
            percentage_change=pct_str,
            unit=snapshot.currency,
            window_start=start,
            window_end=end,
            source_context="LIQUIDITY_RESERVES",
            source_identifiers=src_ids,
            evidence_fresh=True,
            explanation=build_normal_explanation(
                SignalCode.LIQUIDITY_BUFFER_DECLINE,
                f"eligible liquid reserves {current_liq} {snapshot.currency} meet configured safeguards",
            ),
        )

    return _make_result(
        snapshot=snapshot,
        signal_code=SignalCode.LIQUIDITY_BUFFER_DECLINE,
        status=SignalEvaluationStatus.TRIGGERED,
        severity=sev,
        observed_value=str(current_liq),
        baseline_value=str(baseline_liq) if baseline_liq is not None else str(req_reserve),
        threshold_value=str(req_reserve or policy.liquidity_decline_low_pct),
        percentage_change=pct_str,
        unit=snapshot.currency,
        window_start=start,
        window_end=end,
        source_context="LIQUIDITY_RESERVES",
        source_identifiers=src_ids,
        evidence_fresh=True,
        explanation=build_triggered_explanation(
            SignalCode.LIQUIDITY_BUFFER_DECLINE,
            sev,
            f"Eligible liquid reserves stand at {current_liq} {snapshot.currency} "
            f"(required minimum reserve: {req_reserve}; prior baseline: {baseline_liq}).",
        ),
    )


def evaluate_repeated_scenario_shortfall(
    snapshot: MonitoringInputSnapshot,
    policy: MonitoringPolicy,
) -> SignalEvaluationResult:
    end = snapshot.as_of_date
    start = end - timedelta(days=policy.baseline_window_days)

    # Deduplicate by (source_type, source_id) so repeated reads of the same run never count twice
    unique_runs = list({(p.source_type, p.source_id): p for p in snapshot.shortfall_points}.values())
    src_ids = sorted(p.source_id for p in unique_runs)

    if len(unique_runs) < policy.repeated_shortfall_min_runs:
        return _make_result(
            snapshot=snapshot,
            signal_code=SignalCode.REPEATED_SCENARIO_SHORTFALL,
            status=SignalEvaluationStatus.INSUFFICIENT_EVIDENCE,
            severity=WarningSeverity.INFO,
            observed_value=str(len(unique_runs)),
            baseline_value=str(policy.repeated_shortfall_min_runs),
            threshold_value=str(policy.repeated_shortfall_min_runs),
            percentage_change=None,
            unit="distinct_runs",
            window_start=start,
            window_end=end,
            source_context="SCENARIO_SHORTFALL_HISTORY",
            source_identifiers=src_ids,
            evidence_fresh=snapshot.evidence_fresh,
            explanation=build_insufficient_explanation(
                SignalCode.REPEATED_SCENARIO_SHORTFALL,
                f"need >= {policy.repeated_shortfall_min_runs} distinct P4/P6 runs to detect repeated shortfalls",
            ),
        )

    expected_shortfalls = [p for p in unique_runs if p.is_expected_shortfall]
    stress_only_shortfalls = [p for p in unique_runs if p.is_stress_only_shortfall and not p.is_expected_shortfall]
    total_shortfalls = len(expected_shortfalls) + len(stress_only_shortfalls)

    if total_shortfalls < policy.repeated_shortfall_min_runs:
        return _make_result(
            snapshot=snapshot,
            signal_code=SignalCode.REPEATED_SCENARIO_SHORTFALL,
            status=SignalEvaluationStatus.NORMAL,
            severity=WarningSeverity.INFO,
            observed_value=str(total_shortfalls),
            baseline_value=str(len(unique_runs)),
            threshold_value=str(policy.repeated_shortfall_min_runs),
            percentage_change=None,
            unit="distinct_runs",
            window_start=start,
            window_end=end,
            source_context="SCENARIO_SHORTFALL_HISTORY",
            source_identifiers=src_ids,
            evidence_fresh=True,
            explanation=build_normal_explanation(
                SignalCode.REPEATED_SCENARIO_SHORTFALL,
                f"{total_shortfalls} shortfall(s) across {len(unique_runs)} distinct runs",
            ),
        )

    if len(expected_shortfalls) >= policy.repeated_shortfall_high_runs:
        sev = WarningSeverity.CRITICAL
    elif len(expected_shortfalls) >= policy.repeated_shortfall_min_runs:
        sev = WarningSeverity.HIGH
    elif total_shortfalls >= policy.repeated_shortfall_high_runs:
        sev = WarningSeverity.HIGH
    else:
        sev = WarningSeverity.MODERATE

    kind_desc = (
        f"{len(expected_shortfalls)} expected-scenario shortfall(s) and {len(stress_only_shortfalls)} stress-only shortfall(s)"
    )
    return _make_result(
        snapshot=snapshot,
        signal_code=SignalCode.REPEATED_SCENARIO_SHORTFALL,
        status=SignalEvaluationStatus.TRIGGERED,
        severity=sev,
        observed_value=str(total_shortfalls),
        baseline_value=str(len(unique_runs)),
        threshold_value=str(policy.repeated_shortfall_min_runs),
        percentage_change=None,
        unit="distinct_runs",
        window_start=start,
        window_end=end,
        source_context="SCENARIO_SHORTFALL_HISTORY",
        source_identifiers=src_ids,
        evidence_fresh=True,
        explanation=build_triggered_explanation(
            SignalCode.REPEATED_SCENARIO_SHORTFALL,
            sev,
            f"Detected {kind_desc} across {len(unique_runs)} distinct persisted P4/P6 evaluations.",
        ),
        metadata={
            "expected_shortfall_count": len(expected_shortfalls),
            "stress_only_shortfall_count": len(stress_only_shortfalls),
        },
    )
