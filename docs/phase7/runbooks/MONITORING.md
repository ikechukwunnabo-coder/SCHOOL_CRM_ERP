# Runbook — Monitoring

**Status:** target template only; **monitoring/alerts not implemented in production**.  
**Last updated:** 2026-11-27  
**Owner / approver placeholders:** ops owner `TBD`, alert recipients `TBD`, tool selection `TBD`.

## Current state

- `/api/v1/health/` is implemented at `backend/config/urls.py:11` and `backend/apps/core/views.py:10-36`.
- It checks database and cache and returns `{"status": "ok"|"degraded", "database": ..., "cache": ...}`.
- Healthy responses use HTTP 200; degraded responses use HTTP 503 (D-038). Continue to validate the JSON body so the failing dependency is identified.
- `README.md` records local container health and `verify_runtime` evidence only; no production monitoring stack is configured.
- Unexecuted probe/alert templates are packaged at `infrastructure/monitoring/health_probe.py`, `infrastructure/monitoring/health-probe.yml`, and `infrastructure/monitoring/alerts.yml`.

## Planned signals and gates

| Area | Signal | Planned gate / action | Status |
|---|---|---|---|
| Application availability | Synthetic probe of `/api/v1/health/` status code and body plus key routes using `infrastructure/monitoring/health_probe.py` | Alert on HTTP 503, `status != "ok"`, repeated failures, or availability trend toward 99.5% monthly target | Template present; not implemented |
| API/page latency | p95 response time by endpoint class | Investigate when p95 approaches 2s target from Master Spec §31 | Not measured |
| Error rate | 4xx/5xx and unhandled exception rate | Alert on sustained increase over agreed baseline | Not implemented |
| Celery | Queue depth, failed/retried tasks, worker/beat liveness | Alert on stuck queue, beat silence, or repeated task failure | Not implemented |
| Database/Redis | Connection health, saturation, storage capacity | Alert before capacity/connection exhaustion | Not implemented |
| Storage | Private/public object storage capacity and access errors | Alert on failed writes/access or low capacity | Not implemented |
| Backups | Scheduled job success, age of latest backup, checksum | Alert if daily backup fails or age exceeds RPO <= 24h | Not implemented |
| Audit/security | `verify_audit_chain` result, authz denial spikes, login failures | Alert on chain failure or anomalous auth/security events | Not implemented |
| Provider/finance | Webhook rejection rate, verification failures, reconciliation exceptions | Alert on repeated invalid signatures or settlement mismatches | Not implemented |

## Setup steps (pending approval)

1. Select monitoring/error-tracking tools and alert recipients; record owners.
2. Configure probes from `infrastructure/monitoring/health-probe.yml` that fail on HTTP 503 and parse the health JSON body to identify the failing dependency.
3. Add structured log ingestion with request/correlation IDs; verify no PII/secrets are logged.
4. Configure dashboards for web, worker, DB/Redis, storage, and backups.
5. Configure alert routing and escalation per `docs/phase7/runbooks/INCIDENT_RESPONSE.md`.
6. Run an alert drill and record evidence before treating monitoring as operational.

## Verification

- Probe confirms HTTP 200 with `status: ok`, `database: ok`, and `cache: ok`; HTTP 503 or a degraded body triggers an alert.
- Alert drill reaches the on-call recipient and is recorded.
- Dashboard captures web, Celery, DB/Redis, storage, and backup signals.
- No secret/PII values appear in logs or alert payloads.

## Evidence placeholders

- Tool selection / owner: `TBD`
- Alert recipients / escalation: `TBD`
- Probe configuration: `TBD`
- Dashboard links: `TBD`
- Alert drill record: `TBD`
