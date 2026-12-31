"""Deterministic amortization schedule builder and reconciler (Priority 6)."""
from __future__ import annotations

import calendar
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import List

from app.flexicredit.repayment.models import (
    AmortizationResult,
    CandidateSpec,
    FeeTreatment,
    RepaymentFrequency,
    ScheduleEntry,
)

_ZERO = Decimal("0.00")
_Q2 = Decimal("0.01")
_Q10 = Decimal("0.0000000001")
_Q4 = Decimal("0.0001")


def _q2(val: Decimal) -> Decimal:
    return val.quantize(_Q2, rounding=ROUND_HALF_UP)


def periods_per_year(frequency: RepaymentFrequency) -> int:
    if frequency == RepaymentFrequency.MONTHLY:
        return 12
    if frequency == RepaymentFrequency.BIWEEKLY:
        return 26
    if frequency == RepaymentFrequency.WEEKLY:
        return 52
    raise ValueError(f"Unsupported repayment frequency: {frequency}")


def compute_tenure_periods(tenure_months: int, frequency: RepaymentFrequency) -> int:
    """Convert nominal tenure in months into discrete installment count."""
    if tenure_months < 1:
        raise ValueError("tenure_months must be >= 1.")
    if frequency == RepaymentFrequency.MONTHLY:
        return tenure_months
    if frequency == RepaymentFrequency.BIWEEKLY:
        # 26 periods/year => round(tenure_months * 26 / 12), min 1
        return max(1, int((Decimal(tenure_months) * Decimal("26") / Decimal("12")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)))
    if frequency == RepaymentFrequency.WEEKLY:
        return max(1, int((Decimal(tenure_months) * Decimal("52") / Decimal("12")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)))
    raise ValueError(f"Unsupported repayment frequency: {frequency}")


def advance_repayment_date(start_date: date, period_index: int, frequency: RepaymentFrequency) -> date:
    """Compute exact repayment date for 1-based period_index."""
    if period_index < 1:
        raise ValueError("period_index must be >= 1.")
    if frequency == RepaymentFrequency.WEEKLY:
        return start_date + timedelta(days=7 * (period_index - 1))
    if frequency == RepaymentFrequency.BIWEEKLY:
        return start_date + timedelta(days=14 * (period_index - 1))
    # MONTHLY: add (period_index - 1) calendar months preserving day or clamping to month end
    months_offset = period_index - 1
    total_months = (start_date.year * 12 + (start_date.month - 1)) + months_offset
    year = total_months // 12
    month = (total_months % 12) + 1
    last_day = calendar.monthrange(year, month)[1]
    day = min(start_date.day, last_day)
    return date(year, month, day)


def build_amortization_schedule(spec: CandidateSpec) -> AmortizationResult:
    """Build a deterministic, fully reconciled installment-by-installment schedule."""
    if spec.principal < _ZERO:
        raise ValueError("Principal cannot be negative.")
    if spec.annual_interest_rate_pct < _ZERO:
        raise ValueError("Annual interest rate cannot be negative.")
    if spec.flat_fee < _ZERO or spec.percentage_fee_pct < _ZERO:
        raise ValueError("Fees cannot be negative.")

    k = periods_per_year(spec.repayment_frequency)
    n = compute_tenure_periods(spec.tenure_months, spec.repayment_frequency)

    total_fee = _q2(spec.flat_fee + (spec.principal * spec.percentage_fee_pct / Decimal("100")))
    if spec.fee_treatment == FeeTreatment.UPFRONT:
        upfront_fee = total_fee
        financed_fee = _ZERO
    else:
        upfront_fee = _ZERO
        financed_fee = total_fee

    financed_principal = _q2(spec.principal + financed_fee)

    # Periodic nominal rate r = (annual_pct / 100) / k
    periodic_rate = (
        (spec.annual_interest_rate_pct / Decimal("100")) / Decimal(k)
    ).quantize(_Q10, rounding=ROUND_HALF_UP)

    if periodic_rate == Decimal("0"):
        ear_pct = Decimal("0.0000")
    else:
        ear_pct = (((Decimal("1") + periodic_rate) ** k - Decimal("1")) * Decimal("100")).quantize(
            _Q4, rounding=ROUND_HALF_UP
        )

    if financed_principal == _ZERO:
        base_installment = _ZERO
    elif periodic_rate == Decimal("0"):
        base_installment = _q2(financed_principal / Decimal(n))
    else:
        one_plus_r_n = (Decimal("1") + periodic_rate) ** n
        denom = one_plus_r_n - Decimal("1")
        raw_emi = financed_principal * periodic_rate * one_plus_r_n / denom
        base_installment = _q2(raw_emi)

    schedule: List[ScheduleEntry] = []
    balance = financed_principal
    total_interest = _ZERO
    total_principal_repaid = _ZERO

    for t in range(1, n + 1):
        rep_date = advance_repayment_date(spec.start_date, t, spec.repayment_frequency)
        opening = balance
        accrued_interest = _q2(opening * periodic_rate) if opening > _ZERO else _ZERO
        fees_due = upfront_fee if t == 1 else _ZERO

        if t < n:
            if opening <= _ZERO:
                principal_repaid = _ZERO
                installment_amt = _ZERO
            else:
                target_principal = base_installment - accrued_interest
                if target_principal < _ZERO:
                    target_principal = _ZERO
                principal_repaid = min(opening, _q2(target_principal))
                installment_amt = _q2(principal_repaid + accrued_interest)
        else:
            # Final installment settles exact remaining principal
            principal_repaid = opening
            installment_amt = _q2(principal_repaid + accrued_interest)

        closing = _q2(opening - principal_repaid)
        if closing < _ZERO:
            closing = _ZERO

        schedule.append(
            ScheduleEntry(
                installment_number=t,
                repayment_date=rep_date,
                opening_principal=opening,
                accrued_interest=accrued_interest,
                fees_due=fees_due,
                installment_amount=installment_amt,
                principal_repaid=principal_repaid,
                interest_paid=accrued_interest,
                closing_principal=closing,
            )
        )
        balance = closing
        total_interest = _q2(total_interest + accrued_interest)
        total_principal_repaid = _q2(total_principal_repaid + principal_repaid)

    total_installments = sum((e.installment_amount for e in schedule), _ZERO)
    total_repayment = _q2(total_installments + upfront_fee)

    # Monthly equivalent of periodic installment
    if spec.repayment_frequency == RepaymentFrequency.MONTHLY:
        monthly_equiv = base_installment
    else:
        monthly_equiv = _q2(base_installment * Decimal(k) / Decimal("12"))

    reconciled = (
        total_principal_repaid == financed_principal
        and (schedule[-1].closing_principal == _ZERO if schedule else True)
        and all(e.closing_principal >= _ZERO for e in schedule)
    )

    return AmortizationResult(
        periods_per_year=k,
        tenure_periods=n,
        periodic_rate=periodic_rate,
        effective_annual_rate_pct=ear_pct,
        financed_principal=financed_principal,
        upfront_fee=upfront_fee,
        financed_fee=financed_fee,
        total_fees=total_fee,
        periodic_installment=base_installment,
        monthly_equivalent_installment=monthly_equiv,
        total_interest=total_interest,
        total_repayment=total_repayment,
        reconciled=reconciled,
        schedule=schedule,
    )
