"""Stable deduplication keys and evidence fingerprints for Priority 7."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Dict

from app.flexicredit.monitoring.models import SignalCode


def compute_deduplication_key(
    *,
    applicant_profile_id: str,
    signal_code: SignalCode,
    source_context: str,
    window_key: str,
) -> str:
    """Deterministic deduplication key scoped to applicant, signal, source context, and window."""
    raw = f"{applicant_profile_id}:{signal_code.value}:{source_context}:{window_key}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:48]


def compute_evidence_fingerprint(payload: Dict[str, Any]) -> str:
    """Canonical SHA256 fingerprint of evaluated evidence values and thresholds."""
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:48]
