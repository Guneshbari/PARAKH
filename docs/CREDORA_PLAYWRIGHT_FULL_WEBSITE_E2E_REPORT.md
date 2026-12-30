# CREDORA Playwright Full Website E2E Report

**Tool Used:** Playwright MCP (`@playwright/mcp@0.0.88`, Chromium headless shell `v1260`)  
**Target Tested:** `https://credora-sable-zeta.vercel.app/` (Live Vercel Deployment)  
**Date:** 2026-12-30  
**Scope Note:** Live read-only public & unauthenticated redirect verification ran successfully. Authenticated end-to-end journeys for `STUDENT`, `GIG_WORKER`, `REVIEWER`, and `ADMIN` require a live backend + PostgreSQL 16 test database with disposable accounts and remain pending (`VERIFY-S06-01`, `VERIFY-S07-01`, `VERIFY-S08-01`, `VERIFY-S09-02`).

---

## 1. Live Vercel Results Matrix

| Route | Viewport | Expected | Actual | Console Errors/Warnings | Horizontal Overflow | Status |
| :--- | :---: | :--- | :--- | :---: | :---: | :---: |
| `/` | `1280x720` | Landing page loads cleanly | `HTTP/2 200`, title `CREDORA \| Alternative Credit Assessment Demo (Students & Gig Workers)` | `0 / 0` | No (`1280 / 1280`) | **PASS** |
| `/` | `360x800` | Mobile responsive | Loads cleanly | `0 / 0` | No (`360 / 360`) | **PASS** |
| `/login` | `1280x720` | Login renders | Renders cleanly; no localhost API leaks in page scripts | `0 / 0` | No (`1280 / 1280`) | **PASS** |
| `/login` | `360x800` | Mobile responsive | Renders cleanly | `0 / 0` | No (`360 / 360`) | **PASS** |
| `/signup` | `360x800` | Signup renders | Renders cleanly | `0 / 0` | No (`360 / 360`) | **PASS** |
| `/user/dashboard` | `360x800` | Redirects unauth applicant | Redirected to `/login?role=applicant&redirect=%2Fuser%2Fdashboard` | `0 / 0` | No | **PASS** |
| `/admin/dashboard` | `1440x900` | Redirects unauth admin | Redirected to `/login?role=reviewer&redirect=%2Fadmin%2Fdashboard` | `0 / 0` | No (`1440 / 1440`) | **PASS** |
| `/admin/dashboard` | `768x1024` | Tablet responsive | Redirected login view clean | `0 / 0` | No (`768 / 768`) | **PASS** |

## 2. Live HTTP Security Headers Verified (`curl -sI https://credora-sable-zeta.vercel.app/`)

- `HTTP/2 200` (`server: Vercel`)
- `strict-transport-security: max-age=63072000; includeSubDomains; preload`
- `x-content-type-options: nosniff`
- `x-frame-options: DENY`
- `referrer-policy: strict-origin-when-cross-origin`
- `permissions-policy: camera=(), microphone=(), geolocation=()`

## 3. Authenticated Journeys Still Pending Live Full-Stack Provisioning

- `STUDENT` journey (`VERIFY-S06-01`): signup/profile/funding/expenses/liquidity/uploads/consent/assessment/provenance display.
- `GIG_WORKER` journey (`VERIFY-S06-01`): telemetry/insufficiency/SHAP/explanation display.
- `REVIEWER` & `ADMIN` journeys (`VERIFY-S07-01`): queue, single `POST /api/v1/applications/{id}/reviews`, doc review, alerts, audit viewer, RBAC boundaries.
- Session cache isolation (`VERIFY-S08-01`): live User A → logout/401 → User B verification.
- Deployed backend API URL/CORS parity (`VERIFY-S09-02`).
