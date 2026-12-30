# Segment 09 — Deployment, Configuration, Performance & Reliability Remediation Report

**Project:** CREDORA (formerly PARAKH)  
**Branch:** `inti-dev`  
**Starting Commit:** `7a5cbbf` (`fix(integration): harden frontend backend reliability`)  
**Date:** 2026-12-30  
**Verdict:** **`IMPLEMENTATION ACCEPTED - VERIFICATION PENDING`**

---

## 1. Repository Identity & Remote Verification

- **Local `origin` URL:** `git@github.com:Guneshbari/PARAKH.git` (fetch & push)
- **Explanation:** The repository originated as `PARAKH` and was later branded `CREDORA` (`https://github.com/Guneshbari/CREDORA`). Git remote was **not** changed or redirected. All Segment 09 work remains on `inti-dev`.
- **Tracked Secret Hygiene:** 0 tracked `.env`, `.pem`, `.key`, or `.p12` files (excluding `.env.example`); 0 private-key markers across tracked source files.

## 2. Deployment Architecture Discovered (Repository Evidence)

| Layer | Technology / Config | Evidence |
| :--- | :--- | :--- |
| **Frontend (Cloud)** | Vercel (`https://credora-sable-zeta.vercel.app/`) | Referenced in docs; no `vercel.json` in repo; live config not inspectable offline |
| **Frontend (Container)** | Next.js 16.3.5, Node 20 Alpine multi-stage build | [frontend/Dockerfile](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/frontend/Dockerfile) |
| **Backend (Container)** | FastAPI / Uvicorn, Python 3.11-slim (`libgomp1` for LightGBM) | [backend/Dockerfile](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/backend/Dockerfile) |
| **Database** | PostgreSQL 16 Alpine + SQLAlchemy 2.0 pool + Alembic | [docker-compose.yml](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docker-compose.yml), single head `b2c3d4e5f6a7` (11 revisions) |
| **CI** | GitHub Actions (`.github/workflows/backend-ci.yml`) | Triggers only on `main`; runs only `tests/test_student_workflow.py` (`OPS-02`) |

No `render.yaml`, `railway.*`, `fly.toml`, or `Procfile` is present in the repository.

## 3. Confirmed Defects & Remediation Applied

| Area | File(s) Modified | Change Made |
| :--- | :--- | :--- |
| **Production SQLite Fallback Guard** | [config.py](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/backend/app/core/config.py) | Rejects `DATABASE_URL` starting with `sqlite` when `APP_ENV=production`. |
| **Liveness vs Readiness Probes** | [main.py](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/backend/app/main.py) | Preserved lightweight `GET /health` (`{"status": "healthy"}`) and added `GET /ready` executing `SELECT 1` (HTTP `200` connected / `503` unavailable, no internal details leaked). |
| **Compose Config (`OPS-01`)** | [docker-compose.yml](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docker-compose.yml) | Added explicit `UPLOAD_DIR: /data/documents`, `CORS_ORIGINS`, and updated backend healthcheck to `http://localhost:8000/ready`. |
| **Backend Non-Root Container (`OPS-01`)** | [backend/Dockerfile](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/backend/Dockerfile) | Added `appuser`/`appgroup`, writable `/data/documents` ownership, `USER appuser`, documented `data/` retention for `compute_global_shap()`, and updated `HEALTHCHECK` to `/ready`. |
| **Frontend Non-Root Container (`OPS-01`)** | [frontend/Dockerfile](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/frontend/Dockerfile) | Added `nextjs` user/group, `--chown=nextjs:nextjs`, and `USER nextjs`. |
| **Env Branding Cleanup** | [backend/.env.example](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/backend/.env.example) | Updated `APP_NAME=CREDORA API`. |
| **Deployment Regression Tests** | [test_segment09_deployment.py](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/backend/tests/test_segment09_deployment.py) | Added 10 tests covering SQLite prod rejection, CORS wildcard rejection, Compose/Dockerfile hardening, `/health` & `/ready` contract, and single Alembic head. |

## 4. Environment Variable Inventory (Names Only)

- **Backend:** `APP_NAME`, `APP_ENV`, `DEBUG`, `API_V1_PREFIX`, `DATABASE_URL`, `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`, `DB_POOL_RECYCLE`, `SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `CORS_ORIGINS`, `ENABLE_API_DOCS`, `ASSESSMENT_ENGINE`, `MAX_LIQUIDITY_EVIDENCE_AGE_DAYS`, `ML_MANIFEST_PATH`, `ML_DATASET_PATH`, `ML_PREPROCESSOR_PATH`, `UPLOAD_DIR`, `MAX_UPLOAD_SIZE_BYTES`, `RESET_DEMO_PASSWORDS` (entrypoint, non-prod only).
- **Frontend:** `NEXT_PUBLIC_API_URL` (browser-facing), `INTERNAL_API_URL` (server-side container networking). No secrets exposed via `NEXT_PUBLIC_*`.
- **URL Normalization:** `ParakhApiClient` strips trailing/leading slashes cleanly (`${this.baseUrl.replace(/\/$/, '')}/${endpoint.replace(/^\//, '')}`).

## 5. Performance, Concurrency & Migration Safety Audit

- **Threadpool Safety:** Heavy backend routes (`assessments.py`, most of `document_requests.py`) are synchronous `def` handlers, so FastAPI runs them in its threadpool without blocking the asyncio event loop. `submit_document` is `async def` and streams uploads in 64 KB chunks.
- **ML Singleton Safety:** `MLModelAdapter` uses `get_shared_risk_predictor()` guarded by `_PREDICTOR_LOCK = threading.Lock()`.
- **Database Pool & Shutdown:** `SQLAlchemy` engine uses `pool_pre_ping=True`, `pool_size=10`, `max_overflow=20`, `pool_timeout=30`, `pool_recycle=1800`, and `engine.dispose()` in FastAPI `lifespan`.
- **Multi-Worker Migration Guidance:** `docker-entrypoint.sh` runs `alembic upgrade head` once before single-worker `uvicorn`. For multi-replica production deployments, execute `alembic upgrade head` as a dedicated pre-deploy release job rather than concurrently on every replica start.
- **Dependency Consistency:** `backend/requirements.txt` and `requirements-ml.txt` remain unpinned (`ML-04`); local Python 3.9.25 lacks `python-multipart` and `seaborn`, and has `scikit-learn 1.6.1` vs artifact `1.9.1`. No casual lockfile or dependency upgrades were performed.

## 6. Verification Results

- **Pytest (sandboxed):** `python3 -m py_compile backend/app/core/config.py backend/app/main.py backend/tests/test_segment09_deployment.py && cd backend && python3 -m pytest tests/test_segment09_deployment.py tests/test_segment01_security.py -v --tb=short`
  - Result: **`26 passed, 7 skipped, 14 warnings in 4.28s`**
  - Skipped: `test_live_readiness_endpoint_returns_200_and_503` + 6 router tests in `test_segment01_security.py` (all due to missing `python-multipart` in local Python 3.9.25).
- **Alembic Graph:** Single head `b2c3d4e5f6a7` across 11 revisions.
- **Frozen ML Artifacts (SHA-256):** All 6 artifact digests match the Segment 05 baseline verbatim.
- **Student Policy:** `credora-student-deterministic v1.2.0` untouched.

## 7. Blocked & Pending Checks

- `VERIFY-S09-01`: Live `test_live_readiness_endpoint_returns_200_and_503` + `docker compose up --build -d` non-root container boot & `/ready` check (blocked by missing `python-multipart`, Docker daemon, and PostgreSQL 16).
- `VERIFY-S09-02`: Live Vercel (`https://credora-sable-zeta.vercel.app/`) ↔ backend CORS, env vars, security headers, and E2E parity (blocked by offline sandbox and lack of cloud credentials).
- Existing pending items preserved: `VERIFY-S01-01`..`05`, `VERIFY-S02-01`..`07`, `VERIFY-S03-01`, `VERIFY-S05-01`, `VERIFY-S06-01`, `VERIFY-S07-01`, `VERIFY-S08-01` (**19 total `VERIFY-*` items**).
