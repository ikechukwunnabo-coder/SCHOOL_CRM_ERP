# Cross-Module Staging UAT Script

**Status:** template; no UAT result is claimed.  
**Gate:** cross-module workflows must pass in staging before production acceptance.

## Actors

- School administrator.
- Teacher.
- Student or parent portal user.
- Accountant.
- Owner/operator reviewer.

## Prerequisites

- Staging institution with campus, academic session, teacher, student, enrollment, examination, invoice, and portal users.
- Test data approved for staging use.
- All role grants configured from `backend/apps/permissions/grants.py`.

## Cases

| ID | Scenario | Steps | Expected result | Evidence |
| --- | --- | --- | --- | --- |
| CM-UAT-01 | Enrollment to billing | Enroll student, create invoice, view student finance summary | Enrollment and billing records stay consistent | record ids |
| CM-UAT-02 | Teacher workflow | Teacher enters marks and publishes eligible results | Gradebook updates; unauthorized edits denied | screenshots |
| CM-UAT-03 | Portal visibility | Student/parent views portal dashboard and results | Only own records are visible | screenshots |
| CM-UAT-04 | Reconciliation drill-through | Open reconciliation summary and drill into affected records | Totals and linked records agree | screenshot + ids |
| CM-UAT-05 | Institution scoping | Repeat workflows with users from two institutions | No cross-institution data appears | screenshots |
| CM-UAT-06 | Audit coverage | Review audit log after cross-module workflow | Expected actions are logged with actor and scope | audit ids |

## Completion record

Copy to `docs/phase7/evidence/CROSS_MODULE_UAT_<YYYY-MM-DD>.md` and record pass/fail, environment, version/commit, tester, defects, and owner acceptance.
