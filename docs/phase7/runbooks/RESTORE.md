# Runbook — Restore

**Status:** operational template only; **no restore drill has been performed**.  
**Last updated:** 2026-11-27  
**Owner / approver placeholders:** owner `TBD`, approver `TBD`, drill ticket `TBD`.

## Warning

The commands below and `scripts/restore-drill.sh` are **local-drill templates**, not evidence of a completed drill and not an approved production recovery procedure. Do not restore over production data without explicit approval and a reviewed plan.

## Local-drill template

Use a disposable local/staging database. Set values locally only; do not commit credentials.

```sh
createdb --host="$PGHOST" --port="$PGPORT" --username="$PGUSER" school_erp_restore_drill

pg_restore --format=custom --host="$PGHOST" --port="$PGPORT" \
  --username="$PGUSER" --dbname="school_erp_restore_drill" \
  --clean --if-exists "school_erp-<timestamp>.dump"
```

If restoring media/object storage, use the approved copy/sync procedure for the target bucket or directory into an isolated drill location.

## Production template (pending approval)

1. Confirm incident/change approval and choose the recovery point from backup records.
2. Isolate the target environment and prevent writes during restore.
3. Restore database to the approved target using the platform procedure.
4. Restore media/object storage and beat schedule snapshot as applicable.
5. Re-run `python manage.py migrate --noinput` only if the approved plan requires it.
6. Restart Gunicorn, Celery worker, and Celery beat targets.
7. Run verification and record timings; retain incident evidence.

## Verification

- `python manage.py check`, `python manage.py verify_runtime`, and `python manage.py verify_audit_chain` pass against the restored target.
- Login and role-filtered navigation succeed; sampled records and latest audit entries match expectations.
- Media/object files resolve through authenticated endpoints only.
- Record recovery point and elapsed time against targets: RPO <= 24h, RTO <= 8h (Master Spec §31). Both are **not measured**.

## Evidence placeholders

- Owner / executor: `TBD`
- Drill date / approval: `TBD`
- Source backup identifier: `TBD`
- Restore start/end time and elapsed duration: `TBD`
- Verification output: `TBD`
- Gaps and corrective actions: `TBD`
