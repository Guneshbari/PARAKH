"""Reproducible synthetic multi-source gig-worker income profiles for FlexiCredit (Priority 2).

Strictly synthetic data only — zero real personal identifiers, bank credentials,
raw UPI logs, GPS coordinates, or contacts.
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import random
from typing import Any, Dict, List, Optional, Set


def generate_synthetic_income_profiles(seed: int = 42) -> List[Dict[str, Any]]:
    """Generate deterministic synthetic multi-source income profiles for dev and benchmarks."""
    rng = random.Random(seed)
    base_end = datetime(2026, 12, 31, 0, 0, 0, tzinfo=timezone.utc)
    profiles: List[Dict[str, Any]] = []

    def _weekly_events(
        prefix: str,
        weeks: int,
        base_amt: int,
        spread: int,
        skip_weeks: Optional[Set[int]] = None,
        pending_last: bool = False,
        delayed_idx: Optional[int] = None,
        reverse_idx: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        events: List[Dict[str, Any]] = []
        skip_weeks = skip_weeks or set()
        for w in range(weeks):
            if w in skip_weeks:
                continue
            dt = base_end - timedelta(days=(weeks - w) * 7)
            amt = Decimal(str(max(500, base_amt + rng.randint(-spread, spread)))).quantize(Decimal("0.01"))
            status = "SETTLED"
            if pending_last and w == weeks - 1:
                status = "PENDING"
            elif delayed_idx is not None and w == delayed_idx:
                status = "DELAYED"
            events.append({
                "external_event_id": f"{prefix}-w{w:02d}",
                "event_type": "PAYOUT",
                "status": status,
                "gross_amount": str(amt),
                "currency": "INR",
                "occurred_at": dt.isoformat(),
                "earning_period_start": (dt - timedelta(days=6)).date().isoformat(),
                "earning_period_end": dt.date().isoformat(),
                "provenance": "SYNTHETIC_TEST_DATA",
            })
            if reverse_idx is not None and w == reverse_idx:
                events.append({
                    "external_event_id": f"{prefix}-rev-{w:02d}",
                    "event_type": "REVERSAL",
                    "status": "REVERSED",
                    "gross_amount": "350.00",
                    "currency": "INR",
                    "occurred_at": (dt + timedelta(hours=12)).isoformat(),
                    "provenance": "SYNTHETIC_TEST_DATA",
                })
        return events

    # 1. Single-source delivery worker
    profiles.append({
        "archetype": "single_delivery_worker",
        "label": "Synthetic Single-Source Delivery Partner",
        "sources": [{
            "display_name": "QuickDeliver Fleet (Synthetic)",
            "source_identifier": "syn-del-01",
            "category": "DELIVERY_PLATFORM",
            "currency": "INR",
            "expected_cadence_days": 7,
            "provenance": "SYNTHETIC_TEST_DATA",
            "events": _weekly_events("syn-del-01", 10, 4800, 600),
        }],
    })

    # 2. Dual delivery platforms
    profiles.append({
        "archetype": "dual_delivery_worker",
        "label": "Synthetic Dual-Platform Delivery Partner",
        "sources": [
            {
                "display_name": "MetroEats Delivery (Synthetic)",
                "source_identifier": "syn-del-a",
                "category": "DELIVERY_PLATFORM",
                "currency": "INR",
                "expected_cadence_days": 7,
                "provenance": "SYNTHETIC_TEST_DATA",
                "events": _weekly_events("syn-del-a", 10, 3900, 500, pending_last=True),
            },
            {
                "display_name": "FlashMart Logistics (Synthetic)",
                "source_identifier": "syn-del-b",
                "category": "DELIVERY_PLATFORM",
                "currency": "INR",
                "expected_cadence_days": 7,
                "provenance": "SYNTHETIC_TEST_DATA",
                "events": _weekly_events("syn-del-b", 10, 2400, 450, reverse_idx=3),
            },
        ],
    })

    # 3. Ride-hailing + delivery combination
    profiles.append({
        "archetype": "ride_and_delivery_worker",
        "label": "Synthetic Ride-Hailing + Delivery Worker",
        "sources": [
            {
                "display_name": "CityCab Partner (Synthetic)",
                "source_identifier": "syn-ride-01",
                "category": "RIDE_HAILING",
                "currency": "INR",
                "expected_cadence_days": 7,
                "provenance": "SYNTHETIC_TEST_DATA",
                "events": _weekly_events("syn-ride-01", 10, 5200, 1100, delayed_idx=4),
            },
            {
                "display_name": "ParcelDrop Express (Synthetic)",
                "source_identifier": "syn-del-02",
                "category": "DELIVERY_PLATFORM",
                "currency": "INR",
                "expected_cadence_days": 7,
                "provenance": "SYNTHETIC_TEST_DATA",
                "events": _weekly_events("syn-del-02", 8, 2100, 400, skip_weeks={2, 5}),
            },
        ],
    })

    # 4. Freelancer with irregular project payments
    freelance_events = []
    for idx, day_offset in enumerate([82, 64, 41, 19, 5]):
        dt = base_end - timedelta(days=day_offset)
        amt = Decimal(str(rng.choice([8500, 14200, 6800, 21000, 11500]))).quantize(Decimal("0.01"))
        freelance_events.append({
            "external_event_id": f"syn-free-{idx:02d}",
            "event_type": "PAYOUT",
            "status": "SETTLED",
            "gross_amount": str(amt),
            "currency": "INR",
            "occurred_at": dt.isoformat(),
            "provenance": "SYNTHETIC_TEST_DATA",
        })
    profiles.append({
        "archetype": "freelance_irregular",
        "label": "Synthetic Freelance Contractor",
        "sources": [{
            "display_name": "Design & Micro-Contracts (Synthetic)",
            "source_identifier": "syn-free-01",
            "category": "FREELANCE",
            "currency": "INR",
            "expected_cadence_days": None,
            "provenance": "SYNTHETIC_TEST_DATA",
            "events": freelance_events,
        }],
    })

    # 5. Daily-wage worker with inconsistent payment dates
    daily_events = []
    for idx, day_offset in enumerate([45, 43, 39, 31, 28, 22, 14, 9, 3]):
        dt = base_end - timedelta(days=day_offset)
        amt = Decimal(str(rng.randint(550, 950))).quantize(Decimal("0.01"))
        daily_events.append({
            "external_event_id": f"syn-dw-{idx:02d}",
            "event_type": "PAYOUT",
            "status": "SETTLED",
            "gross_amount": str(amt),
            "currency": "INR",
            "occurred_at": dt.isoformat(),
            "provenance": "SYNTHETIC_TEST_DATA",
        })
    profiles.append({
        "archetype": "daily_wage_inconsistent",
        "label": "Synthetic Daily-Wage Earner",
        "sources": [{
            "display_name": "Local Site Daily Wage (Synthetic)",
            "source_identifier": "syn-dw-01",
            "category": "DAILY_WAGE",
            "currency": "INR",
            "expected_cadence_days": None,
            "provenance": "SYNTHETIC_TEST_DATA",
            "events": daily_events,
        }],
    })

    # 6. Part-time employment + platform income
    profiles.append({
        "archetype": "part_time_and_platform",
        "label": "Synthetic Part-Time + Platform Worker",
        "sources": [
            {
                "display_name": "Retail Shift Part-Time (Synthetic)",
                "source_identifier": "syn-pt-01",
                "category": "PART_TIME_EMPLOYMENT",
                "currency": "INR",
                "expected_cadence_days": 30,
                "provenance": "SYNTHETIC_TEST_DATA",
                "events": [
                    {
                        "external_event_id": f"syn-pt-m{m}",
                        "event_type": "PAYOUT",
                        "status": "SETTLED",
                        "gross_amount": "9500.00",
                        "currency": "INR",
                        "occurred_at": (base_end - timedelta(days=m * 30 + 2)).isoformat(),
                        "provenance": "SYNTHETIC_TEST_DATA",
                    }
                    for m in range(3)
                ],
            },
            {
                "display_name": "Evening Delivery Gig (Synthetic)",
                "source_identifier": "syn-plat-02",
                "category": "OTHER_PLATFORM",
                "currency": "INR",
                "expected_cadence_days": 7,
                "provenance": "SYNTHETIC_TEST_DATA",
                "events": _weekly_events("syn-plat-02", 8, 1900, 350),
            },
        ],
    })

    # 7. Sparse / insufficient history case
    profiles.append({
        "archetype": "insufficient_history",
        "label": "Synthetic Sparse History Worker",
        "sources": [{
            "display_name": "New Platform Account (Synthetic)",
            "source_identifier": "syn-sparse-01",
            "category": "OTHER_PLATFORM",
            "currency": "INR",
            "expected_cadence_days": 7,
            "provenance": "SYNTHETIC_TEST_DATA",
            "events": [
                {
                    "external_event_id": "syn-sparse-1",
                    "event_type": "PAYOUT",
                    "status": "SETTLED",
                    "gross_amount": "2100.00",
                    "currency": "INR",
                    "occurred_at": (base_end - timedelta(days=4)).isoformat(),
                    "provenance": "SYNTHETIC_TEST_DATA",
                }
            ],
        }],
    })

    return profiles
