"""Plain-language, non-predictive explanations for Priority 7 monitoring signals."""
from __future__ import annotations

from app.flexicredit.monitoring.models import SignalCode, SignalEvaluationStatus, WarningSeverity


def build_insufficient_explanation(signal_code: SignalCode, reason: str) -> str:
    return (
        f"{signal_code.value}: Insufficient or stale evidence to evaluate reliably ({reason}). "
        "No financial deterioration warning was raised."
    )


def build_normal_explanation(signal_code: SignalCode, detail: str) -> str:
    return f"{signal_code.value}: Within configured monitoring thresholds ({detail})."


def build_triggered_explanation(
    signal_code: SignalCode,
    severity: WarningSeverity,
    detail: str,
) -> str:
    return (
        f"{signal_code.value} ({severity.value}): {detail} "
        "This is an informational financial-stress signal based on observed records and configured "
        "thresholds, not a credit rejection or prediction."
    )


def build_evaluation_summary(
    *,
    triggered: int,
    normal: int,
    insufficient: int,
) -> str:
    return (
        f"Evaluated 7 financial monitoring signal families: {triggered} active signal(s) triggered, "
        f"{normal} within normal thresholds, {insufficient} insufficient-evidence. "
        "Signals are informational monitoring indicators and not credit decisions."
    )
