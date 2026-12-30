"""Segment 05 regression tests for Gig Worker ML pipeline and governance fixes."""
from datetime import datetime, timezone
from decimal import Decimal
import math
from pathlib import Path
from types import SimpleNamespace
import uuid

from app.assessment.pipeline import TelemetryFeaturePipeline, _parse_date
from app.services.model_version import ModelVersionService


def _make_ctx(payouts, shifts=None, **signal_overrides):
    app = SimpleNamespace(
        id=uuid.uuid4(),
        requested_loan_amount=Decimal("25000.00"),
        preferred_repayment_period=12,
        loan_purpose="WORKING_CAPITAL",
    )
    profile = SimpleNamespace(
        gig_work_type="DELIVERY",
        years_working=Decimal("2.0"),
        average_working_days=24,
        existing_monthly_debt=Decimal("5000.00"),
        starting_cashflow_buffer=Decimal("10000.00"),
        monthly_living_expense=Decimal("12000.00"),
        platform_rating=Decimal("4.6"),
        cancellation_rate=Decimal("0.02"),
        payment_reliability=Decimal("0.92"),
    )
    sig_data = {
        "existing_obligation": None,
        "cashflow_buffer": None,
        "platform_rating": None,
        "repayment_reliability": None,
        "payment_regularity": None,
        "telemetry_series": {
            "cutoff_timestamp": "2026-06-01T00:00:00Z",
            "weekly_payouts": payouts,
            "daily_activity": shifts or [],
        },
    }
    sig_data.update(signal_overrides)
    signal = SimpleNamespace(**sig_data)
    return [signal], app, profile


def test_ml02_unsorted_telemetry_produces_identical_features():
    """ML-02: Shuffled telemetry must produce identical features as sorted telemetry."""
    payouts_sorted = [
        {"payout_timestamp": f"2026-04-{d:02d}T12:00:00Z", "net_amount": amt}
        for d, amt in [(1, 5000), (8, 6200), (15, 7400), (22, 8600), (29, 9800)]
    ]
    payouts_shuffled = [
        payouts_sorted[3],
        payouts_sorted[0],
        payouts_sorted[4],
        payouts_sorted[1],
        payouts_sorted[2],
    ]
    pipe = TelemetryFeaturePipeline()
    r_sorted = pipe.extract_features(*_make_ctx(payouts_sorted))
    r_shuffled = pipe.extract_features(*_make_ctx(payouts_shuffled))

    for key in (
        "feat_trend_slope_90d",
        "feat_trend_momentum_30_90",
        "feat_trend_consec_drops",
        "feat_rec_max_drawdown",
        "feat_inc_cv_90d",
        "feat_suf_payout_count",
    ):
        assert r_shuffled[key] == r_sorted[key], key


def test_ml03_duplicate_and_invalid_payouts_filtered():
    """ML-03: Duplicates and NaN/Inf/negative payout amounts must not inflate counts or poison math."""
    payouts = [
        {"payout_timestamp": "2026-04-01T12:00:00Z", "net_amount": 5000.0},
        {"payout_timestamp": "2026-04-01T12:00:00Z", "net_amount": 5000.0},  # duplicate
        {"payout_timestamp": "2026-04-08T12:00:00Z", "net_amount": -1500.0},  # negative
        {"payout_timestamp": "2026-04-15T12:00:00Z", "net_amount": float("nan")},  # NaN
        {"payout_timestamp": "2026-04-22T12:00:00Z", "net_amount": float("inf")},  # Inf
        {"payout_timestamp": "2026-04-29T12:00:00Z", "net_amount": 6000.0},
    ]
    pipe = TelemetryFeaturePipeline()
    res = pipe.extract_features(*_make_ctx(payouts))
    assert res["feat_suf_payout_count"] == 2.0
    assert math.isfinite(res["feat_inc_mean_90d"])
    assert res["feat_inc_mean_90d"] == 5500.0


def test_ml06_legitimate_zero_values_not_dropped_by_truthy_or():
    """ML-06: Legitimate 0.0 signal values must not fall back to non-zero profile values."""
    payouts = [
        {"payout_timestamp": f"2026-04-{d:02d}T12:00:00Z", "net_amount": 7000.0}
        for d in (1, 8, 15, 22)
    ]
    pipe = TelemetryFeaturePipeline()
    res = pipe.extract_features(
        *_make_ctx(
            payouts,
            existing_obligation=Decimal("0.00"),
            cashflow_buffer=Decimal("0.00"),
            repayment_reliability=Decimal("0.00"),
            payment_regularity=Decimal("0.80"),
        )
    )
    assert res["feat_liq_buffer_to_loan"] == 0.0
    assert res["feat_pay_repay_reliability"] == 0.0


def test_ml07_utc_date_parsing_and_clamped_observed_days():
    """ML-07: Aware ISO timestamps convert to UTC date; explicit_observed_days clamped [0, 90]."""
    # 2026-06-01T01:30:00+05:30 == 2026-05-31T20:00:00Z
    assert _parse_date("2026-06-01T01:30:00+05:30").isoformat() == "2026-05-31"

    signals, app, profile = _make_ctx(
        [{"payout_timestamp": "2026-04-01T12:00:00Z", "net_amount": 5000.0}]
    )
    signals[0].telemetry_series["observed_days"] = 250
    pipe = TelemetryFeaturePipeline()
    res_high = pipe.extract_features(signals, app, profile)
    assert res_high["feat_suf_observed_days"] == 90.0

    signals[0].telemetry_series["observed_days"] = -12
    res_low = pipe.extract_features(signals, app, profile)
    assert res_low["feat_suf_observed_days"] == 0.0


def test_ml01_and_ml08_compute_global_shap_uses_feature_engineer_and_setting():
    """ML-01 / ML-08: Verify model_version.py invokes FeatureEngineer and checks ML_PREPROCESSOR_PATH."""
    path = Path(__file__).resolve().parent.parent / "app" / "services" / "model_version.py"
    source = path.read_text(encoding="utf-8")
    assert "FeatureEngineer" in source
    assert "engineer.transform(df)" in source
    assert "settings.ML_PREPROCESSOR_PATH" in source
    assert hasattr(ModelVersionService, "compute_global_shap")
