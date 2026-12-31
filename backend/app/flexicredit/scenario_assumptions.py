"""Versioned, bounded scenario assumption profiles for FlexiCredit (Priority 3)."""
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List, Optional

SIMULATION_ENGINE_VERSION = "flexicredit-scenario-sim/v1.0.0"
DEFAULT_ASSUMPTION_VERSION = "assumptions/v1.0.0"
RANDOM_ALGORITHM_ID = "python-mersenne-twister-seeded-v1"

_Q2 = Decimal("0.01")
_Q4 = Decimal("0.0001")


def _dec(val: Any, q: Decimal = _Q4) -> Decimal:
    if isinstance(val, float):
        raise ValueError("Binary float is not permitted for assumption factors; use Decimal or str.")
    return Decimal(str(val)).quantize(q, rounding=ROUND_HALF_UP)


def _check_bounds(name: str, val: Decimal, lo: Decimal, hi: Decimal) -> Decimal:
    if val < lo or val > hi:
        raise ValueError(f"Assumption '{name}' value {val} is outside allowed bounds [{lo}, {hi}].")
    return val


@dataclass(frozen=True)
class ScenarioAssumptionProfile:
    """Validated, bounded assumptions for a single scenario type."""

    assumption_profile_id: str
    assumption_version: str
    scenario_type: str  # OPTIMISTIC | EXPECTED | STRESS
    activity_multiplier: Decimal
    income_adjustment_factor: Decimal
    payout_delay_days: int
    gap_duration_days: int
    gap_frequency_per_quarter: int
    seasonal_multiplier: Decimal
    common_shock_correlation: Decimal
    source_specific_shocks: Dict[str, Decimal] = field(default_factory=dict)
    volatility_shock_scale: Decimal = Decimal("0.1500")

    def validate(self) -> "ScenarioAssumptionProfile":
        _check_bounds("activity_multiplier", self.activity_multiplier, Decimal("0.2000"), Decimal("1.5000"))
        _check_bounds("income_adjustment_factor", self.income_adjustment_factor, Decimal("0.2500"), Decimal("1.5000"))
        if not (0 <= self.payout_delay_days <= 60):
            raise ValueError(f"Assumption 'payout_delay_days' ({self.payout_delay_days}) must be in [0, 60].")
        if not (0 <= self.gap_duration_days <= 45):
            raise ValueError(f"Assumption 'gap_duration_days' ({self.gap_duration_days}) must be in [0, 45].")
        if not (0 <= self.gap_frequency_per_quarter <= 6):
            raise ValueError(
                f"Assumption 'gap_frequency_per_quarter' ({self.gap_frequency_per_quarter}) must be in [0, 6]."
            )
        _check_bounds("seasonal_multiplier", self.seasonal_multiplier, Decimal("0.4000"), Decimal("1.6000"))
        _check_bounds("common_shock_correlation", self.common_shock_correlation, Decimal("0.0000"), Decimal("1.0000"))
        _check_bounds("volatility_shock_scale", self.volatility_shock_scale, Decimal("0.0000"), Decimal("0.6000"))
        for sid, shock in self.source_specific_shocks.items():
            _check_bounds(f"source_specific_shocks[{sid}]", shock, Decimal("0.1000"), Decimal("1.5000"))
        return self

    def to_metadata_list(self) -> List[Dict[str, Any]]:
        """Return explicit factor metadata records as required by P3_04."""
        factors = [
            ("activity_multiplier", str(self.activity_multiplier), "ratio", "Working-day / activity scaling factor"),
            ("income_adjustment_factor", str(self.income_adjustment_factor), "ratio", "Scenario earning rate multiplier"),
            ("payout_delay_days", str(self.payout_delay_days), "days", "Expected settlement delay beyond earning period"),
            ("gap_duration_days", str(self.gap_duration_days), "days", "Duration of simulated earning interruption"),
            ("gap_frequency_per_quarter", str(self.gap_frequency_per_quarter), "count/quarter", "Frequency of income gaps"),
            ("seasonal_multiplier", str(self.seasonal_multiplier), "ratio", "Seasonal downturn/upturn multiplier"),
            ("common_shock_correlation", str(self.common_shock_correlation), "ratio", "Cross-source common shock weight"),
            ("volatility_shock_scale", str(self.volatility_shock_scale), "ratio", "Seeded dispersion scaling factor"),
        ]
        records = [
            {
                "assumption_profile_id": self.assumption_profile_id,
                "assumption_version": self.assumption_version,
                "scenario_type": self.scenario_type,
                "factor_name": name,
                "factor_value": val,
                "unit": unit,
                "source_or_global_scope": "GLOBAL",
                "description": desc,
                "effective_version": SIMULATION_ENGINE_VERSION,
            }
            for name, val, unit, desc in factors
        ]
        for sid, shock in sorted(self.source_specific_shocks.items()):
            records.append({
                "assumption_profile_id": self.assumption_profile_id,
                "assumption_version": self.assumption_version,
                "scenario_type": self.scenario_type,
                "factor_name": "source_specific_shock",
                "factor_value": str(shock),
                "unit": "ratio",
                "source_or_global_scope": f"SOURCE:{sid}",
                "description": "Source-specific shock multiplier",
                "effective_version": SIMULATION_ENGINE_VERSION,
            })
        return records


def get_default_assumption_profiles(
    overrides: Optional[Dict[str, Dict[str, Any]]] = None,
) -> Dict[str, ScenarioAssumptionProfile]:
    """Return validated OPTIMISTIC, EXPECTED, and STRESS assumption profiles with optional overrides."""
    defaults = {
        "OPTIMISTIC": {
            "assumption_profile_id": "default-optimistic-v1",
            "activity_multiplier": "1.1200",
            "income_adjustment_factor": "1.0800",
            "payout_delay_days": 0,
            "gap_duration_days": 0,
            "gap_frequency_per_quarter": 0,
            "seasonal_multiplier": "1.0500",
            "common_shock_correlation": "0.2000",
            "volatility_shock_scale": "0.0800",
        },
        "EXPECTED": {
            "assumption_profile_id": "default-expected-v1",
            "activity_multiplier": "1.0000",
            "income_adjustment_factor": "1.0000",
            "payout_delay_days": 2,
            "gap_duration_days": 0,
            "gap_frequency_per_quarter": 0,
            "seasonal_multiplier": "1.0000",
            "common_shock_correlation": "0.3500",
            "volatility_shock_scale": "0.1200",
        },
        "STRESS": {
            "assumption_profile_id": "default-stress-v1",
            "activity_multiplier": "0.7800",
            "income_adjustment_factor": "0.8500",
            "payout_delay_days": 10,
            "gap_duration_days": 7,
            "gap_frequency_per_quarter": 1,
            "seasonal_multiplier": "0.8800",
            "common_shock_correlation": "0.6500",
            "volatility_shock_scale": "0.2200",
        },
    }

    resolved: Dict[str, ScenarioAssumptionProfile] = {}
    for stype, base in defaults.items():
        ovr = (overrides or {}).get(stype, {})
        shocks_raw = ovr.get("source_specific_shocks") or {}
        shocks = {str(k): _dec(v) for k, v in shocks_raw.items()}
        profile = ScenarioAssumptionProfile(
            assumption_profile_id=str(ovr.get("assumption_profile_id", base["assumption_profile_id"])),
            assumption_version=DEFAULT_ASSUMPTION_VERSION,
            scenario_type=stype,
            activity_multiplier=_dec(ovr.get("activity_multiplier", base["activity_multiplier"])),
            income_adjustment_factor=_dec(ovr.get("income_adjustment_factor", base["income_adjustment_factor"])),
            payout_delay_days=int(ovr.get("payout_delay_days", base["payout_delay_days"])),
            gap_duration_days=int(ovr.get("gap_duration_days", base["gap_duration_days"])),
            gap_frequency_per_quarter=int(ovr.get("gap_frequency_per_quarter", base["gap_frequency_per_quarter"])),
            seasonal_multiplier=_dec(ovr.get("seasonal_multiplier", base["seasonal_multiplier"])),
            common_shock_correlation=_dec(ovr.get("common_shock_correlation", base["common_shock_correlation"])),
            source_specific_shocks=shocks,
            volatility_shock_scale=_dec(ovr.get("volatility_shock_scale", base["volatility_shock_scale"])),
        ).validate()
        resolved[stype] = profile
    return resolved
