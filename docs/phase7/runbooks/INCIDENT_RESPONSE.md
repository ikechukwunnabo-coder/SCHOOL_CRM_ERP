# Runbook — Incident Response

**Status:** operational template only; **not executed in production**.  
**Last updated:** 2026-11-27  
**Owner / approver placeholders:** incident commander `TBD`, security lead `TBD`, communications owner `TBD`.

## Detection and triage

1. Record source of detection (monitoring alert, user report, audit anomaly, provider notification).
2. Assign severity and incident commander; open an incident record.
3. Preserve logs, audit entries, request IDs, and artifact/version details before remediation changes them.
4. Classify suspected scope: authentication/RBAC, data exposure, finance/provider, availability, or infrastructure.

## Containment

- Revoke affected sessions/credentials or disable compromised accounts via approved admin action.
- Rotate exposed secrets; do not record secret values in the incident ticket.
- Isolate affected service/target if safe; avoid destructive data changes unless approved.
- If financial/webhook events are involved, pause provider processing according to the approved provider procedure.

## Investigation and remediation

- Correlate `backend/apps/audit` events with application/worker logs.
- Use `python manage.py verify_audit_chain` to check audit integrity where applicable.
- Apply the smallest approved fix or configuration change; follow `docs/phase7/runbooks/DEPLOYMENT.md` for release steps.
- If rollback is required, follow `docs/phase7/runbooks/ROLLBACK.md`; if data is corrupted, follow `docs/phase7/runbooks/RESTORE.md`.

## Communication and closure

- Notify stakeholders per the approved contact list (contacts currently `TBD`).
- Record impact, decisions, evidence links, and recovery time.
- Complete post-incident root-cause analysis and assign corrective actions with owners/dates.

## Verification

- Incident cause is documented; affected users/data are identified or explicitly scoped as unknown with follow-up.
- Secrets are rotated and audit chain verification is recorded.
- Monitoring alerts are reset only after service and queue health return to baseline.
- Corrective actions are tracked to closure.

## Evidence placeholders

- Incident ID / severity: `TBD`
- Detection time / detection source: `TBD`
- Incident commander / responders: `TBD`
- Evidence/log links: `TBD`
- Containment and remediation actions: `TBD`
- Stakeholder notifications: `TBD`
- Post-incident report link: `TBD`
