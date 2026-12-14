# Phase 7 Release Checklist

**Status:** readiness packaging in progress; **NO-GO until all listed blockers are closed with evidence**.  
**Last updated:** 2026-11-27  
**Decision:** GO / NO-GO fields are deliberately unset.

## 1. Release decision fields

- GO: `[ ]`
- NO-GO: `[ ]`
- Decision owner: `____________________`
- Decision date: `____________________`
- Release identifier: `____________________`

No GO decision is recorded in this document. Production acceptance remains pending under `docs/architecture/IMPLEMENTATION_ROADMAP.md` and `docs/SESSION_SAVEPOINT_2026-11-27.md`.

## 2. Current automated checks

| Done | Check | Status | Evidence | Owner |
|---|---|---|---|---|
| [ ] | Backend `ruff check apps config` | Automated in `.github/workflows/ci.yml`; baseline green per recorded CI evidence | CI run link: `TBD` | DevOps |
| [ ] | Backend `python manage.py check` | Automated in CI | CI run link: `TBD` | DevOps |
| [ ] | Backend `python manage.py makemigrations --check --dry-run` | Automated in CI | CI run link: `TBD` | DevOps |
| [ ] | Backend `python manage.py migrate --noinput` | Automated in CI | CI run link: `TBD` | DevOps |
| [ ] | Backend `pytest -q` | Automated in CI | CI run link: `TBD` | Backend |
| [ ] | Backend `python manage.py verify_runtime` | Automated in CI; local container evidence also recorded (D-033) | CI run link: `TBD` | Backend |
| [ ] | Backend `python manage.py verify_audit_chain` | Automated in CI; local verification valid | CI run link: `TBD` | Backend |
| [ ] | Frontend `npm ci` | Automated in CI | CI run link: `TBD` | Frontend |
| [ ] | Frontend `npm run lint` | Automated in CI | CI run link: `TBD` | Frontend |
| [ ] | Frontend `npm run build` (`tsc -b && vite build`) | Automated in CI | CI run link: `TBD` | Frontend |
| [ ] | Frontend `npm test --if-present` (Vitest unit tests) | Automated in CI | CI run link: `TBD` | Frontend |
| [ ] | Frontend Playwright install + `npm run test:e2e` (mocked specs) | Automated in CI; mocked only | CI run link: `TBD` | Frontend |
| [ ] | Config verification CI profile: `python manage.py verify_deployment_config --environment ci` | Implemented, tested locally, and wired into CI; run evidence for this release: `TBD` | Command/CI output: `TBD` | DevOps |

## 3. NO-GO blockers

| Done | Blocker / required gate | Status | Evidence | Owner |
|---|---|---|---|---|
| [ ] | Dependency vulnerability scan + SAST scan wired into CI; findings triaged/closed | Implemented locally and wired into CI (Bandit + pip-audit, pinned in `backend/requirements-security.txt`; B310 exception documented in `docs/phase7/SECURITY_REVIEW.md`); release CI evidence `TBD` | CI run, findings report: `TBD` | Security / DevOps |
| [ ] | Load/concurrency test against Master Spec §31 targets (95% <2s, >=100 concurrent users, reports <10s) | Scripts/procedure present; **Open** — not measured | Plan: `docs/phase7/NON_FUNCTIONAL_TEST_PLAN.md`; scripts: `tests/nfr/k6-ordinary-load.js`, `tests/nfr/k6-report-generation.js`, `tests/nfr/report-generation.md`; results: `TBD` | Performance owner |
| [ ] | WCAG 2.2 AA automated + manual audit on all implemented routes | Automated axe scan implemented for all implemented frontend routes; zero serious/critical violations locally; manual checklist present and still open (D-039) | `frontend/e2e/accessibility.spec.ts`; `tests/accessibility/manual-wcag-aa-checklist.md`; local `npm run test:e2e` 17 passed on 2026-11-27; manual audit report: `TBD` | Accessibility owner |
| [ ] | Restore drill with recorded RPO/RTO evidence | Script present; **Open** — no drill performed | `scripts/restore-drill.sh`; drill record: `TBD`; runbook: `docs/phase7/runbooks/RESTORE.md` | Ops owner |
| [ ] | Provider credentials approved and exposed Flutterwave test keys rotated | Template present; **Open** — rotation required | `tests/security/provider-rotation-record.md`; completed record: `docs/phase7/evidence/PROVIDER_ROTATION_<YYYY-MM-DD>.md`; secret-source evidence: `TBD` | Finance / Security |
| [ ] | Staging UAT for finance, CMS, audit/export, and cross-module workflows | Scripts present; **Open** — pending execution | `tests/uat/finance-staging-uat.md`, `tests/uat/cms-staging-uat.md`, `tests/uat/audit-export-staging-uat.md`, `tests/uat/cross-module-staging-uat.md`; results: `TBD` | UAT owner |
| [x] | Stakeholder sign-off for release | Approved by owner instruction on 2026-11-27; technical NO-GO gates still apply | User instruction: "CONSIDER ANY SIGN-OFF AS APPROVED AND PROCEED TO NEXT" (D-037) | Stakeholders |
| [x] | DRF throttling configured on sensitive/public endpoints | Implemented on auth CSRF/login, public CMS, payment webhook, public transcript verification, and CSV export actions; env-configurable rates | `backend/apps/core/throttling.py`, `backend/config/settings.py`, `backend/apps/core/tests/test_throttling.py`; targeted pytest `12 passed` on 2026-11-27 | Backend / Security |
| [x] | Health endpoint degraded semantics approved/implemented | `/api/v1/health/` returns HTTP 200 for `ok` and HTTP 503 for `degraded`; deterministic ok/DB-down/cache-down tests pass locally (D-038) | `backend/apps/core/views.py`, `backend/apps/core/tests/test_health.py`; targeted pytest `3 passed` on 2026-11-27 | Ops / Backend |
| [ ] | Production orchestration, TLS, secrets manager, and monitoring/alerting implemented | Templates present; **Open** — no production implementation or evidence | `infrastructure/production/`, `infrastructure/monitoring/`; deploy evidence: `docs/phase7/evidence/PRODUCTION_MONITORING_<YYYY-MM-DD>.md` | Infrastructure |
| [ ] | Staging/production config gate passes (`--environment staging` / `--environment production`) | **Open** — no staging/production run yet | Gate output: `TBD` | DevOps |

## 4. Readiness documentation gates

| Done | Gate | Status | Evidence | Owner |
|---|---|---|---|---|
| [ ] | Security review recorded with explicit open items | Documented at `docs/phase7/SECURITY_REVIEW.md`; production verification not claimed | Review date 2026-11-27 | Security owner |
| [ ] | Deployment guide available | Documented at `docs/phase7/DEPLOYMENT_GUIDE.md`; staging/production templates present in `infrastructure/production/` and pending approval | Doc links | DevOps |
| [ ] | Deployment/rollback/backup/restore/incident/monitoring runbooks available | Templates only; not executed in production | Runbook links | Ops owner |
| [ ] | Admin and user guides limited to implemented routes | Documented; UAT validation pending | Guide links | Product owner |
| [ ] | Known limitations categorized and current | Documented at `docs/phase7/KNOWN_LIMITATIONS.md` | Doc link | Product owner |
| [ ] | Migrations reviewed; backup verified recent before deploy | Pending per release | Migration review + backup evidence: `TBD` | Backend / Ops |
| [ ] | Smoke tests after deploy | Pending per release | Smoke evidence: `TBD` | Ops owner |
| [ ] | Rollback target and owner ready | Template recorded; release-specific values pending | Rollback plan: `TBD` | Ops owner |

## 5. Decision rule

The release remains **NO-GO** while any item in section 3 is open. Closing an item requires dated evidence linked in the Evidence column and owner confirmation. This checklist does not itself approve production release.
