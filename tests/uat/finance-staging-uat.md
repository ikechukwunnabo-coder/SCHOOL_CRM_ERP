# Finance Staging UAT Script

**Status:** template; no UAT result is claimed.  
**Gate:** finance workflows must pass in staging before production acceptance.

## Actors

- School finance officer.
- School administrator.
- Auditor with read-only finance access.
- Owner/operator reviewer.

## Prerequisites

- Staging data set with at least one active institution, campus, academic session, student, fee invoice, payment, and reconciled transaction.
- Flutterwave test credentials and webhook endpoint configured by the owner.
- Test users provisioned with scoped roles.

## Cases

| ID | Scenario | Steps | Expected result | Evidence |
| --- | --- | --- | --- | --- |
| FIN-UAT-01 | Create invoice | Create invoice for a student with fee items and due date | Invoice saved, number generated, audit log written | screenshot + audit entry id |
| FIN-UAT-02 | Record payment | Record manual payment against invoice | Invoice balance updates; receipt visible | screenshot + invoice id |
| FIN-UAT-03 | Flutterwave webhook | Send signed test webhook for successful and failed payment | Signature accepted; status transitions correctly; duplicate webhook is idempotent | webhook payload id + finance record |
| FIN-UAT-04 | Reconciliation | Run reconciliation summary for the session | Summary totals match payment records; discrepancy list is accurate | summary screenshot |
| FIN-UAT-05 | Export | Export finance dashboard/report through UI | CSV/XLSX/PDF downloads with expected columns and no cross-institution data | exported file name + checksum |
| FIN-UAT-06 | Permissions | Attempt finance actions as auditor and unassigned user | Read-only auditor allowed; unauthorized user denied with audit record | screenshots |

## Completion record

Copy to `docs/phase7/evidence/FINANCE_UAT_<YYYY-MM-DD>.md` and record pass/fail, environment, version/commit, tester, defects, and owner acceptance.
