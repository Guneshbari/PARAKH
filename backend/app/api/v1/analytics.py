"""Portfolio analytics aggregation API route.

Provides server-side SQL aggregations over Application, ApplicantProfile,
and CreditAssessment tables for the admin/reviewer dashboard.
All queries use GROUP BY and aggregate functions for efficiency — strictly no N+1.

Date-range filtering (P2-03):
  - start_date / end_date are optional YYYY-MM-DD query parameters.
  - Semantics: inclusive on both bounds, applied against Application.created_at (UTC)
    for application-level metrics and CreditAssessment.created_at (UTC) for
    assessment-level metrics so every returned aggregate uses the same population.
  - start_date > end_date → HTTP 422 (Unprocessable Entity).
  - Omitting both parameters preserves existing unfiltered behaviour exactly.
"""
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import extract, func
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user, get_db
from app.models.applicant import ApplicantProfile
from app.models.application import Application, ApplicationStatus
from app.models.assessment import CreditAssessment, RiskLevel
from app.models.financial_signal import FinancialSignal
from app.models.user import User, UserRole
from app.schemas.analytics import (
    MonthlyVolumePoint,
    PortfolioAnalyticsResponse,
    ReboundTrajectoryPoint,
    ScoreBucket,
    SectorRiskItem,
)

router = APIRouter(tags=["analytics"])

# Score bucket definitions matching the alternative credit resilience tier system
SCORE_BUCKETS = [
    {"min": 800, "max": 850, "range": "800–850", "label": "Exceptional Resilience", "risk_tier": "LOWER_ESTIMATED RISK"},
    {"min": 740, "max": 799, "range": "740–799", "label": "Strong Shock Recovery", "risk_tier": "LOWER_ESTIMATED RISK"},
    {"min": 680, "max": 739, "range": "680–739", "label": "Moderate Cyclical Variance", "risk_tier": "MODERATE_ESTIMATED RISK"},
    {"min": 600, "max": 679, "range": "600–679", "label": "Elevated Income Volatility", "risk_tier": "HIGHER_ESTIMATED RISK"},
    {"min": 0, "max": 599, "range": "< 600", "label": "Insufficient Evidence / High Volatility", "risk_tier": "INSUFFICIENT_EVIDENCE_MANUAL_REVIEW"},
]

# Month name lookup
MONTH_NAMES = [
    "", "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]



def _app_date_filters(start_date: Optional[date], end_date: Optional[date]) -> list:
    """Return SQLAlchemy filter expressions for Application.created_at within [start_date, end_date].

    Dates are treated as UTC calendar days:
      start_date → start-of-day midnight UTC (inclusive)
      end_date   → end-of-day midnight UTC of the *next* day (exclusive upper bound)
    This guarantees full-day inclusion regardless of the sub-second created_at value.
    """
    filters = []
    if start_date is not None:
        filters.append(Application.created_at >= datetime(start_date.year, start_date.month, start_date.day, 0, 0, 0, tzinfo=timezone.utc))
    if end_date is not None:
        # Exclusive upper bound: < start of next day = inclusive end of end_date
        next_day = datetime(end_date.year, end_date.month, end_date.day, 0, 0, 0, tzinfo=timezone.utc) + timedelta(days=1)
        filters.append(Application.created_at < next_day)
    return filters


def _assess_date_filters(start_date: Optional[date], end_date: Optional[date]) -> list:
    """Return SQLAlchemy filter expressions for CreditAssessment.created_at within [start_date, end_date]."""
    filters = []
    if start_date is not None:
        filters.append(CreditAssessment.created_at >= datetime(start_date.year, start_date.month, start_date.day, 0, 0, 0, tzinfo=timezone.utc))
    if end_date is not None:
        next_day = datetime(end_date.year, end_date.month, end_date.day, 0, 0, 0, tzinfo=timezone.utc) + timedelta(days=1)
        filters.append(CreditAssessment.created_at < next_day)
    return filters


def _build_sector_risk(db: Session, start_date: Optional[date] = None, end_date: Optional[date] = None) -> List[SectorRiskItem]:
    """Aggregate risk tier distribution by gig work type from persisted data.

    Optionally restricted to assessments whose created_at falls within [start_date, end_date].
    """
    assess_filters = _assess_date_filters(start_date, end_date)
    sector_risk_rows = (
        db.query(
            ApplicantProfile.applicant_segment,
            ApplicantProfile.gig_work_type,
            CreditAssessment.risk_level,
            func.count(CreditAssessment.id),
        )
        .join(Application, Application.id == CreditAssessment.application_id)
        .join(ApplicantProfile, ApplicantProfile.id == Application.applicant_profile_id)
        .filter(*assess_filters)
        .group_by(ApplicantProfile.applicant_segment, ApplicantProfile.gig_work_type, CreditAssessment.risk_level)
        .all()
    )

    sector_map: Dict[str, Dict[str, int]] = {}
    for seg, gig_type, risk_lvl, count in sector_risk_rows:
        seg_val = seg.value if hasattr(seg, "value") else str(seg or "GIG_WORKER")
        label = "STUDENT" if seg_val == "STUDENT" else (gig_type or "GIG_WORKER")
        if label not in sector_map:
            sector_map[label] = {
                "lower": 0,
                "moderate": 0,
                "higher": 0,
                "manual_review": 0,
                "total": 0,
            }
        lvl_val = risk_lvl.value if hasattr(risk_lvl, "value") else str(risk_lvl)
        if lvl_val == RiskLevel.LOWER.value:
            sector_map[label]["lower"] += count
        elif lvl_val == RiskLevel.MODERATE.value:
            sector_map[label]["moderate"] += count
        elif lvl_val == RiskLevel.HIGHER.value:
            sector_map[label]["higher"] += count
        elif lvl_val == RiskLevel.INSUFFICIENT.value:
            sector_map[label]["manual_review"] += count
        sector_map[label]["total"] += count

    return [
        SectorRiskItem(
            sector=sector_name,
            lower_risk=counts["lower"],
            moderate_risk=counts["moderate"],
            higher_risk=counts["higher"],
            manual_review=counts["manual_review"],
            total=counts["total"],
        )
        for sector_name, counts in sector_map.items()
    ]


def _build_rebound_trajectory(
    db: Session,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> List[ReboundTrajectoryPoint]:
    """Derive cohort cashflow rebound curves (Days 0 to 21) from real telemetry_series."""
    assess_filters = _assess_date_filters(start_date, end_date)
    rows = (
        db.query(CreditAssessment.risk_level, FinancialSignal.telemetry_series)
        .join(Application, Application.id == CreditAssessment.application_id)
        .join(FinancialSignal, FinancialSignal.application_id == Application.id)
        .filter(*assess_filters, FinancialSignal.telemetry_series.isnot(None))
        .all()
    )

    sample_offsets = [0, 3, 6, 9, 12, 15, 18, 21]
    buckets: Dict[str, Dict[int, List[float]]] = {
        "LOWER": {d: [] for d in sample_offsets},
        "MODERATE": {d: [] for d in sample_offsets},
        "HIGHER": {d: [] for d in sample_offsets},
    }

    for risk_lvl, telemetry in rows:
        lvl_val = risk_lvl.value if hasattr(risk_lvl, "value") else str(risk_lvl)
        if lvl_val not in buckets or not isinstance(telemetry, dict):
            continue
        daily = telemetry.get("daily_activity") or []
        if len(daily) < 30:
            continue

        # Sort chronologically and compute baseline from active days
        ordered = sorted(daily, key=lambda x: str(x.get("date", "")))
        earnings = [float(d.get("net_earnings", 0.0) or 0.0) for d in ordered]
        active_vals = [v for v in earnings if v > 0]
        if not active_vals:
            continue
        active_vals_sorted = sorted(active_vals)
        baseline = active_vals_sorted[len(active_vals_sorted) // 2]
        if baseline <= 0:
            continue

        # Find steepest rolling 3-day trough within indices [10, len-22]
        max_start = len(earnings) - 22
        if max_start <= 10:
            continue
        best_idx = 10
        best_sum = float("inf")
        for i in range(10, max_start + 1):
            window_sum = sum(earnings[i : i + 3])
            if window_sum < best_sum:
                best_sum = window_sum
                best_idx = i

        for off in sample_offsets:
            # 3-day trailing average normalized to baseline (%)
            end_i = min(len(earnings), best_idx + off + 3)
            start_i = max(best_idx, end_i - 3)
            avg_val = sum(earnings[start_i:end_i]) / max(1, (end_i - start_i))
            pct = round(min(130.0, max(0.0, (avg_val / baseline) * 100.0)), 1)
            buckets[lvl_val][off].append(pct)

    # Return empty list if no cohort has telemetry data
    if not any(buckets[k][0] for k in buckets):
        return []

    def _mean(vals: List[float]) -> Optional[float]:
        return round(sum(vals) / len(vals), 1) if vals else None

    return [
        ReboundTrajectoryPoint(
            day=f"Day {off}",
            day_index=off,
            lower_risk=_mean(buckets["LOWER"][off]),
            moderate_risk=_mean(buckets["MODERATE"][off]),
            higher_risk=_mean(buckets["HIGHER"][off]),
        )
        for off in sample_offsets
    ]


@router.get(
    "/portfolio",
    response_model=PortfolioAnalyticsResponse,
    status_code=status.HTTP_200_OK,
    summary="Portfolio Analytics Aggregation",
    description=(
        "Returns aggregated portfolio KPIs computed from Application, ApplicantProfile, "
        "and CreditAssessment tables. Includes status distribution, risk distribution, "
        "score histogram, monthly volume trend, and sector risk breakdown. "
        "Optional start_date / end_date (YYYY-MM-DD) filter all metrics to the "
        "inclusive date window applied against Application.created_at and "
        "CreditAssessment.created_at (UTC). "
        "Restricted to REVIEWER and ADMIN roles."
    ),
)
def get_portfolio_analytics(
    start_date: Optional[date] = Query(
        None,
        description="Inclusive start of date range (YYYY-MM-DD, UTC calendar day). "
                    "Records created on or after this date are included.",
        examples=["2026-01-01"],
    ),
    end_date: Optional[date] = Query(
        None,
        description="Inclusive end of date range (YYYY-MM-DD, UTC calendar day). "
                    "Records created on or before this date are included.",
        examples=["2026-12-31"],
    ),
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> PortfolioAnalyticsResponse:
    """Compute and return portfolio-level analytics from the database.

    If start_date and/or end_date are provided every aggregate is filtered to that
    inclusive date window.  Omitting both parameters preserves the original
    unfiltered behaviour exactly.
    """
    # RBAC enforcement
    if current_user.role not in (UserRole.REVIEWER, UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: only reviewers and administrators can access portfolio analytics.",
        )

    # Date-range validation: reversed range is a client error
    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="start_date must not be after end_date.",
        )

    # Build reusable filter clause lists for Application- and Assessment-based queries
    app_filters = _app_date_filters(start_date, end_date)
    assess_filters = _assess_date_filters(start_date, end_date)

    # 1. Total applications and total applicants count
    total_applications: int = (
        db.query(func.count(Application.id)).filter(*app_filters).scalar() or 0
    )
    # Total unique applicants: if dates provided, count distinct profiles from filtered applications
    if start_date is not None or end_date is not None:
        total_applicants: int = (
            db.query(func.count(func.distinct(Application.applicant_profile_id)))
            .filter(*app_filters)
            .scalar()
            or 0
        )
    else:
        total_applicants: int = db.query(func.count(ApplicantProfile.id)).scalar() or 0

    # 2. Status distribution: COUNT GROUP BY status
    status_rows = (
        db.query(Application.status, func.count(Application.id))
        .filter(*app_filters)
        .group_by(Application.status)
        .all()
    )
    status_distribution: Dict[str, int] = {}
    for app_status, count in status_rows:
        key = app_status.value if hasattr(app_status, "value") else str(app_status)
        status_distribution[key] = count

    # Ensure all canonical ApplicationStatus values are present
    for s in ApplicationStatus:
        if s.value not in status_distribution:
            status_distribution[s.value] = 0

    # 3. Risk distribution: COUNT GROUP BY risk_level from CreditAssessment
    risk_rows = (
        db.query(CreditAssessment.risk_level, func.count(CreditAssessment.id))
        .filter(*assess_filters)
        .group_by(CreditAssessment.risk_level)
        .all()
    )
    risk_distribution: Dict[str, int] = {}
    for risk_level, count in risk_rows:
        key = risk_level.value if hasattr(risk_level, "value") else str(risk_level)
        risk_distribution[key] = count

    # Ensure all canonical RiskLevel values are present
    for rl in RiskLevel:
        if rl.value not in risk_distribution:
            risk_distribution[rl.value] = 0

    # 4. Average credit score and risk probability
    avg_row = db.query(
        func.avg(CreditAssessment.credit_score),
        func.avg(CreditAssessment.risk_probability),
        func.count(CreditAssessment.id),
    ).filter(*assess_filters).first()

    average_credit_score: Optional[float] = None
    average_risk_probability: Optional[float] = None
    total_assessments: int = 0

    if avg_row:
        if avg_row[0] is not None:
            average_credit_score = round(float(avg_row[0]), 1)
        if avg_row[1] is not None:
            average_risk_probability = round(float(avg_row[1]), 4)
        total_assessments = avg_row[2] or 0

    # 5. Assessment completion rate & pipeline counts
    assessed_applications = status_distribution.get(ApplicationStatus.ASSESSED.value, 0)
    manual_review_applications = status_distribution.get(ApplicationStatus.MANUAL_REVIEW.value, 0)
    completed_applications = status_distribution.get(ApplicationStatus.COMPLETED.value, 0)

    completed_statuses_count = (
        assessed_applications + manual_review_applications + completed_applications
    )
    assessment_completion_rate = (
        round((completed_statuses_count / total_applications) * 100, 1)
        if total_applications > 0
        else 0.0
    )

    # 6. Score distribution histogram
    score_distribution: List[ScoreBucket] = []
    if total_assessments > 0:
        scored_total = (
            db.query(func.count(CreditAssessment.id))
            .filter(CreditAssessment.credit_score.isnot(None), *assess_filters)
            .scalar()
        ) or 1

        for bucket in SCORE_BUCKETS:
            bucket_count: int = (
                db.query(func.count(CreditAssessment.id))
                .filter(
                    CreditAssessment.credit_score.isnot(None),
                    CreditAssessment.credit_score >= bucket["min"],
                    CreditAssessment.credit_score <= bucket["max"],
                    *assess_filters,
                )
                .scalar()
            ) or 0

            score_distribution.append(
                ScoreBucket(
                    range=bucket["range"],
                    label=bucket["label"],
                    count=bucket_count,
                    percentage=round((bucket_count / scored_total) * 100, 1) if scored_total > 0 else 0.0,
                    risk_tier=bucket["risk_tier"],
                )
            )

    # 7. Monthly volume trend (last 6 months)
    monthly_volume: List[MonthlyVolumePoint] = []
    now = datetime.now(timezone.utc)

    for i in range(5, -1, -1):
        target_date = now - timedelta(days=i * 30)
        target_year = target_date.year
        target_month = target_date.month

        month_count: int = (
            db.query(func.count(Application.id))
            .filter(
                extract("year", Application.created_at) == target_year,
                extract("month", Application.created_at) == target_month,
                *app_filters,
            )
            .scalar()
        ) or 0

        month_avg_score = (
            db.query(func.avg(CreditAssessment.credit_score))
            .filter(
                CreditAssessment.credit_score.isnot(None),
                extract("year", CreditAssessment.created_at) == target_year,
                extract("month", CreditAssessment.created_at) == target_month,
                *assess_filters,
            )
            .scalar()
        )

        month_label = f"{MONTH_NAMES[target_month]} {target_year}"
        monthly_volume.append(
            MonthlyVolumePoint(
                month=month_label,
                count=month_count,
                avg_score=round(float(month_avg_score), 1) if month_avg_score is not None else None,
            )
        )

    # 8. Sector risk breakdown (respects same date window via CreditAssessment.created_at)
    sector_risk = _build_sector_risk(db, start_date=start_date, end_date=end_date)
    rebound_trajectory = _build_rebound_trajectory(db, start_date=start_date, end_date=end_date)

    return PortfolioAnalyticsResponse(
        total_applications=total_applications,
        total_applicants=total_applicants,
        status_distribution=status_distribution,
        risk_distribution=risk_distribution,
        average_credit_score=average_credit_score,
        average_risk_probability=average_risk_probability,
        assessment_completion_rate=assessment_completion_rate,
        total_assessments=total_assessments,
        assessed_applications=assessed_applications,
        manual_review_applications=manual_review_applications,
        completed_applications=completed_applications,
        score_distribution=score_distribution,
        monthly_volume=monthly_volume,
        sector_risk=sector_risk,
        rebound_trajectory=rebound_trajectory,
    )


@router.get(
    "/sector-risk",
    response_model=List[SectorRiskItem],
    status_code=status.HTTP_200_OK,
    summary="Sector Risk Distribution",
    description=(
        "Returns risk tier distribution grouped by applicant gig work type/sector. "
        "Only includes records where persisted data exists. Restricted to REVIEWER and ADMIN roles."
    ),
)
def get_sector_risk(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
) -> List[SectorRiskItem]:
    """Compute and return sector-level risk distribution from the database."""
    if current_user.role not in (UserRole.REVIEWER, UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: only reviewers and administrators can access sector risk analytics.",
        )
    return _build_sector_risk(db)
