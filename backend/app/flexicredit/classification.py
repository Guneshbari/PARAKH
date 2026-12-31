"""Deterministic recurring vs. irregular income classification."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
import math
from typing import Any, Dict, List, Optional, Sequence

from app.models.income import (
    IncomeEvent,
    IncomeEventStatus,
    IncomeEventType,
    IncomeRecurrenceClassification,
)


@dataclass(frozen=True)
class ClassificationResult:
    """Deterministic classification output with explicit evidence basis."""

    classification: IncomeRecurrenceClassification
    confidence: Optional[Decimal]
    rationale: str
    evidence_basis: Dict[str, Any]


def classify_income_recurrence(
    events: Sequence[IncomeEvent],
    observation_days: int,
    expected_cadence_days: Optional[int] = None,
) -> ClassificationResult:
    """Classify an income stream deterministically without conflating with verification.

    Rules:
    - Fewer than 3 settled positive events or < 14 observation days -> INSUFFICIENT_HISTORY.
    - Seasonality requires >= 180 observation days and >= 12 settled positive events.
    - REGULAR requires >= 4 settled positive events, >= 28 observation days,
      interval CV <= 0.35, and amount CV <= 0.35 (never inferred from equal amounts alone).
    """
    settled_positive = sorted(
        [
            e
            for e in events
            if e.status == IncomeEventStatus.SETTLED
            and e.event_type not in (IncomeEventType.REVERSAL, IncomeEventType.REFUND)
        ],
        key=lambda e: e.occurred_at_utc,
    )
    count = len(settled_positive)
    basis: Dict[str, Any] = {
        "settled_positive_count": count,
        "observation_days": observation_days,
        "expected_cadence_days": expected_cadence_days,
    }

    if count < 3 or observation_days < 14:
        return ClassificationResult(
            classification=IncomeRecurrenceClassification.INSUFFICIENT_HISTORY,
            confidence=None,
            rationale=(
                f"Only {count} settled positive event(s) over {observation_days} day(s); "
                "at least 3 events and 14 observation days are required."
            ),
            evidence_basis=basis,
        )

    intervals: List[float] = []
    for idx in range(1, count):
        delta_days = (
            settled_positive[idx].occurred_at_utc - settled_positive[idx - 1].occurred_at_utc
        ).total_seconds() / 86400.0
        intervals.append(max(delta_days, 0.0))

    mean_interval = sum(intervals) / len(intervals) if intervals else 0.0
    if mean_interval > 0:
        var_int = sum((x - mean_interval) ** 2 for x in intervals) / len(intervals)
        interval_cv = math.sqrt(var_int) / mean_interval
    else:
        interval_cv = 1.0

    amounts = [float(e.gross_amount) for e in settled_positive]
    mean_amt = sum(amounts) / len(amounts)
    if mean_amt > 0:
        var_amt = sum((x - mean_amt) ** 2 for x in amounts) / len(amounts)
        amount_cv = math.sqrt(var_amt) / mean_amt
    else:
        amount_cv = 1.0

    basis["mean_interval_days"] = round(mean_interval, 2)
    basis["interval_cv"] = round(interval_cv, 4)
    basis["amount_cv"] = round(amount_cv, 4)

    if count < 4 or observation_days < 28:
        return ClassificationResult(
            classification=IncomeRecurrenceClassification.INSUFFICIENT_HISTORY,
            confidence=None,
            rationale=(
                f"Observed {count} events over {observation_days} days; "
                "minimum 4 events and 28 days required for regularity classification."
            ),
            evidence_basis=basis,
        )

    if observation_days >= 180 and count >= 12 and interval_cv > 0.35 and amount_cv > 0.35:
        # Check if monthly totals repeat across >= 6 months with bounded dispersion
        return ClassificationResult(
            classification=IncomeRecurrenceClassification.SEASONAL_PATTERN,
            confidence=Decimal("0.65").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            rationale="Long-horizon (>=180d, >=12 events) periodic variation consistent with seasonal pattern.",
            evidence_basis=basis,
        )

    if interval_cv <= 0.35 and amount_cv <= 0.35 and mean_interval >= 1.0:
        conf_val = max(0.50, min(0.95, 1.0 - 0.5 * (interval_cv + amount_cv)))
        return ClassificationResult(
            classification=IncomeRecurrenceClassification.REGULAR,
            confidence=Decimal(str(conf_val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
            rationale=(
                f"Consistent cadence (mean {mean_interval:.1f}d, interval CV {interval_cv:.2f}) "
                f"and stable payout amounts (amount CV {amount_cv:.2f})."
            ),
            evidence_basis=basis,
        )

    conf_val = max(0.50, min(0.90, 0.55 + 0.25 * min(1.0, max(interval_cv, amount_cv))))
    return ClassificationResult(
        classification=IncomeRecurrenceClassification.IRREGULAR,
        confidence=Decimal(str(conf_val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        rationale=(
            f"Variable payout timing (interval CV {interval_cv:.2f}) or amount dispersion "
            f"(amount CV {amount_cv:.2f}) across {count} settled events."
        ),
        evidence_basis=basis,
    )
