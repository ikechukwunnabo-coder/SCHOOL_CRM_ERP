# API Design

**Status:** Living API design. M1–M4 endpoints, including M3/M4 hardening endpoints, are implemented and remote-CI green (`45218305149`, commit `a7cfb58`); historical CI was green through the transcript slice (`45149166162`). The initial closure run (`45217310279`, commit `d59f744`) failed because CI skipped database migration before audit verification; fixed by `a7cfb58` (historical evidence only). Remaining Phase 4+ groups stay illustrative until coded. M3 and M4 are accepted with formal UAT/sign-off recorded and Q-003 confirmed (D-032).
**Style:** RESTful JSON APIs (Django REST Framework), versioned, with generated schema at `/api/schema/` and Swagger UI at `/api/docs/`.

## 1. Conventions
- **Base path & versioning:** `/api/v1/` (versioned to allow evolution). Public CMS read endpoints may be namespaced (e.g. `/api/v1/public/`) and strictly limited to published content.
- **Resources:** plural nouns, hierarchical where clear (e.g. `/students/{id}/guardians`, `/sessions/{id}/terms`, `/invoices/{id}/payments`). Use filters for cross-cutting queries.
- **Methods:** `GET` read, `POST` create/action, `PATCH` partial update, `PUT` replace only if needed, `DELETE` archive/disable where allowed (prefer state transitions for official records; never hard-delete immutable/posted/official data).
- **IDs:** UUIDs for resource identifiers in URLs; human-readable official numbers as attributes.
- **Response envelope (consistent):** e.g. `{ "data": ..., "meta": {...} }` for single/collection and `{ "errors": [...] }` for failures; finalize shape in implementation (consistency over specific form).

## 2. Authentication & Authorization
- **Auth (recommended/pending D-011):** HttpOnly/Secure/SameSite cookies with CSRF protection for state-changing requests; login/logout, password reset (time-limited single-use tokens). IP-based throttling is implemented on CSRF/login (`backend/apps/core/throttling.py`); account lockout/alerts and MFA remain pending. Alternative token approach must include rotation/revocation and secure storage (no long-lived tokens in localStorage).
- **Auth endpoints (examples):** `POST /auth/login`, `POST /auth/logout`, `POST /auth/password-reset/request`, `POST /auth/password-reset/confirm`, `GET /auth/me`, session/refresh as applicable.
- **Authorization:** deny-by-default, enforced server-side on every endpoint and queryset (institution, campus, role/scope, record/object-level). 401 unauthenticated, 403 unauthorized; do not leak existence of out-of-scope resources where sensitive (prefer 404/403 per policy consistently).
- **RBAC checks:** permission codes/scopes per `RBAC_PERMISSION_MATRIX.md`; scoped to institution/campus/class/subject/record/own.

## 3. Multi-tenancy / Scoping
- Institution context resolved from authenticated user/session (and/or explicit header/path where designed) and **always enforced server-side**.
- Campus scoping applied where relevant; list endpoints filtered by authorized scopes by default.
- Prevent cross-institution/cross-campus access in views, serializers, services, and background jobs.

## 4. Pagination, Filtering, Sorting, Search
- **Pagination:** cursor or page-number pagination for collections (default & max page size enforced) to protect large datasets.
- **Filtering:** query params for common fields (e.g. `session`, `term`, `campus`, `class`, `arm`, `status`, `date_from/date_to`) with validated whitelists.
- **Sorting:** `ordering`/`sort` param with allowed fields only.
- **Search:** limited full-text/substring search on indexed fields where appropriate.

## 5. Validation & Error Handling
- **Validation:** server-side authoritative (DRF serializers + model/service validation); clear, field-level error messages; reject invalid state transitions and out-of-range marks/scores/quantities.
- **Standard HTTP codes:** 200/201 success, 204 no content, 400 validation, 401 unauth, 403 forbidden, 404 not found, 409 conflict (duplicates/state/idempotency), 422 if used consistently, 429 throttled, 5xx server errors.
- **Error format:** consistent structure with code, message, and field errors (no sensitive/internal details leaked).
- **Idempotency:** required for payment callbacks/webhooks and critical create/post operations (idempotency keys) to prevent duplicates.

## 6. Domain Endpoint Groups (illustrative, non-exhaustive)

| Group | Examples | Notes |
|---|---|---|
| Auth/Accounts | `/auth/*`, `/users`, `/roles`, `/permissions` | admin/scoped management; self profile limited |
| Institutions/Config | `/institutions`, `/campuses`, `/settings`, branding | scoped admin |
| Admissions | `/enquiries`, `/applications`, `/applications/{id}/submit|decide|convert` | workflow actions as explicit endpoints |
| Students/Guardians | `/students`, `/students/{id}/lifecycle`, `/guardians`, `/students/{id}/guardians`, documents | conversion preserves identity; history read |
| Employees | `/employees`, departments/positions | base HR; payroll R2 |
| Academics | `/sessions`, `/terms`, `/classes`, `/arms`, `/subjects`, `/offerings`, `/enrolments` | historical structures |
| Teaching/Timetable | `/teacher-assignments`, `/timetables`, `/timetable-slots` | conflict validation |
| Attendance | `/attendance-sessions`, `/attendance-records`, `/attendance-records/{id}/corrections` | corrections audited |
| Examinations/Results | `/assessment-schemes`, `/components`, `/grading-scales`, `/results`, `/results/{id}/submit|review|approve|publish`, `/results/{id}/corrections` | scoped to assigned teacher; controlled workflow |
| Report Cards | `/report-cards/generate`, `/report-cards/{id}` (PDF/download) | approved/published data only; authorized access |
| Transcripts | `/transcript-requests`, `/transcripts`, `/transcripts/{id}/issue|correct|revoke|download`, `POST /transcripts/verify/` with `{token}` | verify is public and returns minimal non-student info |
| Finance | `/fee-categories`, `/fee-schedules`, `/invoices`, `/payments`, `/receipts`, `/adjustments`, `/reconciliation-records`, `/reconciliation-records/import`, `/reconciliation-records/{id}/reconcile`, `/reconciliation-records/summary`, `/webhooks/payments/{provider}` | server-verified payments, idempotent, signed webhooks; reconciliation import/match/exception and query-backed summary implemented for dev/staging (D-034/D-035); provider go-live/settlement controls pending |
| Inventory/Procurement/Assets | `/items`, `/stores`, `/stock-movements`, `/stock-counts`, `/suppliers`, `/requisitions`, `/purchase-orders`, `/grns`, `/assets`, `/assets/{id}/history` | transactional movements; controlled adjustments |
| ID Cards | `/id-card-templates`, `/id-cards/generate`, `/id-cards/bulk-generate`, `/id-cards/{id}/approve|issue|revoke|replace`, `/id-cards/verify/{token}` | limited verification response |
| CMS (admin) & Public | `/cms/pages`, `/cms/posts`, `/cms/menu-items`, `/cms/redirects` (CRUD plus page/post `POST .../{id}/submit_for_review|approve|reject|publish|unpublish|archive|schedule|cancel_schedule/`, `GET .../{id}/history|revisions/`, and `POST .../{id}/revisions/{revision_id}/restore/` where implemented); `/cms/public/pages`, `/cms/public/posts`, `/cms/public/menu` read-only published; `/cms/public/redirects/?path=...` resolves internal redirect targets | strict separation from private ERP; `submit_for_review` moves drafts to review and clears publication timestamp, `approve` publishes review content, `reject` returns review content to draft, `unpublish` returns content to draft, `archive` moves it to archived, `schedule` requires a future timestamp and stores `scheduled_publish_at`, `cancel_schedule` returns scheduled content to draft, lifecycle transitions write audit events/revision snapshots, history returns institution/target-scoped audit events, revisions return content snapshots, and restore applies a snapshot under `cms.update` while creating a new revision/audit event; Celery beat may run `cms.publish_due_content` to publish due scheduled pages/posts; SEO/OG metadata fields and internal redirects are supported; media/events/gallery workflows, branding, and external sitemap/search-console automation remain planned |
| Communications | `/notifications`, `/templates`, `/announcements`, delivery logs | consent/preferences aware |
| Reports/Exports | `/reports/*`, `/exports` (async status/download) | scoped, logged; async for large jobs |
| Audit | `/audit-logs` (read-only, restricted) | immutable |

### 6.1 Implemented endpoints (M1–M4 backend)
| Area | Concrete paths | Notes |
|---|---|---|
| Auth/health | `/api/v1/health/`, `/api/v1/auth/csrf|login|logout|me/` | session + CSRF auth; schema/docs at `/api/schema/`, `/api/docs/` |
| Institutions | `/api/v1/institutions/`, `/api/v1/campuses/` | institution/campus scoped reads |
| Admissions/students/imports | `/api/v1/admissions/...`, `/api/v1/students/...`, `/api/v1/imports/...` | M2 workflow and controlled import endpoints |
| Employees | `/api/v1/employees/` | M3 employee records |
| Academics | `/api/v1/academic-sessions/`, `/api/v1/terms/`, `/api/v1/class-levels/`, `/api/v1/arms/`, `/api/v1/subjects/`, `/api/v1/subject-offerings/`, `/api/v1/class-enrolments/` | M3 structure; standard router CRUD |
| Teaching | `/api/v1/teacher-assignments/`, `/api/v1/teacher-assignments/my-assignments/`, `/api/v1/teacher-assignments/{id}/reassign/`, `/api/v1/workload-policies/`, `/api/v1/timetables/`, `/api/v1/timetables/{id}/add-slot|approve|publish|revise/`, `/api/v1/timetable-slots/` | effective-dated assignments, institution-scoped workload policy, recurrence, draft/approve/publish/revise workflow, versioned conflict checks |
| Portals | `/api/v1/portal/` (teacher), `/api/v1/portal/parent/`, `/api/v1/portal/parent/children/{student_id}/`, `/api/v1/portal/student/`, `/api/v1/portal/student/report-cards/{report_card_id}/download/`, `/api/v1/portal/student/materials/{material_id}/download/`, `/api/v1/portal/student/assignments/{assignment_id}/submit/`, `/api/v1/portal/student/submissions/{submission_id}/download/`, `/api/v1/portal/student/discussions/{thread_id}/posts/`, `/api/v1/portal/student/discussions/{thread_id}/reply/`, `/api/v1/portal/student/quizzes/{quiz_id}/submit/` | teacher portal payload is read-only and limited to teaching roles
plus HOD/Principal/VP; it returns teacher profile, active assignments, unique assigned-class students, published
timetable slots, 14-day attendance summaries/recent sessions, teacher-attendance summary/recent records, published-only
materials, published announcements, published/closed classroom assignments as `lms_assignments`, recent student
submissions for those assignments, published/locked discussions, published/closed quizzes with computed open state,
and recent auto-graded quiz attempts for active assigned offerings in published classrooms; the frontend can open a
scoped read-only answer review through the existing LMS quiz-attempt detail endpoint, download published private
material files through the existing LMS material download endpoint under `lms.download`, inspect scoped discussion
posts and post staff replies through the existing LMS discussion endpoints under `lms.view`/`lms.update`, and submit scoped submission reviews
(`graded`/`returned`, optional score/comment) through the existing LMS review endpoint under `lms.update`; the
`lms_assignments` key is
distinct from the `assignments` key for `TeacherAssignment` records; parent portal is read-only and limited to `portal_access` linked children in the guardian's institution/campus scope; detail returns active enrolment, attendance, issued/partially-paid/paid invoices, and outstanding balance; student portal is self-scoped through `Student.user` in the user's institution/campus scope and returns profile, academic history, subjects, published timetable, attendance, published results/report cards, published announcements, published learning materials/assignments, published/locked discussions, published/closed quizzes with answer-safe choices, availability windows, and computed open state, and authenticated report-card/material/submission downloads plus discussion post reading/replies and one auto-graded quiz attempt while the quiz window is open; `portals.view` is granted to Parent/Guardian and Student, and `portals.submit` to Student for assignment submissions, discussion replies, and quiz attempts |
| LMS | `/api/v1/lms/classrooms/`, `/api/v1/lms/classrooms/{id}/publish/`, `/api/v1/lms/materials/`, `/api/v1/lms/materials/{id}/publish|download/`, `/api/v1/lms/announcements/`, `/api/v1/lms/announcements/{id}/publish/`, `/api/v1/lms/assignments/`, `/api/v1/lms/assignments/{id}/publish/`, `/api/v1/lms/submissions/`, `/api/v1/lms/submissions/{id}/review|download/`, `/api/v1/lms/discussions/`, `/api/v1/lms/discussions/{id}/publish|lock|posts|reply/`, `/api/v1/lms/discussions/{id}/posts/{post_id}/moderate/`, `/api/v1/lms/quizzes/`, `/api/v1/lms/quizzes/{id}/publish|close/`, `/api/v1/lms/quiz-questions/`, `/api/v1/lms/quiz-attempts/`, `/api/v1/lms/quiz-attempts/{id}/review/` | classroom per subject offering with draft/published status; learning materials (`file`/`link`/`note`) with private file storage, HTTPS-only public links, draft/published status; classroom announcements with draft/published status; assignments with due dates/scores and one text/file submission per student, late flagging, and teacher review; discussion threads with draft/published/locked status, publishing/locking, post listing with inline management-page inspection, staff replies to published threads, and post hide/restore moderation with hidden posts excluded from student listings; single-choice quizzes with draft/published/closed status, optional availability windows, nested choice authoring, attempt list/detail answer review with bounded staff score overrides, and one auto-graded
attempt per student while the window is open; teacher-only users limited to active assigned offerings; `lms` module grants view/create/update/delete_or_archive/publish/download with `download` mapped to `view` and `review` mapped to `update` |
| Attendance | `/api/v1/attendance-sessions/`, `/api/v1/attendance-sessions/open/`, `/api/v1/attendance-sessions/{id}/mark/`, `/api/v1/attendance-sessions/{id}/expected-students/`, `/api/v1/attendance-sessions/{id}/close/`, `/api/v1/attendance-sessions/{id}/correct/`, `/api/v1/attendance-records/`, `/api/v1/attendance-corrections/`, `/api/v1/teacher-attendance/`, `/api/v1/teacher-attendance/mark/`, `/api/v1/teacher-attendance/{id}/approve/`, `/api/v1/teacher-attendance/query/` | student offering-based and teacher attendance; corrections require reason and privileged grant |
| Examinations | `/api/v1/examinations/assessment-schemes/`, `/api/v1/examinations/assessment-components/`, `/api/v1/examinations/grading-scales/`, `/api/v1/examinations/grading-policies/`, `/api/v1/examinations/results/`, `/api/v1/examinations/results/submit/`, `/api/v1/examinations/results/{id}/return-for-correction|approve|publish|correct/` | configurable assessment/grading and effective-dated grading policy, weighted scoring, controlled workflow, correction history |
| Report cards | `/api/v1/examinations/report-cards/`, `POST /api/v1/examinations/report-cards/generate/`, `GET /api/v1/examinations/report-cards/{id}/download/` | published-only snapshots; generated private PDF with hash/snapshot metadata and authenticated download |
| Transcripts | `/api/v1/transcripts/requests/`, `/api/v1/transcripts/`, `/api/v1/transcripts/requests/{id}/review|approve|reject|generate/`, `/api/v1/transcripts/{id}/issue|correct|revoke|download|verifications/`, `POST /api/v1/transcripts/verify/` | request/issue/correct/revoke workflow; private PDF; public token verification with minimal response |
| Alumni | `/api/v1/alumni/records/` | read-only graduation-linked alumni records |
| Phase 8 operations | `/api/v1/inventory/...`, `/api/v1/procurement/...` (including `grns/{id}/return/`, `supplier-return-lines/`, and `supplier-return-assets/`), `/api/v1/assets/...` (including `assets/{id}/request-disposal|approve-disposal|reject-disposal|record-proceeds/`, `asset-accounting-policies/{id}/approve|retire/`), `/api/v1/library/...` (including `catalogue-imports/marc/`, `digital-resources/`, `public/opac|digital-resources/`, `notification-webhook/receive/`), `/api/v1/transport/vehicles|fuel-logs|staff|routes|route-stops|student-assignments/`, `/api/v1/hostel/hostels|rooms|beds|wardens|occupancies|incidents|attendance|roommate-preferences/` (including `incidents/{id}/set_status/`, `attendance/{id}/set_status/`, and `roommate-preferences/suggest/`), `/api/v1/maintenance/requests|work-orders|work-order-updates|work-order-parts|work-order-dispatches|work-order-dispatch-events/` (including
`work-orders/{id}/complete|issue-part|dispatch|acknowledge-dispatch/`, `work-orders/send-sla-reminders/`, and
`provider-webhook/receive/`) | dev foundations with scoped RBAC; stock-managed supplier returns post outbound
inventory movements, while asset-controlled returns require explicit `asset_ids`, link serialized assets through
`SupplierReturnAsset`, and mark them `returned_to_supplier`; asset disposal, accounting-policy
approval/retirement, maintenance spare-part issue, provider dispatch/acknowledgement, SLA reminder generation, and
transport/hostel/maintenance status and lifecycle changes use explicit actions; transport fuel logs and hostel
incidents and boarding-attendance records are API-immutable after creation, fuel logs with computed cost and
chronology/odometer validation, incidents with controlled investigate/resolve/close transitions, and attendance with
active-occupancy/date/period duplicate checks plus controlled status corrections, and explicit prefer/avoid roommate
preferences with scoped suggestions that are limited to the active hostel when the source student is occupied; maintenance requests/work
orders can reference scoped transport vehicles and cannot reference both an asset and a vehicle; accounting policies are
draft-created and approved only by a different approver, posted journal entries are immutable, maintenance part
issues create inventory movements and read-only issue history, provider dispatch history and dispatch event history
are read-only, optional outbound provider delivery posts to a validated HTTPS settings URL and records
attempt/error fields so failed same-provider dispatches can be retried, provider callbacks are HMAC-SHA256 signed,
throttled, idempotent, and limited to acknowledgement/failure updates, SLA reminders are one-shot in-app
notifications, completed work orders optionally post idempotent finance journals when enabled, library public
endpoints are allowlisted, notification webhook is signed/idempotent, and optional outbound library notification
delivery posts compact metadata to a validated HTTPS settings URL without recipients or message bodies |

M3/M4 querysets are institution/campus scoped with object-level enforcement; role/negative and cross-scope/IDOR API tests cover the implemented grants. Frontend M3/M4 pages, 17 Vitest tests, and 2 mocked Playwright specs are implemented and green in remote CI run `45218305149`. M3/M4 are accepted with formal UAT/sign-off recorded and Q-003 confirmed (D-032). Phase 5 dev-complete slice (D-034/D-035, not production acceptance) adds finance reconciliation records/summary, notifications (`/api/v1/notifications/templates|logs/`), and accounting (`/api/v1/accounting/accounts|journal-entries/`) with scoped RBAC, idempotency/balance checks, and audit events; production provider go-live, settlement reconciliation, UAT, and sign-off remain pending.

## 7. File Uploads & Downloads
- Multipart uploads with validation (type/size/MIME/extension, safe names); malware-scan hook where available.
- Private documents served via authenticated endpoint or short-lived signed URLs after authorization check; public CMS media via controlled public storage/CDN paths only.

## 8. Async & Webhooks
- Long-running operations (bulk generate, exports, large reports) return job/task IDs with status polling endpoints.
- Webhooks: verify signatures, enforce idempotency, record events, reconcile asynchronously; return fast 2xx on accepted valid events.

## 9. Documentation & Testing
- OpenAPI schema is generated at `/api/schema/` with Swagger UI at `/api/docs/`; add examples for critical workflows.
- M1–M3 have local service/workflow tests; M4 adds service tests plus API role/negative tests for result approval/publication and transcript permission/PDF/verification workflows. The closure adds object-level scoping and cross-scope/IDOR API tests, 17 Vitest tests, and 2 mocked Playwright specs. Contract coverage for validation/idempotency remains outstanding.
- Graduation→alumni linkage is implemented at `/api/v1/alumni/records/`; remaining Phase 4+ endpoint paths/names stay illustrative until coded.
