"""Locale-aware monetary, percentage, and date formatting helpers (Priority 8)."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

CURRENCY_SYMBOLS = {
    "INR": "₹",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
}


def format_money(amount: Any, currency: str = "INR", locale: str = "en") -> str:
    """Format monetary Decimal/str preserving sign and 2-decimal precision without currency conversion."""
    if amount is None:
        return "उपलब्ध नहीं" if locale == "hi" else "N/A"
    dec = Decimal(str(amount))
    sym = CURRENCY_SYMBOLS.get(currency.upper(), f"{currency.upper()} ")
    sign = "-" if dec < Decimal("0") else ""
    abs_val = abs(dec)
    formatted = f"{abs_val:,.2f}"
    return f"{sign}{sym}{formatted}"


def format_percent(val: Any, locale: str = "en") -> str:
    if val is None:
        return "उपलब्ध नहीं" if locale == "hi" else "N/A"
    dec = Decimal(str(val))
    return f"{dec:.2f}%"


def format_date_str(val: Any) -> str:
    if val is None:
        return "N/A"
    if isinstance(val, datetime):
        return val.date().isoformat()
    if isinstance(val, date):
        return val.isoformat()
    return str(val)
