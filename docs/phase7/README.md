# Phase 7 — Dev-Hardening / Readiness Packaging

**Status:** dev-hardening/readiness packaging in progress; **NOT production-accepted**.  
**Last updated:** 2026-12-16
**Scope:** documentation packaging only. This directory does not change code, CI, settings, or infrastructure.

## 1. Purpose

Phase 7 packages the current implementation state into readiness documentation: security review, deployment/operations guidance, runbook templates, release gates, non-functional test planning, known limitations, and role-based guides. It records evidence and open gaps; it does not convert development completeness into production acceptance.

## 2. Current baseline

- **M1–M4:** accepted, with M3/M4 formal acceptance recorded under D-032 (`docs/architecture/IMPLEMENTATION_ROADMAP.md`, `docs/architecture/DECISIONS_REGISTER.md`).
- **Runtime:** local containerized backend/Celery/Redis validation recorded under D-033; not a production claim.
- **Phase 5 finance:** dev-complete/green slice recorded under D-034/D-035; **not production-accepted**.
- **Phase 6 CMS:** dev-complete/green slice landed with publication lifecycle, review-state, review-decision, audit-backed lifecycle-history, content-revision snapshot, revision-restore, revision-compare, scheduled-publishing, content-preview, SEO/redirect controls, menu/redirect edit-delete, page/post editing, public sitemap/feed endpoints, robots.txt, discovery metadata, local CMS media library, homepage sections, public news/events/announcements sections, and public media gallery, approved featured public media on CMS pages/posts, and the public events calendar, and dedicated public events/gallery pages with safe public navigation links and approved public PDF documents (D-094–D-119); UAT and production acceptance remain separate.
- **Phase 7:** security-scan CI evidence, throttle-rate calibration, performance, manual WCAG review, restore, provider, infrastructure, and UAT gates remain open; automated WCAG scans and stakeholder sign-off are recorded locally (D-037/D-039). Load/report scripts, UAT scripts, manual WCAG checklist, provider rotation record, production/monitoring templates, and the evidence ledger are packaged as unexecuted templates (`docs/SESSION_SAVEPOINT_2026-11-27.md`).

## 3. Document index

| Document | Purpose | Status |
|---|---|---|
| `docs/phase7/README.md` | Index, scope, and overall Phase 7 status | Current |
| `docs/phase7/SECURITY_REVIEW.md` | 2026-11-27 review of implemented controls and explicit open security items | Review recorded; production verification not claimed |
| `docs/phase7/DEPLOYMENT_GUIDE.md` | Dev/CI instructions and staging/production deployment template | Dev/CI documented; staging/prod template pending approval |
| `docs/phase7/runbooks/DEPLOYMENT.md` | Deployment operational template | Template only; not executed in production |
| `docs/phase7/runbooks/ROLLBACK.md` | Rollback operational template | Template only; not executed in production |
| `docs/phase7/runbooks/BACKUP.md` | Backup operational template with local `pg_dump` drill pattern | Template only; no drill claimed |
| `docs/phase7/runbooks/RESTORE.md` | Restore operational template with local `pg_restore` drill pattern | Template only; no drill claimed |
| `docs/phase7/runbooks/INCIDENT_RESPONSE.md` | Incident triage/containment/communication template | Template only; not executed in production |
| `docs/phase7/runbooks/MONITORING.md` | Monitoring/alerting target template | Template only; not implemented in production |
| `docs/phase7/RELEASE_CHECKLIST.md` | GO/NO-GO evidence checklist | NO-GO until listed blockers close; decision fields unset |
| `docs/phase7/NON_FUNCTIONAL_TEST_PLAN.md` | Planned load/availability/accessibility/restore gates from Master Spec §31 | Automated accessibility scan green; other items not measured |
| `docs/phase7/KNOWN_LIMITATIONS.md` | Current implemented, UAT-needed, partial, and pending limitations | Current |
| `docs/phase7/guides/ADMIN_GUIDE.md` | Admin workflows for implemented frontend routes only | UAT validation pending |
| `docs/phase7/guides/USER_GUIDE.md` | End-user workflows for implemented frontend routes only | UAT validation pending |
| `docs/phase7/evidence/README.md` | Evidence naming convention and current no-evidence state | Current; no execution evidence files present |
| `tests/nfr/` | k6 ordinary-load and report-generation scripts plus report procedure | Templates only; not executed |
| `tests/uat/` | Finance, CMS, audit/export, and cross-module staging UAT scripts | Templates only; not executed |
| `tests/accessibility/manual-wcag-aa-checklist.md` | Manual keyboard/screen-reader WCAG 2.2 AA checklist | Template only; not executed |
| `tests/security/provider-rotation-record.md` | Provider credential rotation record template | Template only; no rotation claimed |
| `scripts/restore-drill.sh` | Isolated-target restore drill script | Template only; not executed |
| `infrastructure/production/` | Production Compose/env/nginx templates | Templates only; not deployed |
| `infrastructure/monitoring/` | Health-probe and alert templates | Templates only; not configured |

## 4. Decision boundary

- A documented control or planned gate is not evidence that the control was exercised in production.
- The health endpoint `/api/v1/health/` returns HTTP 200 for `"status": "ok"` and HTTP 503 for `"status": "degraded"` (D-038); production availability tooling is still not configured.
- `python manage.py verify_deployment_config --environment ci|staging|production` is an implemented configuration-review gate. The `ci` profile is wired into CI; staging/production evidence remains pending.
- Production release approval remains governed by `docs/architecture/IMPLEMENTATION_ROADMAP.md` and `docs/architecture/DECISIONS_REGISTER.md`.
