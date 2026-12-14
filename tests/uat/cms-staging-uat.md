# CMS Staging UAT Script

**Status:** template; no UAT result is claimed.  
**Gate:** CMS public and admin workflows must pass in staging before production acceptance.

## Actors

- CMS editor.
- School administrator.
- Anonymous public visitor.
- Owner/operator reviewer.

## Prerequisites

- Staging CMS pages, announcements, and published/unpublished records.
- Login and role grants available for CMS editor and administrator.
- Public site base URL and SEO settings configured.

## Cases

| ID | Scenario | Steps | Expected result | Evidence |
| --- | --- | --- | --- | --- |
| CMS-UAT-01 | Public page | Open published page as anonymous visitor | Page renders with correct title, body, metadata, and no private data | screenshot + URL |
| CMS-UAT-02 | Draft visibility | Open unpublished page as anonymous visitor | Draft is not visible | screenshot + response status |
| CMS-UAT-03 | Create and publish | Create page, save draft, then publish | Status changes to published and public page becomes visible | page id + screenshot |
| CMS-UAT-04 | Update and unpublish | Edit published page, then unpublish | Public page disappears or shows expected fallback | page id + screenshot |
| CMS-UAT-05 | Permissions | Attempt CMS edit as teacher and unassigned user | Unauthorized users are denied; audit log records denial if configured | screenshots |
| CMS-UAT-06 | Accessibility | Keyboard-navigate public and admin CMS flows | Focus order, labels, and visible focus meet WCAG 2.2 AA checklist | checklist result |

## Completion record

Copy to `docs/phase7/evidence/CMS_UAT_<YYYY-MM-DD>.md` and record pass/fail, environment, version/commit, tester, defects, and owner acceptance.
