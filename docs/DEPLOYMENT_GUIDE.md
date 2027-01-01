# CREDORA (PARAKH) — Free-Tier Cloud Deployment Guide

Architecture: **Vercel** (Next.js frontend) + **Reverhost** (FastAPI + real LightGBM/SHAP backend) + **Neon PostgreSQL** (managed Postgres 16).

---

## 1. Neon PostgreSQL Setup
1. Create a free project on Neon (PostgreSQL 16).
2. Copy the **pooled or direct** connection string with SSL enabled:
   `postgresql://<user>:<password>@<neon-host>/<db>?sslmode=require`
3. The backend automatically converts `postgres://` / `postgresql://` to `postgresql+psycopg://`.

---

## 2. Reverhost Backend Service
- **Repository:** `https://github.com/Guneshbari/PARAKH.git` (`main`)
- **Build Context:** `.` (repository root — **important** so `src/`, `models/`, `data/`, and `.dockerignore` are included)
- **Dockerfile Path:** `backend/Dockerfile`
- **Exposed Port:** `8000` (listens on `$PORT`, binds `0.0.0.0`, single Uvicorn worker)
- **Health Check:** `/health` (process only, fast) or `/ready` (DB connectivity)
- **Environment Variables:** Copy all variables from section 1 of `.env.demo.example`:
  - `APP_ENV=production`, `DEBUG=false`, `ASSESSMENT_ENGINE=ml`, `UVICORN_WORKERS=1`
  - `RUN_MIGRATIONS_ON_STARTUP=true`
  - `DB_POOL_SIZE=1`, `DB_MAX_OVERFLOW=0`
  - `DATABASE_URL` (Neon URL with `?sslmode=require`)
  - `SECRET_KEY` (generated via `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`)
  - `CORS_ORIGINS=https://<your-vercel-app>.vercel.app` (no wildcard `*`)

> **Document storage note:** Uploaded files use local container disk (`/data/documents`). Ephemeral container restarts can lose uploaded files; all core seeded workflows (applications, scores, TreeSHAP, reviews, alerts, document requests, FlexiCredit income history) live in Neon PostgreSQL and persist across restarts.

---

## 3. Vercel Frontend Service
- **Repository:** `https://github.com/Guneshbari/PARAKH.git` (`main`)
- **Root Directory:** `frontend/apps/web`
- **Install Command:** `cd ../.. && npm ci` (or leave default workspace detection if Vercel resolves `frontend/package-lock.json`)
- **Build Command:** `cd ../.. && npm --workspace=web run build`
- **Environment Variables:**
  - `NEXT_PUBLIC_API_URL=https://<your-reverhost-backend-domain>`
  - `INTERNAL_API_URL=https://<your-reverhost-backend-domain>`
- After Vercel assigns your URL, update `CORS_ORIGINS` on Reverhost to match exactly.

---

## 4. Database Migrations & One-Time Demo Seeding
1. On first backend boot (`RUN_MIGRATIONS_ON_STARTUP=true`), Alembic runs `alembic upgrade head` automatically to revision **`b8c9d0e1f2a3`**.
   - To run manually instead: `alembic upgrade head` inside the backend container.
2. Run the **idempotent, real-ML demo seeder once** (never auto-runs on restart):
   ```bash
   python scripts/seed_full_demo.py --confirm-production-seed
   ```
   This provisions `ADMIN`, `REVIEWER`, `APPLICANT` (gig worker & student), 18 interrelated applications, 90-day telemetry with income-shock rebound arcs, real LightGBM + TreeSHAP assessments (`LOWER`, `MODERATE`, `HIGHER`), student financials, reviews, document requests, operational alerts, and FlexiCredit income events.
   *(Re-running is safe and creates zero duplicates. Set `DEMO_PASSWORD` / `ADMIN_PASSWORD` in env to customize.)*

---

## 5. Evaluator Demo Accounts (Synthetic Data)
| Role | Email | Default Password |
| --- | --- | --- |
| **Admin** | `admin@parakh.com` | `AdminPassword123!` |
| **Reviewer** | `reviewer@parakh.internal` | `Password123!` |
| **Gig Worker (PRIMARY)** | `arjun.verma@example.com` | `Password123!` |
| **Student (PRIMARY)** | `student.demo@credora.example` | `Password123!` |
| **Higher-Risk Gig** | `deepak.verma@demo.credora.example` / `suresh.yadav@demo.credora.example` | `Password123!` |
| **Moderate-Risk Gig** | `kavita.nair@demo.credora.example` / `vikram.joshi@demo.credora.example` | `Password123!` |

*(All passwords are stored as bcrypt hashes; override via `DEMO_PASSWORD` / `ADMIN_PASSWORD` before seeding.)*

---

## 6. Verify Real ML Inference Is Active
1. `GET /health` → `{"status":"healthy"}`
2. `GET /ready` → HTTP `200` (Neon PostgreSQL reachable)
3. Sign in as `admin@parakh.com` → `/admin/model-insights`:
   - Confirm active model is `volatility-aware-risk-model v1.0.0`
   - Confirm **Global TreeSHAP** returns `sample_count=12000`
   - Confirm **Subgroup Audits** load for all 3 tabs
4. Sign in as `arjun.verma@example.com` → confirm `shap_values`, `key_protective_factors`, and `key_risk_factors` appear on the latest assessment.

---

## 7. Free-Tier Limitations to Know
- **Memory (256 MB Reverhost):** Single-request FastAPI + LightGBM + TreeSHAP inference completed inside a hard `--memory=256m --cpus=0.25` Docker cgroup test, **but** peak `ru_maxrss` reached `342.7 MB` (shared libs + numpy/pandas/sklearn/shap). Avoid running concurrent Global SHAP requests; consider a 512 MB+ free tier (or Render/Hugging Face Spaces/Koyeb) if you ever hit OOM kills during live judging.
- **Cold starts:** Both Reverhost and Neon may sleep after inactivity; first request after idle takes several seconds.
- **Ephemeral uploads:** Local `/data/documents` files do not survive container replacement.
- **Model disclaimer:** Trained on synthetic gig worker profiles with provisional `0.50` diagnostic threshold; for hackathon/portfolio demonstration only.
