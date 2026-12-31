"""Versioned affordability calculation policy and threshold configuration (Priority 4)."""
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, Optional

AFFORDABILITY_POLICY_VERSION = "credora-affordability-v1.0.0"

_Q4 = Decimal("0.0001")


def _dec(val: Any) -> Decimal:
    if isinstance(val, float):
        raise ValueError("Binary float is not permitted for policy thresholds; use Decimal or str.")
    return Decimal(str(val)).quantize(_Q4, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class AffordabilityAssumptions:
    """Versioned, configurable thresholds for deterministic affordability assessment.

    All thresholds are prototype decision-support parameters and NOT regulatory standards.
    """

    policy_version: str = AFFORDABILITY_POLICY_VERSION
    max_repayment_to_residual_ratio: Decimal = Decimal("0.6000")
    max_total_debt_to_income_ratio: Decimal = Decimal("0.5000")
    min_liquidity_reserve_months: Decimal = Decimal("1.0000")
    reserve_replenishment_months: Decimal = Decimal("3.0000")
    max_liquidity_age_days: int = 90
    require_verified_evidence: bool = False

    def validate(self) -> "AffordabilityAssumptions":
        if not (Decimal("0.1000") <= self.max_repayment_to_residual_ratio <= Decimal("0.9000")):
            raise ValueError("max_repayment_to_residual_ratio must be in [0.10, 0.90].")
        if not (Decimal("0.1000") <= self.max_total_debt_to_income_ratio <= Decimal("0.8000")):
            raise ValueError("max_total_debt_to_income_ratio must be in [0.10, 0.80].")
        if not (Decimal("0.0000") <= self.min_liquidity_reserve_months <= Decimal("12.0000")):
            raise ValueError("min_liquidity_reserve_months must be in [0.00, 12.00].")
        if not (Decimal("1.0000") <= self.reserve_replenishment_months <= Decimal("24.0000")):
            raise ValueError("reserve_replenishment_months must be in [1.00, 24.00].")
        if not (1 <= self.max_liquidity_age_days <= 365):
            raise ValueError("max_liquidity_age_days must be in [1, 365].")
        return self

    def to_dict(self) -> Dict[str, Any]:
        return {
            "policy_version": self.policy_version,
            "max_repayment_to_residual_ratio": str(self.max_repayment_to_residual_ratio),
            "max_total_debt_to_income_ratio": str(self.max_total_debt_to_income_ratio),
            "min_liquidity_reserve_months": str(self.min_liquidity_reserve_months),
            "reserve_replenishment_months": str(self.reserve_replenishment_months),
            "max_liquidity_age_days": self.max_liquidity_age_days,
            "require_verified_evidence": self.require_verified_evidence,
            "governance_note": (
                "Configurable prototype affordability safeguards; NOT regulatory lending standards "
                "and NOT a probability of default."
            ),
        }


def get_default_affordability_assumptions(
    overrides: Optional[Dict[str, Any]] = None,
) -> AffordabilityAssumptions:
    """Build and validate AffordabilityAssumptions with optional explicit overrides."""
    if not overrides:
        return AffordabilityAssumptions().validate()
    return AffordabilityAssumptions(
        max_repayment_to_residual_ratio=_dec(
            overrides.get("max_repayment_to_residual_ratio", "0.6000")
        ),
        max_total_debt_to_income_ratio=_dec(
            overrides.get("max_total_debt_to_income_ratio", "0.5000")
        ),
        min_liquidity_reserve_months=_dec(
            overrides.get("min_liquidity_reserve_months", "1.0000")
        ),
        reserve_replenishment_months=_dec(
            overrides.get("reserve_replenishment_months", "3.0000")
        ),
        max_liquidity_age_days=int(overrides.get("max_liquidity_age_days", 90)),
        require_verified_evidence=bool(overrides.get("require_verified_evidence", False)),
    ).validate()
