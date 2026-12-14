# RBAC Permission Matrix

**Status:** Approved (2026-11-20) as the MVP authorization baseline; implemented locally through M3/M4 hardening. Deny-by-default. Configurable per-verb grants are enforced by `HasModuleVerbPermission` for institution/campus context and M1–M4 modules, with object-level queryset scoping, canonical role names plus backward-compatible aliases, and role/negative plus cross-scope/IDOR API tests. M3/M4 are accepted with formal UAT/sign-off recorded and Q-003 confirmed (D-032); approval thresholds and remaining domain-specific predicates continue to be refined.

## 1. Principles
- **Deny-by-default:** no access unless explicitly granted.
- **Scope-aware:** permissions evaluated against institution, campus, assigned class/arm, assigned subject, assigned record, or own profile.
- **Backend authoritative:** frontend hides/disables by role, but APIs/services/jobs enforce authorization.
- **Separation of duties (configurable):** e.g. result entry vs approval; requester vs approver for sensitive finance/procurement/actions where policy requires.
- **Audit:** sensitive actions logged (who, what, target, when, reason/change summary).

## 2. Actions (standard verbs)
`view, create, update, delete_or_archive, submit, review, approve, publish, export, print, reverse_or_refund, issue_or_revoke`

## 3. Roles (suggested, configurable)
Super Administrator, Institution Administrator, Campus Administrator, Principal/Head Teacher, Vice Principal/Deputy Head, Head of Department, Class Teacher, Subject Teacher, Assistant Teacher, Examination Officer, Registrar/Admissions Officer, Bursar/Accountant, HR Officer, Librarian, Transport Officer, Parent/Guardian, Student, Alumni, Website Editor. (Users may hold multiple roles; effective permissions are scoped.)

## 4. Permission Matrix (MVP-focused, high level)

Legend: **F**=Full (within scope), **S**=Scoped/limited, **O**=Own/linked only, **A**=Approval/review capable, **R**=Read-only, **-**=No access. Exact CRUD per verb to be detailed in implementation.

| Module / Resource | Super/Inst Admin | Campus Admin | Principal/VP | HoD | Class Teacher | Subject Teacher | Exam Officer | Registrar/Admissions | Bursar/Accountant | HR Officer | Website Editor | Parent/Guardian | Student | Alumni |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Institution/Campus/Settings | F | S(campus) | R/S | R | - | - | - | R | R | R | R | - | - | - |
| Users/Roles/Permissions | F | S | - | - | - | - | - | - | - | S(HR scope) | - | - | - | - |
| Students (profiles/lifecycle) | F | S | S | S | S(class) | S(assigned students, view limited) | S | F(admissions/enrol) | R(finance link) | R | - | O(linked) | O(self) | O(linked self via alumni profile) |
| Guardians & relationships | F | S | S | - | S(class) | R(limited) | - | F | R | - | - | O(self/linked) | - | - |
| Admissions/Enquiries/Applications | F | S | S/A | - | - | - | - | F (create/review/process) | R(fees) | - | - | S(applicant/own where enabled) | - | - |
| Academic structure (sessions/terms/classes/arms/subjects/offerings) — M3 | F | S | S/A | S(dept) | R(class) | R(assigned) | S | R | - | - | - | R(limited) | R(limited) | - |
| Teacher allocations (teaching) — M3 | F | S | S/A | S/A(dept) | R(own class context) | R(own) | R | R | - | R(staff refs) | - | - | - | - |
| Timetable (recurrence + draft/approve/publish/revise) — M3 | F | S | S/A | S | R(class) | R(own) | R | R | - | - | - | R(linked) | R(self) | - |
| Attendance (student offering-based + teacher attendance) — M3 | F | S | S | S | S(class mark/correct*) | S(assigned class/subject mark*) | R | R | - | S(staff) | - | R(linked) | R(self) | - |
| Assessments/Results (entry/workflow) — M4 backend | F | S | A | A(review scope) | R(class overview) | S(entry/submit for assigned only) | F/A(config/workflow) | R | - | - | - | R(published, linked; portal pending) | R(published, self; portal pending) | - |
| Report cards — M4 | F | S | A/publish | R | R(class) | R(assigned) | S(generate/manage per policy) | R | - | - | - | R(published, linked; portal pending) | R(published, self; portal pending) | - |
| LMS classrooms/materials/announcements/assignments/discussions/quizzes (D-074/D-076/D-077/D-078/D-079/D-080/D-081) | F | S | A(publish) | S(dept) | S(class) | S(assigned) | R | R | - | - | - | R(published, linked) | R(published, self; submit/reply/quiz) | - |
| Transcripts (official) | F | S | A/issue | R | - | - | S/A(per policy) | S(request/admin) | - | - | - | R/Request*(policy) | R/Request*(policy) | R/Request*(policy) |
| Alumni records (graduation-linked) — M4 closure | F | S | R | R | R(linked) | R(linked) | R | R | - | - | - | R(linked) | R(self, after linkage) | O(self) |
| Finance (fees/invoices/payments/receipts) | F | S | R/A(policy) | - | - | - | - | R | F (post/reconcile; reverse/refund with A) | - | - | R/O(linked) pay/view* | R/O(self)* | - |
| Inventory/Procurement/Assets (MVP basic assets) | F | S | A | S(dept) | R/request* | R/request* | - | - | S(cost/approve per policy) | - | - | - | - | - |
| ID Cards | F | S | A | - | R | R | - | S(generate per policy) | - | S(staff cards) | - | R(own status*) | R(own status*) | - |
| CMS / Public website | F | S | A(publish) | - | - | - | - | - | - | - | F(content; publish per policy) | - | - | - |
| Communications/Notifications | F | S | S | S | S(class) | S(assigned) | S | S | S(finance notices) | S | S(public notices) | R(receive) | R(receive) | R(receive) |
| Reports/Dashboards/Exports | F | S | S | S | S(class) | S(assigned) | S | S | S(finance) | S | S(web) | R(limited linked) | R(limited self) | R(limited self) |
| Audit logs | F (view) | R(scoped) | R(scoped) | - | - | - | R(scoped) | R(scoped) | R(scoped) | - | - | - | - | - |

`*` = subject to specific policy/workflow constraints (e.g. corrections require reason/approval, payments require verification, transcript requests/issuance controlled).

## 5. Scoped Permission Rules (must enforce)
- **Institution/Campus:** no cross-institution access; campus-scoped roles limited to assigned campus records.
- **Subject Teacher:** may `create/update/submit` results/attendance **only** for assigned subject/class/arm/session/term; no authority over unassigned scopes unless separately authorized.
- **Class Teacher:** overall class view for assigned class/arm; **not** automatic edit rights for all subjects' marks.
- **Parent/Guardian:** access only students explicitly linked and authorized; restricted fields per policy.
- **Student/Alumni:** own/linked records only; alumni access separate from active-student access.
- **Finance/Procurement:** segregation-of-duties configurable (requester vs approver; no self-approval where enabled); reverse/refund/adjustment require authorization.
- **CMS:** publication workflow permissions; public endpoints expose only explicitly published public fields.

## 6. Sensitive Actions & Approval (examples)
- Publish/approve results; correct approved results; issue/correct/revoke transcripts and ID cards.
- Post/verify/reverse/refund financial transactions.
- Approve high-value PO/GRN discrepancies/stock adjustments/asset disposal (per thresholds).
- Grant/modify roles/permissions; cross-scope overrides.
All require audit records; some require second approver per institution policy (to be configured).

## 7. Details to refine during implementation (non-blocking)
- Exact per-verb grants per role, record-level predicates, and approval thresholds.
- HoD/Exam Officer granular review powers per school policy.
- Parent/student request rights for transcripts/certificates and payable actions.
- **M3/M4:** `academics`, `teaching`, `attendance`, `employees`, `examinations`, `transcripts`, and `alumni` module grants are seeded in data. Canonical role names match the matrix, with backward-compatible aliases (`Academic Head` → `Head of Department`, `Teacher` → `Subject Teacher`, `Principal` → `Principal/Head Teacher`, `Principal/VP` → `Principal/Head Teacher` + `Vice Principal/Deputy Head`).
*Encode as configurable RBAC data and validate with negative authorization tests in each phase. M3/M4 role-name alignment and negative/cross-scope tests are closed locally; formal UAT/sign-off and Q-003 confirmation are recorded under D-032.*

## 8. Implemented M3 enforcement notes
- `employees`: `view/create/update` for admins/Registrar/Academic Head; `delete_or_archive`/`export` admin-only.
- `academics`: `view` for admins/Registrar/Academic Head/Teacher; `create/update` for admins/Registrar/Academic Head; `publish` for admins/Academic Head; `delete/export` admin-only.
- `teaching`: `view` for admins/Registrar/Academic Head/Teacher; assignment mutations and `approve/publish` for admins/Academic Head.
- `attendance`: `view/create` for admins/Registrar/Academic Head/Teacher; correction/`update`/`approve` for admins/Academic Head; `export` admin-only; `print` for admins/Registrar/Academic Head/Teacher.
- Object-level institution/campus/record queryset scoping is implemented for M3 APIs; teacher scope is enforced in services and querysets.
- Role/negative and cross-scope/IDOR API tests cover M3 grants; workload policy, timetable recurrence/publish, and teacher attendance are implemented locally.

## 9. Implemented M4 backend enforcement notes
- `examinations`: `view` for admins/Registrar/Academic Head/Teacher/Examination Officer/Principal-VP; `create/update/submit` for admins/Academic Head/Teacher/Examination Officer.
- `examinations`: `review` for admins/Academic Head/Examination Officer/Principal-VP; `approve/publish` for admins/Examination Officer/Principal-VP; `delete_or_archive` admin-only.
- Result services enforce assigned-offering scope for teachers and deny self-approval; corrections require reason and return the record to submitted status for re-approval.
- API role/negative tests cover teacher denial and Examination Officer approval/publication; result/report-card portal views are implemented through the parent portal and self-scoped student portal with published-only filtering.
- `transcripts`: `view/download/print` for admins/Registrar/Academic Head/Examination Officer/Principal-VP; `create` for admins/Registrar/Examination Officer; `update`/correction for admins/Registrar; `review` for admins/Academic Head/Examination Officer/Principal-VP; `approve` for admins/Examination Officer/Principal-VP; `issue_or_revoke` for admins/Registrar/Principal-VP; `delete_or_archive` admin-only.
- Transcript services enforce institution/campus scope, deny request self-approval, require reasons for rejection/correction/revocation, and preserve prior versions/snapshots; public verification is hash-token-only and returns no student personal data.
- Transcript API role/negative tests cover teacher denial and registrar request/generate/issue/download plus public verification; parent and student portal read foundations are implemented separately under `/api/v1/portal/`, while transcript portal request viewing remains unimplemented.
- M4 closure adds object-level queryset scoping and cross-scope/IDOR tests, effective-dated grading policy, private PDF report-card download, and read-only graduation-linked alumni records via `/api/v1/alumni/records/`. These are validated locally and accepted with formal UAT/sign-off and Q-003 confirmation recorded (D-032).

## 10. Implemented Phase 9 portal enforcement notes
- `portals`: `view` is granted to `Parent/Guardian` and `Student`; `submit` is granted to `Student` only. Seed migrations are `app_permissions/0025_seed_portal_permissions.py`, `app_permissions/0026_add_student_portal_access.py`, and `app_permissions/0028_seed_portal_submit_permission.py`.
- `GET /api/v1/portal/parent/` lists only students linked through `StudentGuardian.portal_access=True` for the authenticated guardian, within the guardian's institution and campus scope.
- `GET /api/v1/portal/parent/children/{student_id}/` returns only a linked, portal-enabled, in-scope student; cross-campus, unlinked, and portal-disabled child IDs return 404.
- Child detail exposes profile, relationship, current active enrolment, attendance summary/recent records, issued/partially-paid/paid invoices, and outstanding balance; generic student/finance APIs are not opened to parent accounts.
- `GET /api/v1/portal/student/` resolves the authenticated user through `Student.user`, rejects missing/unlinked profiles with 404, and returns only self-scoped profile, academic history, subjects, published timetable, attendance, published results, published report cards, published announcements, published learning materials/assignments, and published/locked discussions.
- `GET /api/v1/portal/student/report-cards/{report_card_id}/download/` requires the card to belong to the linked student, be published, and have a file; cross-student, unpublished, and missing-file requests are denied.
- Student discussion reads use `portals.view`; replies use `portals.submit`, resolve only the linked student and a published/locked discussion in a published classroom for an active offering, and reject locked or blank replies.
- Parent tests cover linked-only listing, portal-access filtering, same-campus scoping, detail composition, non-parent denial, cross-campus denial, and portal-access denial. Student tests cover self-scope, published-only results/report cards, missing-profile/cross-campus denial, report-card download ownership, published discussion visibility, replies, and locked-thread denial. LMS expansion beyond the implemented materials/assignments/announcements/discussions foundation and payment/messaging portal scope remain pending.

## 11. Implemented Phase 9 LMS enforcement notes
- `lms`: `view`, `create`, `update`, `delete_or_archive`, `publish`, and `download` are seeded by `app_permissions/0027_seed_lms_permissions.py`; `download` is mapped to the `view` verb.
- `/api/v1/lms/classrooms/` and `/api/v1/lms/materials/` are institution/campus scoped; teacher-only users (teaching roles without a broad management role) see only active `TeacherAssignment` offerings, and create/update/publish is denied for unassigned offerings.
- Classroom `publish/` and material `publish/` set the published status/actor/timestamp; material `download/` requires a `file` source with stored content and is permission-checked as `view`.
- `link` materials require HTTPS public hosts; localhost, `*.local`, and non-global IP addresses are rejected. `file` materials use private storage and validated upload content.
- `GET /api/v1/portal/student/` includes only published materials belonging to published classrooms for the student's active enrolments; `GET /api/v1/portal/student/materials/{material_id}/download/` resolves only published materials and stored files for the linked student.
- D-076 adds `/api/v1/lms/assignments/` with `publish/` and `/api/v1/lms/submissions/` with `review/` and `download/`, scoped to institution/campus and teacher active-assignment offerings. Assignments are student-visible only when published in a published classroom for an active offering. Submissions are one-per-student-per-assignment with a text or private-file source; late submissions are accepted and flagged; review records status, bounded score, comment, and grading actor.
- The student portal exposes published-only assignments with nested submission summaries; `POST /api/v1/portal/student/assignments/{assignment_id}/submit/` requires `portals.submit` for `Student` and resolves only the linked student's published assignment, while `GET /api/v1/portal/student/submissions/{submission_id}/download/` requires `portals.view` and own-submission ownership.
- D-077 adds `/api/v1/lms/announcements/` with `publish/`, reusing the existing `lms` `view`/`create`/`update`/`publish` grants and the same institution/campus plus teacher active-assignment scoping. Announcements are student-visible only when published in a published classroom for an active offering; the student portal exposes them under the `announcements` payload. No new permission verb, role, or module is introduced, and student accounts are denied on the staff announcement API.
- D-078 adds `/api/v1/lms/discussions/` with `publish/`, `lock/`, and read-only `posts/`, reusing the existing `lms` grants (`lock` maps to `update`; `posts` maps to `view`) and the same institution/campus plus teacher active-assignment scoping. Discussions are student-visible only when published or locked in a published classroom for an active offering; the student portal exposes them under the `discussions` payload. `GET /api/v1/portal/student/discussions/{thread_id}/posts/` uses `portals.view`, while `POST /api/v1/portal/student/discussions/{thread_id}/reply/` uses the existing `portals.submit` grant and rejects locked or blank replies. No new permission verb, role, or module is introduced, and student accounts are denied on the staff discussion API.
- D-079 adds `/api/v1/lms/quizzes/` with `publish/` and `close/`, nested-choice authoring at `/api/v1/lms/quiz-questions/`, and read-only `/api/v1/lms/quiz-attempts/`, reusing the existing `lms` grants and the same institution/campus plus teacher active-assignment scoping. Quizzes are student-visible only when published or closed in a published classroom for an active offering; the student portal exposes them under the `quizzes` payload with correctness flags removed. `POST /api/v1/portal/student/quizzes/{quiz_id}/submit/` uses the existing `portals.submit` grant, requires one complete answer set, rejects duplicate attempts, and auto-grades selected choices. No new permission verb, role, or module is introduced, and student accounts are denied on the staff quiz APIs.
- D-080 adds optional `available_from`/`available_until` windows to the same quiz records and reuses the existing `lms` create/update grants for staff scheduling. Serializer validation requires the end to follow the start, and the shared `quiz_is_open` check requires published status plus the current time inside the window. The student portal exposes `available_from`, `available_until`, and `is_open`; submissions remain under `portals.submit` and return `quiz_not_open` outside the window. No new permission verb, role, module, scheduler, or notification grant is introduced.
- LMS tests cover teacher assignment scoping, unassigned-offering denial, draft/published filtering, published-only student materials, secure download, URL validation rejection, non-teacher/student download denial, assignment publishing, scoped submission creation, duplicate/ownership guards, late flagging, review score validation, published-only announcements, discussion publish/lock behavior, student post visibility/replies, locked-thread rejection, quiz availability-window validation and open-state enforcement, and student denial on staff discussion APIs. Quizzes/exams, threaded/nested discussion replies, attachments/reactions, moderation queues, read receipts, and gradebook integration remain pending.

## 12. Implemented Phase 9 teacher portal enforcement notes
- `GET /api/v1/portal/` requires `teaching.view` for the module gate and restricts access to `Class Teacher`, `Subject Teacher`, `Head of Department`, `Principal/Head Teacher`, and `Vice Principal/Deputy Head`; superusers bypass the role list. The frontend `/portal/teacher` route and navigation item use the same role set.
- Payload data is derived only from active `TeacherAssignment` records resolved by `resolve_teacher_scope`, so unassigned offerings, classes, students, timetable slots, attendance sessions, and materials are excluded.
- Students are unique active `ClassEnrolment` rows for the assigned session/class/arm. Timetable slots are published-only for assigned offerings. Attendance covers assigned offerings from the last 14 days with per-session student status counts plus the teacher's own status/approval summary and recent records.
- Materials are published-only and restricted to published classrooms for assigned offerings.
- D-081 expands the same read-only teacher portal payload with published announcements, published/closed classroom assignments (`lms_assignments`), published/locked discussions, and published/closed quizzes with computed open state, all derived from active `TeacherAssignment` records in published classrooms. D-082 adds read-only `submissions` for those same scoped classroom assignments (student identity, text/file presence, status, late flag, score/comment metadata, and download via the existing authenticated `GET /api/v1/lms/submissions/{id}/download/` endpoint gated by `lms.view`/download mapping). D-083 adds read-only `quiz_attempts` for published/closed quizzes in the same scoped classrooms (student identity, quiz/classroom/subject context, score/max score, and submitted timestamp). D-084 adds a teacher-portal answer-review action that calls the existing authenticated, scoped `GET /api/v1/lms/quiz-attempts/{id}/` detail endpoint under `lms.view`; it exposes per-question prompt, selected answer text, correctness, and awarded points only for attempts already within the teacher's scoped attempt list. The expansions reuse `teaching.view`/`lms.view` and existing role gates; they add no write action, permission verb, role, or module. The `assignments` key remains `TeacherAssignment` data and must not be conflated with `lms_assignments`.
- D-085 adds a scoped submission-review form to `/portal/teacher` for submissions already present in the portal payload. The action is shown only with `lms.update` and posts `graded`/`returned` status, optional score, and teacher comment to the existing authenticated `POST /api/v1/lms/submissions/{id}/review/` endpoint. The existing serializer/service validates the review payload and enforces teacher active-assignment scope; no new permission verb, role, module, endpoint, model, or migration is introduced.
- D-086 adds a download action to the `/portal/teacher` Learning materials panel for published `file` materials with `has_download`, shown only with `lms.download`. It calls the existing authenticated, scoped `GET /api/v1/lms/materials/{id}/download/` endpoint and reuses the existing backend download permission/scoping; no new permission verb, role, module, endpoint, model, or migration is introduced.
- D-087 adds a read-only posts action to the `/portal/teacher` Discussions panel for published or locked discussions. It calls the existing authenticated, scoped `GET /api/v1/lms/discussions/{id}/posts/` endpoint under `lms.view` and shows author/student identity, body, and posted date; no new permission verb, role, module, endpoint, model, or migration is introduced.
- D-088 adds the same read-only posts inspection to the `/lms/materials` Discussions panel. The action is available to users who can already view the LMS page and calls the existing scoped `GET /api/v1/lms/discussions/{id}/posts/` endpoint under `lms.view`; no new permission verb, role, module, endpoint, model, or migration is introduced.
- D-089 expands the existing CMS frontend to list/create/publish pages and posts and list/create menu items using the existing `/api/v1/cms/pages/`, `/cms/posts/`, `/cms/menu-items/`, and publish actions, and renders published menu/pages/posts on `/public/site` via the existing `/api/v1/cms/public/pages|posts|menu` read endpoints. It reuses existing CMS role gates (admin/HOD content, principal publish per policy) and existing public published-filtering; no new permission verb, role, module, endpoint, model, or migration is introduced.
- Teacher portal tests cover populated profile/assignment/student/timetable/attendance/material, LMS-activity/submission, discussion-post, and quiz-attempt payloads, unassigned-offering exclusion, and parent-role denial; frontend route/permission tests cover teacher access, material download, teacher and staff LMS discussion-post fetching, answer-review fetching, scoped submission review, registrar denial, and CMS page/post/menu rendering. Manual quiz grading, discussion replies/writes, other teacher-portal writes, assignment submission creation from the portal, moderation, messaging, payments, full CMS media/events/gallery/revision/SEO/branding/scheduling scope, and production acceptance remain pending.
