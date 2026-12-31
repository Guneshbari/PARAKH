"""Versioned policy and constraint configuration for FlexiCredit Adaptive Repayment Optimization (Priority 6)."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, Optional

REPAYMENT_OPTIMIZER_POLICY_VERSION = "credora-repayment-optimizer-v1.0.0"
REPAYMENT_RANKING_POLICY_VERSION = "credora-repayment-ranking-v1.0.0"

_Q4 = Decimal("0.0001")
_Q2 = Decimal("0.01")


def dec4(val: Any) -> Decimal:
    """Convert non-float value to 4-decimal Decimal."""
    if isinstance(val, float):
        raise ValueError("Binary float is not permitted in repayment optimization; use Decimal or str.")
    return Decimal(str(val)).quantize(_Q4, rounding=ROUND_HALF_UP)


def dec2(val: Any) -> Decimal:
    """Convert non-float value to 2-decimal monetary Decimal."""
    if isinstance(val, float):
        raise ValueError("Binary float is not permitted in monetary calculations; use Decimal or str.")
    return Decimal(str(val)).quantize(_Q2, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class RepaymentOptimizerPolicy:
    """Versioned, bounded optimization constraints and ranking weights.

    All thresholds are prototype simulation safeguards, NOT regulatory lending standards.
    """

    policy_version: str = REPAYMENT_OPTIMIZER_POLICY_VERSION
    ranking_policy_version: str = REPAYMENT_RANKING_POLICY_VERSION
    max_candidates: int = 64
    max_installment_to_income_ratio: Decimal = Decimal("0.4000")
    max_total_debt_to_income_ratio: Decimal = Decimal("0.5000")
    max_installment_to_residual_ratio: Decimal = Decimal("0.6000")
    min_post_installment_stress_residual: Decimal = Decimal("0.00")
    require_strict_reserve_coverage: bool = False
    require_verified_evidence: bool = False
    min_principal: Decimal = Decimal("0.00")
    max_principal: Decimal = Decimal("5000000.00")
    min_annual_interest_rate_pct: Decimal = Decimal("0.0000")
    max_annual_interest_rate_pct: Decimal = Decimal("60.0000")
    min_tenure_months: int = 1
    max_tenure_months: int = 60

    # Transparent ranking weights (must sum to 1.0000)
    weight_stress_headroom: Decimal = Decimal("0.3500")
    weight_total_cost: Decimal = Decimal("0.2500")
    weight_expected_burden: Decimal = Decimal("0.2000")
    weight_tenure_efficiency: Decimal = Decimal("0.1000")
    weight_liquidity_buffer: Decimal = Decimal("0.1000")

    def validate(self) -> "RepaymentOptimizerPolicy":
        if not (1 <= self.max_candidates <= 250):
            raise ValueError("max_candidates must be in [1, 250].")
        if not (Decimal("0.0500") <= self.max_installment_to_income_ratio <= Decimal("0.9000")):
            raise ValueError("max_installment_to_income_ratio must be in [0.05, 0.90].")
        if not (Decimal("0.1000") <= self.max_total_debt_to_income_ratio <= Decimal("0.9000")):
            raise ValueError("max_total_debt_to_income_ratio must be in [0.10, 0.90].")
        if not (Decimal("0.1000") <= self.max_installment_to_residual_ratio <= Decimal("0.9500")):
            raise ValueError("max_installment_to_residual_ratio must be in [0.10, 0.95].")
        if self.min_post_installment_stress_residual < Decimal("0.00"):
            raise ValueError("min_post_installment_stress_residual cannot be negative.")
        if self.min_principal < Decimal("0.00") or self.max_principal <= self.min_principal:
            raise ValueError("Invalid principal bounds in policy.")
        if self.min_tenure_months < 1 or self.max_tenure_months < self.min_tenure_months:
            raise ValueError("Invalid tenure bounds in policy.")
        weight_sum = (
            self.weight_stress_headroom
            + self.weight_total_cost
            + self.weight_expected_burden
            + self.weight_tenure_efficiency
            + self.weight_liquidity_buffer
        )
        if weight_sum != Decimal("1.0000"):
            raise ValueError(f"Ranking weights must sum to 1.0000, got {weight_sum}.")
        return self

    def to_dict(self) -> Dict[str, Any]:
        return {
            "policy_version": self.policy_version,
            "ranking_policy_version": self.ranking_policy_version,
            "max_candidates": self.max_candidates,
            "max_installment_to_income_ratio": str(self.max_installment_to_income_ratio),
            "max_total_debt_to_income_ratio": str(self.max_total_debt_to_income_ratio),
            "max_installment_to_residual_ratio": str(self.max_installment_to_residual_ratio),
            "min_post_installment_stress_residual": str(self.min_post_installment_stress_residual),
            "require_strict_reserve_coverage": self.require_strict_reserve_coverage,
            "require_verified_evidence": self.require_verified_evidence,
            "min_principal": str(self.min_principal),
            "max_principal": str(self.max_principal),
            "min_annual_interest_rate_pct": str(self.min_annual_interest_rate_pct),
            "max_annual_interest_rate_pct": str(self.max_annual_interest_rate_pct),
            "min_tenure_months": self.min_tenure_months,
            "max_tenure_months": self.max_tenure_months,
            "ranking_weights": {
                "stress_headroom": str(self.weight_stress_headroom),
                "total_cost": str(self.weight_total_cost),
                "expected_burden": str(self.weight_expected_burden),
                "tenure_efficiency": str(self.weight_tenure_efficiency),
                "liquidity_buffer": str(self.weight_liquidity_buffer),
            },
            "governance_note": (
                "Configurable prototype repayment simulation safeguards; NOT regulatory lending standards, "
                "NOT lender quotes, and NOT loan approvals."
            ),
        }


def get_default_repayment_policy(
    overrides: Optional[Dict[str, Any]] = None,
) -> RepaymentOptimizerPolicy:
    """Build and validate RepaymentOptimizerPolicy with optional explicit overrides."""
    if not overrides:
        return RepaymentOptimizerPolicy().validate()
    return RepaymentOptimizerPolicy(
        max_candidates=int(overrides.get("max_candidates", 64)),
        max_installment_to_income_ratio=dec4(
            overrides.get("max_installment_to_income_ratio", "0.4000")
        ),
        max_total_debt_to_income_ratio=dec4(
            overrides.get("max_total_debt_to_income_ratio", "0.5000")
        ),
        max_installment_to_residual_ratio=dec4(
            overrides.get("max_installment_to_residual_ratio", "0.6000")
        ),
        min_post_installment_stress_residual=dec2(
            overrides.get("min_post_installment_stress_residual", "0.00")
        ),
        require_strict_reserve_coverage=bool(
            overrides.get("require_strict_reserve_coverage", False)
        ),
        require_verified_evidence=bool(overrides.get("require_verified_evidence", False)),
    ).validate()
