# Report Generation Performance Procedure

**Status:** procedure template; no measured result is claimed.  
**Target:** individual report card or transcript generation `p95 < 10s` under Master Spec §31.

## Inputs

- `BASE_URL`: staging-like environment base URL.
- `K6_SESSION_COOKIE`: session cookie for an authorized test user, supplied by the test owner at runtime.
- `K6_REPORT_URLS`: comma-separated report-card/transcript generation or download endpoints with valid fixture IDs.
- `K6_DURATION`: measurement window, default `10m`.

## Run

```bash
BASE_URL=https://staging.example K6_SESSION_COOKIE="<session-cookie>" \
K6_REPORT_URLS="/api/v1/examinations/report-cards/<id>/download/,/api/v1/transcripts/<id>/download/" \
npx k6 run tests/nfr/k6-report-generation.js
```

## Evidence to record

- Environment, data volume, and hardware/profile.
- Raw k6 summary output.
- p95/avg/min/max duration and error rate.
- Any failures, retries, and follow-up issue links.
- Sanitized evidence file: `docs/phase7/evidence/REPORT_GENERATION_RESULTS_<YYYY-MM-DD>.md`.

## Gate

The gate passes only when report/transcript generation `p95 < 10s`, error rate is below 1%, and failures are explained or closed.
