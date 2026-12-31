"""Transparent multi-criteria ranking of FEASIBLE repayment plans (Priority 6)."""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List

from app.flexicredit.repayment.models import EvaluatedPlan, FeasibilityStatus
from app.flexicredit.repayment.policy import RepaymentOptimizerPolicy

_ZERO = Decimal("0.0000")
_ONE = Decimal("1.0000")
_Q4 = Decimal("0.0001")


def _norm_higher_better(val: Decimal, min_v: Decimal, max_v: Decimal) -> Decimal:
    if max_v == min_v:
        return _ONE
    return ((val - min_v) / (max_v - min_v)).quantize(_Q4, rounding=ROUND_HALF_UP)


def _norm_lower_better(val: Decimal, min_v: Decimal, max_v: Decimal) -> Decimal:
    if max_v == min_v:
        return _ONE
    return ((max_v - val) / (max_v - min_v)).quantize(_Q4, rounding=ROUND_HALF_UP)


def rank_feasible_plans(
    plans: List[EvaluatedPlan],
    policy: RepaymentOptimizerPolicy,
) -> List[EvaluatedPlan]:
    """Rank only FEASIBLE plans using transparent normalized criteria and deterministic tie-breaking.

    Infeasible and insufficient-evidence plans remain unranked (rank_position=None).
    """
    feasible = [p for p in plans if p.feasibility_status == FeasibilityStatus.FEASIBLE]
    non_feasible = [p for p in plans if p.feasibility_status != FeasibilityStatus.FEASIBLE]

    if not feasible:
        return non_feasible

    stress_heads = [p.stress_headroom if p.stress_headroom is not None else Decimal("0.00") for p in feasible]
    total_costs = [p.amortization.total_interest + p.amortization.total_fees for p in feasible]
    exp_burdens = [p.expected_installment_to_income if p.expected_installment_to_income is not None else Decimal("1.0000") for p in feasible]
    tenures = [Decimal(p.spec.tenure_months) for p in feasible]
    liq_heads = [p.liquidity_reserve_headroom if p.liquidity_reserve_headroom is not None else Decimal("0.00") for p in feasible]

    min_sh, max_sh = min(stress_heads), max(stress_heads)
    min_tc, max_tc = min(total_costs), max(total_costs)
    min_eb, max_eb = min(exp_burdens), max(exp_burdens)
    min_tn, max_tn = min(tenures), max(tenures)
    min_lh, max_lh = min(liq_heads), max(liq_heads)

    scored: List[EvaluatedPlan] = []
    for p in feasible:
        sh = p.stress_headroom if p.stress_headroom is not None else Decimal("0.00")
        tc = p.amortization.total_interest + p.amortization.total_fees
        eb = p.expected_installment_to_income if p.expected_installment_to_income is not None else Decimal("1.0000")
        tn = Decimal(p.spec.tenure_months)
        lh = p.liquidity_reserve_headroom if p.liquidity_reserve_headroom is not None else Decimal("0.00")

        s_sh = _norm_higher_better(sh, min_sh, max_sh)
        s_tc = _norm_lower_better(tc, min_tc, max_tc)
        s_eb = _norm_lower_better(eb, min_eb, max_eb)
        s_tn = _norm_lower_better(tn, min_tn, max_tn)
        s_lh = _norm_higher_better(lh, min_lh, max_lh)

        composite = (
            policy.weight_stress_headroom * s_sh
            + policy.weight_total_cost * s_tc
            + policy.weight_expected_burden * s_eb
            + policy.weight_tenure_efficiency * s_tn
            + policy.weight_liquidity_buffer * s_lh
        ).quantize(_Q4, rounding=ROUND_HALF_UP)

        breakdown: Dict[str, str] = {
            "stress_headroom_norm": str(s_sh),
            "total_cost_norm": str(s_tc),
            "expected_burden_norm": str(s_eb),
            "tenure_efficiency_norm": str(s_tn),
            "liquidity_buffer_norm": str(s_lh),
            "composite_score": str(composite),
        }

        scored.append(
            replace(
                p,
                ranking_score=composite,
                ranking_breakdown=breakdown,
            )
        )

    # Deterministic sort with explicit tie-breakers
    scored.sort(
        key=lambda p: (
            -(p.ranking_score if p.ranking_score is not None else _ZERO),
            -(p.stress_headroom if p.stress_headroom is not None else Decimal("0.00")),
            p.amortization.total_repayment,
            p.spec.tenure_months,
            p.spec.candidate_id,
        )
    )

    ranked_feasible = [replace(p, rank_position=idx + 1) for idx, p in enumerate(scored)]
    return ranked_feasible + non_feasible
