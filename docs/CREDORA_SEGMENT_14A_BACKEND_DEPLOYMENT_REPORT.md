# CREDORA Segment 14A — Production Backend Deployment Readiness & Configuration Report

**Project:** CREDORA (formerly PARAKH)  
**Repository:** `Guneshbari/PARAKH` (`origin`: `git@github.com:Guneshbari/PARAKH.git`)  
**Branch:** `inti-dev`  
**Frontend Deployment:** `https://credora-sable-zeta.vercel.app/` (Vercel)  

---

## 1. Deployment State Classification

| Dimension | Status | Details |
| :--- | :---: | :--- |
| **Deployment Readiness (Code & Hardening)** | **READY** | Production config validation, `postgres://`/`postgresql://` scheme normalization, controlled migration toggle (`RUN_MIGRATIONS_ON_STARTUP`), dynamic `$PORT` + `--proxy-headers` Uvicorn startup, `/health` & `/ready` probes, non-root Docker container. |
| **Deployment Configuration Prepared** | **COMPLETE** | [render.yaml](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/render.yaml) (Managed PostgreSQL 16 + FastAPI Docker Web Service + 1 GB persistent disk at `/data/documents`) & [backend/.env.production.example](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/backend/.env.production.example). |
| **Deployment Actually Executed** | **NOT EXECUTED (EXTERNAL CREDENTIALS UNAVAILABLE)** | No Render, Railway, Fly.io, or authenticated cloud provider CLI/account credentials are present in this environment. No deployed backend URL is claimed. |
| **Production Integration Verified (`OPS-03` / `VERIFY-S09-02`)** | **EXTERNALLY_BLOCKED / PARTIALLY_REMEDIATED** | Deferred to Segment 14B once the backend is deployed via Render Blueprint and Vercel `NEXT_PUBLIC_API_URL` is configured. |

---

## 2. Production Hardening Changes Applied

1. **Managed PostgreSQL URL Normalization ([config.py](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/backend/app/core/config.py)):**
   - Normalizes `postgres://` and `postgresql://` connection strings (emitted by Render, Neon, Railway, etc.) to `postgresql+psycopg://` when `APP_ENV=production` while still rejecting SQLite, empty URLs, and development/localhost markers.
2. **Controlled Migration Execution & Production Uvicorn Startup ([docker-entrypoint.sh](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/backend/docker-entrypoint.sh)):**
   - Added `RUN_MIGRATIONS_ON_STARTUP` (default `true` for Docker Compose/CI; set to `"false"` in production so `alembic upgrade head` runs once in Render's `preDeployCommand` rather than racing across replicas).
   - Bound Uvicorn to `${PORT:-8000}` and, when `APP_ENV=production`, enabled `--workers "${UVICORN_WORKERS:-1}" --proxy-headers --forwarded-allow-ips="${FORWARDED_ALLOW_IPS:-127.0.0.1}"`.
3. **Production Blueprint ([render.yaml](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/render.yaml)) & Env Template ([.env.production.example](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/backend/.env.production.example)):**
   - **Selected Provider & Architecture:** Render Managed **PostgreSQL 16** (`credora-postgres`, automated provider backups) + Docker Web Service (`credora-backend` built from `backend/Dockerfile`, non-root `appuser`, `healthCheckPath: /ready`, `preDeployCommand: alembic upgrade head`, persistent disk mounted at `/data/documents` for uploaded documents).
   - **Required Environment Variable Names (no secret values stored in Git):**
     `APP_ENV`, `DEBUG`, `ENABLE_API_DOCS`, `SECRET_KEY` (`generateValue: true` in Render), `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `DATABASE_URL` (`fromDatabase` in Render), `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`, `DB_POOL_RECYCLE`, `CORS_ORIGINS` (`https://credora-sable-zeta.vercel.app`), `ASSESSMENT_ENGINE`, `RUN_MIGRATIONS_ON_STARTUP`, `UPLOAD_DIR`, `MAX_UPLOAD_SIZE_BYTES`, `UVICORN_WORKERS`.

---

## 3. Manual Deployment, Backup & Rollback Procedures

### 3.1 Manual Deployment Steps (Render Blueprint)
1. In the **Render Dashboard**, select **New → Blueprint** and connect `Guneshbari/PARAKH` (`inti-dev` or `main`).
2. Render provisions `credora-postgres` (PostgreSQL 16) and `credora-backend` using `render.yaml`, automatically generating `SECRET_KEY` and injecting `DATABASE_URL`.
3. Verify the `preDeployCommand` (`alembic upgrade head`) completes to revision `b2c3d4e5f6a7` and `GET https://<render-service>.onrender.com/ready` returns `{"status":"ready","database":"connected"}`.
4. Confirm `GET https://<render-service>.onrender.com/docs` returns `404` (`ENABLE_API_DOCS=false` in production).
5. In **Vercel** (`credora-sable-zeta`), set `NEXT_PUBLIC_API_URL=https://<render-service>.onrender.com` and trigger a frontend redeploy, then run Segment 14B post-deployment smoke tests.

### 3.2 Database Backup, Document Storage & Rollback
- **Backups:** Render Managed PostgreSQL provides automated daily snapshots and point-in-time recovery (on paid plans). Before manual schema changes, take an on-demand `pg_dump` snapshot.
- **Document Storage:** Uploaded documents under `/data/documents` require the Render persistent disk (`credora-uploads`) mounted at `/data/documents` (single-replica) or migration to S3/R2 before horizontal multi-instance scaling.
- **Rollback:** Roll back the `credora-backend` service to the previous Render deploy; if a migration was applied, run `alembic downgrade <previous_rev>` against a verified backup before redeploying the prior image.

---

## 4. Protected Invariants

- Student deterministic policy `credora-student-deterministic v1.2.0` unchanged.
- All 6 frozen ML artifacts under `models/artifacts/` unchanged.
- `ML-05` remains `OPEN`.
- `OPS-03` remains `PARTIALLY_REMEDIATED` and `VERIFY-S09-02` remains `EXTERNALLY_BLOCKED` until Segment 14B verifies live production frontend ↔ backend parity.
