# Phase 7 Known Limitations

**Status:** current as of 2026-12-18; **NOT production-accepted**.\
**Purpose:** separate what is implemented/tested from what still needs UAT, what is partial, and what is pending or out of scope.

## 1. Implemented / tested (development and CI evidence)

| Area | Evidence | Boundary |
|---|---|---|
| Foundation, M2, M3/M4 workflows | `docs/architecture/IMPLEMENTATION_ROADMAP.md`; M3/M4 accepted under D-032 | Acceptance does not cover Phase 5/6/7 production readiness. |
| RBAC, scoped APIs, IDOR/role-negative tests | `backend/apps/permissions/permissions.py`, `backend/apps/permissions/grants.py`, backend app tests; CI runs `pytest -q` | Backend RBAC is authoritative; frontend filtering is advisory. |
| Session/CSRF auth flow | `backend/apps/accounts/views.py`, `backend/apps/accounts/tests/test_auth.py`, `backend/apps/core/tests/test_throttling.py` | CSRF/login IP-based throttling is implemented; lockout/alert behavior and rate calibration are pending. |
| Tamper-evident audit chain | `backend/apps/audit/migrations/0002_auditlog_immutability_chain.py`, `backend/apps/audit/management/commands/verify_audit_chain.py`; CI runs verification | Local/global verification valid; retention and production protection pending. |
| Phase 5 finance foundation slice | Invoices/payments/adjustments, reconciliation, notifications, journal posting, parent scoping; `docs/architecture/IMPLEMENTATION_ROADMAP.md` D-034/D-035 | Dev-complete only; not production-accepted. |
| Phase 6 CMS slice | `backend/apps/cms/models.py`, `backend/apps/cms/api.py`, `frontend/src/pages/CmsAdminPage.tsx`, `frontend/src/pages/PublicSitePage.tsx`; dev-complete/green with local media-library foundation (D-110) approved featured public media (D-114), safe public navigation links (D-118), and approved public PDF documents (D-119) | Slice only; UAT pending. |
| Local container runtime | `docker-compose.yml`, `backend/apps/core/management/commands/verify_runtime.py`, `README.md:41-43` (D-033) | Local validation only; not production orchestration. |
| Automated CI regression, security, and accessibility scans | `.github/workflows/ci.yml`: backend ruff/Bandit/pip-audit/config check/migration/migrate/pytest/runtime/audit and frontend npm ci/lint/build/unit/mocked E2E plus axe scans | Release CI run evidence pending; automated scans are local evidence only. Manual WCAG review, load test, and production config profile evidence are pending. |

## 2. Implemented / UAT-needed

| Area | Current implementation | UAT gap |
|---|---|---|
| Finance slice | Invoice→payment→allocation/adjustment, reconciliation import/match/summary, notification logs, accounting journal foundation, parent scoping, ops dashboards/reconciliation UI | Full staging UAT, live settlement/bank reconciliation, and provider go-live pending; sign-off recorded by instruction (D-037), production acceptance still pending. |
| CMS slice | Pages/posts/menu items with draft/published/archived and public flags; `/cms/pages` admin and `/public/site` pages | Editor/publisher UAT, public-content review, and production acceptance pending. |
| Audit/export | Scoped read-only audit API, audit CSV export, finance/accounting/notification/audit exports driven by `export` grants | UAT for scope correctness, downstream file handling, and approver review pending. |
| M3/M4 frontend pages | Calendar, timetable, workload, attendance, results, report cards, transcripts | Historical M3/M4 UAT is recorded (D-032); combined current-build UAT with finance/CMS changes remains pending. |
| Admin/user guides | `docs/phase7/guides/ADMIN_GUIDE.md`, `docs/phase7/guides/USER_GUIDE.md` | UAT validation of documented steps pending. |
| Release/runbooks | Templates in `docs/phase7/runbooks/` | No production execution, alert drill, or restore drill performed. |

## 3. Partial limitations

- **Health gate:** `/api/v1/health/` at `backend/config/urls.py:11` and `backend/apps/core/views.py` returns HTTP 200 for `ok` and HTTP 503 for `degraded` (D-038). Production probes, dashboards, and alert routing are not implemented; see `docs/phase7/runbooks/MONITORING.md`.
- **Security scan evidence gap:** Bandit and pip-audit are wired into CI and clean locally; release CI run evidence is pending. Bandit `B310` is globally skipped by documented triage covering the finance verification and maintenance provider-dispatch `urlopen` call sites, so new `urlopen` usages need review (`backend/bandit.yaml`, `docs/phase7/SECURITY_REVIEW.md`).
- **Throttling calibration:** `backend/apps/core/throttling.py` and `backend/config/settings.py` implement explicit auth/public/webhook/export throttles with env-configurable rates; production thresholds are not load-tested, and password-reset lockout/account alerts remain outside this slice.
- **CMS slice:** `backend/apps/cms/models.py` covers pages, posts, menu items, basic SEO/OG metadata, internal redirects, and institution-scoped media asset metadata with lifecycle audit history, revision snapshots/restore/compare, and scheduled publishing. `GET /api/v1/cms/public/sitemap/` and `GET /api/v1/cms/public/feed/` publish XML sitemap/RSS discovery endpoints for public content with optional institution scoping; `GET /robots.txt` points crawlers to the sitemap, and `/public/site` exposes sitemap/RSS discovery links. Admin UI supports page/post/menu/redirect/homepage-section create-edit-delete flows plus local media upload/list/delete and featured public media selection. Public home sections, published news/events/announcements lists, approved public images, approved featured page/post images, a published-events calendar month view, and dedicated public events/gallery routes with public discovery navigation validated safe menu/homepage-section links, and approved downloadable PDF documents with attachment/sandbox headers are exposed read-only. Inline rich-content media embedding, event recurrence, full gallery/branding workflows, and external search-console/feed submission automation from Phase 6 scope are not implemented; deployed worker/beat execution evidence and UAT for scheduled publishing remain pending.
- **Finance slice:** Provider adapters and signature verification exist (`backend/apps/finance/services.py:413-428`), but live settlement, bank reconciliation, and production provider configuration are not complete.
- **Maintenance provider callbacks:** Signed callback ingestion, throttling, provider/event idempotency, ack/failure updates, and scoped event history exist, but real provider callback traffic, production secret custody/rotation, callback monitoring, and provider-specific retry/backoff policy are not validated.
- **Library provider delivery:** A disabled-by-default outbound notification adapter posts compact metadata to a validated HTTPS URL with failure recording, but real provider delivery/callback traffic, production secret/token custody, delivery monitoring, and provider-specific retry/backoff policy are not validated.
- **Audit/export:** CSV export is synchronous and capped at 5,000 rows (`backend/apps/audit/api.py:73-105`); bulk async progress/status and downstream retention rules are pending.
- **Frontend template README:** `frontend/README.md` is still the Vite/React/Oxlint template text and does not document this application. Use `docs/phase7/guides/ADMIN_GUIDE.md` and `docs/phase7/guides/USER_GUIDE.md` for implemented routes.
- **HR Officer no grants outside employee base:** HR Officer appears in `backend/apps/permissions/grants.py:75-81` only for `employees` view/create/update/export; there are no HR Officer grants in finance/audit/cms/accounting modules (`:140-190`) and no HR/leave/payroll module or HR-specific frontend route.
- **Configuration gate:** `python manage.py verify_deployment_config --environment ci|staging|production` is implemented and tested locally; CI runs the `ci` profile, but no staging/production gate evidence exists yet.

## 4. Pending / provider / infrastructure gaps

- Rotate exposed Flutterwave test keys and approve provider credentials/secrets source (`docs/SESSION_SAVEPOINT_2026-11-27.md`).
- Approve and implement production orchestration, TLS termination, secrets manager, and monitoring/alerting. `docker-compose.yml` remains local/dev only.
- Production Celery pool/prefork sizing is pending; Compose uses `--pool=solo` from local validation, not a production setting.
- Automated WCAG 2.2 AA scans are green locally (15 route scans); manual keyboard/screen-reader review and load/concurrency, report latency, availability, and RPO/RTO measurements remain outstanding (`docs/phase7/NON_FUNCTIONAL_TEST_PLAN.md`).
- Backup schedules and restore drills are not performed; see `docs/phase7/runbooks/BACKUP.md` and `docs/phase7/runbooks/RESTORE.md`.
- Full UAT for Phase 5 finance, Phase 6 CMS, and Phase 7 readiness remains open. Stakeholder sign-off is recorded as approved by owner instruction (D-037); production acceptance remains unset/NO-GO.
- Production release decision remains unset/NO-GO in `docs/phase7/RELEASE_CHECKLIST.md`.

## 5. R2/R3 exclusions

Per `docs/architecture/IMPLEMENTATION_ROADMAP.md` §4, the following are outside the current MVP/Phase 7 package and require separate planning, approval, and acceptance:

- **R2:** full double-entry accounting/GL integration, HR/leave/payroll, full inventory/procurement/asset management, library, transport, hostel, LMS, full alumni portal, advanced analytics.
- **R3:** WhatsApp, biometric, GPS, online exams, AI-assisted analytics, multi-institution SaaS/billing, and additional integrations.

A documented exclusion is not an implemented capability.
