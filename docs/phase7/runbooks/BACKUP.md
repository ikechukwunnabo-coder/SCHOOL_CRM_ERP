# Runbook — Backup

**Status:** operational template only; **no backup or restore drill has been performed**.  
**Last updated:** 2026-11-27  
**Owner / approver placeholders:** owner `TBD`, approver `TBD`, schedule `TBD`.

## Scope

- PostgreSQL database (primary backup object).
- Private and public media/object storage (separate policies; encryption/versioning pending approval).
- Celery beat schedule file and configuration snapshots where applicable.
- Audit log retention is part of the database backup; separate retention policy remains pending.

## Local-drill template (not a production procedure)

Set environment values locally only; do not commit credentials.

```sh
TIMESTAMP=$(date -u +%Y%m%dT%H%M%SZ)
pg_dump --format=custom --host="$PGHOST" --port="$PGPORT" \
  --username="$PGUSER" --dbname="$PGDATABASE" \
  --file="school_erp-$TIMESTAMP.dump"
```

For a plain SQL export (local inspection only):

```sh
pg_dump --host="$PGHOST" --port="$PGPORT" --username="$PGUSER" \
  --dbname="$PGDATABASE" --file="school_erp-$TIMESTAMP.sql"
```

## Production template (pending approval)

1. Run automated daily backup at the approved time; enable point-in-time recovery where the platform supports it.
2. Write encrypted backups to approved storage with retention and access controls.
3. Back up private/public object storage using approved versioning or bucket backup.
4. Record job status, size, checksum, retention expiry, and alerts on failure.
5. Schedule quarterly restore drills and record evidence (`docs/phase7/runbooks/RESTORE.md`).

## Verification

- Backup command exits successfully; dump is non-empty and checksum recorded.
- Backup job logs show success and are retained as evidence.
- Restore drill proves usability; a successful backup alone does not prove recovery.
- Target RPO: <= 24h (Master Spec §31); not measured yet.

## Evidence placeholders

- Owner / executor: `TBD`
- Backup timestamp and identifier: `TBD`
- Size/checksum: `TBD`
- Storage location/encryption confirmation: `TBD`
- Job log link: `TBD`
- Restore drill link/date: `TBD`
