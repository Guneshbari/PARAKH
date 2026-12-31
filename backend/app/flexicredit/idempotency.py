"""Deterministic duplicate-detection and idempotency key generation for IncomeEvent."""
import hashlib
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from uuid import UUID

from app.flexicredit.normalization import quantize_money, validate_currency


def compute_event_idempotency_key(
    income_source_id: UUID,
    event_type: str,
    gross_amount: Decimal,
    currency: str,
    occurred_at_utc: datetime,
    external_event_id: Optional[str] = None,
    earning_period_start: Optional[date] = None,
    earning_period_end: Optional[date] = None,
    sequence_discriminator: Optional[str] = None,
) -> str:
    """Compute a deterministic SHA-256 idempotency key scoped to an IncomeSource.

    Rules:
    - If external_event_id is provided, key is strictly source-scoped to external_event_id.
    - Otherwise, uses a multi-attribute fallback fingerprint including source_id,
      event_type, exact UTC timestamp, earning period, quantized amount, currency,
      and optional sequence_discriminator (never amount + date alone).
    """
    src_str = str(income_source_id)
    if external_event_id is not None and external_event_id.strip():
        payload = f"EXT|{src_str}|{external_event_id.strip()}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    amt_str = str(quantize_money(gross_amount))
    cur_str = validate_currency(currency)
    ts_str = occurred_at_utc.isoformat()
    p_start = earning_period_start.isoformat() if earning_period_start else ""
    p_end = earning_period_end.isoformat() if earning_period_end else ""
    disc = sequence_discriminator.strip() if sequence_discriminator else ""
    payload = f"FP|{src_str}|{event_type.upper()}|{ts_str}|{p_start}|{p_end}|{amt_str}|{cur_str}|{disc}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
