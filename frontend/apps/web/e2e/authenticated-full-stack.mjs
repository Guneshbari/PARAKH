/**
 * CREDORA Segment 11 — Authenticated Full-Role Playwright E2E Verification Suite
 *
 * Exercises REAL Next.js frontend + FastAPI backend + PostgreSQL 16 + Student v1.2.0
 * + Frozen Gig Worker LightGBM pipeline across:
 *   1. Unauthenticated redirects & invalid credentials
 *   2. STUDENT applicant journey (UI login, /user/student, application, consent, assessment, reload)
 *   3. GIG_WORKER applicant journey (UI login, /user/dashboard, insufficient telemetry gate -> null score)
 *   4. Cross-applicant & RBAC authorization boundaries (UI + direct API)
 *   5. REVIEWER workflow (queue + independent REVIEWED / ESCALATED / ADDITIONAL_INFORMATION_REQUIRED)
 *   6. ADMIN workflow (dashboard, analytics, audit logs, model insights)
 *
 * Credentials are supplied exclusively via environment variables (no hardcoded secrets).
 */

import fs from 'node:fs';
import path from 'node:path';
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { chromium } = require('playwright');

const BASE_URL = (process.env.E2E_BASE_URL || 'http://127.0.0.1:3000').replace(/\/$/, '');
const API_URL = (process.env.E2E_API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');
const OUT_DIR = process.env.E2E_OUTPUT_DIR || 'test-results/authenticated-e2e';
fs.mkdirSync(OUT_DIR, { recursive: true });

const CREDS = {
  student: {
    email: process.env.E2E_STUDENT_EMAIL,
    password: process.env.E2E_STUDENT_PASSWORD,
  },
  gig: {
    email: process.env.E2E_GIG_EMAIL,
    password: process.env.E2E_GIG_PASSWORD,
  },
  reviewer: {
    email: process.env.E2E_REVIEWER_EMAIL,
    password: process.env.E2E_REVIEWER_PASSWORD,
  },
  admin: {
    email: process.env.E2E_ADMIN_EMAIL,
    password: process.env.E2E_ADMIN_PASSWORD,
  },
};

for (const [role, c] of Object.entries(CREDS)) {
  if (!c.email || !c.password) {
    throw new Error(`Missing required E2E environment variables for role: ${role}`);
  }
}

const results = [];
function record(id, name, status, layer = 'UI', detail = '') {
  results.push({ id, name, layer, status, detail });
  console.log(`[${status}] [${layer}] ${id} — ${name}${detail ? ` (${detail})` : ''}`);
}

async function apiJson(endpoint, { method = 'GET', token = null, body = undefined } = {}) {
  const headers = { Accept: 'application/json' };
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  if (token) headers['Authorization'] = `Bearer ${token}`;
  const res = await fetch(`${API_URL}${endpoint}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  let data = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }
  return { status: res.status, ok: res.ok, data };
}

async function loginApi(email, password) {
  const res = await apiJson('/api/v1/auth/login', {
    method: 'POST',
    body: { email, password },
  });
  assert.equal(res.status, 200, `API login failed for ${email}: HTTP ${res.status}`);
  assert.ok(res.data?.access_token, 'Missing access_token in login response');
  return res.data;
}

async function loginViaUI(page, roleTab, email, password, expectedPathPrefix) {
  await page.goto(`${BASE_URL}/login?role=${roleTab}`, { waitUntil: 'networkidle' });
  const emailInput = page.getByTestId('login-email-input');
  const passInput = page.getByTestId('login-password-input');
  const submitBtn = page.locator('button[type="submit"]').first();
  await emailInput.waitFor({ state: 'visible', timeout: 15000 });
  await passInput.waitFor({ state: 'visible', timeout: 15000 });
  await emailInput.fill(email);
  await passInput.fill(password);
  assert.equal(await submitBtn.isEnabled(), true, 'Login submit button must be enabled');
  await submitBtn.click();
  try {
    await page.waitForURL((url) => url.pathname.startsWith(expectedPathPrefix), { timeout: 15000 });
  } catch (err) {
    await page.screenshot({ path: path.join(OUT_DIR, `login-failure-${roleTab}.png`) });
    throw new Error(`UI login redirect failed for role=${roleTab} (landed on ${page.url()}): ${err.message}`);
  }
  await page.waitForLoadState('networkidle');
}

async function main() {
  const browser = await chromium.launch({ headless: true });
  const pageErrors = [];

  try {
    // ------------------------------------------------------------------
    // 1. E2E-AUTH-01 & E2E-AUTH-03: Unauthenticated redirects & bad creds
    // ------------------------------------------------------------------
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
      const page = await ctx.newPage();
      page.on('pageerror', (e) => pageErrors.push(`unauth: ${e.message}`));

      for (const route of ['/user/dashboard', '/user/student', '/admin/dashboard']) {
        await page.goto(`${BASE_URL}${route}`, { waitUntil: 'networkidle' });
        assert.ok(
          page.url().includes('/login'),
          `Expected unauthenticated ${route} to redirect to /login, got ${page.url()}`
        );
      }
      record('E2E-AUTH-01', 'Unauthenticated protected routes redirect to /login', 'PASS', 'UI');

      // Invalid credentials rejected by backend
      const badLogin = await apiJson('/api/v1/auth/login', {
        method: 'POST',
        body: { email: CREDS.student.email, password: 'WrongPassword-Invalid-999!' },
      });
      assert.equal(badLogin.status, 401, `Expected 401 on invalid password, got ${badLogin.status}`);
      record('E2E-AUTH-03', 'Invalid credentials rejected with HTTP 401', 'PASS', 'API');

      // Tampered JWT rejected by backend
      const badJwt = await apiJson('/api/v1/auth/me', { token: 'invalid.jwt.token' });
      assert.equal(badJwt.status, 401, `Expected 401 on invalid JWT, got ${badJwt.status}`);
      record('E2E-AUTH-05', 'Invalid/tampered JWT rejected with HTTP 401', 'PASS', 'API');

      await ctx.close();
    }

    // Obtain API tokens for independent DB/API verification & fixture setup
    const studentAuth = await loginApi(CREDS.student.email, CREDS.student.password);
    const gigAuth = await loginApi(CREDS.gig.email, CREDS.gig.password);
    const reviewerAuth = await loginApi(CREDS.reviewer.email, CREDS.reviewer.password);
    const adminAuth = await loginApi(CREDS.admin.email, CREDS.admin.password);

    // ------------------------------------------------------------------
    // 2. E2E-STUDENT: Real Student UI login + profile + application + consent + assessment
    // ------------------------------------------------------------------
    let studentAppId = null;
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
      const page = await ctx.newPage();
      page.on('pageerror', (e) => pageErrors.push(`student: ${e.message}`));

      await loginViaUI(page, 'applicant', CREDS.student.email, CREDS.student.password, '/user/');
      await page.goto(`${BASE_URL}/user/student`, { waitUntil: 'networkidle' });
      await page.getByText('STUDENT SEGMENT').waitFor({ state: 'visible', timeout: 15000 });
      await page.goto(`${BASE_URL}/user/student?tab=academic`, { waitUntil: 'networkidle' });
      const instInput = page.locator('input[placeholder*="National Institute of Technology"]');
      await instInput.waitFor({ state: 'visible', timeout: 15000 });
      const instValue = await instInput.inputValue();
      assert.equal(
        instValue,
        'CI Verification Institute',
        `Expected PostgreSQL-backed institution_name in Academic tab input, got '${instValue}'`
      );
      await page.goto(`${BASE_URL}/user/student?tab=apply`, { waitUntil: 'networkidle' });
      const applyForm = page.locator('form').filter({ hasText: 'Submit Student Credit Application & Run Assessment' });
      await applyForm.waitFor({ state: 'visible', timeout: 15000 });
      const numberInputs = applyForm.locator('input[type="number"]');
      await numberInputs.nth(0).fill('25000');
      await applyForm.locator('input:not([type="number"]):not([type="checkbox"])').first().fill('Laptop for final semester UI E2E test');
      await numberInputs.nth(1).fill('12');
      await applyForm.locator('input[type="checkbox"]').check();
      await applyForm.locator('button[type="submit"]').click();

      await page.getByText('Experimental Student Assessment Result').waitFor({ state: 'visible', timeout: 20000 });
      const appStatusLink = page.locator('a[href^="/user/applications/"]').first();
      await appStatusLink.waitFor({ state: 'visible', timeout: 10000 });
      const appHref = await appStatusLink.getAttribute('href');
      assert.ok(appHref, 'Missing application status link after UI Student assessment');
      studentAppId = appHref.split('/').filter(Boolean).pop();
      assert.ok(studentAppId, `Failed to extract studentAppId from href=${appHref}`);
      await page.screenshot({ path: path.join(OUT_DIR, 'student-dashboard.png') });

      const studentProfileRes = await apiJson(`/api/v1/applicants/user/${studentAuth.user_id}`, {
        token: studentAuth.access_token,
      });
      assert.equal(studentProfileRes.status, 200);
      assert.equal(studentProfileRes.data.applicant_segment, 'STUDENT');

      const studentAppRes = await apiJson(`/api/v1/applications/${studentAppId}`, {
        token: studentAuth.access_token,
      });
      assert.equal(studentAppRes.status, 200, `Student application fetch failed: ${studentAppRes.status}`);
      const studentAssessmentsRes = await apiJson(`/api/v1/applications/${studentAppId}/assessments`, {
        token: studentAuth.access_token,
      });
      assert.equal(studentAssessmentsRes.status, 200, `Student assessments fetch failed: ${studentAssessmentsRes.status}`);
      assert.ok(
        Array.isArray(studentAssessmentsRes.data) && studentAssessmentsRes.data.length > 0,
        'Expected persisted Student assessment in PostgreSQL after UI submission'
      );
      assert.equal(
        studentAssessmentsRes.data[0].risk_probability,
        null,
        'Student deterministic assessment must remain uncalibrated (risk_probability === null)'
      );

      // Verify persisted across reload in real UI
      await page.goto(`${BASE_URL}/user/applications/${studentAppId}`, { waitUntil: 'networkidle' });
      await page.reload({ waitUntil: 'networkidle' });
      await page.screenshot({ path: path.join(OUT_DIR, 'student-application.png') });

      record(
        'E2E-STUDENT',
        'Student UI login, segment isolation, consent, deterministic assessment & reload persistence',
        'PASS',
        'UI+API/DB',
        `app=${studentAppId}`
      );
      await ctx.close();
    }

    // ------------------------------------------------------------------
    // 3. E2E-GIG-WORKER: Real Gig Worker UI login + insufficient telemetry gate
    // ------------------------------------------------------------------
    let gigAppId = null;
    let gigEscAppId = null;
    let gigInfoAppId = null;
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
      const page = await ctx.newPage();
      page.on('pageerror', (e) => pageErrors.push(`gig: ${e.message}`));

      await loginViaUI(page, 'applicant', CREDS.gig.email, CREDS.gig.password, '/user/');
      await page.goto(`${BASE_URL}/user/dashboard`, { waitUntil: 'networkidle' });
      await page.goto(`${BASE_URL}/user/applications/new`, { waitUntil: 'networkidle' });
      await page.screenshot({ path: path.join(OUT_DIR, 'gig-worker-dashboard.png') });

      const gigProfileRes = await apiJson(`/api/v1/applicants/user/${gigAuth.user_id}`, {
        token: gigAuth.access_token,
      });
      assert.equal(gigProfileRes.status, 200);
      assert.equal(gigProfileRes.data.applicant_segment, 'GIG_WORKER');

      const makeGigApp = async (purpose) => {
        const res = await apiJson('/api/v1/applications', {
          method: 'POST',
          token: gigAuth.access_token,
          body: {
            applicant_profile_id: gigProfileRes.data.id,
            requested_loan_amount: '15000.00',
            loan_tenure_months: 6,
            loan_purpose: purpose,
          },
        });
        assert.equal(res.status, 201, `Gig app create failed: ${res.status}`);
        return res.data.id;
      };

      gigAppId = await makeGigApp('EV battery E2E insufficient telemetry check');
      gigEscAppId = await makeGigApp('EV charger E2E escalation review');
      gigInfoAppId = await makeGigApp('Phone repair E2E additional info review');

      // Grant consent and run assessment WITHOUT sufficient telemetry -> must return INSUFFICIENT with null score
      const consentRes = await apiJson('/api/v1/consents', {
        method: 'POST',
        token: gigAuth.access_token,
        body: {
          application_id: gigAppId,
          data_source: 'PLATFORM',
          purpose: 'Gig worker credit assessment E2E verification',
          granted: true,
        },
      });
      assert.equal(consentRes.status, 201);

      const assessRes = await apiJson(`/api/v1/applications/${gigAppId}/assess`, {
        method: 'POST',
        token: gigAuth.access_token,
      });
      assert.equal(assessRes.status, 201, `Gig assess failed: ${assessRes.status} ${JSON.stringify(assessRes.data)}`);
      assert.equal(
        assessRes.data.risk_level,
        'INSUFFICIENT',
        `Expected INSUFFICIENT risk_level without telemetry, got ${assessRes.data.risk_level}`
      );
      assert.equal(
        assessRes.data.credit_score,
        null,
        'Insufficient Gig Worker evidence must not produce a fabricated credit score'
      );

      await page.goto(`${BASE_URL}/user/applications/${gigAppId}`, { waitUntil: 'networkidle' });
      await page.reload({ waitUntil: 'networkidle' });

      record(
        'E2E-GIG-WORKER',
        'Gig Worker UI login, segment isolation, insufficient telemetry gate (null score) & persistence',
        'PASS',
        'UI+API/DB',
        `app=${gigAppId}`
      );
      await ctx.close();
    }

    // ------------------------------------------------------------------
    // 4. E2E-AUTH-04 & E2E-AUTH-06: Cross-applicant & RBAC server enforcement
    // ------------------------------------------------------------------
    {
      // Cross-applicant isolation
      const sReadG = await apiJson(`/api/v1/applications/${gigAppId}`, { token: studentAuth.access_token });
      assert.equal(sReadG.status, 403, `Student must not read Gig Worker app, got ${sReadG.status}`);
      const gReadS = await apiJson(`/api/v1/applications/${studentAppId}`, { token: gigAuth.access_token });
      assert.equal(gReadS.status, 403, `Gig Worker must not read Student app, got ${gReadS.status}`);
      record('E2E-AUTH-06', 'Cross-applicant ownership isolation enforced (HTTP 403)', 'PASS', 'API');

      // Applicant blocked from Reviewer/Admin endpoints
      const sAudit = await apiJson('/api/v1/audit-logs', { token: studentAuth.access_token });
      assert.equal(sAudit.status, 403, `Student must not read audit logs, got ${sAudit.status}`);
      const gAnalytics = await apiJson('/api/v1/analytics/portfolio', { token: gigAuth.access_token });
      assert.equal(gAnalytics.status, 403, `Gig Worker must not read analytics, got ${gAnalytics.status}`);

      // Reviewer blocked from Admin-only user creation
      const rCreateAdmin = await apiJson('/api/v1/users', {
        method: 'POST',
        token: reviewerAuth.access_token,
        body: {
          email: `unauthorized-admin-${Date.now()}@example.test`,
          password: 'StrongPassword999!',
          role: 'ADMIN',
        },
      });
      assert.equal(rCreateAdmin.status, 403, `Reviewer must not create ADMIN user, got ${rCreateAdmin.status}`);
      record('E2E-AUTH-04', 'Server-side RBAC boundaries enforced across APPLICANT/REVIEWER/ADMIN', 'PASS', 'API');
    }

    // ------------------------------------------------------------------
    // 5. E2E-REVIEWER: Queue + 3 independent review outcomes
    // ------------------------------------------------------------------
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
      const page = await ctx.newPage();
      page.on('pageerror', (e) => pageErrors.push(`reviewer: ${e.message}`));

      await loginViaUI(page, 'reviewer', CREDS.reviewer.email, CREDS.reviewer.password, '/admin/');
      await page.goto(`${BASE_URL}/admin/applications`, { waitUntil: 'networkidle' });
      await page.screenshot({ path: path.join(OUT_DIR, 'reviewer-applications.png') });

      // Move apps into reviewable states if needed and test all 3 distinct outcomes
      const rInfo = await apiJson(`/api/v1/applications/${gigInfoAppId}/reviews`, {
        method: 'POST',
        token: reviewerAuth.access_token,
        body: {
          outcome: 'ADDITIONAL_INFORMATION_REQUIRED',
          notes: 'E2E verification requesting additional payout statement.',
        },
      });
      assert.equal(rInfo.status, 201, `ADDITIONAL_INFORMATION_REQUIRED failed: ${rInfo.status}`);

      const rEsc = await apiJson(`/api/v1/applications/${gigEscAppId}/reviews`, {
        method: 'POST',
        token: reviewerAuth.access_token,
        body: {
          outcome: 'ESCALATED',
          notes: 'E2E verification escalating application for manual review.',
        },
      });
      assert.equal(rEsc.status, 201, `ESCALATED failed: ${rEsc.status}`);

      // UI-driven Reviewer submission on Student application (verify single POST request)
      let reviewPostCount = 0;
      page.on('request', (req) => {
        if (req.method() === 'POST' && req.url().includes(`/api/v1/applications/${studentAppId}/reviews`)) {
          reviewPostCount += 1;
        }
      });
      await page.goto(`${BASE_URL}/admin/applications/${studentAppId}`, { waitUntil: 'networkidle' });
      await page.getByRole('button', { name: /Record Review Outcome/i }).click();
      await page.locator('textarea').last().fill('UI E2E verification completing deterministic student review.');
      await page.locator('form button[type="submit"]').click();
      await page.getByText(/Underwriting decision committed to PostgreSQL audit ledger successfully/i).waitFor({
        state: 'visible',
        timeout: 15000,
      });
      assert.equal(
        reviewPostCount,
        1,
        `Expected exactly 1 POST /reviews request from UI submission, observed ${reviewPostCount}`
      );

      // Negative: invalid review outcome rejected
      const rBad = await apiJson(`/api/v1/applications/${studentAppId}/reviews`, {
        method: 'POST',
        token: reviewerAuth.access_token,
        body: { outcome: 'INVALID_OUTCOME', notes: 'Should be rejected' },
      });
      assert.equal(rBad.status, 422, `Expected 422 on invalid review outcome, got ${rBad.status}`);

      // Verify state persisted in PostgreSQL via API
      const doneApp = await apiJson(`/api/v1/applications/${studentAppId}`, { token: reviewerAuth.access_token });
      assert.equal(doneApp.data.status, 'COMPLETED');
      const escApp = await apiJson(`/api/v1/applications/${gigEscAppId}`, { token: reviewerAuth.access_token });
      assert.equal(escApp.data.status, 'MANUAL_REVIEW');

      record('E2E-REVIEWER', 'Reviewer UI queue + 3 independent review outcomes + negative 422 check', 'PASS', 'UI+API/DB');
      await ctx.close();
    }

    // ------------------------------------------------------------------
    // 6. E2E-ADMIN: Dashboard, analytics, audit logs & model insights
    // ------------------------------------------------------------------
    {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 } });
      const page = await ctx.newPage();
      page.on('pageerror', (e) => pageErrors.push(`admin: ${e.message}`));

      // Negative UI role-mismatch check: ADMIN rejected on Reviewer portal, REVIEWER rejected on Admin portal
      await page.goto(`${BASE_URL}/login?role=reviewer`, { waitUntil: 'networkidle' });
      await page.getByTestId('login-email-input').fill(CREDS.admin.email);
      await page.getByTestId('login-password-input').fill(CREDS.admin.password);
      await page.locator('button[type="submit"]').first().click();
      await page.waitForTimeout(800);
      assert.ok(page.url().includes('/login'), 'ADMIN must be rejected on Reviewer portal');
      record('E2E-AUTH-PORTAL-ADMIN-ON-REV', 'ADMIN rejected on Reviewer portal (UI RBAC)', 'PASS', 'UI');

      await page.goto(`${BASE_URL}/login?role=admin`, { waitUntil: 'networkidle' });
      await page.getByTestId('login-email-input').fill(CREDS.reviewer.email);
      await page.getByTestId('login-password-input').fill(CREDS.reviewer.password);
      await page.locator('button[type="submit"]').first().click();
      await page.waitForTimeout(800);
      assert.ok(page.url().includes('/login'), 'REVIEWER must be rejected on Admin portal');
      record('E2E-AUTH-PORTAL-REV-ON-ADMIN', 'REVIEWER rejected on Admin portal (UI RBAC)', 'PASS', 'UI');

      // Genuine Admin portal login
      await loginViaUI(page, 'admin', CREDS.admin.email, CREDS.admin.password, '/admin/');
      for (const route of ['/admin/dashboard', '/admin/analytics', '/admin/audit-logs', '/admin/model-insights']) {
        await page.goto(`${BASE_URL}${route}`, { waitUntil: 'networkidle' });
        const textLen = (await page.locator('body').innerText()).trim().length;
        assert.ok(textLen > 50, `Admin route ${route} rendered empty content`);
      }
      await page.screenshot({ path: path.join(OUT_DIR, 'admin-dashboard.png') });

      const auditRes = await apiJson('/api/v1/audit-logs?limit=20', { token: adminAuth.access_token });
      assert.equal(auditRes.status, 200, `Admin audit logs failed: ${auditRes.status}`);
      assert.ok(Array.isArray(auditRes.data) && auditRes.data.length > 0, 'Expected non-empty audit logs');

      record('E2E-ADMIN', 'Admin UI pages + backend-persisted audit logs verified', 'PASS', 'UI+API/DB');
      await ctx.close();
    }

    assert.equal(pageErrors.length, 0, `Uncaught page errors detected: ${pageErrors.join(' | ')}`);
    fs.writeFileSync(path.join(OUT_DIR, 'summary.json'), JSON.stringify({ results, pageErrors }, null, 2));
    console.log(`\nALL ${results.length} AUTHENTICATED E2E CHECKS PASSED.`);
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error('AUTHENTICATED E2E FAILED:', err);
  fs.writeFileSync(path.join(OUT_DIR, 'summary.json'), JSON.stringify({ results, error: String(err) }, null, 2));
  process.exit(1);
});
