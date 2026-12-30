# CREDORA Remote CI Verification Report

**Repository:** `Guneshbari/PARAKH` (`origin`: `git@github.com:Guneshbari/PARAKH.git`)  
**Branch:** `inti-dev`  
**Baseline Commit:** `99f099f`  
**Date:** 2026-12-30  

## Workflow Created

- [credora-full-stack-ci.yml](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/.github/workflows/credora-full-stack-ci.yml)
- Triggers on `push` and `pull_request` to `[main, inti-dev]` plus manual `workflow_dispatch`.
- Preserves existing `.github/workflows/backend-ci.yml`.
- Exact 6-job matrix on GitHub-hosted `ubuntu-latest` runners (no local Docker daemon required):
  1. `backend-unit-security-api` — Python `3.11`, pip cache, 21 backend test files + JUnit upload.
  2. `postgresql-16-integration` — Python `3.11`, `postgres:16-alpine` service container, `alembic upgrade head` (`b2c3d4e5f6a7`), live `check_consent_has_owner` check, live Postgres tests + JUnit upload.
  3. `ml-regression-and-benchmarks` — Python `3.11` (`scikit-learn==1.9.1`, `seaborn`), pre/post SHA-256 verification of all 6 frozen ML artifacts, full `tests/ml` + `tests/data` + `tests/benchmarks` + JUnit upload.
  4. `frontend-lint-typecheck-build` — Node `22`, `npm ci`, `npm run typecheck`, `npm run lint` (JSON report artifact), `npm --workspace=web run build`.
  5. `docker-production-smoke` — `docker compose up --build -d`, `/health` & `/ready` 200 checks, non-root UID checks, `/ready` 503 check with Postgres stopped, logs upload & teardown.
  6. `playwright-authenticated-e2e` — Node `22`, Playwright Chromium, full Docker Compose stack, responsive overflow check across all 6 viewports (`360x800`..`1440x900`), auth redirects, screenshot & stack log artifacts.

## Current Expected First-Run Status & Known Follow-Ups

- `frontend-lint-typecheck-build` is expected to fail on `npm run lint` until the remaining **79 pre-existing ESLint errors** (63 `no-explicit-any`, 15 `react-hooks/set-state-in-effect`, 1 `preserve-manual-memoization`) are cleared (no `continue-on-error` was added to hide it).
- `gh` CLI is not installed on this local host, so remote GitHub Actions run URL/logs must be checked directly in the GitHub Actions UI after push: `https://github.com/Guneshbari/PARAKH/actions`.

---

## First-Run Analysis (`run 52789830194`, commit `3219c8b`) & Corrections

- **`frontend-lint-typecheck-build`:** `failure` at `Run ESLint and save JSON report` (expected due to 79 pre-existing ESLint errors; kept as a mandatory failing gate).
- **`postgresql-16-integration`:** `failure` at `Verify live PostgreSQL check_consent_has_owner constraint` (`UndefinedColumn: column is_granted does not exist`).
  - **Root cause:** CI SQL omitted `data_source` / `granted_at` and used `is_granted` instead of `granted`.
  - **Fix applied:** Matched exact `consents` schema from `backend/app/models/consent.py` and `b2c3d4e5f6a7`, asserted `exc.diag.constraint_name == "check_consent_has_owner"` specifically, added valid owned-consent insert + rollback verification, and configured `Run live PostgreSQL integration tests` with `if: always() && steps.alembic_migrate.outcome == 'success'`.
- **Diagnostic Decoupling & Honest Naming:** Removed `frontend-lint-typecheck-build` from `needs:` on `docker-production-smoke` and Playwright smoke so diagnostics always execute independently. Renamed `playwright-authenticated-e2e` → `playwright-public-responsive-smoke` and installed Playwright explicitly into `/tmp/pw` with `NODE_PATH=/tmp/pw/node_modules`.
