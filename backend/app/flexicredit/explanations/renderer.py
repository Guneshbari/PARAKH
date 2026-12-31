"""Deterministic template renderer and placeholder validator (Priority 8)."""
from __future__ import annotations

import string
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.flexicredit.explanations.catalog import CATALOG_VERSIONS, EXPLANATION_TEMPLATES
from app.flexicredit.explanations.contracts import (
    EXPLANATION_CONTRACT_VERSION,
    ExplanationDomain,
    LocalizedExplanation,
    SupportedLocale,
)
from app.flexicredit.explanations.terminology import TERMINOLOGY_CATALOG_VERSION


def _extract_placeholders(template_str: str) -> set[str]:
    return {
        field_name
        for _, field_name, _, _ in string.Formatter().parse(template_str)
        if field_name is not None
    }


def validate_catalog_consistency() -> List[str]:
    """Verify every template has matching placeholders across en and hi catalogs."""
    errors: List[str] = []
    for tpl_id, locales in EXPLANATION_TEMPLATES.items():
        if "en" not in locales or "hi" not in locales:
            errors.append(f"Template {tpl_id} missing en or hi catalog.")
            continue
        for key in ("title", "summary", "detail_1", "detail_2", "limitation"):
            en_ph = _extract_placeholders(locales["en"][key])
            hi_ph = _extract_placeholders(locales["hi"][key])
            if en_ph != hi_ph:
                errors.append(f"Placeholder mismatch in {tpl_id}.{key}: en={en_ph} vs hi={hi_ph}")
    return errors


def render_localized_explanation(
    *,
    domain: ExplanationDomain,
    requested_locale: str,
    source_entity_type: str,
    source_entity_id: str,
    calculation_policy_version: str,
    classification_code: str,
    parameters: Dict[str, Any],
    extra_limitations: Optional[List[str]] = None,
    template_id: Optional[str] = None,
) -> LocalizedExplanation:
    """Render a deterministic localized explanation without mutating source values."""
    norm_locale = (requested_locale or "en").strip().lower()
    fallback_used = False
    fallback_reason: Optional[str] = None

    if norm_locale not in (SupportedLocale.EN.value, SupportedLocale.HI.value):
        fallback_used = True
        fallback_reason = f"Unsupported locale '{requested_locale}'; fell back to 'en'."
        effective_locale = SupportedLocale.EN.value
    else:
        effective_locale = norm_locale

    tpl_key = template_id or f"{domain.value}.DEFAULT"
    tpl_group = EXPLANATION_TEMPLATES.get(tpl_key)
    if tpl_group is None:
        raise ValueError(f"Unknown explanation template: {tpl_key}")

    if effective_locale not in tpl_group:
        fallback_used = True
        fallback_reason = f"Missing '{effective_locale}' translation for {tpl_key}; fell back to 'en'."
        effective_locale = SupportedLocale.EN.value

    tpl = tpl_group[effective_locale]
    safe_params = dict(parameters)
    safe_params.setdefault("classification", classification_code)
    safe_params.setdefault("policy_version", calculation_policy_version)

    rendered_title = tpl["title"].format(**safe_params)
    rendered_summary = tpl["summary"].format(**safe_params)
    rendered_details = [
        tpl["detail_1"].format(**safe_params),
        tpl["detail_2"].format(**safe_params),
    ]
    limitations = [tpl["limitation"].format(**safe_params)]
    if extra_limitations:
        limitations.extend(extra_limitations)

    return LocalizedExplanation(
        explanation_code=f"EXP.{domain.value}.{classification_code}",
        domain=domain,
        locale=effective_locale,
        catalog_version=CATALOG_VERSIONS[effective_locale],
        contract_version=EXPLANATION_CONTRACT_VERSION,
        terminology_version=TERMINOLOGY_CATALOG_VERSION,
        source_entity_type=source_entity_type,
        source_entity_id=source_entity_id,
        calculation_policy_version=calculation_policy_version,
        classification_code=classification_code,
        template_id=tpl_key,
        parameters=parameters,
        rendered_title=rendered_title,
        rendered_summary=rendered_summary,
        rendered_details=rendered_details,
        limitations=limitations,
        fallback_used=fallback_used,
        fallback_reason=fallback_reason,
        generated_at=datetime.now(timezone.utc),
    )
