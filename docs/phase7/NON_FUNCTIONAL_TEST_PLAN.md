# Phase 7 Non-Functional Test Plan

**Status:** planned only; all targets are **not measured**.  
**Last updated:** 2026-11-27  
**Source of targets:** `MASTER_CRM_ERP_SCHOOL_PROMPT.md` §31 and `docs/architecture/DECISIONS_REGISTER.md` (D-015).

## 1. Scope and boundary

- This plan records the tests and gates to run later. It does not claim results.
- Load-test scripts, a restore-drill script, monitoring templates, and a manual WCAG checklist are present as templates in `tests/`, `scripts/`, `infrastructure/monitoring/`, and `tests/accessibility/`; no execution evidence is present in `docs/phase7/evidence/`.
- An automated WCAG 2.2 AA axe scan is configured in `frontend/e2e/accessibility.spec.ts` and runs with mocked E2E; manual keyboard/screen-reader review is not complete.
- CI currently verifies functional regression and static security scans (backend lint/Bandit/pip-audit/check/migration/migrate/pytest/runtime/audit; frontend lint/build/unit/mocked E2E including automated axe checks). These are **not** load, availability, manual accessibility, or recovery evidence.
- Local container runtime validation (D-033) is not a load, availability, or recovery measurement.

## 2. Targets and test plan

| Area | Master Spec §31 target | Planned tooling / procedure | Gate to apply later | Status / evidence |
|---|---|---|---|---|
| Ordinary API/page response | 95% of ordinary requests under 2s under agreed test load | `tests/nfr/k6-ordinary-load.js` against staging-like data volume; mix of public reads and optional authenticated reads with `K6_SESSION_COOKIE` at `>=100` concurrent VUs | `http_req_duration p(95) < 2000 ms`; sustained VUs `>=100`; record error rate and endpoint breakdown | Script present; **not measured**; result `TBD` |
| Initial load test | At least 100 concurrent users, subject to agreed deployment hardware | Same `tests/nfr/k6-ordinary-load.js` staged ramp-up and steady state; capture web, DB, Redis, and worker metrics | At least 100 concurrent users sustained for the agreed duration without SLA breach; hardware/profile recorded | Script present; **not measured**; result `TBD` |
| Report generation | Typical individual report/transcript under 10s | `tests/nfr/k6-report-generation.js` with procedure in `tests/nfr/report-generation.md`, using published fixtures and `K6_REPORT_URLS` | Individual report/transcript generation `p95 < 10s`; failures recorded | Script/procedure present; **not measured**; result `TBD` |
| Bulk exports | Asynchronous background processing with progress/status | Celery-backed export job observation for finance/accounting/notifications/audit exports | Export is queued/backgrounded, exposes progress/status, and does not block the request; capacity result recorded | **Not measured**; result `TBD` |
| Availability | 99.5% monthly target, excluding agreed planned maintenance | `infrastructure/monitoring/health_probe.py`, `health-probe.yml`, and `alerts.yml` wired to an owner-approved external probe/synthetic platform | Monthly availability `>=99.5%` excluding approved maintenance; HTTP 503 or degraded health JSON must page | Templates present; **not measured**; result `TBD` |
| Recovery Point Objective | <= 24h | Backup job log review plus `scripts/restore-drill.sh` and `docs/phase7/runbooks/BACKUP.md`/`RESTORE.md` | Latest usable backup age `<=24h` and verified by restore | Script present; **not measured**; result `TBD` |
| Recovery Time Objective | <= 8h | Timed `scripts/restore-drill.sh` run in isolated/staging target | Elapsed restore-to-service time `<=8h`; gaps documented | Script present; **not measured**; result `TBD` |
| Backup cadence | Automated daily backup; point-in-time recovery where supported | Backup scheduler logs and platform capability evidence | Daily successful backup evidence; PITR capability decision recorded | **Not measured**; result `TBD` |
| Restore testing | At least quarterly | Scheduled drill record using `scripts/restore-drill.sh` with owner, timestamp, and verification output | One completed drill per quarter with evidence; no drill claimed now | Script present; **not measured**; result `TBD` |
| Accessibility | WCAG 2.2 AA | `@axe-core/playwright` automated scan in `frontend/e2e/accessibility.spec.ts` plus `tests/accessibility/manual-wcag-aa-checklist.md` for keyboard/screen-reader review on all implemented routes | Zero critical/serious automated violations; manual AA checklist completed for each implemented route | Automated scan green locally; manual checklist present but **not measured**; result `TBD` |
| Browser support | Current and previous major Chrome, Edge, Firefox, Safari | Manual/E2E matrix on implemented routes (browser tooling TBD) | All listed browser/version combinations pass agreed smoke flows | **Not measured**; result `TBD` |
| Mobile/responsive | Modern Android and iOS browsers | Responsive review on implemented routes | Layout and core flows usable on approved devices | **Not measured**; result `TBD` |

## 3. Health-check caveat for NFR measurement

`/api/v1/health/` (`backend/apps/core/views.py`) returns HTTP 200 when `status` is `"ok"` and HTTP 503 when `status` is `"degraded"` (D-038). Load and availability tooling must check the status code and parse the JSON body (`status`, `database`, `cache`) to identify the failing dependency.

## 4. Execution order (when approved)

1. Approve target hardware, data volume, tools, owners, and test window.
2. Run backend/frontend CI gates first; confirm release artifact digest.
3. Run ordinary-load and report-generation tests; record raw outputs and dashboards.
4. Run accessibility automated scan and manual review on all implemented routes.
5. Run backup verification and timed restore drill in isolated target.
6. Observe availability over the agreed measurement window.
7. Triage failures, fix, re-run affected gates, and attach evidence to `docs/phase7/RELEASE_CHECKLIST.md`.

## 5. Evidence placeholders

Record sanitized execution output under `docs/phase7/evidence/` using the naming convention in `docs/phase7/evidence/README.md`.

- Test environment / data volume: `TBD`
- Tool versions and configuration: `TBD`
- Raw result files / dashboards: `TBD`
- Issue links and closure evidence: `TBD`
- Owner / approver: `TBD`
