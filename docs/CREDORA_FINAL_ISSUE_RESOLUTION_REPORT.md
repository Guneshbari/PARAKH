# CREDORA Final Issue Resolution Report

**Branch:** `inti-dev`  
**Baseline Commit:** `1fa2ff7`  
**Remote:** `git@github.com:Guneshbari/PARAKH.git` (verified; unchanged)  
**Date:** 2026-12-30  
**Verdict:** **`IMPLEMENTATION ACCEPTED — PARTIAL VERIFICATION`**

---

## 1. Resolution of the Four Previously `OPEN` Findings

| Finding | Severity | Previous | Final Status | Evidence & Technical Rationale |
| :--- | :---: | :---: | :---: | :--- |
| **`ML-04`** | HIGH | `OPEN` | **`VERIFIED_RESOLVED`** | Serialized estimators in `models/artifacts/` were pickled with `scikit-learn 1.9.1` (requires Python ≥ 3.10). Pinned `scikit-learn==1.9.1` in `backend/requirements.txt` and `requirements-ml.txt`. Full Python 3.11 ML/data/benchmark suite passed **`312 passed, 0 failed, 22 warnings`** (including `test_predicted_probabilities_bounded` and `test_impact_benchmark.py`, 0 `InconsistentVersionWarning`s). |
| **`ST-08`** | INFO | `OPEN` | **`VERIFIED_RESOLVED`** | Removed provenance overwrite in `StudentService._apply_verification()` (`backend/app/services/student.py`). `student_engine.py:458-460` already promotes `VERIFIED` records to `INDEPENDENTLY_VERIFIED` weight (`1.00`) dynamically without destroying the persisted source. Regression test `test_st08_verification_preserves_original_evidence_provenance` passed. Section 6 tracker inconsistency reconciled. |
| **`ML-05`** | MEDIUM | `OPEN` | **`OPEN`** *(Governance Decision)* | Measured all 17 optional feature defaults in `ml_model_adapter.py` against `CreditRiskPreprocessor.fitted_medians_`. Defaults are mixed (some optimistic, some conservative), so replacing them shifts scores in both directions. Left open pending explicit ML governance approval rather than making an unsafe silent scoring change. |
| **`OPS-03`** | LOW | `OPEN` | **`PARTIALLY_REMEDIATED`** | Live Vercel frontend (`https://credora-sable-zeta.vercel.app/`) verified `HTTP/2 200`, `server: Vercel`, HSTS + 4 security headers present, 0 console errors/warnings, proper auth redirects, and 0 horizontal overflow across `360x800`, `768x1024`, `1280x720`, and `1440x900`. Backend URL/CORS/auth parity remains pending (`VERIFY-S09-02`). |

## 2. ML-05 Empirical Default vs Fitted Median Comparison

| Feature | Adapter Default | Fitted Median | Delta | Direction |
| :--- | ---: | ---: | ---: | :--- |
| `feat_ten_platform_rating` | `4.500` | `4.360` | `+0.140` | Optimistic |
| `feat_ten_trips_completed` | `500.000` | `972.000` | `-472.000` | Conservative |
| `feat_ten_cancellation_rate` | `0.030` | `0.056` | `-0.026` | Optimistic |
| `feat_pay_utility_on_time` | `0.900` | `0.880` | `+0.020` | Mildly optimistic |
| `feat_pay_max_bill_delay` | `3.000` | `4.000` | `-1.000` | Optimistic |
| `feat_pay_repay_reliability` | `0.950` | `0.880` | `+0.070` | Optimistic |
| `feat_act_active_days_ratio` | `0.650` | `0.789` | `-0.139` | Conservative |
| `feat_liq_buffer_to_loan` | `0.200` | `0.287` | `-0.087` | Conservative |
| `feat_bur_dti_ratio` | `0.250` | `0.094` | `+0.156` | Conservative |
| `feat_inc_cv_90d` | `0.250` | `0.287` | `-0.037` | Optimistic |
| `feat_liq_net_margin` | `0.150` | `0.278` | `-0.128` | Conservative |
| `feat_liq_burn_months` | `2.000` | `0.597` | `+1.403` | Optimistic |
| `feat_rec_max_drawdown` | `0.200` | `0.729` | `-0.528` | Optimistic |
| `feat_act_max_idle_streak` | `5.000` | `3.000` | `+2.000` | Conservative |
| `feat_act_weekend_intensity` | `0.300` | `0.299` | `+0.001` | Aligned |
| `feat_inc_iqr_ratio` | `0.350` | `0.355` | `-0.005` | Aligned |
| `feat_inc_min_max_ratio` | `0.500` | `0.265` | `+0.235` | Optimistic |

## 3. Additional Real Defects Found & Fixed During Full-Stack Verification

1. **`frontend/packages/api/index.ts:628-630`:** Fixed swapped `ApiError` constructor arguments in `downloadSubmittedDocumentFile()` (`new ApiError(message, status, null, code)`).
2. **`frontend/apps/web/app/admin/applications/[id]/page.tsx`:** Added missing `Eye`/`Download` imports from `lucide-react` and typed `reviewPayload` as `BackendReviewOutcomeCreate`.
3. **`backend/tests/test_segment01_security.py:280`:** Added required `gig_work_type="DELIVERY"` to `ApplicantProfileCreate` fixture so `test_reviewer_cannot_create_profile_or_application_for_other_user` executes cleanly.
4. **`backend/tests/test_phase13a2_sufficiency_gate.py` & `test_phase13a3_telemetry_pipeline.py`:** Added missing `from typing import Any` imports uncovered once `python-multipart` was installed.
