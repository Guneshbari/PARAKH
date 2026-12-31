"""Currency, Decimal money, and UTC/business-timezone normalization for FlexiCredit."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Optional, Tuple, Union
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

DEFAULT_BUSINESS_TIMEZONE = "Asia/Kolkata"
_MONEY_Q = Decimal("0.01")
_RATE_Q = Decimal("0.000001")

VALID_ISO_CURRENCIES = frozenset({
    "AED", "AUD", "BDT", "BRL", "CAD", "CHF", "CNY", "EUR", "GBP",
    "HKD", "IDR", "INR", "JPY", "KRW", "LKR", "MYR", "NGN", "NPR",
    "NZD", "PHP", "PKR", "SAR", "SGD", "THB", "USD", "ZAR",
})


def validate_currency(code: str) -> str:
    """Validate and normalize an ISO-4217 3-letter currency code."""
    if not isinstance(code, str):
        raise ValueError("Currency code must be a string.")
    normalized = code.strip().upper()
    if len(normalized) != 3 or normalized not in VALID_ISO_CURRENCIES:
        raise ValueError(f"Unsupported or invalid ISO-4217 currency code: '{code}'.")
    return normalized


def quantize_money(value: Union[Decimal, int, str]) -> Decimal:
    """Convert numeric input to 2-decimal-place Decimal without binary float imprecision."""
    if isinstance(value, float):
        raise ValueError("Binary float is not permitted for monetary amounts; pass Decimal or str.")
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid monetary amount: '{value}'.") from exc
    if not dec.is_finite():
        raise ValueError(f"Non-finite monetary amount is not permitted: '{value}'.")
    return dec.quantize(_MONEY_Q, rounding=ROUND_HALF_UP)


def normalize_timestamp(value: Union[datetime, str]) -> Tuple[datetime, Optional[str]]:
    """Normalize a datetime or ISO-8601 string to UTC while preserving original offset."""
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            raise ValueError("Timestamp string cannot be empty.")
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"Invalid ISO-8601 timestamp: '{value}'.") from exc
    elif isinstance(value, datetime):
        dt = value
    else:
        raise ValueError(f"Unsupported timestamp type: {type(value).__name__}.")

    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc), "+00:00"

    offset = dt.utcoffset()
    if offset is None:
        offset_str = "+00:00"
    else:
        total_seconds = int(offset.total_seconds())
        sign = "+" if total_seconds >= 0 else "-"
        abs_sec = abs(total_seconds)
        hours, rem = divmod(abs_sec, 3600)
        minutes = rem // 60
        offset_str = f"{sign}{hours:02d}:{minutes:02d}"

    return dt.astimezone(timezone.utc), offset_str


def _resolve_tz(tz_name: str) -> ZoneInfo:
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Unknown business timezone: '{tz_name}'.") from exc


def get_business_week_start(dt_utc: datetime, tz_name: str = DEFAULT_BUSINESS_TIMEZONE) -> date:
    """Return the Monday calendar date of the business-timezone week containing dt_utc."""
    if dt_utc.tzinfo is None:
        dt_utc = dt_utc.replace(tzinfo=timezone.utc)
    local_date = dt_utc.astimezone(_resolve_tz(tz_name)).date()
    return local_date - timedelta(days=local_date.weekday())


def get_business_month_key(dt_utc: datetime, tz_name: str = DEFAULT_BUSINESS_TIMEZONE) -> str:
    """Return YYYY-MM calendar month key in the configured business timezone."""
    if dt_utc.tzinfo is None:
        dt_utc = dt_utc.replace(tzinfo=timezone.utc)
    local_date = dt_utc.astimezone(_resolve_tz(tz_name)).date()
    return f"{local_date.year:04d}-{local_date.month:02d}"


def normalize_currency_amount(
    gross_amount: Decimal,
    source_currency: str,
    target_currency: Optional[str] = None,
    explicit_rate: Optional[Union[Decimal, str]] = None,
) -> Tuple[Optional[Decimal], Optional[str], Optional[Decimal], Optional[str]]:
    """Normalize monetary amount only when same-currency or an explicit rate is provided.

    Never invents exchange rates.
    """
    src_cur = validate_currency(source_currency)
    amt = quantize_money(gross_amount)
    if target_currency is None:
        return amt, src_cur, Decimal("1.000000"), "IDENTITY"

    tgt_cur = validate_currency(target_currency)
    if tgt_cur == src_cur:
        return amt, tgt_cur, Decimal("1.000000"), "IDENTITY"

    if explicit_rate is None:
        return None, None, None, None

    if isinstance(explicit_rate, float):
        raise ValueError("Conversion rate must be Decimal or str, not float.")
    rate = Decimal(str(explicit_rate)).quantize(_RATE_Q, rounding=ROUND_HALF_UP)
    if rate <= 0:
        raise ValueError("Conversion rate must be strictly positive.")
    converted = (amt * rate).quantize(_MONEY_Q, rounding=ROUND_HALF_UP)
    return converted, tgt_cur, rate, "EXPLICIT_RATE"
