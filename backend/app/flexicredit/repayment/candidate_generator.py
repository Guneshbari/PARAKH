"""Bounded deterministic candidate plan generator (Priority 6)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import List, Optional, Sequence, Set, Tuple

from app.flexicredit.repayment.models import CandidateSpec, FeeTreatment, RepaymentFrequency
from app.flexicredit.repayment.policy import RepaymentOptimizerPolicy, dec2, dec4


def generate_candidate_plans(
    *,
    principals: Sequence[Decimal],
    annual_interest_rates_pct: Sequence[Decimal],
    flat_fee: Decimal,
    percentage_fee_pct: Decimal,
    fee_treatments: Sequence[FeeTreatment],
    tenures_months: Sequence[int],
    frequencies: Sequence[RepaymentFrequency],
    start_dates: Sequence[date],
    preferred_tenure_months: Optional[int] = None,
    preferred_frequency: Optional[RepaymentFrequency] = None,
    preferred_start_date: Optional[date] = None,
    policy: Optional[RepaymentOptimizerPolicy] = None,
) -> List[CandidateSpec]:
    """Generate a bounded, deduplicated, deterministic set of CandidateSpec objects."""
    pol = policy or RepaymentOptimizerPolicy().validate()

    if not principals or not annual_interest_rates_pct or not tenures_months or not frequencies or not start_dates or not fee_treatments:
        raise ValueError("Search space dimensions cannot be empty.")

    norm_principals = sorted({dec2(p) for p in principals})
    norm_rates = sorted({dec4(r) for r in annual_interest_rates_pct})
    norm_tenures = sorted({int(t) for t in tenures_months})
    if preferred_tenure_months is not None and preferred_tenure_months not in norm_tenures:
        norm_tenures = sorted(set(norm_tenures) | {int(preferred_tenure_months)})

    norm_freqs = list(dict.fromkeys(frequencies))
    if preferred_frequency is not None and preferred_frequency not in norm_freqs:
        norm_freqs.append(preferred_frequency)

    norm_dates = sorted(set(start_dates))
    if preferred_start_date is not None and preferred_start_date not in norm_dates:
        norm_dates = sorted(set(norm_dates) | {preferred_start_date})

    norm_treatments = list(dict.fromkeys(fee_treatments))
    norm_flat_fee = dec2(flat_fee)
    norm_pct_fee = dec4(percentage_fee_pct)

    for p in norm_principals:
        if p < pol.min_principal or p > pol.max_principal:
            raise ValueError(f"Principal {p} outside policy bounds [{pol.min_principal}, {pol.max_principal}].")
    for r in norm_rates:
        if r < pol.min_annual_interest_rate_pct or r > pol.max_annual_interest_rate_pct:
            raise ValueError(
                f"Annual interest rate {r}% outside policy bounds "
                f"[{pol.min_annual_interest_rate_pct}%, {pol.max_annual_interest_rate_pct}%]."
            )
    for t in norm_tenures:
        if t < pol.min_tenure_months or t > pol.max_tenure_months:
            raise ValueError(f"Tenure {t} months outside policy bounds [{pol.min_tenure_months}, {pol.max_tenure_months}].")
    if norm_flat_fee < Decimal("0.00") or norm_pct_fee < Decimal("0.0000"):
        raise ValueError("Fees cannot be negative.")

    cartesian_size = (
        len(norm_principals)
        * len(norm_rates)
        * len(norm_treatments)
        * len(norm_tenures)
        * len(norm_freqs)
        * len(norm_dates)
    )
    if cartesian_size > pol.max_candidates:
        raise ValueError(
            f"Candidate search space ({cartesian_size}) exceeds maximum allowed candidates ({pol.max_candidates})."
        )

    candidates: List[CandidateSpec] = []
    seen_keys: Set[Tuple[Any, ...]] = set()
    idx = 0

    for p in norm_principals:
        for r in norm_rates:
            for ft in norm_treatments:
                for t in norm_tenures:
                    for freq in norm_freqs:
                        for sd in norm_dates:
                            dedup_key = (p, r, norm_flat_fee, norm_pct_fee, ft.value, t, freq.value, sd)
                            if dedup_key in seen_keys:
                                continue
                            seen_keys.add(dedup_key)
                            idx += 1
                            is_pref = (
                                (preferred_tenure_months is None or t == preferred_tenure_months)
                                and (preferred_frequency is None or freq == preferred_frequency)
                                and (preferred_start_date is None or sd == preferred_start_date)
                                and (
                                    preferred_tenure_months is not None
                                    or preferred_frequency is not None
                                    or preferred_start_date is not None
                                )
                            )
                            candidates.append(
                                CandidateSpec(
                                    candidate_id=f"PLAN-{idx:03d}",
                                    principal=p,
                                    annual_interest_rate_pct=r,
                                    flat_fee=norm_flat_fee,
                                    percentage_fee_pct=norm_pct_fee,
                                    fee_treatment=ft,
                                    tenure_months=t,
                                    repayment_frequency=freq,
                                    start_date=sd,
                                    is_user_preferred=is_pref,
                                )
                            )

    return candidates
