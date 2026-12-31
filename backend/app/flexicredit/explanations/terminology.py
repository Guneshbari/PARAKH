"""Controlled English-Hindi financial terminology glossary (Priority 8)."""
from __future__ import annotations

from typing import Dict, List

TERMINOLOGY_CATALOG_VERSION = "credora-financial-terminology-v1.0.0"

FINANCIAL_TERMINOLOGY: List[Dict[str, str]] = [
    {"key": "emi", "en": "EMI (Equated Monthly Installment)", "hi": "ईएमआई (मासिक किस्त)", "note": "Preserves EMI abbreviation"},
    {"key": "income", "en": "Income", "hi": "आय", "note": "Gross vs settled distinguished explicitly"},
    {"key": "expenses", "en": "Essential Expenses", "hi": "आवश्यक खर्च", "note": "Excludes one-time expenses"},
    {"key": "obligations", "en": "Existing Obligations", "hi": "मौजूदा देनदारियां", "note": "Existing debt commitments"},
    {"key": "liquidity_reserve", "en": "Liquidity Reserve", "hi": "तरलता भंडार", "note": "Eligible liquid reserves"},
    {"key": "interest", "en": "Interest", "hi": "ब्याज", "note": "Simulation assumption, not lender quote"},
    {"key": "repayment", "en": "Repayment", "hi": "पुनर्भुगतान", "note": "Principal + interest + fees"},
    {"key": "affordability", "en": "Affordability", "hi": "वहनीयता (भुगतान क्षमता)", "note": "Distinct from credit risk"},
    {"key": "evidence", "en": "Financial Evidence", "hi": "वित्तीय प्रमाण", "note": "Verified vs declared distinguished"},
    {"key": "risk", "en": "Credit Risk", "hi": "ऋण जोखिम", "note": "Separate from affordability"},
    {"key": "scenario_stress", "en": "Stress Scenario", "hi": "तनाव परिदृश्य", "note": "Adverse income simulation"},
    {"key": "scenario_expected", "en": "Expected Scenario", "hi": "अपेक्षित परिदृश्य", "note": "Central planning condition"},
    {"key": "insufficient_evidence", "en": "Insufficient Evidence", "hi": "अपर्याप्त प्रमाण", "note": "Never treated as zero"},
]
