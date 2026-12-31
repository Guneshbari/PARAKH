"""Versioned contracts for Priority 8 Multilingual Explanation System."""
from __future__ import annotations

import enum
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional

EXPLANATION_CONTRACT_VERSION = "credora-explanation-contract-v1.0.0"


class SupportedLocale(str, enum.Enum):
    """Supported explanation locales."""

    EN = "en"
    HI = "hi"


class ExplanationDomain(str, enum.Enum):
    """Seven supported explanation domains."""

    STUDENT_ASSESSMENT = "STUDENT_ASSESSMENT"
    GIG_WORKER_ASSESSMENT = "GIG_WORKER_ASSESSMENT"
    INCOME_AGGREGATION = "INCOME_AGGREGATION"
    SCENARIO_SIMULATION = "SCENARIO_SIMULATION"
    AFFORDABILITY = "AFFORDABILITY"
    REPAYMENT_OPTIMIZATION = "REPAYMENT_OPTIMIZATION"
    FINANCIAL_MONITORING = "FINANCIAL_MONITORING"


@dataclass(frozen=True)
class LocalizedExplanation:
    """Canonical localized explanation payload preserving invariant calculation outputs."""

    explanation_code: str
    domain: ExplanationDomain
    locale: str
    catalog_version: str
    contract_version: str
    source_entity_type: str
    source_entity_id: str
    calculation_policy_version: str
    classification_code: str
    template_id: str
    parameters: Dict[str, Any]
    rendered_title: str
    rendered_summary: str
    rendered_details: List[str]
    limitations: List[str]
    fallback_used: bool
    fallback_reason: Optional[str]
    generated_at: datetime
    terminology_version: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "explanation_code": self.explanation_code,
            "domain": self.domain.value,
            "locale": self.locale,
            "catalog_version": self.catalog_version,
            "contract_version": self.contract_version,
            "terminology_version": self.terminology_version,
            "source_entity_type": self.source_entity_type,
            "source_entity_id": self.source_entity_id,
            "calculation_policy_version": self.calculation_policy_version,
            "classification_code": self.classification_code,
            "template_id": self.template_id,
            "parameters": self.parameters,
            "rendered_title": self.rendered_title,
            "rendered_summary": self.rendered_summary,
            "rendered_details": self.rendered_details,
            "limitations": self.limitations,
            "fallback_used": self.fallback_used,
            "fallback_reason": self.fallback_reason,
            "generated_at": self.generated_at.isoformat(),
        }
