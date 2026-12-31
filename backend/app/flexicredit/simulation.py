"""Deterministic Income Scenario Simulation Engine for FlexiCredit (Priority 3)."""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import math
import random
from statistics import median
from typing import Any, Dict, List, Optional, Sequence, Tuple

from app.flexicredit.aggregation import aggregate_income_timeline
from app.flexicredit.normalization import DEFAULT_BUSINESS_TIMEZONE, quantize_money
from app.flexicredit.scenario_assumptions import (
    DEFAULT_ASSUMPTION_VERSION,
    RANDOM_ALGORITHM_ID,
    SIMULATION_ENGINE_VERSION,
    ScenarioAssumptionProfile,
    get_default_assumption_profiles,
)
from app.models.income import IncomeEvent, IncomeEventStatus, IncomeEventType, IncomeSource
from app.models.student import VerificationStatus

_ZERO = Decimal("0.00")
_MONEY_Q = Decimal("0.01")
_PCT_Q = Decimal("0.01")
_WEEKS_PER_MONTH = Decimal("4.3333")

HORIZON_CONFIG: Dict[str, Tuple[int, int]] = {
    "1_MONTH": (4, 1),
    "3_MONTHS": (13, 3),
    "6_MONTHS": (26, 6),
}


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def analyze_historical_income(
    sources: Sequence[IncomeSource],
    events: Sequence[IncomeEvent],
    observation_start: datetime,
    observation_end: datetime,
    business_timezone: str = DEFAULT_BUSINESS_TIMEZONE,
) -> Dict[str, Any]:
    """Derive deterministic historical statistics strictly within [observation_start, observation_end)."""
    ws = _as_utc(observation_start)
    we = _as_utc(observation_end)
    if we <= ws:
        raise ValueError("observation_end must be strictly greater than observation_start.")

    # Strict cutoff: exclude any event at or after observation_end (zero future-data leakage)
    bounded_events = [e for e in events if ws <= _as_utc(e.occurred_at_utc) < we]
    agg = aggregate_income_timeline(
        sources=sources,
        events=bounded_events,
        window_start=ws,
        window_end=we,
        business_timezone=business_timezone,
    )
    primary = agg["primary_summary"]
    weekly_vals = [Decimal(w["net_settled"]) for w in primary["weekly_totals"]]
    monthly_vals = [Decimal(m["net_settled"]) for m in primary["monthly_totals"]]

    obs_days = agg["observation_days"]
    settled_count = sum(
        1
        for e in bounded_events
        if e.status == IncomeEventStatus.SETTLED
        and e.event_type not in (IncomeEventType.REVERSAL, IncomeEventType.REFUND)
    )
    verified_sources = agg["verified_source_count"]

    if weekly_vals:
        mean_w = (sum(weekly_vals) / Decimal(len(weekly_vals))).quantize(_MONEY_Q, rounding=ROUND_HALF_UP)
        med_w = Decimal(str(median([float(x) for x in weekly_vals]))).quantize(_MONEY_Q, rounding=ROUND_HALF_UP)
        min_w = min(weekly_vals)
        max_w = max(weekly_vals)
        if len(weekly_vals) >= 2 and float(mean_w) > 0:
            var_w = sum((float(x) - float(mean_w)) ** 2 for x in weekly_vals) / len(weekly_vals)
            cv_w = Decimal(str(min(5.0, math.sqrt(var_w) / float(mean_w)))).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        else:
            cv_w = Decimal("0.0000")
    else:
        mean_w = med_w = min_w = max_w = _ZERO
        cv_w = Decimal("0.0000")

    # Sufficiency & confidence (explicitly non-probabilistic)
    if settled_count < 3 or obs_days < 14 or Decimal(primary["net_settled_income"]) <= _ZERO:
        sufficiency = "INSUFFICIENT_DATA"
        confidence = "LOW"
    elif settled_count < 6 or obs_days < 30:
        sufficiency = "LIMITED_DATA"
        confidence = "LOW"
    elif settled_count >= 10 and obs_days >= 60 and verified_sources >= 1:
        sufficiency = "STRONG_DATA"
        confidence = "HIGH"
    else:
        sufficiency = "ADEQUATE_DATA"
        confidence = "MODERATE"

    has_observed_seasonality = obs_days >= 180 and settled_count >= 12

    return {
        "aggregation": agg,
        "observation_days": obs_days,
        "settled_event_count": settled_count,
        "weekly_mean": str(mean_w),
        "weekly_median": str(med_w),
        "weekly_min": str(min_w),
        "weekly_max": str(max_w),
        "weekly_cv": str(cv_w),
        "monthly_observed_count": len(monthly_vals),
        "data_sufficiency": sufficiency,
        "confidence_label": confidence,
        "has_observed_seasonality": has_observed_seasonality,
    }


def _simulate_single_scenario(
    scenario_type: str,
    profile: ScenarioAssumptionProfile,
    source_breakdown: List[Dict[str, Any]],
    observation_days: int,
    horizon_weeks: int,
    horizon_months: int,
    granularity: str,
    forecast_start: datetime,
    seed: int,
    has_observed_seasonality: bool,
    weekly_cv: Decimal,
) -> Dict[str, Any]:
    rng = random.Random(seed)
    obs_weeks = max(Decimal("1"), Decimal(str(observation_days)) / Decimal("7"))

    # Base weekly earning rate per source from historical net settled income
    source_baselines: List[Tuple[str, str, Decimal]] = []
    for sb in source_breakdown:
        net_val = Decimal(sb["net_settled"])
        base_weekly = (net_val / obs_weeks).quantize(_MONEY_Q, rounding=ROUND_HALF_UP) if net_val > _ZERO else _ZERO
        source_baselines.append((sb["source_id"], sb["display_name"], base_weekly))

    # Build gap week indices deterministically
    gap_weeks_count = min(horizon_weeks, round((profile.gap_duration_days / 7.0) * max(1, profile.gap_frequency_per_quarter) * (horizon_months / 3.0))) if profile.gap_duration_days > 0 and profile.gap_frequency_per_quarter > 0 else 0
    gap_week_indices = set()
    gap_details: List[Dict[str, Any]] = []
    if gap_weeks_count > 0:
        step = max(1, horizon_weeks // (gap_weeks_count + 1))
        for g in range(gap_weeks_count):
            idx = min(horizon_weeks - 1, (g + 1) * step - 1)
            gap_week_indices.add(idx)
            g_start = (forecast_start + timedelta(days=idx * 7)).date().isoformat()
            g_end = (forecast_start + timedelta(days=(idx + 1) * 7)).date().isoformat()
            gap_details.append({
                "week_index": idx + 1,
                "gap_start": g_start,
                "gap_end": g_end,
                "duration_days": min(7, profile.gap_duration_days),
                "reason": f"Configured {scenario_type} income gap assumption",
            })

    delay_weeks = profile.payout_delay_days // 7
    seasonal_basis = "OBSERVED" if has_observed_seasonality else ("HYPOTHETICAL" if profile.seasonal_multiplier != Decimal("1.0000") else "NEUTRAL")

    # Initialize period buckets (earned vs cash_receipts separated; delayed cash never double-counted)
    earned_by_week: List[Decimal] = [_ZERO for _ in range(horizon_weeks)]
    receipts_by_week: List[Decimal] = [_ZERO for _ in range(horizon_weeks)]
    delayed_unreceived = _ZERO
    source_totals: Dict[str, Dict[str, Any]] = {
        sid: {
            "source_id": sid,
            "display_name": sname,
            "baseline_weekly": str(base_w),
            "projected_earned": _ZERO,
            "projected_cash_receipts": _ZERO,
            "shock_factor_applied": "1.0000",
        }
        for sid, sname, base_w in source_baselines
    }

    vol_scale = float(profile.volatility_shock_scale) * min(1.5, max(0.25, float(weekly_cv) if float(weekly_cv) > 0 else 0.5))
    corr = float(profile.common_shock_correlation)

    for w_idx in range(horizon_weeks):
        common_z = rng.gauss(0.0, 1.0)
        is_gap = w_idx in gap_week_indices
        for sid, _, base_w in source_baselines:
            if base_w <= _ZERO:
                continue
            idio_z = rng.gauss(0.0, 1.0)
            blended_z = corr * common_z + (1.0 - corr) * idio_z
            stochastic_factor = max(0.55, min(1.45, 1.0 + vol_scale * blended_z))
            src_shock = profile.source_specific_shocks.get(sid, Decimal("1.0000"))

            combined_factor = (
                profile.activity_multiplier
                * profile.income_adjustment_factor
                * profile.seasonal_multiplier
                * src_shock
                * Decimal(str(round(stochastic_factor, 4)))
            )
            earned = _ZERO if is_gap else (base_w * combined_factor).quantize(_MONEY_Q, rounding=ROUND_HALF_UP)
            earned_by_week[w_idx] += earned
            source_totals[sid]["projected_earned"] += earned

            receipt_idx = w_idx + delay_weeks
            if receipt_idx < horizon_weeks:
                receipts_by_week[receipt_idx] += earned
                source_totals[sid]["projected_cash_receipts"] += earned
            else:
                delayed_unreceived += earned

    # Build period projections
    weekly_periods: List[Dict[str, Any]] = []
    cum_earned = _ZERO
    cum_receipts = _ZERO
    for w_idx in range(horizon_weeks):
        p_start = (forecast_start + timedelta(days=w_idx * 7)).date()
        p_end = (forecast_start + timedelta(days=(w_idx + 1) * 7)).date()
        cum_earned += earned_by_week[w_idx]
        cum_receipts += receipts_by_week[w_idx]
        weekly_periods.append({
            "period_index": w_idx + 1,
            "period_label": f"W{w_idx + 1}",
            "period_start": p_start.isoformat(),
            "period_end": p_end.isoformat(),
            "projected_earned": str(earned_by_week[w_idx]),
            "projected_cash_receipts": str(receipts_by_week[w_idx]),
            "cumulative_earned": str(cum_earned),
            "cumulative_cash_receipts": str(cum_receipts),
            "is_gap_period": w_idx in gap_week_indices,
        })

    # Roll up weekly into monthly buckets cleanly (1-to-1 assignment, zero double counting)
    monthly_buckets: Dict[int, Tuple[Decimal, Decimal]] = defaultdict(lambda: (_ZERO, _ZERO))
    for w_idx in range(horizon_weeks):
        m_idx = min(horizon_months - 1, int(w_idx * horizon_months / horizon_weeks))
        e_prev, r_prev = monthly_buckets[m_idx]
        monthly_buckets[m_idx] = (e_prev + earned_by_week[w_idx], r_prev + receipts_by_week[w_idx])

    monthly_periods: List[Dict[str, Any]] = []
    m_cum_earned = _ZERO
    m_cum_receipts = _ZERO
    for m_idx in range(horizon_months):
        e_val, r_val = monthly_buckets[m_idx]
        m_cum_earned += e_val
        m_cum_receipts += r_val
        monthly_periods.append({
            "period_index": m_idx + 1,
            "period_label": f"M{m_idx + 1}",
            "projected_earned": str(e_val),
            "projected_cash_receipts": str(r_val),
            "cumulative_earned": str(m_cum_earned),
            "cumulative_cash_receipts": str(m_cum_receipts),
        })

    total_earned = sum(earned_by_week, _ZERO)
    total_receipts = sum(receipts_by_week, _ZERO)
    avg_monthly_earned = (total_earned / Decimal(horizon_months)).quantize(_MONEY_Q, rounding=ROUND_HALF_UP)

    return {
        "scenario_type": scenario_type,
        "assumption_profile_id": profile.assumption_profile_id,
        "assumption_version": profile.assumption_version,
        "seasonal_evidence_basis": seasonal_basis,
        "total_projected_earned": str(total_earned),
        "total_projected_cash_receipts": str(total_receipts),
        "earned_but_delayed_beyond_horizon": str(delayed_unreceived),
        "average_monthly_projected_earned": str(avg_monthly_earned),
        "income_gaps": gap_details,
        "payout_delay_days": profile.payout_delay_days,
        "periods": weekly_periods if granularity == "WEEKLY" else monthly_periods,
        "weekly_periods": weekly_periods,
        "monthly_periods": monthly_periods,
        "source_projections": [
            {
                "source_id": v["source_id"],
                "display_name": v["display_name"],
                "baseline_weekly": v["baseline_weekly"],
                "projected_earned": str(v["projected_earned"]),
                "projected_cash_receipts": str(v["projected_cash_receipts"]),
            }
            for v in source_totals.values()
        ],
        "assumptions_applied": profile.to_metadata_list(),
        "explanation": (
            f"{scenario_type} simulation over {horizon_months} month(s) ({horizon_weeks} weeks): "
            f"activity={profile.activity_multiplier}x, earning_rate={profile.income_adjustment_factor}x, "
            f"seasonal={profile.seasonal_multiplier}x ({seasonal_basis}), delay={profile.payout_delay_days}d, "
            f"gaps={len(gap_details)}. Total projected earned={total_earned}, expected cash receipts={total_receipts}."
        ),
    }


def run_income_simulation(
    sources: Sequence[IncomeSource],
    events: Sequence[IncomeEvent],
    observation_start: datetime,
    observation_end: datetime,
    horizon: str = "3_MONTHS",
    granularity: str = "MONTHLY",
    seed: int = 42,
    business_timezone: str = DEFAULT_BUSINESS_TIMEZONE,
    assumption_overrides: Optional[Dict[str, Dict[str, Any]]] = None,
    fixed_baseline_monthly_override: Optional[Decimal] = None,
    included_source_ids: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Run deterministic 3-scenario simulation + FIXED_MONTHLY_INCOME_BASELINE comparison."""
    if horizon not in HORIZON_CONFIG:
        raise ValueError(f"Unsupported horizon '{horizon}'; expected one of {list(HORIZON_CONFIG.keys())}.")
    if granularity not in ("WEEKLY", "MONTHLY"):
        raise ValueError("granularity must be WEEKLY or MONTHLY.")

    horizon_weeks, horizon_months = HORIZON_CONFIG[horizon]
    filtered_sources = (
        [s for s in sources if str(s.id) in set(included_source_ids)]
        if included_source_ids is not None
        else list(sources)
    )
    allowed_ids = {s.id for s in filtered_sources}
    filtered_events = [e for e in events if e.income_source_id in allowed_ids]

    hist = analyze_historical_income(
        sources=filtered_sources,
        events=filtered_events,
        observation_start=observation_start,
        observation_end=observation_end,
        business_timezone=business_timezone,
    )
    agg = hist["aggregation"]
    primary = agg["primary_summary"]
    profiles = get_default_assumption_profiles(assumption_overrides)

    forecast_start = _as_utc(observation_end)
    scenarios: Dict[str, Dict[str, Any]] = {}
    for idx, stype in enumerate(("OPTIMISTIC", "EXPECTED", "STRESS")):
        scenarios[stype] = _simulate_single_scenario(
            scenario_type=stype,
            profile=profiles[stype],
            source_breakdown=primary["source_breakdown"],
            observation_days=hist["observation_days"],
            horizon_weeks=horizon_weeks,
            horizon_months=horizon_months,
            granularity=granularity,
            forecast_start=forecast_start,
            seed=seed + idx * 101,
            has_observed_seasonality=hist["has_observed_seasonality"],
            weekly_cv=Decimal(hist["weekly_cv"]),
        )

    # Fixed monthly income baseline (independent of scenario multipliers)
    if fixed_baseline_monthly_override is not None:
        fixed_monthly = quantize_money(fixed_baseline_monthly_override)
        baseline_method = "EXPLICIT_BENCHMARK_OVERRIDE"
    else:
        fixed_monthly = (Decimal(hist["weekly_median"]) * _WEEKS_PER_MONTH).quantize(_MONEY_Q, rounding=ROUND_HALF_UP)
        baseline_method = "HISTORICAL_WEEKLY_MEDIAN_ANNUALIZED_MONTHLY (weekly_median * 4.3333)"

    fixed_horizon_total = (fixed_monthly * Decimal(horizon_months)).quantize(_MONEY_Q, rounding=ROUND_HALF_UP)
    comparisons: Dict[str, Dict[str, Any]] = {}
    for stype in ("OPTIMISTIC", "EXPECTED", "STRESS"):
        scen_total = Decimal(scenarios[stype]["total_projected_earned"])
        abs_diff = (scen_total - fixed_horizon_total).quantize(_MONEY_Q, rounding=ROUND_HALF_UP)
        if fixed_horizon_total > _ZERO:
            pct_diff = ((abs_diff / fixed_horizon_total) * Decimal("100")).quantize(_PCT_Q, rounding=ROUND_HALF_UP)
        else:
            pct_diff = None
        comparisons[stype] = {
            "scenario_total_earned": str(scen_total),
            "fixed_baseline_total": str(fixed_horizon_total),
            "absolute_difference": str(abs_diff),
            "percentage_difference": str(pct_diff) if pct_diff is not None else None,
        }

    limitations = [
        "Simulated income projections are planning estimates only and NOT observed, settled, verified, or guaranteed earnings.",
        "Fixed monthly income baseline is a reference comparison only; irregular earners experience intra-month volatility and payout timing gaps.",
        "This simulation does not predict default probability or constitute a loan approval decision.",
    ]
    if agg["currency_limitation"]:
        limitations.append(agg["currency_limitation"])
    if hist["data_sufficiency"] in ("INSUFFICIENT_DATA", "LIMITED_DATA"):
        limitations.append(
            f"Historical evidence is {hist['data_sufficiency']}; projections carry {hist['confidence_label']} confidence."
        )

    return {
        "engine_version": SIMULATION_ENGINE_VERSION,
        "assumption_version": DEFAULT_ASSUMPTION_VERSION,
        "random_algorithm": RANDOM_ALGORITHM_ID,
        "seed": seed,
        "horizon": horizon,
        "horizon_weeks": horizon_weeks,
        "horizon_months": horizon_months,
        "granularity": granularity,
        "currency": agg["primary_currency"],
        "currency_limitation": agg["currency_limitation"],
        "observation_window_start": agg["observation_window_start"],
        "observation_window_end": agg["observation_window_end"],
        "business_timezone": business_timezone,
        "data_sufficiency": hist["data_sufficiency"],
        "confidence_label": hist["confidence_label"],
        "historical_summary": {
            "net_settled_income": primary["net_settled_income"],
            "pending_payout_amount": primary["pending_payout_amount"],
            "delayed_payout_amount": primary["delayed_payout_amount"],
            "settled_event_count": hist["settled_event_count"],
            "observation_days": hist["observation_days"],
            "weekly_mean": hist["weekly_mean"],
            "weekly_median": hist["weekly_median"],
            "weekly_min": hist["weekly_min"],
            "weekly_max": hist["weekly_max"],
            "weekly_cv": hist["weekly_cv"],
            "data_quality_warnings": primary["data_quality_warnings"],
        },
        "fixed_monthly_income_baseline": {
            "label": "FIXED_MONTHLY_INCOME_BASELINE (Comparison Only — Not Guaranteed)",
            "method": baseline_method,
            "monthly_amount": str(fixed_monthly),
            "horizon_total": str(fixed_horizon_total),
            "comparisons_vs_scenarios": comparisons,
        },
        "scenarios": scenarios,
        "limitations": limitations,
    }
