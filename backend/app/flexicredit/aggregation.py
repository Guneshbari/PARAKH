"""Deterministic multi-source income aggregation, concentration, and anomaly analysis."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from statistics import median
from typing import Any, Dict, List, Optional, Sequence

from app.flexicredit.classification import classify_income_recurrence
from app.flexicredit.normalization import (
    DEFAULT_BUSINESS_TIMEZONE,
    get_business_month_key,
    get_business_week_start,
    normalize_currency_amount,
    quantize_money,
    validate_currency,
)
from app.models.income import (
    IncomeEvent,
    IncomeEventStatus,
    IncomeEventType,
    IncomeSource,
    IncomeSourceStatus,
)
from app.models.student import VerificationStatus

AGGREGATION_CONTRACT_VERSION = "flexicredit-income-aggregation/v1.0.0"
_ZERO = Decimal("0.00")
_PCT_Q = Decimal("0.01")
_HHI_Q = Decimal("0.0001")


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _resolve_event_amount(
    event: IncomeEvent,
    target_currency: Optional[str],
    conversion_rates: Optional[Dict[str, Decimal]],
) -> Optional[Decimal]:
    if target_currency is None:
        return quantize_money(event.gross_amount)
    rate = None
    if conversion_rates and event.currency in conversion_rates:
        rate = conversion_rates[event.currency]
    converted, _, _, _ = normalize_currency_amount(
        event.gross_amount,
        event.currency,
        target_currency=target_currency,
        explicit_rate=rate,
    )
    return converted


def _detect_source_anomalies(
    source: IncomeSource,
    source_events: Sequence[IncomeEvent],
    window_end: datetime,
) -> List[Dict[str, Any]]:
    warnings: List[Dict[str, Any]] = []
    settled_positive = sorted(
        [
            e
            for e in source_events
            if e.status == IncomeEventStatus.SETTLED
            and e.event_type not in (IncomeEventType.REVERSAL, IncomeEventType.REFUND)
        ],
        key=lambda e: e.occurred_at_utc,
    )
    if len(settled_positive) >= 3:
        amounts = [float(e.gross_amount) for e in settled_positive]
        med = median(amounts)
        if med > 0:
            for ev in settled_positive:
                if float(ev.gross_amount) > 3.0 * med:
                    warnings.append({
                        "code": "EXTREME_AMOUNT_SPIKE",
                        "source_id": str(source.id),
                        "event_id": str(ev.id),
                        "message": f"Event amount {ev.gross_amount} exceeds 3x source median ({med:.2f}).",
                    })

    if source.expected_cadence_days and source.expected_cadence_days > 0 and len(settled_positive) >= 2:
        gap_threshold = source.expected_cadence_days * 1.5
        for idx in range(1, len(settled_positive)):
            gap = (settled_positive[idx].occurred_at_utc - settled_positive[idx - 1].occurred_at_utc).total_seconds() / 86400.0
            if gap > gap_threshold:
                warnings.append({
                    "code": "MISSING_OBSERVATION_PERIOD",
                    "source_id": str(source.id),
                    "message": (
                        f"Gap of {gap:.1f} days between payouts exceeds expected cadence "
                        f"({source.expected_cadence_days}d); missing period not treated as zero income."
                    ),
                })

    for ev in source_events:
        if _as_utc(ev.occurred_at_utc) > window_end + timedelta(days=1):
            warnings.append({
                "code": "FUTURE_DATED_EVENT",
                "source_id": str(source.id),
                "event_id": str(ev.id),
                "message": "Event timestamp is in the future relative to the observation window.",
            })
        if ev.status == IncomeEventStatus.DELAYED:
            warnings.append({
                "code": "DELAYED_PAYOUT",
                "source_id": str(source.id),
                "event_id": str(ev.id),
                "message": f"Delayed payout of {ev.gross_amount} {ev.currency} excluded from settled cashflow.",
            })

    return warnings


def aggregate_income_timeline(
    sources: Sequence[IncomeSource],
    events: Sequence[IncomeEvent],
    window_start: datetime,
    window_end: datetime,
    business_timezone: str = DEFAULT_BUSINESS_TIMEZONE,
    target_currency: Optional[str] = None,
    conversion_rates: Optional[Dict[str, Decimal]] = None,
) -> Dict[str, Any]:
    """Produce a canonical, deterministic multi-source income aggregation summary.

    Uses half-open interval [window_start, window_end) in UTC so events are never
    counted in two adjacent periods. Never mixes currencies without explicit rates.
    """
    if window_end <= window_start:
        raise ValueError("window_end must be strictly greater than window_start.")

    ws = window_start if window_start.tzinfo else window_start.replace(tzinfo=timezone.utc)
    we = window_end if window_end.tzinfo else window_end.replace(tzinfo=timezone.utc)
    observation_days = max(1, (we - ws).days)

    resolved_target = validate_currency(target_currency) if target_currency else None
    source_map: Dict[str, IncomeSource] = {str(s.id): s for s in sources}

    # Filter events strictly within [window_start, window_end)
    in_window_events: List[IncomeEvent] = [
        e for e in events if ws <= (e.occurred_at_utc if e.occurred_at_utc.tzinfo else e.occurred_at_utc.replace(tzinfo=timezone.utc)) < we
    ]

    # Group by currency unless target_currency is specified and all events are convertible
    currencies_present = sorted({validate_currency(e.currency) for e in in_window_events} | {validate_currency(s.currency) for s in sources})
    currency_limitation: Optional[str] = None
    if resolved_target is None and len(currencies_present) > 1:
        currency_limitation = (
            f"Multiple currencies present ({', '.join(currencies_present)}) with no conversion policy; "
            "totals are grouped by currency and never cross-added."
        )

    events_by_currency: Dict[str, List[IncomeEvent]] = defaultdict(list)
    for ev in in_window_events:
        if resolved_target is not None:
            converted = _resolve_event_amount(ev, resolved_target, conversion_rates)
            if converted is None:
                currency_limitation = (
                    f"Missing explicit conversion rate for {ev.currency} -> {resolved_target}; "
                    "unconverted events excluded from consolidated target currency."
                )
                continue
            events_by_currency[resolved_target].append(ev)
        else:
            events_by_currency[validate_currency(ev.currency)].append(ev)

    primary_currency = resolved_target or (currencies_present[0] if currencies_present else "INR")
    currency_groups: Dict[str, Dict[str, Any]] = {}

    for cur, cur_events in sorted(events_by_currency.items()):
        currency_groups[cur] = _compute_currency_aggregation(
            currency=cur,
            sources=sources,
            source_map=source_map,
            events=cur_events,
            observation_days=observation_days,
            business_timezone=business_timezone,
            window_end=we,
            target_currency=resolved_target,
            conversion_rates=conversion_rates,
        )

    if not currency_groups:
        currency_groups[primary_currency] = _compute_currency_aggregation(
            currency=primary_currency,
            sources=sources,
            source_map=source_map,
            events=[],
            observation_days=observation_days,
            business_timezone=business_timezone,
            window_end=we,
            target_currency=resolved_target,
            conversion_rates=conversion_rates,
        )

    primary_summary = currency_groups[primary_currency]
    overall_classification = classify_income_recurrence(
        events=in_window_events,
        observation_days=observation_days,
    )

    return {
        "contract_version": AGGREGATION_CONTRACT_VERSION,
        "observation_window_start": ws.isoformat(),
        "observation_window_end": we.isoformat(),
        "observation_days": observation_days,
        "business_timezone": business_timezone,
        "primary_currency": primary_currency,
        "currencies_present": currencies_present,
        "currency_limitation": currency_limitation,
        "distinct_active_source_count": sum(1 for s in sources if s.status == IncomeSourceStatus.ACTIVE),
        "total_source_count": len(sources),
        "verified_source_count": sum(1 for s in sources if s.verification_status == VerificationStatus.VERIFIED),
        "recurrence_classification": overall_classification.classification.value,
        "recurrence_confidence": str(overall_classification.confidence) if overall_classification.confidence is not None else None,
        "recurrence_rationale": overall_classification.rationale,
        "recurrence_evidence_basis": overall_classification.evidence_basis,
        "primary_summary": primary_summary,
        "currency_summaries": currency_groups,
    }


def _compute_currency_aggregation(
    currency: str,
    sources: Sequence[IncomeSource],
    source_map: Dict[str, IncomeSource],
    events: Sequence[IncomeEvent],
    observation_days: int,
    business_timezone: str,
    window_end: datetime,
    target_currency: Optional[str],
    conversion_rates: Optional[Dict[str, Decimal]],
) -> Dict[str, Any]:
    total_settled_gross = _ZERO
    total_reversals_refunds = _ZERO
    pending_amount = _ZERO
    delayed_amount = _ZERO
    failed_amount = _ZERO

    weekly_buckets: Dict[str, Dict[str, Decimal]] = defaultdict(
        lambda: {"settled_gross": _ZERO, "reversals_and_refunds": _ZERO, "net_settled": _ZERO, "pending": _ZERO, "delayed": _ZERO}
    )
    monthly_buckets: Dict[str, Dict[str, Decimal]] = defaultdict(
        lambda: {"settled_gross": _ZERO, "reversals_and_refunds": _ZERO, "net_settled": _ZERO, "pending": _ZERO, "delayed": _ZERO}
    )
    source_totals: Dict[str, Dict[str, Any]] = {}
    for s in sources:
        source_totals[str(s.id)] = {
            "source_id": str(s.id),
            "display_name": s.display_name,
            "category": s.category.value,
            "status": s.status.value,
            "provenance": s.provenance.value,
            "verification_status": s.verification_status.value,
            "settled_gross": _ZERO,
            "reversals_and_refunds": _ZERO,
            "net_settled": _ZERO,
            "pending_amount": _ZERO,
            "delayed_amount": _ZERO,
            "event_count": 0,
            "events": [],
        }

    for ev in events:
        amt = _resolve_event_amount(ev, target_currency, conversion_rates)
        if amt is None:
            continue
        sid = str(ev.income_source_id)
        if sid not in source_totals and sid in source_map:
            s = source_map[sid]
            source_totals[sid] = {
                "source_id": sid,
                "display_name": s.display_name,
                "category": s.category.value,
                "status": s.status.value,
                "provenance": s.provenance.value,
                "verification_status": s.verification_status.value,
                "settled_gross": _ZERO,
                "reversals_and_refunds": _ZERO,
                "net_settled": _ZERO,
                "pending_amount": _ZERO,
                "delayed_amount": _ZERO,
                "event_count": 0,
                "events": [],
            }

        week_key = get_business_week_start(ev.occurred_at_utc, business_timezone).isoformat()
        month_key = get_business_month_key(ev.occurred_at_utc, business_timezone)
        bucket_entry = source_totals.get(sid)
        if bucket_entry is not None:
            bucket_entry["event_count"] += 1
            bucket_entry["events"].append(ev)

        is_reversal_or_refund = (
            ev.event_type in (IncomeEventType.REVERSAL, IncomeEventType.REFUND)
            or ev.status in (IncomeEventStatus.REVERSED, IncomeEventStatus.REFUNDED)
        )

        if is_reversal_or_refund:
            total_reversals_refunds += amt
            weekly_buckets[week_key]["reversals_and_refunds"] += amt
            monthly_buckets[month_key]["reversals_and_refunds"] += amt
            if bucket_entry is not None:
                bucket_entry["reversals_and_refunds"] += amt
        elif ev.status == IncomeEventStatus.SETTLED:
            total_settled_gross += amt
            weekly_buckets[week_key]["settled_gross"] += amt
            monthly_buckets[month_key]["settled_gross"] += amt
            if bucket_entry is not None:
                bucket_entry["settled_gross"] += amt
        elif ev.status == IncomeEventStatus.PENDING:
            pending_amount += amt
            weekly_buckets[week_key]["pending"] += amt
            monthly_buckets[month_key]["pending"] += amt
            if bucket_entry is not None:
                bucket_entry["pending_amount"] += amt
        elif ev.status == IncomeEventStatus.DELAYED:
            delayed_amount += amt
            weekly_buckets[week_key]["delayed"] += amt
            monthly_buckets[month_key]["delayed"] += amt
            if bucket_entry is not None:
                bucket_entry["delayed_amount"] += amt
        elif ev.status == IncomeEventStatus.FAILED:
            failed_amount += amt

    net_settled_income = total_settled_gross - total_reversals_refunds

    for wk in weekly_buckets.values():
        wk["net_settled"] = wk["settled_gross"] - wk["reversals_and_refunds"]
    for mo in monthly_buckets.values():
        mo["net_settled"] = mo["settled_gross"] - mo["reversals_and_refunds"]

    # Source breakdown & concentration
    source_breakdown: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    positive_shares: List[Decimal] = []

    for sid, st in source_totals.items():
        st_net = st["settled_gross"] - st["reversals_and_refunds"]
        st["net_settled"] = st_net
        if net_settled_income > _ZERO and st_net > _ZERO:
            share_pct = ((st_net / net_settled_income) * Decimal("100")).quantize(_PCT_Q, rounding=ROUND_HALF_UP)
        else:
            share_pct = _ZERO
        if share_pct > _ZERO:
            positive_shares.append(share_pct)

        src_obj = source_map.get(sid)
        src_events = st.pop("events")
        cls_res = classify_income_recurrence(
            events=src_events,
            observation_days=observation_days,
            expected_cadence_days=src_obj.expected_cadence_days if src_obj else None,
        )
        if src_obj is not None:
            warnings.extend(_detect_source_anomalies(src_obj, src_events, window_end))

        source_breakdown.append({
            "source_id": st["source_id"],
            "display_name": st["display_name"],
            "category": st["category"],
            "status": st["status"],
            "provenance": st["provenance"],
            "verification_status": st["verification_status"],
            "settled_gross": str(st["settled_gross"]),
            "reversals_and_refunds": str(st["reversals_and_refunds"]),
            "net_settled": str(st_net),
            "pending_amount": str(st["pending_amount"]),
            "delayed_amount": str(st["delayed_amount"]),
            "event_count": st["event_count"],
            "contribution_percentage": str(share_pct),
            "recurrence_classification": cls_res.classification.value,
        })

    largest_share = max(positive_shares) if positive_shares else _ZERO
    hhi = sum(((s / Decimal("100")) ** 2 for s in positive_shares), _ZERO).quantize(_HHI_Q, rounding=ROUND_HALF_UP)
    meaningful_sources = sum(1 for s in positive_shares if s >= Decimal("10.00"))
    single_source_dependency = bool(positive_shares and (largest_share >= Decimal("75.00") or len(positive_shares) <= 1))

    completeness_ratio = (
        Decimal(str(min(len(events), 12) / 12.0)).quantize(_PCT_Q, rounding=ROUND_HALF_UP)
        if events
        else _ZERO
    )

    return {
        "currency": currency,
        "income_basis": "NET_SETTLED_CASHFLOW (settled_gross - reversals_and_refunds; excludes pending, delayed, and failed)",
        "total_settled_gross": str(total_settled_gross),
        "total_reversals_and_refunds": str(total_reversals_refunds),
        "net_settled_income": str(net_settled_income),
        "pending_payout_amount": str(pending_amount),
        "delayed_payout_amount": str(delayed_amount),
        "failed_payout_amount": str(failed_amount),
        "income_event_count": len(events),
        "data_completeness_score": str(completeness_ratio),
        "largest_source_contribution_pct": str(largest_share),
        "source_concentration_hhi": str(hhi),
        "meaningful_source_count": meaningful_sources,
        "single_source_dependency_flag": single_source_dependency,
        "weekly_totals": [
            {
                "week_start": k,
                "settled_gross": str(v["settled_gross"]),
                "reversals_and_refunds": str(v["reversals_and_refunds"]),
                "net_settled": str(v["net_settled"]),
                "pending_amount": str(v["pending"]),
                "delayed_amount": str(v["delayed"]),
            }
            for k, v in sorted(weekly_buckets.items())
        ],
        "monthly_totals": [
            {
                "month": k,
                "settled_gross": str(v["settled_gross"]),
                "reversals_and_refunds": str(v["reversals_and_refunds"]),
                "net_settled": str(v["net_settled"]),
                "pending_amount": str(v["pending"]),
                "delayed_amount": str(v["delayed"]),
            }
            for k, v in sorted(monthly_buckets.items())
        ],
        "source_breakdown": source_breakdown,
        "data_quality_warnings": warnings,
    }
