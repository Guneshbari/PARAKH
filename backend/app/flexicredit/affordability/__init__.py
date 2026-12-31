"""FlexiCredit Dedicated Affordability Assessment Engine (Priority 4)."""
from app.flexicredit.affordability.engine import (
    AffordabilityClassification,
    evaluate_affordability,
)
from app.flexicredit.affordability.policy import (
    AFFORDABILITY_POLICY_VERSION,
    AffordabilityAssumptions,
    get_default_affordability_assumptions,
)

__all__ = [
    "AFFORDABILITY_POLICY_VERSION",
    "AffordabilityAssumptions",
    "AffordabilityClassification",
    "evaluate_affordability",
    "get_default_affordability_assumptions",
]
