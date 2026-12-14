#!/usr/bin/env bash
set -euo pipefail

: "${SOURCE_DATABASE_URL:?SOURCE_DATABASE_URL is required}"
: "${TARGET_DATABASE_URL:?TARGET_DATABASE_URL is required}"
: "${RESTORE_TARGET_CONFIRMED:?set RESTORE_TARGET_CONFIRMED=isolated to proceed}"

BACKUP_FILE="${1:?usage: restore-drill.sh <backup.dump>}"
STARTED_AT="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

if [ "${RESTORE_TARGET_CONFIRMED}" != "isolated" ]; then
  echo "refusing to restore outside an isolated target" >&2
  exit 2
fi

pg_restore --clean --if-exists --no-owner --no-privileges --dbname="${TARGET_DATABASE_URL}" "${BACKUP_FILE}"
psql "${TARGET_DATABASE_URL}" -c "select count(*) from public.audit_auditlog;"
psql "${TARGET_DATABASE_URL}" -c "select count(*) from public.institutions_institution;"
psql "${TARGET_DATABASE_URL}" -c "select count(*) from public.finance_invoice;"

echo "started_at=${STARTED_AT}"
echo "finished_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
echo "backup_file=${BACKUP_FILE}"
echo "target=${TARGET_DATABASE_URL%%:*}"
