# Admin Guide — Implemented Frontend Routes

**Status:** documentation draft; **UAT validation pending**.  
**Last updated:** 2026-11-27  
**Scope:** based only on routes implemented in `frontend/src/App.tsx`. Routes or portals not listed here are not part of the current frontend.

## 1. Access and navigation

- Sign in at `/login` using the configured email/password session flow.
- `/public/site` is the published public CMS content view; it is reachable without the protected shell.
- All other listed routes are inside the protected application shell. Navigation links are filtered by role (`frontend/src/components/AppShell.tsx:8-28`), and route wrappers show “Not available” when the module view grant is absent (`frontend/src/components/RequirePermission.tsx`).
- **Role-filtered navigation is a UI convenience only. Backend RBAC is authoritative**: the server enforces institution/campus scope, module/verb grants, and workflow state regardless of what the UI displays.

## 2. Implemented route inventory

| Route | Purpose | Frontend access gate |
|---|---|---|
| `/login` | Sign in; session restored via `/api/v1/auth/me` | Public |
| `/public/site` | View published public CMS content | Public |
| `/` | School operations dashboard landing page | Authenticated |
| `/academics/calendar` | Manage academic sessions and terms used by academics, attendance, and examinations | `academics` view |
| `/academics/timetable` | Build draft timetables, add slots, then approve/publish | `teaching` view |
| `/teaching/workload` | Review effective-dated assignments, reassign workload, configure workload policies | `teaching` view |
| `/attendance/students` | Open offering-based sessions, mark students, close register, request corrections | `attendance` view |
| `/attendance/teachers` | Query, mark, and approve employee attendance | `attendance` view |
| `/examinations/results` | Record marks; submit; review/approve/publish/correct results | `examinations` view |
| `/examinations/report-cards` | Generate snapshots from published results and download PDFs | `examinations` view |
| `/transcripts` | Request, review, approve, generate, issue, correct, revoke, download, and verify transcripts | `transcripts` view |
| `/operations/dashboards` | Finance, accounting, and notification summaries with permitted CSV exports | finance/accounting/notifications view |
| `/operations/reconciliation` | Import, reconcile, and resolve finance reconciliation records | `finance` view |
| `/operations/audit-logs` | Read scoped audit trail and export CSV when permitted | `audit` view |
| `/cms/pages` | Create and publish CMS pages | `cms` view |
| `/portal/teacher` | Teacher-specific assignments, timetable, and attendance summary | `teaching` view |

## 3. Common admin workflows

1. **Set up academic structure:** open `/academics/calendar` to maintain sessions/terms before using timetable, attendance, and examination workflows.
2. **Prepare teaching structure:** use `/academics/timetable` for draft slots and conflict checks, then approve/publish when allowed; use `/teaching/workload` for effective-dated assignments and policy values.
3. **Run attendance:** use `/attendance/students` for offering-based registers and `/attendance/teachers` for employee attendance; corrections require the privileged backend grant and reason.
4. **Run examinations:** at `/examinations/results`, record marks, submit the offering, then follow review→approve→publish; corrections require reason and re-approval. Generate official snapshots/PDFs at `/examinations/report-cards` only from published results.
5. **Manage transcripts:** at `/transcripts`, create/approve requests, generate documents, issue, correct, or revoke. Copy the raw verification token when displayed—it is shown only at generation/correction time—and use the verification panel to check status.
6. **Monitor operations:** use `/operations/dashboards` for query-backed summaries and permitted CSV exports; use `/operations/reconciliation` for import/match/resolution and `/operations/audit-logs` for scoped, read-only audit events.
7. **Publish public content:** at `/cms/pages`, create pages and publish when the `cms` publish grant permits; verify public output at `/public/site`.

## 4. Verification notes

- Confirm that a user sees only the navigation allowed by their role and that direct URL access to unauthorized routes shows “Not available”.
- Confirm sensitive actions fail at the backend even if the UI is manipulated; do not rely on hidden links/buttons.
- Confirm `/api/v1/health/` returns HTTP 200 with body `status: ok` for smoke checks; HTTP 503 means a dependency is degraded (D-038).
- UAT scripts, results, and sign-off for these routes are **pending**.

## 5. Evidence placeholders

- UAT owner / testers: `TBD`
- UAT script version: `TBD`
- Results / issue links: `TBD`
- Approver sign-off: `TBD`
