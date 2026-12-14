# Runbook — Deployment

**Status:** operational template only; **not executed in production**.  
**Last updated:** 2026-11-27  
**Owner / approver placeholders:** owner `TBD`, approver `TBD`, change ticket `TBD`.

## Preconditions

- Release tag/artifact digest recorded; dependencies pinned.
- Required env groups approved (see `docs/phase7/DEPLOYMENT_GUIDE.md`).
- Recent verified backup and reviewed migration plan.
- Rollback plan and owner recorded (`docs/phase7/runbooks/ROLLBACK.md`).
- `python manage.py verify_deployment_config --environment <env>` passes for the target environment.

## Steps

1. Freeze the release artifact and record the current running version.
2. Apply approved environment configuration from the secret source; do not use committed placeholders.
3. Build backend image from `backend/Dockerfile`; build frontend static assets with `cd frontend && npm ci && npm run build`.
4. Prepare database/static assets:
   - `python manage.py migrate --noinput`
   - `python manage.py collectstatic --noinput`
5. Start/replace targets: Gunicorn web process, Celery worker (`--pool=<approved-pool> <approved-sizing-flags>`), Celery beat.
6. Serve `frontend/dist` through the approved static host/reverse proxy with TLS termination.
7. Run smoke checks and record results.

## Verification

- `python manage.py verify_deployment_config --environment <env>` passes.
- `python manage.py verify_runtime` passes; `python manage.py verify_audit_chain` reports valid.
- `/api/v1/health/` returns HTTP 200 with `database: ok` and `cache: ok`; HTTP 503 indicates degraded dependencies (D-038).
- Login and role-filtered navigation match `docs/phase7/guides/ADMIN_GUIDE.md`.
- No increase in application/CELERY error logs during smoke window.

## Evidence placeholders

- Owner / executor: `TBD`
- Start/end time: `TBD`
- Artifact tag/digest: `TBD`
- Config gate output: `TBD`
- Migration and static collection output: `TBD`
- Smoke-test evidence: `TBD`
- Approver sign-off: `TBD`
