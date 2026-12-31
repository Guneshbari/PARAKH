# Synthetic Worker-Type Fairness Benchmark Results (`credora-worker-fairness-v1.0.0`)

**Dataset Origin:** `SYNTHETIC_BENCHMARK` (`36` synthetic records, strictly isolated from `REAL_PRODUCTION`)  
**Minimum Sample Threshold:** `5`

| Worker Category | Sample Count | Eligible Count | Small Sample Flag | Stress-Affordable Rate (Eligible) |
| :--- | :---: | :---: | :---: | :---: |
| `DELIVERY_PARTNER` | 8 | 6 | No | 4/6 (0.6667) |
| `RIDE_HAILING_DRIVER` | 7 | 6 | No | 4/6 (0.6667) |
| `FREELANCER` | 6 | 5 | No | 3/5 (0.6000) |
| `DAILY_WAGE_WORKER` | 6 | 5 | No | 3/5 (0.6000) |
| `MULTI_SOURCE_WORKER` | 6 | 6 | No | 5/6 (0.8333) |
| `UNKNOWN_OR_UNCLASSIFIED` | 3 | 0 | **Yes (`SMALL_SAMPLE`)** | *Withheld* |

**Limitation:** Synthetic benchmark results verify metric computation, small-sample suppression, and confidence-interval reproducibility; they do **not** establish real-world production fairness.
