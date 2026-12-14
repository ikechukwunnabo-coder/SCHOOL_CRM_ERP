# Runbook — Rollback

**Status:** operational template only; **not executed in production**.  
**Last updated:** 2026-11-27  
**Owner / approver placeholders:** owner `TBD`, approver `TBD`, incident/change ticket `TBD`.

## Preconditions

- Fault is confirmed and rollback decision is approved.
- Previous release artifact/image tag is identified and still available.
- Database migration impact is reviewed: forward-only/reversible status recorded (no destructive rollback assumed).
- Latest backup/restore path is known (`docs/phase7/runbooks/BACKUP.md`, `docs/phase7/runbooks/RESTORE.md`).

## Steps

1. Record current version, configuration, and failure evidence before changing anything.
2. Stop or drain new traffic from the failing release according to the approved platform procedure.
3. Redeploy the previous immutable backend image/artifact and previous frontend static build.
4. Restore the previous environment configuration from the approved source; do not reuse rotated/leaked secrets.
5. Migrations:
   - If no schema change was applied, re-run `python manage.py check` and `python manage.py migrate --noinput` to confirm state consistency.
   - If a schema change was applied, execute only the pre-reviewed compensating migration plan; do not blindly reverse destructive migrations.
6. Restart/replace Gunicorn, Celery worker, and Celery beat targets with previous versions.
7. If data corruption is suspected, escalate to the restore runbook and an approved recovery point.

## Verification

- Previous release version is running on web/worker/beat targets.
- `python manage.py verify_deployment_config --environment <env>` passes for the restored config.
- `python manage.py verify_runtime` and `python manage.py verify_audit_chain` pass.
- Login, role-filtered navigation, and critical workflow smoke checks pass.
- Error rate and queue depth return to baseline; audit log records the rollback action/decision.

## Evidence placeholders

- Owner / executor: `TBD`
- Decision time and approver: `TBD`
- From-version / to-version: `TBD`
- Migration decision and output: `TBD`
- Smoke-test evidence: `TBD`
- Follow-up corrective action owner: `TBD`
