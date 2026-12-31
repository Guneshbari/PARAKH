"""FlexiCredit deterministic financial simulation and aggregation domain package."""
from app.flexicredit.aggregation import (
    AGGREGATION_CONTRACT_VERSION,
    aggregate_income_timeline,
)
from app.flexicredit.classification import classify_income_recurrence
from app.flexicredit.idempotency import compute_event_idempotency_key
from app.flexicredit.normalization import (
    DEFAULT_BUSINESS_TIMEZONE,
    VALID_ISO_CURRENCIES,
    get_business_month_key,
    get_business_week_start,
    normalize_currency_amount,
    normalize_timestamp,
    quantize_money,
    validate_currency,
)

__all__ = [
    "AGGREGATION_CONTRACT_VERSION",
    "DEFAULT_BUSINESS_TIMEZONE",
    "VALID_ISO_CURRENCIES",
    "aggregate_income_timeline",
    "classify_income_recurrence",
    "compute_event_idempotency_key",
    "get_business_month_key",
    "get_business_week_start",
    "normalize_currency_amount",
    "normalize_timestamp",
    "quantize_money",
    "validate_currency",
]
