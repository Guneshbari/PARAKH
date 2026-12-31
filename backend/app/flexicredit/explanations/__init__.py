"""FlexiCredit Multilingual Explanation System package (Priority 8)."""
from app.flexicredit.explanations.catalog import CATALOG_VERSIONS, EXPLANATION_TEMPLATES
from app.flexicredit.explanations.contracts import (
    EXPLANATION_CONTRACT_VERSION,
    ExplanationDomain,
    LocalizedExplanation,
    SupportedLocale,
)
from app.flexicredit.explanations.formatting import format_date_str, format_money, format_percent
from app.flexicredit.explanations.renderer import render_localized_explanation, validate_catalog_consistency
from app.flexicredit.explanations.terminology import FINANCIAL_TERMINOLOGY, TERMINOLOGY_CATALOG_VERSION

__all__ = [
    "CATALOG_VERSIONS",
    "EXPLANATION_CONTRACT_VERSION",
    "EXPLANATION_TEMPLATES",
    "ExplanationDomain",
    "FINANCIAL_TERMINOLOGY",
    "LocalizedExplanation",
    "SupportedLocale",
    "TERMINOLOGY_CATALOG_VERSION",
    "format_date_str",
    "format_money",
    "format_percent",
    "render_localized_explanation",
    "validate_catalog_consistency",
]
