# Segment 06 — Applicant Frontend & Student/Gig Worker Workflows Remediation Report

**Repository:** `Guneshbari/PARAKH` (CREDORA)  
**Branch:** `inti-dev` (starting HEAD: `2511ee1`)  
**Date:** 2026-12-30  
**References:**
- [CREDORA_END_TO_END_GAP_ANALYSIS.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_END_TO_END_GAP_ANALYSIS.md)
- [CREDORA_REMEDIATION_MASTER_TRACKER.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_REMEDIATION_MASTER_TRACKER.md)

---

## 1. Executive Summary

Segment 06 restored the broken applicant-facing frontend contracts and document-upload workflow wiped by the `7b10ef2` (`-X theirs`) merge (`FE-01`, `FE-02`, `FE-03`, `FE-04`, `FE-06`), hardened document download timeouts/401 handling, and eliminated the email-substring heuristic for Student navigation in both `MobileNav.tsx` and `Sidebar.tsx` (`FE-07`, including fixing React Rules of Hooks ordering in `MobileNav.tsx`).

No backend, database, Student engine, or Gig Worker ML files were modified. `FE-05` (`admin/applications/[id]/page.tsx`) remains `OPEN` for Segment 07 (Reviewer/Admin portal).

## 2. Findings Remediated

| Finding ID | Severity | Status | Fix Summary |
| :--- | :---: | :--- | :--- |
| **FE-01** | CRITICAL | `VERIFICATION_PENDING` | Restored `DocumentType`, `AllowedFileType`, `DocumentRequestStatus`, `SubmittedDocument`, `DocumentSubmissionResult`, `DocumentRequest`, `DocumentReviewDecision`, `DocumentReviewInput` in `frontend/packages/types/index.ts`. |
| **FE-02** | CRITICAL | `VERIFICATION_PENDING` | Restored all `BackendDocument*` transport types in `frontend/packages/api/types.ts`. |
| **FE-03** | CRITICAL | `VERIFICATION_PENDING` | Restored missing imports/adapters in `frontend/packages/api/index.ts` and added `AbortController` timeout + `onUnauthorized` 401 handling to `downloadSubmittedDocumentFile()`. |
| **FE-04** | CRITICAL | `VERIFICATION_PENDING` | Removed duplicate `AdaptedSectorRisk` interface and restored `adaptSubmittedDocument()` & `adaptDocumentRequest()` in `frontend/packages/api/adapters.ts`. |
| **FE-06** | CRITICAL | `VERIFICATION_PENDING` | Restored `FileText`/`Upload` icons, `documentRequests`/`selectedFiles`/`uploadErrors`/`submittingIds`/`submissionSuccess` state, and upload validation/submit handlers in `frontend/apps/web/app/user/applications/[id]/page.tsx`. |
| **FE-07** | MEDIUM | `VERIFICATION_PENDING` | Replaced `user.email.includes('student')` heuristic in `MobileNav.tsx` and `Sidebar.tsx` with persisted `profile.applicant_segment === 'STUDENT'`, and moved hooks above early return in `MobileNav.tsx`. |

## 3. Files Modified & Added

- `frontend/packages/types/index.ts`
- `frontend/packages/api/types.ts`
- `frontend/packages/api/adapters.ts`
- `frontend/packages/api/index.ts`
- `frontend/apps/web/app/user/applications/[id]/page.tsx`
- `frontend/apps/web/components/layout/MobileNav.tsx`
- `frontend/apps/web/components/layout/Sidebar.tsx`
- `docs/CREDORA_END_TO_END_GAP_ANALYSIS.md` *(appended Section 27)*
- `docs/CREDORA_REMEDIATION_MASTER_TRACKER.md` *(updated `FE-01`..`04`, `FE-06`, `FE-07`, dashboard, `VERIFY-S06-01`, S06 log)*
- `docs/SEGMENT_06_APPLICANT_FRONTEND_WORKFLOW_REMEDIATION_REPORT.md` *(new)*

## 4. Verification Results & Limitations

- **Static contract check (Python assertion script):** **PASSED** — confirmed all restored exports, unique `AdaptedSectorRisk`, `AbortController` timeout, all required state/handlers in `user/applications/[id]/page.tsx`, and zero `email.includes('student')` heuristics in `MobileNav.tsx`/`Sidebar.tsx`.
- **Frontend `tsc` / `next build` / live browser E2E (`360px`–`1440px`):** **BLOCKED_BY_ENVIRONMENT** (`frontend/node_modules` absent; offline sandbox). Tracked under `VERIFY-S01-03` and `VERIFY-S06-01`.
- **Backend / ML / Student regression status:** Untouched in Segment 06.

## 5. Acceptance Verdict

**`IMPLEMENTATION ACCEPTED - VERIFICATION PENDING`** — All targeted applicant-facing merge regressions and the navigation heuristic are fixed and statically verified; full TypeScript build and live browser E2E/responsive testing remain pending in a Node 20 + Docker environment.
