# Phase 7 Evidence Ledger

This directory holds sanitized execution evidence for Phase 7 gates. Template files in `tests/`, `scripts/`, and `infrastructure/` are not evidence of execution.

## Naming convention

- `LOAD_ORDINARY_<YYYY-MM-DD>.md`
- `REPORT_GENERATION_RESULTS_<YYYY-MM-DD>.md`
- `RESTORE_DRILL_<YYYY-MM-DD>.md`
- `PROVIDER_ROTATION_<YYYY-MM-DD>.md`
- `CI_RELEASE_GATE_<YYYY-MM-DD>.md`
- `FINANCE_UAT_<YYYY-MM-DD>.md`
- `CMS_UAT_<YYYY-MM-DD>.md`
- `AUDIT_EXPORT_UAT_<YYYY-MM-DD>.md`
- `CROSS_MODULE_UAT_<YYYY-MM-DD>.md`
- `MANUAL_WCAG_AA_<YYYY-MM-DD>.md`
- `PRODUCTION_MONITORING_<YYYY-MM-DD>.md`

## Required fields for each evidence file

- Environment and commit/version.
- Test date and tester/owner.
- Commands or steps executed.
- Sanitized output, screenshots, or linked artifacts.
- Pass/fail decision.
- Defects, follow-ups, and owner acceptance.

## Current state

No execution evidence files are present. Absence of a file means the gate is not evidenced.
