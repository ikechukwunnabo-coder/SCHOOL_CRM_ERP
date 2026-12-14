# Manual WCAG 2.2 AA Checklist

**Status:** template; no manual audit result is claimed. Automated axe coverage is recorded separately in `frontend/e2e/accessibility.spec.ts`.

## Global checks

| ID | Check | Result | Evidence |
| --- | --- | --- | --- |
| WCAG-M-01 | Keyboard-only navigation reaches all interactive controls | pending | notes/video |
| WCAG-M-02 | Visible focus indicator is present and sufficiently contrasted | pending | screenshot |
| WCAG-M-03 | Skip link works on every layout where applicable | pending | screenshot |
| WCAG-M-04 | Screen-reader labels, roles, and states are announced correctly | pending | transcript |
| WCAG-M-05 | Form errors are announced and linked to fields | pending | transcript |
| WCAG-M-06 | Modal/drawer focus is trapped and restored | pending | notes |
| WCAG-M-07 | Color is not the only means of conveying information | pending | screenshot |
| WCAG-M-08 | Text spacing and 200% zoom do not break layout | pending | screenshot |
| WCAG-M-09 | Tables have headers and understandable captions where needed | pending | screenshot |
| WCAG-M-10 | Timeouts and status messages are announced appropriately | pending | notes |

## Route checks

| Route | Keyboard | Screen reader | Zoom/color | Result |
| --- | --- | --- | --- | --- |
| `/login` | pending | pending | pending | pending |
| `/public/site` | pending | pending | pending | pending |
| `/` | pending | pending | pending | pending |
| `/academics/calendar` | pending | pending | pending | pending |
| `/academics/timetable` | pending | pending | pending | pending |
| `/teaching/workload` | pending | pending | pending | pending |
| `/attendance/students` | pending | pending | pending | pending |
| `/attendance/teachers` | pending | pending | pending | pending |
| `/examinations/results` | pending | pending | pending | pending |
| `/examinations/report-cards` | pending | pending | pending | pending |
| `/transcripts` | pending | pending | pending | pending |
| `/operations/dashboards` | pending | pending | pending | pending |
| `/operations/reconciliation` | pending | pending | pending | pending |
| `/operations/audit-logs` | pending | pending | pending | pending |
| `/cms/pages` | pending | pending | pending | pending |
| `/portal/teacher` | pending | pending | pending | pending |

## Completion record

Copy to `docs/phase7/evidence/MANUAL_WCAG_AA_<YYYY-MM-DD>.md` and record tester, browser/assistive technology versions, findings, severity, remediation links, and owner acceptance.

The gate passes only when no critical or serious WCAG 2.2 AA issues remain unresolved.
