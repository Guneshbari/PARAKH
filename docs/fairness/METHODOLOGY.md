# Worker-Type Fairness Evaluation Methodology (`credora-worker-fairness-v1.0.0`)

## 1. Purpose & Limitations
This evaluation framework provides a **read-only, descriptive comparison** of CREDORA/FlexiCredit assessment, affordability, repayment feasibility, and data-quality metrics across worker categories (`DELIVERY_PARTNER`, `RIDE_HAILING_DRIVER`, `FREELANCER`, `DAILY_WAGE_WORKER`, `MULTI_SOURCE_WORKER`, and `UNKNOWN_OR_UNCLASSIFIED`).

- **Not a Bias-Free Claim:** Descriptive parity or disparity in synthetic or real cohorts does **not** prove the absence or presence of real-world algorithmic bias.
- **Non-Interventional:** No scores, thresholds, or eligibility outcomes are modified to equalize group outcomes.
- **Synthetic vs Real Isolation:** Synthetic benchmark evaluations (`SYNTHETIC_BENCHMARK`) are strictly separated from real applicant evaluations (`REAL_PRODUCTION`).

## 2. Statistical Methods
- **Binary Proportions:** 95% Wilson score confidence intervals:
  $$\frac{\hat{p} + \frac{z^2}{2n} \pm z\sqrt{\frac{\hat{p}(1-\hat{p})}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}, \quad z = 1.96$$
- **Continuous Metrics:** Deterministic bootstrap 95% confidence intervals (`seed=42`, `n_boot=200`) for mean/median sustainable EMI and stress headroom.
- **Small-Sample Policy:** Cohorts with `sample_count < min_sample_size` (default `5`) are flagged `SMALL_SAMPLE`; their counts are always displayed, while unstable rate/CI estimates are withheld.
