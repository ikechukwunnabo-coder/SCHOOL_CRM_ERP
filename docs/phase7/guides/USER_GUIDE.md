# User Guide — Implemented Frontend Routes

**Status:** documentation draft; **UAT validation pending**.  
**Last updated:** 2026-11-27  
**Scope:** based only on routes implemented in `frontend/src/App.tsx`. No unlisted frontend route or portal is documented here.

## 1. Signing in and moving around

1. Open `/login` and sign in with the institution-provided email and password.
2. The dashboard at `/` opens after authentication and shows workflows available for your role.
3. The sidebar shows only role-allowed links (`frontend/src/components/AppShell.tsx:28`). If a link is missing, your role does not have the frontend module view grant for it.
4. Use **Sign out** in the top bar to end the session.
5. `/public/site` shows published public website content without sign-in.

Role filtering is only a UI aid. **Backend RBAC is authoritative**: the server enforces permissions, institution/campus scope, and workflow rules. Hiding a link does not grant or deny server access by itself.

## 2. Routes available by role

| Route | What you can do when your role permits it |
|---|---|
| `/login` | Sign in to the application. |
| `/public/site` | Read published public CMS pages/posts. |
| `/` | Open the school operations dashboard. |
| `/academics/calendar` | View academic sessions and terms. |
| `/academics/timetable` | View the published/draft timetable information available to your role. |
| `/teaching/workload` | View teaching assignments and workload information. |
| `/attendance/students` | View/mark student attendance for assigned offerings where permitted. |
| `/attendance/teachers` | View/mark teacher attendance where permitted. |
| `/examinations/results` | Enter or view results according to your examination role and workflow stage. |
| `/examinations/report-cards` | Generate/download report cards from published results where permitted. |
| `/transcripts` | Request a transcript, verify a token, or review/issue/download where your role permits. |
| `/operations/dashboards` | View permitted finance, accounting, and notification summaries. |
| `/operations/reconciliation` | Import/reconcile/resolve finance records where permitted. |
| `/operations/audit-logs` | View the scoped audit trail; export only if your role has the export grant. |
| `/cms/pages` | Create/publish CMS pages where permitted. |
| `/portal/teacher` | View a teacher-focused summary of assignments, timetable, and attendance. |

## 3. Task guidance

- **Teacher:** use `/portal/teacher` for a scoped summary; `/academics/timetable`, `/teaching/workload`, `/attendance/students`, `/examinations/results`, and `/examinations/report-cards` are available only where your role and assignments allow.
- **Examination/registrar staff:** use `/examinations/results`, `/examinations/report-cards`, and `/transcripts` to follow approval/publication and issuance workflows. Never share raw verification tokens except through approved channels.
- **Operations/finance staff:** use `/operations/dashboards` and `/operations/reconciliation` for permitted summaries and reconciliation work; `/operations/audit-logs` is read-only except for permitted CSV export.
- **Website editors/administrators:** use `/cms/pages` to prepare and publish pages, then check `/public/site`.

## 4. Verification notes

- A user without a module view grant sees “Not available” when opening that route directly.
- Actions that require a higher verb (approve/publish/export/issue) are shown only when the role permits them; the backend still decides final authorization.
- UAT validation of these steps and screenshots is **pending**.

## 5. Evidence placeholders

- UAT owner / testers: `TBD`
- UAT script version: `TBD`
- Results / issue links: `TBD`
- Approver sign-off: `TBD`
