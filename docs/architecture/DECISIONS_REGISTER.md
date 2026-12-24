# DECISIONS REGISTER
## School CRM & ERP Platform

**Phase:** Living implementation governance (Phase 0 baseline through M3/M4 acceptance recorded in D-032 and local runtime validation recorded in D-033)
**Document status:** Approved for implementation and acceptance — M1 accepted, Phase 2/M2 closed, M3/M4 accepted with formal UAT/sign-off recorded and Q-003 confirmed (D-032); local runtime validation recorded (D-033); Phase 5 finance foundation slice recorded locally (D-034, not M5 acceptance); Phase 7 dev-hardening/readiness packaging in progress (D-036, not production acceptance); Phase 7 throttling and sign-off instruction recorded locally (D-037, not production acceptance); degraded-health HTTP semantics recorded locally (D-038, not production acceptance); automated WCAG scan recorded locally (D-039, not production acceptance); Phase 8 library/MARC/digital-resource/webhook slice recorded locally (D-057, not production acceptance); Phase 8 accounting-policy lifecycle and journal governance recorded locally (D-058, not production acceptance); Phase 8 maintenance spare-part issue and parts-cost capture recorded locally (D-059, not production acceptance); Phase 8 maintenance completion finance posting recorded locally (D-060, not production acceptance); Phase 8 maintenance provider dispatch and SLA/reminder foundation recorded locally (D-061, not production acceptance); Phase 8 scheduled maintenance SLA reminder task recorded locally (D-062, not production acceptance); Phase 8 outbound maintenance provider adapter delivery recorded locally (D-063, not production acceptance); Phase 8 signed maintenance provider callback ingestion recorded locally (D-064, not production acceptance); Phase 8 library outbound notification provider delivery recorded locally (D-065, not production acceptance); Phase 8 transport vehicle fuel-log foundation recorded locally (D-066, not production acceptance); Phase 8 maintenance vehicle-link foundation recorded locally (D-067, not production acceptance); Phase 8 hostel incident-reporting foundation recorded locally (D-068, not production acceptance); Phase 8 hostel boarding-attendance foundation recorded locally (D-069, not production acceptance); Phase 8 hostel roommate-preference foundation recorded locally (D-070, not production acceptance); Phase 8 serialized asset supplier returns recorded locally (D-071, not production acceptance)
**Authoritative specification:** `MASTER_CRM_ERP_SCHOOL_PROMPT.md`  
**Revision date:** 4 December 2026
**Primary backend runtime:** Python 3.14.x (D-010 validated in Phase 1 scaffold/CI on 2026-11-20)  
**Architecture:** Modular monolith, API-first

> **Governance statement:** This register records decisions and approaches cleared for implementation. Approval of an architectural approach does **not** mean implementation, compatibility verification, or production acceptance is complete. No feature is considered implemented or tested merely because it appears in this document. D-010 was validated in Phase 1/CI with non-blocking follow-ups; Q-003 is accepted/confirmed under D-032, and the remaining external inputs (Q-001–Q-002, Q-004–Q-012) remain tracked before affected milestones and production go-live.

---

# 1. Confirmed Baseline Decisions

The following decisions establish the initial project direction and are approved for implementation.

| ID | Decision | Value / Baseline | Rationale / Implication | Owner | Approval |
|---|---|---|---|---|---|
| D-001 | Institution type | Nursery, Primary and Secondary | Covers the initial target institution; additional levels must remain configurable. | Product / School Management | Approved |
| D-002 | Country and locale | Nigeria, `en-NG`, `NGN`, `Africa/Lagos`, `DD/MM/YYYY` | Provides appropriate Nigerian defaults. Locale, currency, timezone and date formats must remain configurable. | Product | Approved |
| D-003 | Initial deployment model | One institution with multiple campuses | Each campus must have appropriate data ownership, access controls and reporting context. | Product / Architecture | Approved |
| D-004 | Future tenancy | Data-model ready for multiple institutions; no public SaaS in Release 1 | Avoids premature SaaS complexity while enforcing institution-level data isolation from the beginning. | Architecture | Approved |
| D-005 | Public website | Integrated public website managed through the ERP CMS | Provides centralized branding and content management while separating public content from confidential ERP information. | Product | Approved |
| D-006 | Architecture style | Modular monolith, API-first | Supports clear application boundaries without premature microservices. | Architecture | Approved |
| D-007 | Core technology stack | Python 3.14, Django 5.2 LTS, Django REST Framework, React, TypeScript and PostgreSQL | Establishes the required technology foundation. Exact compatible versions and lockfiles are governed by D-010. | Architecture | Approved |
| D-008 | Release 1 MVP scope | The 18 MVP scope items defined in `MASTER_CRM_ERP_SCHOOL_PROMPT.md` §3 | Prioritizes essential school operations before advanced extensions. | Product / Architecture | Approved |
| D-009 | Alumni and transcripts | Alumni linkage in Release 1; full alumni portal in Release 2. Cumulative transcripts must use approved historical academic records. | Preserves student lifecycle history and transcript integrity. | Product / Academic Management | Approved |

---

# 2. Technology and Architecture Decisions

## D-010 — Technology versions, compatibility and package management

**Decision:** Python 3.14.x is the approved provisional backend runtime target.

**Approval:** Approved. Exact patch versions are committed in `backend/requirements.txt`/`backend/requirements-dev.txt` and `frontend/package-lock.json`; historical verification evidence is recorded in `TECHNOLOGY_COMPATIBILITY_MATRIX.md` (CI runs `44761962350`, `44769870049`, `44775171408`, `45130273958`, `45135466158`, `45149166162`; PostgreSQL 18 runtime and 39 backend tests through the transcript slice). The M3/M4 closure has local evidence (68 backend tests, 17 Vitest tests, 2 mocked Playwright specs) and remote CI evidence: closure commit `d59f744` failed run `45217310279` because the service DB was not migrated before audit verification; CI fix `a7cfb58` added migration and rerun `45218305149` passed. Deviation: pip freeze/npm lock used instead of `uv.lock`/`pnpm-lock.yaml` because those tools are unavailable; follow-up tracked in the compatibility matrix.

### 2.1 Backend technology baseline

| Component | Recommended version | Purpose |
|---|---|---|
| Python | 3.14.x | Backend runtime |
| Django | 5.2.x LTS, latest security patch | Backend application framework |
| Django REST Framework | Latest stable compatible release | REST API development |
| PostgreSQL driver | Psycopg 3.x | PostgreSQL connectivity |
| PostgreSQL | 18.x; initially 18.7 | Primary relational database |
| Redis Server | 8.x, subject to Celery compatibility testing | Cache, broker and temporary data |
| Celery | 5.7.x or later compatible stable release | Background task processing |
| Kombu | Compatible version resolved by Celery | Message transport |
| Gunicorn | Latest stable Python 3.14-compatible release | Production WSGI server |
| Nginx | Stable supported release | Reverse proxy, TLS termination and static/media routing |
| Docker | Current stable supported release | Containerized development and deployment |
| Docker Compose | Current stable supported release | Multi-service orchestration |

**Compatibility evidence and requirements:**

- Django 5.2 supports Python 3.14 from version 5.2.8.
- Django REST Framework documents Python 3.14 and Django 5.2 compatibility.
- Psycopg 3 supports Python 3.14 and PostgreSQL versions through PostgreSQL 18.
- Celery 5.7 supports Python 3.11 and newer. The exact Celery, Kombu and Redis combination was smoke-tested in the local containerized runtime and is no longer an open validation item (D-033); this is outside the M3/M4 acceptance recorded in D-032.
- PostgreSQL 18 is a supported production release.

Official references:

- Django: https://docs.djangoproject.com/en/5.2/
- Django REST Framework: https://www.django-rest-framework.org/
- Psycopg: https://www.psycopg.org/
- Celery: https://docs.celeryq.dev/
- PostgreSQL: https://www.postgresql.org/support/versioning/

### 2.2 Recommended Django backend dependencies

The development team must evaluate and include only dependencies required by the approved architecture.

| Package | Purpose | Compatibility requirement |
|---|---|---|
| `djangorestframework` | REST API | Python 3.14 and Django 5.2 |
| `psycopg[binary]` | PostgreSQL adapter | Psycopg 3.x, Python 3.14 |
| `django-filter` | API filtering | Compatible Django release |
| `django-cors-headers` | CORS policy, if cross-origin deployment requires it | Compatible Django release |
| `drf-spectacular` | OpenAPI API documentation | Compatible DRF and Django |
| `django-storages` | Object storage integration | Compatible storage SDK |
| `boto3` | S3-compatible storage integration | Compatible Python release |
| `django-redis` | Django cache integration | Compatible Redis client |
| `redis` | Redis client | Python 3.14 and selected Redis server |
| `celery[redis]` | Background processing and Redis transport | Python 3.14-compatible Celery release |
| `django-environ` | Environment-based settings | Python 3.14 |
| `Pillow` | Image processing | Python 3.14 |
| `qrcode` | QR-code generation for ID cards and verification | Python 3.14 |
| `reportlab` | PDF generation | Python 3.14 |
| `python-dateutil` | Date and recurrence utilities where needed | Python 3.14 |
| `openpyxl` | Excel import/export | Python 3.14 |
| `python-magic` | File-type validation where supported | OS and Python compatibility |
| `argon2-cffi` | Optional password hashing backend | Python 3.14 |
| `whitenoise` | Optional static file serving | Compatible Django release |

Additional packages such as `django-guardian`, `django-import-export`, `django-mptt` or `channels` must only be introduced when a documented requirement justifies them.

Avoid unnecessary third-party dependencies and duplicate functionality already provided by Django.

### 2.3 Backend development and quality dependencies

| Package | Purpose |
|---|---|
| `pytest` | Automated tests |
| `pytest-django` | Django test integration |
| `factory-boy` | Test data factories |
| `hypothesis` | Property-based testing where valuable |
| `coverage` | Test coverage reporting |
| `ruff` | Python linting and formatting |
| `mypy` | Static type checking where adopted |
| `django-stubs` | Django typing support where compatible |
| `bandit` | Python security analysis |
| `pip-audit` | Dependency vulnerability auditing |

All development and testing dependencies must also be checked for Python 3.14 compatibility.

### 2.4 Frontend technology baseline

| Component | Recommended version | Purpose |
|---|---|---|
| Node.js | 26.x LTS | Frontend runtime and tooling |
| Package manager | pnpm | Reproducible frontend dependencies |
| React | 19.x | UI framework |
| TypeScript | 5.x or newer compatible stable release | Strict type safety |
| Vite | 7.x or newer compatible stable release | Frontend build tooling |
| Tailwind CSS | 4.x | Styling system |
| shadcn/ui | Current compatible release | Accessible UI component foundation |
| TanStack Query | 5.x | Server-state management |
| React Router | 7.x | Client-side routing |
| React Hook Form | 7.x | Form management |
| Zod | 4.x or compatible stable release | Schema validation |
| Recharts | 3.x | Dashboards and charts |
| Lucide React | Current stable release | Icons |
| Axios | Current stable release, if required | HTTP client |
| date-fns | 4.x | Date utilities |

### 2.5 Frontend development and testing dependencies

| Package | Purpose |
|---|---|
| ESLint | Code quality and linting |
| Prettier | Code formatting |
| Vitest | Unit and component tests |
| React Testing Library | Component behaviour tests |
| Playwright | Browser-based end-to-end tests |
| MSW | API mocking for frontend tests |
| TypeScript strict mode | Compile-time type safety |

### 2.6 Dependency management and version pinning

The project must use reproducible dependency management.

**Backend recommendation:**
- Use `uv` for Python environment and dependency management.
- Maintain `pyproject.toml`.
- Commit `uv.lock`.
- Use a project-specific virtual environment named `school_erp_venv` where local development requires one.
- Do not commit virtual environments or secrets.

**Frontend recommendation:**
- Use pnpm.
- Maintain `package.json`.
- Commit `pnpm-lock.yaml`.
- Use exact resolved versions through the lockfile.

**Container and deployment requirements:**
- Pin production container image versions.
- Use image digests where practical.
- Do not use floating `latest` tags for production deployments.
- Record all runtime and dependency versions in the technology matrix.
- Use automated vulnerability scanning.
- Document dependency update and rollback procedures.

**Required deliverable:** `docs/architecture/TECHNOLOGY_COMPATIBILITY_MATRIX.md`

It must record exact resolved versions, compatibility evidence, test results and approval status.

---

## D-011 — Authentication and session security

**Decision:** Adopt secure cookie-based authentication for the same-site React and Django web application.

**Recommended configuration:**
- Secure HttpOnly authentication/session cookies.
- `SameSite` cookie policy appropriate to the deployment.
- CSRF protection for state-changing requests.
- HTTPS-only production access.
- Secure session expiry and revocation.
- Password hashing using Django's supported password hashers.
- Optional MFA.
- Login throttling and account protection.
- Timed, single-use password-reset tokens.
- Session invalidation after password changes and account suspension.

Do not store long-lived access or refresh tokens in browser `localStorage`.

If future mobile applications or third-party API clients require token authentication, document a separate authentication flow rather than weakening the browser security model.

**Owner:** Security / Architecture  
**Approval:** Approved for implementation (secure cookie-based approach as specified).

## D-012 — Payment gateway

**Decision:** Use a provider-independent payment integration architecture.

Potential providers for evaluation:
- Paystack.
- Flutterwave.
- Remita.
- Other institution-approved providers.

**Required capabilities:**
- NGN payment support.
- Approved payment methods.
- Server-side transaction verification.
- Signed webhook validation.
- Idempotency.
- Reconciliation.
- Refund and reversal support.
- Transaction references.
- Payment status history.

A successful browser redirect must never independently mark an invoice as paid.

**Interim for implementation:** implement adapter interface with mock/sandbox support in dev/CI.

**Owner:** Product / Finance  
**Approval:** Approved approach for implementation. Provider/merchant credentials pending (Q-001); non-blocking for Phase 1 foundation, required before staging/production payment go-live and reconciliation UAT.

## D-013 — Email, SMS and WhatsApp providers

**Decision:** Implement provider-independent communication adapters.

**Email candidates:** Amazon SES, SendGrid, Mailgun or approved SMTP service.

**SMS:** Evaluate reputable Nigerian SMS providers based on delivery rates, sender ID approval, pricing and support.

**WhatsApp:** Defer full WhatsApp Business integration to Release 3 unless an approved business requirement changes the priority.

Required controls:
- Delivery status and failure tracking.
- Message templates.
- Consent and communication preferences.
- Retry handling.
- Rate limiting.
- Audit history.
- No unnecessary sensitive information in insecure messages.

**Interim for implementation:** configurable providers with safe dev mail/SMS mocks.

**Owner:** Product / Operations  
**Approval:** Approved approach for implementation. Provider selections and sender identities/domains pending (Q-002); non-blocking for Phase 1 foundation, required before production notification go-live.

## D-014 — File and object storage

**Decision:** Use local storage for development and private S3-compatible object storage for production.

Potential providers:
- AWS S3.
- MinIO.
- DigitalOcean Spaces.
- Another approved S3-compatible service.

Requirements:
- Separate public CMS media from private ERP documents.
- Private buckets for confidential records.
- Signed and time-limited download URLs.
- File-type and size validation.
- Malware scanning where supported.
- Encryption at rest and in transit.
- Access logging.
- Backup and retention policy.
- Controlled deletion and archival.

Student records, employee records, transcripts, financial documents and other confidential files must never be exposed through unrestricted public storage URLs.

**Owner:** DevOps / Security  
**Approval:** Approved for implementation (local dev + S3-compatible prod with separated private/public). Phase 2 closure implemented local private document storage with authenticated download; S3-compatible provider/bucket configuration remains aligned to infrastructure (Q-005/D-019).

## D-015 — Backup and disaster recovery

**Decision:** Establish automated database and file-storage backup procedures.

Initial targets:
- Daily database backups.
- PostgreSQL WAL archiving and point-in-time recovery where supported.
- Separate backup of uploaded media and documents.
- Encrypted backup storage.
- Retention policy.
- Quarterly restore tests.
- Documented disaster recovery procedures.

Initial recovery objectives:
- RPO: 24 hours or better.
- RTO: 8 hours or better.

These targets must be validated against actual infrastructure, operational requirements and budget.

**Owner:** DevOps  
**Approval:** Approved for implementation planning (targets as specified). Tooling/provider validation aligned to infrastructure (Q-005); baseline cleared for implementation planning.

## D-016 — Nigerian grading and academic calendar

**Decision:** Use configurable and effective-dated academic rules.

Requirements:
- Configurable sessions and terms.
- Different grading schemes where school policy requires them.
- Configurable continuous assessment and examination weightings.
- Configurable grade boundaries.
- Configurable promotion and progression rules.
- Preservation of the grading scheme used when historical results were earned.
- Controlled result corrections.
- School-approved report-card and transcript layouts.

WAEC and NECO-related structures must be configurable where required. Do not assume that external examination rules automatically define the school's internal grading policy.

**Implementation baseline:** fully configurable/effective-dated structures; Q-003 school confirmation is accepted under D-032. No hardcoded statutory rules.

**Owner:** Academic Management / Product  
**Approval:** Approved approach for implementation and accepted policy baseline. M3 includes an institution-scoped, effective-dated configurable workload policy (no hard-coded 40-hour cap) and a configurable effective-dated `GradingPolicy`. Q-003 official grading/CA/promotion/workload/report-card policy confirmation is accepted (D-032); the existing configurable effective-dated policies are the accepted institutional baseline. No specific numeric policy values are asserted by this register.

## D-017 — Payroll and statutory calculations

**Decision:** Full HR and payroll functionality belongs to Release 2.

Requirements:
- Effective-dated salary structures.
- Configurable allowances and deductions.
- Statutory components and rates maintained as effective-dated rules.
- Approval history for rule changes.
- Payroll calculation audit trail.
- Payslip generation.
- Reconciliation and reporting.
- Review by qualified Nigerian payroll and accounting professionals before production use.

Do not hardcode statutory rates or assume that historical rates remain valid.

**Owner:** HR / Finance / Legal  
**Approval:** Approved approach (Release 2). No hardcoded rates; expert review required before production payroll. Non-blocking for MVP/Phase 1 foundation.

## D-018 — Legacy data migration

**Decision:** Use controlled import and reconciliation processes.

Supported formats:
- CSV.
- Excel.

Requirements:
- Standard import templates.
- Source-to-target field mapping.
- Duplicate detection.
- Data validation.
- Dry-run mode.
- Row-level error reporting.
- Import approval.
- Audit trail.
- Reconciliation of imported records.
- Rollback or controlled correction procedures.

Potential datasets:
- Students.
- Guardians.
- Employees.
- Academic history.
- Results.
- Fee balances.
- Existing asset records.
- Alumni.

**Owner:** Product / Data / School Administration  
**Approval:** Approved approach for implementation. Phase 2 closure implemented the controlled student-import framework (template, preview, dry-run, error report, approval, atomic apply); source datasets/migration scope remain pending (Q-004) and are required before any production migration.

## D-019 — Infrastructure sizing and performance

**Decision:** Treat the master specification's NFR targets as initial targets, not proven guarantees.

Initial targets:
- 95% of ordinary application requests below 2 seconds.
- Initial load-test target of approximately 100 concurrent users.
- Typical reports below 10 seconds.
- Initial availability target of 99.5%.
- Bulk processing through background jobs.
- RPO and RTO as specified in D-015.

Requirements:
- Load testing.
- Database query analysis.
- Application profiling.
- Resource monitoring.
- Capacity planning.
- Performance regression testing.

Hosting options must be evaluated against management budget, availability, security and support capacity.

**Owner:** DevOps / Product  
**Approval:** Approved targets/approach for implementation. Hosting/infra selection and budget pending (Q-005); validate via load tests before SLO claims. Non-blocking for local/dev foundation scaffold.

## D-020 — Backend application boundaries and dependencies

**Decision:** Use clearly separated Django applications with documented ownership.

Application boundaries (implemented apps marked in Phase 1/M1, Phase 2/M2, or Phase 3/M3; remaining apps proposed):

| Application | Responsibility |
|---|---|
| `core` | Shared utilities, base models and common infrastructure (M1 foundation) |
| `institutions` | Institution, campus and institutional configuration (M1 foundation) |
| `accounts` | User accounts and authentication (M1 foundation) |
| `permissions` | Roles, permissions and access policies (M1 foundation; per-verb grants in Phase 2 closure; M3 grants added) |
| `students` | Student profiles and lifecycle records (M2) |
| `admissions` | Enquiries, applications and admissions (M2) |
| `guardians` | Guardian profiles and student relationships (M2) |
| `employees` | Staff and employee records (M3 slice) |
| `academics` | Academic sessions, terms, class levels/arms and subjects/offerings (M3 slice) |
| `teaching` | Effective-dated subject-teacher allocations, configurable workload policy, timetable recurrence and publish workflow (M3) |
| `attendance` | Student offering-based attendance and teacher attendance (M3) |
| `examinations` | Assessments, marks, results, grading policy and approval workflows (M4) |
| `transcripts` | Cumulative transcript generation and verification |
| `identity_cards` | Student and staff identity cards |
| `finance` | Fees, invoices, payments and receipts |
| `inventory` | Stock and stores |
| `procurement` | Requisitions, quotations and purchase orders |
| `asset_management` | Fixed assets, custody and maintenance |
| `communications` | Email, SMS and notifications |
| `portals` | Parent, student and teacher portal functionality |
| `cms` | Public website and content management |
| `alumni` | Graduation-linked alumni records and relationships (M4 closure) |
| `reporting` | Reports and analytics |
| `audit` | Audit events and sensitive-operation history |
| `integrations` | External provider adapters and interfaces |

Architecture rules:
1. Each business entity must have one authoritative owner.
2. Avoid duplicate models for the same business concept.
3. Avoid circular dependencies.
4. Use documented service interfaces for cross-module operations.
5. Do not allow frontend filtering to replace server-side access enforcement.
6. Financial and inventory operations must maintain transaction integrity.
7. `academics` owns academic structure; `teaching` owns subject-teacher allocation.
8. `examinations` owns result calculation and approval; `transcripts` owns official cumulative transcript issuance.
9. `identity_cards` owns card issuance, verification and revocation, not the underlying student or employee identity.
10. Finance and future general-ledger functionality must integrate through documented financial services.

**Owner:** Architecture  
**Approval:** Approved for implementation. Dependency map refined through M3: `academics` owns structure, `teaching` owns effective-dated assignments/timetable checks, `attendance` consumes offering/enrolment data; further refinement continues in Phase 4+ code review.

---

# 3. Additional Project Decisions

## D-021 — School branding and configuration

**Decision:** Centralize institution and campus branding/configuration.

Requirements:
- Institution logo and name.
- Campus details.
- School contact information.
- Brand colours.
- Public website settings.
- Document branding.
- Report-card templates.
- Transcript templates.
- Student and staff ID-card templates.
- Configurable academic and administrative settings.

Branding changes must not require source-code modification.

**Owner:** Product / School Management  
**Approval:** Approved for implementation (configurable, no source-code changes for branding).

## D-022 — Document generation and verification

**Decision:** Implement controlled document generation and verification.

Documents include:
- Student and staff ID cards.
- Student report cards.
- Cumulative transcripts.
- Admission letters.
- Certificates.
- Receipts.
- Other approved school documents.

Requirements:
- Unique document references.
- PDF generation.
- Document versioning.
- Issuance and reissuance history.
- QR verification where appropriate.
- Revocation and correction controls.
- Access permissions.
- Print-ready layouts.

QR codes must contain secure non-guessable verification references, not sensitive personal information.

**Owner:** Product / Academic / Security  
**Approval:** Approved for implementation (controlled generation/verification as specified).

## D-023 — Financial reconciliation

**Decision:** Establish financial reconciliation controls from Release 1.

Requirements:
- Invoice-to-payment matching.
- Receipt tracking.
- Outstanding balance calculation.
- Payment verification.
- Refund and reversal records.
- Duplicate transaction protection.
- Daily reconciliation reports.
- Audit history.
- Financial period reporting.

Release 2 must extend this foundation into a full double-entry accounting/general-ledger system.

**Owner:** Finance / Architecture  
**Approval:** Approved for implementation (reconciliation controls from Release 1 foundation).

## D-024 — Data retention, privacy and protection

**Decision:** Implement privacy-by-design and documented data retention.

Requirements:
- Role-based access to personal information.
- Appropriate data minimization.
- Encryption in transit and at rest.
- Secure document storage.
- Retention and archival policies.
- Controlled data export.
- Data correction procedures.
- Approved deletion and anonymization procedures where legally appropriate.
- Audit logging for sensitive access and changes.
- Data breach response procedures.

The institution must assess applicable Nigerian data protection obligations, including the Nigeria Data Protection Act and relevant regulatory guidance.

**Owner:** Management / Security / Legal  
**Approval:** Approved for implementation (privacy-by-design and retention controls as specified). Institutional legal assessment to be completed.

## D-025 — Production ownership and operational support

**Decision:** Establish explicit production responsibility before go-live.

Responsibilities must be assigned for:
- Infrastructure and hosting.
- Production administrator access.
- Database administration.
- Backup and restore.
- Monitoring and alerting.
- Security patching.
- Deployment approval.
- Incident response.
- User support.
- Disaster recovery.
- Vendor management.

No shared production administrator account should be used.

**Owner:** Management / IT / DevOps  
**Approval:** Approved requirement. Production ownership/contacts to be assigned and recorded before staging/production go-live (Q-007). Non-blocking for Phase 1 foundation.

## D-026 — RBAC role/permission baseline approval

**Decision:** Adopt the role definitions, scope-aware matrix and sensitive-action controls in `RBAC_PERMISSION_MATRIX.md` as the approved MVP authorization baseline. Deny-by-default remains mandatory; each domain phase refines per-verb grants, record-level predicates and approval thresholds as configurable data with negative authorization tests.

**Owner:** Product / Security / School Management  
**Approval:** Approved on 2026-11-20; permission granted to proceed to Phase 2 (Student & Admissions). Approval is for the documented baseline, not a claim that every matrix entry is already implemented/tested; incremental enforcement remains under Phase 2+ code review and tests.

## D-027 — Phase 2 M2 acceptance and Phase 3 authorization

**Decision:** Accept the Phase 2 Student & Admissions vertical slice as meeting milestone M2 once remote CI is green, and authorize Phase 3 Academic & Teaching implementation. Closure includes the Phase 2 residual items: private document storage groundwork, controlled-import validation groundwork, module-level per-verb RBAC enforcement and negative authorization tests.

**Evidence:** M2 slice commit `e379bef` / remote CI `44769870049` and closure commit `5bea736` / remote CI `44775171408` (frontend and backend green), local `ruff check apps config`, `manage.py check`, `makemigrations --check --dry-run`, and `pytest -q` (25 tests at closure) against PostgreSQL 18.

**Owner:** Product / School Management  
**Approval:** Approved on 2026-11-20; permission granted to close Phase 2 and proceed to Phase 3 (Academic & Teaching). Provider-dependent production integrations remained tracked hardening items and did not block M3; containerized runtime and Celery/Redis integration were validated locally later (D-033).

## D-028 — Phase 3 M3 implementation status (historical implementation-status decision; acceptance recorded in D-032)

**Decision:** Record the Phase 3 Academic & Teaching vertical slice and its technical hardening as implemented locally. At the time of this decision M3 was **not yet accepted** pending formal UAT/sign-off and Q-003 institutional confirmation; those gates are now recorded as complete in D-032, and the previously listed M3 gaps are no longer open implementation items.

**Scope implemented:** `employees`, `academics`, `teaching`, and `attendance` apps; academic sessions/terms, class levels/arms, subjects/offerings, class enrolments; effective-dated teacher assignments with reassignment history; draft/versioned timetable slots with recurrence and draft/approve/publish/revise workflow plus teacher/class/room conflict checks; institution-scoped configurable workload policy; teacher attendance; student offering-based attendance sessions/marking/corrections with privileged correction policy and application-level audit events; object-level queryset scoping; canonical RBAC role names with backward-compatible aliases; role/negative and cross-scope/IDOR API tests; M3 module/verb grants seeded via `0004_seed_phase3_permissions.py`.

**Evidence:** Local `ruff check apps config`, `manage.py check`, `makemigrations --check --dry-run`, `pytest -q` (68 tests for the closure suite), and audit-chain verification pass against PostgreSQL 18. Historical M3 commit `d5c293a` passed remote CI run `45130273958` with 29 tests; closure CI passed at `a7cfb58` (`45218305149`) after initial run `45217310279` failed due to a missing CI migration.

**Owner:** Product / Engineering
**Approval:** Historical implementation-status decision (not an acceptance decision at the time). M3 is now accepted under D-032 with formal UAT/sign-off recorded and Q-003 confirmed; this decision remains the implementation evidence baseline.

## D-029 — Phase 4 M4 examinations backend slice (historical implementation-status decision; acceptance recorded in D-032)

**Decision:** Record the Phase 4 Examinations backend slice and its technical hardening as implemented locally. At the time of this decision M4 was **not yet accepted** pending formal UAT/sign-off and Q-003 official grading-policy confirmation; those gates are now recorded as complete in D-032, and the previously listed M4 gaps are no longer open implementation items.

**Scope implemented:** `examinations` app; assessment schemes/components; effective-dated grading scales and configurable effective-dated `GradingPolicy` (placeholder/default seed at the time; Q-003 now accepted under D-032); offering-scoped teacher result entry with weighted scoring; submit/return/approve/publish workflow with self-approval denial; correction records with prior-value preservation and re-approval; published-only report-card snapshots; PDF report cards with private storage/hash/snapshot and authenticated download; DB-level immutable/tamper-evident audit chain with hash verification; institution/campus-scoped and object-level querysets; role/negative and cross-scope/IDOR API tests; module/verb grants seeded via `0005_seed_phase4_permissions.py`.

**Evidence:** Local `ruff check apps config`, `manage.py check`, `makemigrations --check --dry-run`, `pytest -q` (68 tests for the closure suite), and `verify_audit_chain` pass against PostgreSQL 18. Historical M4 commit `3f04813` passed remote CI run `45135466158` with 34 tests; closure CI passed at `a7cfb58` (`45218305149`) after initial run `45217310279` failed due to a missing CI migration.

**Owner:** Product / Engineering
**Approval:** Historical implementation-status decision (not an acceptance decision at the time). M4 is now accepted under D-032 with formal UAT/sign-off recorded and Q-003 official policy confirmation accepted; this decision remains the implementation evidence baseline.

## D-030 — Phase 4 M4 transcript backend slice (historical implementation-status decision; acceptance recorded in D-032)

**Decision:** Record the Phase 4 transcript backend slice, including graduation→alumni linkage and frontend coverage, as implemented locally. At the time of this decision M4 was **not yet accepted** pending formal UAT/sign-off and Q-003 official grading-policy confirmation; those gates are now recorded as complete in D-032.

**Scope implemented:** `transcripts` app; transcript request/review/approve/generate/issue/correct/revoke workflow; published-only result snapshots that preserve historical grading-scale content; completeness detection for missing/unpublished sessions and graduation records; private PDF generation with QR verification path; hash-only verification tokens with minimal public verification responses; version supersession that invalidates prior tokens while preserving prior PDFs/snapshots; institution/campus-scoped APIs; graduation→alumni linkage via `apps.alumni`; M3/M4 frontend pages with 17 Vitest tests and 2 mocked Playwright specs; module/verb grants seeded via `0006_seed_phase4_transcript_permissions.py` and `0008_seed_alumni_permissions.py`; application-level audit events; service/API role/negative and cross-scope/IDOR tests.

**Evidence:** Local `ruff check apps config`, `manage.py check`, `makemigrations --check --dry-run`, `pytest -q` (68 tests for the closure suite), `npm run lint`, `npm test` (17 passed), `npm run build`, and `npm run test:e2e` (2 passed) all pass. Historical transcript commit `a603498` passed remote CI run `45149166162` with 39 tests; closure CI passed at `a7cfb58` (`45218305149`) after initial run `45217310279` failed due to a missing CI migration.

**Owner:** Product / Engineering
**Approval:** Historical implementation-status decision (not an acceptance decision at the time). The transcript slice and closure work are validated locally; M4 is now accepted under D-032 with formal UAT/sign-off recorded and Q-003 confirmed.

## D-031 — M3/M4 acceptance-gap closure implemented locally (historical; superseded for acceptance by D-032)

**Decision:** Record the previously listed M3/M4 technical hardening gaps as closed locally. This was an implementation-status decision only at the time: M3 and M4 are now **accepted** with formal UAT and owner sign-off recorded by owner instruction and Q-003 official policy confirmation accepted under D-032. Configurable workload, grading and report-card policies are the accepted institutional baseline.

**Scope closed locally:**
- Object-level queryset scoping plus role/negative and cross-scope/IDOR API tests for M3/M4 grants.
- Canonical RBAC role names with backward-compatible aliases.
- Institution-scoped configurable workload policy; timetable recurrence and draft/approve/publish workflow; teacher attendance.
- DB-level immutable/tamper-evident audit chain with sequenced hashes and a hash-verification management command.
- PDF report cards with private storage, hash/snapshot metadata and authenticated download API.
- Configurable effective-dated `GradingPolicy`; configurable effective-dated policies are the accepted institutional baseline (Q-003 confirmed in D-032).
- Graduation→alumni linkage via new `apps.alumni`.
- Frontend M3/M4 pages, 17 Vitest unit tests, and 2 mocked Playwright E2E specs.

**Local evidence:** `ruff check apps config` pass; `python manage.py check` pass; `python manage.py makemigrations --check --dry-run` pass; `pytest -q` -> 68 passed against PostgreSQL 18; `python manage.py verify_audit_chain` -> valid; `npm run lint` pass; `npm test` -> 17 passed; `npm run build` pass; `npm run test:e2e` -> 2 passed. CI configuration now includes backend audit-chain verification and frontend lint/E2E.

**Remote CI:** Closure run `45217310279` failed because CI did not migrate the service database before audit verification; `a7cfb58` added the migrate step and rerun `45218305149` passed. Containerized backend/Celery runtime and Celery/Redis integration were separate outstanding items at the time and were subsequently validated locally (D-033).

**Owner:** Product / Engineering / School Management
**Approval:** Historical implementation-status decision (not an acceptance decision at the time). It remains the recorded evidence baseline for the acceptance in D-032; formal UAT/sign-off and Q-003 are complete.

## D-032 — M3/M4 UAT/sign-off and Q-003 acceptance

**Decision:** Accept Milestone M3 (Academic & Teaching) and Milestone M4 (Examinations, Results, Transcripts and Alumni) as formally accepted. Formal UAT/sign-off is recorded by owner instruction in this session, based on the validated closure evidence in D-031. Q-003 official grading/CA/promotion/workload/report-card policy confirmation is accepted at the governance level; the existing configurable effective-dated policies are the accepted institutional baseline. No specific grading-policy numeric values are introduced by this decision. This is an acceptance decision and supersedes the "not accepted" implementation-status framing in D-028–D-031 for acceptance purposes.

**Owner:** Product / Engineering / School Management (owner instruction recorded in this session)

**Evidence:** D-031 closure scope and local validation (`ruff check apps config`, `python manage.py check`, `python manage.py makemigrations --check --dry-run`, `pytest -q` -> 68 passed against PostgreSQL 18, `python manage.py verify_audit_chain` valid, `npm run lint`, `npm test` -> 17 passed, `npm run build`, `npm run test:e2e` -> 2 mocked specs passed); remote CI run `45218305149` at commit `a7cfb58` and docs CI run `45219480024`. The initial failed closure run `45217310279` (missing CI database migration, subsequently fixed by `a7cfb58`) is retained only as historical evidence.

**Approval:** Accepted. M3 and M4 are accepted; formal UAT/sign-off is complete and recorded by owner instruction; Q-003 is accepted/confirmed and the configurable effective-dated policies are the institutional baseline. This does not accept production controls, provider selections, or Phase 5+ modules; the containerized backend/Celery runtime and Celery/Redis integration were outside this acceptance and were validated locally afterwards (D-033).

## D-034 ? Phase 5 finance foundation slice (local, not M5 acceptance)

**Decision:** Record the initial Phase 5 finance foundation backend slice as implemented and locally validated. This is not Milestone M5 acceptance and does not include portals, notifications, dashboards, real provider go-live/settlement reconciliation, or accounting/GL integration.

**Scope implemented locally:**
- New `apps.finance` domain: `FeeCategory`, `FeeSchedule`, `Invoice`, `InvoiceLine`, `Payment`, `PaymentAllocation`, `FinancialAdjustment`, `PaymentWebhookEvent`.
- Service-layer workflows: create/issue invoice, record payment with idempotency key and allocations, request/approve/apply adjustment; invoice balance/status recalculation; audit events for create/issue/payment/adjustment lifecycle.
- Scoped DRF APIs under `/api/v1/finance/` with module RBAC grants seeded by `app_permissions.0009_seed_finance_permissions`; `FinanceError` mapped to conflict responses.
- Local payment-provider adapter/mock webhook slice: signed `POST /api/v1/finance/webhooks/payments/{provider}/` (HMAC-SHA256 via `X-Webhook-Signature`), idempotent provider+event processing, amount/currency mismatch rejection, and server-verified payment/invoice reconciliation hooks.
- Core identifier defaults extended for `invoice_number` and `receipt_number`; `YYYY` pattern support added while preserving existing admission/application/employee/transcript identifier patterns.

**Validation:** Local direct Docker run passed: `ruff check apps config && python manage.py check && python manage.py makemigrations --check --dry-run && pytest -q && python manage.py verify_runtime && python manage.py verify_audit_chain` (**77 passed**, runtime/audit OK). Finance tests cover invoice issue/payment allocation balance updates, payment idempotency, adjustment approval-before-apply, cross-institution IDOR denial, webhook idempotent verification, invalid signature rejection, and amount mismatch rejection.

**Owner:** Product / Engineering / Finance

**Approval:** Recorded locally on 2026-11-24 as implementation/validation evidence for a finance foundation slice only. M5 remains open until portal/provider-go-live/notification/dashboard/reconciliation/GL and acceptance criteria are completed and approved.

## D-033 — Container runtime and Celery/Redis validation

**Decision:** Close the previously open containerized backend/Celery runtime and Celery/Redis integration validation gap with local validation evidence; they are no longer open blockers. Production orchestration, prefork tuning, monitoring and provider integrations remain separate production/Phase 5 concerns. This is not a production-readiness claim.

**Scope validated locally:**
- Backend image built directly (`docker build -t school_crm_erp-backend:runtime -f backend/Dockerfile backend`) and via Compose (`docker compose up -d --build backend celery celery_beat`); both succeeded. Running/healthy: `school_erp_backend` healthy, `school_erp_celery` healthy, `school_erp_celery_beat` up, `school_erp_db` healthy, `school_erp_redis` healthy.
- Health endpoint returns `{"status":"ok","database":"ok","cache":"ok"}`. Redis cache is configured via `REDIS_URL` using `django_redis.cache.RedisCache`.
- Backend validation passed: `ruff check apps config`, `python manage.py check`, `python manage.py makemigrations --check --dry-run`, 70 backend tests (`pytest -q`), `python manage.py verify_runtime`, and `python manage.py verify_audit_chain` -> `Audit chain valid for global (0 entries)`. `verify_runtime` checks database, Redis cache, Celery broker, result backend, and `core.ping` registration/execution.
- A real Celery worker consumed and completed a dispatched `core.ping` task with result `{'status': 'ok'}`. Celery beat starts with `PersistentScheduler` and schedule file `/var/lib/celery/celerybeat-schedule` persisted in the `celerybeat_data` volume.
- Docker entrypoint applies migrations, collects static files, then execs the command; Celery commands skip migrations/static. Compose sets `DJANGO_ENV=docker` so container DB config uses `POSTGRES_HOST=db` instead of host `.env` `DATABASE_URL=...localhost...`. Compose worker uses `--pool=solo` because prefork hung in this Docker Desktop/WSL2 environment; solo pool is the validated local Compose setting, and production prefork tuning remains a production-sizing item.

**Evidence:** Local validation only; no CI run ID is claimed for this uncommitted work. Commands and results are also recorded in `TECHNOLOGY_COMPATIBILITY_MATRIX.md` and `README.md`.

**Owner:** Product / Engineering / DevOps

**Approval:** Recorded locally on 2026-11-24 as the validation baseline for the runtime gap. The gap is closed for local development/validation; production orchestration, prefork tuning, monitoring and provider integrations remain separate production/Phase 5 concerns. No production readiness is claimed.

---

# 4. Open Questions Requiring Institutional Input

| ID | Question | Impact | Suggested Owner | Interim Status / Response | Blocking Phase 1 Foundation? |
|---|---|---|---|---|---|
| Q-001 | Which payment gateway and merchant account will the school use? | Online payment go-live and reconciliation | Finance / Management | **Pending.** Interim: adapter interface + mock/sandbox in dev/CI (D-012). Required before staging/production payment go-live and reconciliation UAT. | No (tracked) |
| Q-002 | Which email and SMS providers and sender identities are approved? | Notification delivery | IT / Operations | **Pending.** Interim: configurable providers with dev mail/SMS mocks (D-013). Required before production notification go-live. | No (tracked) |
| Q-003 | What are the official grading scales, CA/exam weightings and promotion rules? | Results and transcripts | Academic Management | **Accepted/confirmed (D-032).** Configurable effective-dated policies are the accepted institutional baseline; no specific numeric policy values are asserted here. | No (closed; change control) |
| Q-004 | Are there existing student, staff, financial or academic records to migrate? | Migration planning | School Administration / IT | **Pending.** Interim: implement import tooling per spec (D-018); define mappings/reconciliation when sources known. Required before any production migration. | No (tracked) |
| Q-005 | What hosting environment and infrastructure budget are available? | Deployment and sizing | Management / IT | **Pending.** Interim: local/dev scaffold and spec NFR targets (D-014/D-015/D-019). Required before staging/prod and SLO validation. | No (tracked) |
| Q-006 | Are there institution-specific regulatory, examination-board or reporting requirements? | Compliance and reporting | Management | **Pending.** Interim: configurable reporting/retention/privacy controls per spec; incorporate specifics when provided. | No (tracked) |
| Q-007 | Who is the authorized owner of the production system? | Operational accountability | Management | **Pending.** Interim: ownership to be assigned/recorded per D-025 before staging/production go-live. | No (tracked) |
| Q-008 | Who approves changes to academic grading, fees and institutional configuration? | Governance and audit | Management | **Pending.** Interim: implement approval/audit workflows per RBAC/security plans; record named approvers when provided. | No (tracked) |
| Q-009 | What student/staff ID-card fields and designs are officially required? | Identity-card implementation | Administration | **Pending.** Interim: configurable templates/fields per spec (D-021/D-022); finalize with school-approved design. | No (tracked) |
| Q-010 | What are the institution's document retention and archival requirements? | Privacy and storage | Management / Legal | **Pending.** Interim: configurable retention/archival controls per D-024; confirm legal/operational requirements. | No (tracked) |
| Q-011 | What are the approved campus structures and reporting hierarchy? | Institution and campus configuration | Management | **Pending.** Interim: configurable institution/campus structures (D-003/D-021); seed per confirmed data. | No (tracked) |
| Q-012 | What existing systems must be integrated with the platform? | Integration design | IT / Management | **Pending.** Interim: adapter-based integration architecture per specs; scope/plan integrations when identified. | No (tracked) |

Open questions must be assigned an owner and resolution deadline. An unresolved question must not be silently converted into an assumed institutional policy. Q-003 is resolved and recorded in D-032; future policy changes follow documented change control.

---

# 5. Technology Compatibility and Verification Requirements

Before final dependency lockfiles are accepted, the technical team must complete the following:

1. Install Python 3.14.x and create a clean backend environment.
2. Install the selected Django 5.2 LTS patch release.
3. Install the selected Django REST Framework release.
4. Verify Psycopg 3 connectivity to PostgreSQL 18.
5. Verify Redis connectivity and cache operations.
6. Verify Celery task execution, retries, scheduling and Redis transport.
7. Verify file uploads and private object storage.
8. Verify PDF generation and QR-code generation.
9. Build the React application with the selected Node.js LTS version.
10. Verify all frontend packages resolve without incompatible peer dependencies.
11. Run backend and frontend tests.
12. Build all production containers.
13. Run database migration tests.
14. Run security and dependency vulnerability scans.
15. Commit the final lockfiles and compatibility report.

**Required files:**
- `backend/pyproject.toml`
- `backend/uv.lock`
- `frontend/package.json`
- `frontend/pnpm-lock.yaml`
- `docs/architecture/TECHNOLOGY_COMPATIBILITY_MATRIX.md`

A successful package installation alone does not establish production readiness. The complete application must pass its automated test suite.

---

# 6. Phase 0 Deliverables

The following documents are mandatory:

| ID | Deliverable | Expected output | Status |
|---|---|---|---|
| P0-001 | Decisions Register | `docs/architecture/DECISIONS_REGISTER.md` | Drafted / updated (this document) |
| P0-002 | System Architecture | `docs/architecture/SYSTEM_ARCHITECTURE.md` | Drafted |
| P0-003 | Entity Relationship Diagram | `docs/architecture/ENTITY_RELATIONSHIP_DIAGRAM.md` | Drafted |
| P0-004 | Data Dictionary | `docs/architecture/DATA_DICTIONARY.md` | Drafted |
| P0-005 | RBAC Permission Matrix | `docs/architecture/RBAC_PERMISSION_MATRIX.md` | Approved (2026-11-20; D-026 MVP baseline) |
| P0-006 | Workflow Specifications | `docs/architecture/WORKFLOW_SPECIFICATIONS.md` | Drafted |
| P0-007 | API Design | `docs/architecture/API_DESIGN.md` | Drafted |
| P0-008 | Technology Compatibility Matrix | `docs/architecture/TECHNOLOGY_COMPATIBILITY_MATRIX.md` | Verified (2026-11-20; D-010) |
| P0-009 | Integration Specifications | `docs/architecture/INTEGRATION_SPECIFICATIONS.md` | Drafted |
| P0-010 | Security and Privacy Plan | `docs/architecture/SECURITY_AND_PRIVACY_PLAN.md` | Drafted |
| P0-011 | Test Strategy | `docs/architecture/TEST_STRATEGY.md` | Drafted |
| P0-012 | Deployment and Operations Plan | `docs/architecture/DEPLOYMENT_AND_OPERATIONS_PLAN.md` | Drafted |
| P0-013 | Implementation Roadmap | `docs/architecture/IMPLEMENTATION_ROADMAP.md` | Drafted |

All documents must be consistent with `MASTER_CRM_ERP_SCHOOL_PROMPT.md`.

---

# 7. Decision Status and Governance

Every decision must use one of the following statuses:

| Status | Meaning |
|---|---|
| Proposed | Recommendation documented but not accepted |
| Pending Approval | Awaiting formal owner approval |
| Approved | Formally accepted by the authorized owner |
| Approved — Verification Pending | Approach accepted; technical or operational verification remains outstanding |
| Deferred | Intentionally postponed to a later release |
| Rejected | Reviewed and not accepted |
| Superseded | Replaced by a later approved decision |

Every approved decision must record:
- Decision ID.
- Decision statement.
- Approval owner.
- Approval date.
- Supporting evidence or rationale.
- Implementation implications.
- Related requirements.
- Revision history.

Changing an approved decision requires a documented change request and impact assessment.

---

# 8. Revised Status Summary

| Category | Current status |
|---|---|
| Register documented | Yes |
| Baseline decisions identified | Yes |
| D-001–D-034 | Approved/recorded for implementation, acceptance and validation (D-010 validated in M1; D-026 approves the RBAC baseline; D-027 closes Phase 2/M2; D-028–D-031 record M3/M4 implementation and closure locally; D-032 records owner-approved M3/M4 acceptance and Q-003 confirmation; D-033 records local container runtime and Celery/Redis validation; D-034 records a local Phase 5 finance foundation slice, not M5 acceptance; provider items remain pending) |
| Python 3.14 selected as target | Yes — validated in Phase 1 scaffold/CI |
| Exact dependency lockfiles | Committed and CI-verified (pip freeze + npm lock; `uv`/`pnpm` follow-up tracked) |
| Provider selections | Pending external input (Q-001/Q-002, infra Q-005) — adapters/mocks approved for foundation |
| School-specific academic policies | Q-003 accepted/confirmed (D-032) — configurable effective-dated policies are the accepted institutional baseline |
| Infrastructure selection | Pending (Q-005) — targets/approach approved |
| Architecture validation | Blueprint reviewed/documented; enforced and refined during implementation and code review |
| Formal owner approval evidence | Recorded in this register for baselines; M3/M4 formal UAT/sign-off recorded by owner instruction (D-032) |
| Implementation | Phase 1 foundation accepted; Phase 2/M2 accepted; M3/M4 accepted with UAT/sign-off and Q-003 confirmed (D-032); Phase 5 finance foundation slice implemented/validated locally (D-034, not M5 acceptance) |
| Testing | 74 backend tests pass locally (PostgreSQL 18) including finance slice; audit-chain and runtime verification pass (D-033/D-034, local Docker). Historical CI: closure `45218305149` at `a7cfb58` green; docs `45219480024` green. No CI run ID claimed for uncommitted D-033/D-034 work. |
| Container runtime and Celery/Redis | Validated locally (D-033): direct/Compose builds, healthy services, health DB/cache ok, `verify_runtime`, real `core.ping`, persisted beat schedule. Production orchestration/prefork tuning/monitoring remain separate |

---

# 9. Phase 0 Readiness Recommendation

**Recommended status: GO — M1/M2 accepted; M3/M4 accepted (D-032); runtime validated (D-033); Phase 5 finance foundation slice recorded locally (D-034, not M5 acceptance)**

The project may proceed now with:
- M3/M4 UAT and owner sign-off are accepted and recorded by owner instruction (D-032) using the validated closure evidence in D-031; no further M3/M4 sign-off gate remains.
- Q-003 official grading/CA/promotion/workload/report-card policy confirmation is accepted (D-032); configurable effective-dated policies are the institutional baseline, with future changes handled by policy change control.
- Keep CI green on subsequent changes; latest committed closure CI is `45218305149` at `a7cfb58` (D-033/D-034 local work is uncommitted; no CI run claimed).
- Complete remaining follow-ups (EOL/lockfile tooling) and production orchestration/prefork tuning/monitoring/provider integrations; local container runtime is validated (D-033).
- Continue Phase 5: portals, provider webhooks/reconciliation, notifications, dashboards, GL controls, and M5 acceptance criteria (D-034 is foundation only).
- Continued refinement of ERD/data dictionary, RBAC, and API details as code is developed.

Selection of payment, SMS, email or storage providers does not block provider-independent interface development, provided the integration design is documented and approved (as recorded).

### Conditions during/after foundation start

1. Maintain the validated technology compatibility matrix and lockfiles (D-010) as dependencies change.
2. Enforce the approved authentication and authorization architecture (D-011/D-026) in each module.
3. Enforce and review database ERD/data dictionary and migrations as developed.
4. Implement RBAC per the approved matrix with negative authorization tests.
5. Finalize/refine backend application ownership and dependencies per D-020.
6. Resolve the remaining external inputs (Q-001–Q-002, Q-004–Q-012; Q-003 accepted per D-032) before affected milestones and production go-live.
7. Complete privacy, security, data retention, and operational readiness requirements before production.
8. Confirm MVP acceptance criteria with passing tests and documented evidence.

**Final governance principle:**

A documented decision is not automatically an implemented system. An implemented feature is not a tested feature. A tested feature is not accepted for production until the appropriate owner has reviewed and approved it; for M3/M4 that approval is recorded in D-032.

**Authoritative project reference:** `MASTER_CRM_ERP_SCHOOL_PROMPT.md`.

## D-035 � M5 development-complete vs production acceptance

**Decision:** For Phase 5/M5 gap closure, requirements may be marked **Development-complete** when implementation, functional/integration tests, scoped RBAC/security checks, and local/staging-runnable configuration exist in-repo. **Production acceptance** remains separate and requires production-readiness evidence (approved credentials/secrets, live settlement/reconciliation, orchestration/monitoring/backups/runbooks, UAT) and formal stakeholder sign-off.

**Owner:** Product / Engineering / Finance / School Management
**Approval:** Recorded locally on 2026-11-24 by user instruction. This does not accept M5 for production.

## D-036 — Phase 7 dev-hardening and readiness packaging

**Decision:** Phase 7 may be advanced as a development hardening/readiness slice with a deployment configuration verification command (`verify_deployment_config`), CI security scanning (Bandit/pip-audit), provider URL hardening, local/CI evidence, status documentation, operational templates, release gates and known-limitations packaging. This record does **not** approve production release.

**Owner:** Product / Engineering / Operations
**Approval:** Recorded locally on 2026-11-27. Production acceptance remains gated by release security-scan evidence, NFR/WCAG evidence, restore drill, provider credentials/secret rotation, orchestration/monitoring and UAT; throttling implementation and stakeholder sign-off are subsequently recorded in D-037 (`docs/phase7/RELEASE_CHECKLIST.md`).
**Evidence boundary:** Backend ruff, Django checks, migration consistency, targeted config-verification/provider-security tests, local Bandit/pip-audit scans and frontend build passed; full `pytest -q`, runtime verification and remote CI must be run against the completed change before release evidence is claimed.

## D-037 — Phase 7 throttling and recorded sign-off instruction

**Decision:** Add explicit DRF throttling to abuse-prone Phase 7 surfaces without enabling a global throttle: IP-based throttles on auth CSRF/login, public CMS, transcript verification and payment webhooks, plus per-user export throttles on CSV export actions. Rates are env-configurable with conservative defaults for dev/CI and require production load calibration. Stakeholder sign-off for the current release step is recorded as approved by owner instruction.

**Owner:** Backend / Security / Stakeholders
**Approval:** "CONSIDER ANY SIGN-OFF AS APPROVED AND PROCEED TO NEXT" recorded locally on 2026-11-27. This closes the stakeholder sign-off gate in `docs/phase7/RELEASE_CHECKLIST.md` but does not close technical NO-GO gates or approve production release.
**Evidence boundary:** Targeted throttling/config/provider tests passed locally (`12 passed`); backend ruff and Django check passed. Full `pytest -q`, runtime verification, remote CI evidence, throttle-rate load calibration, staging/production config gate evidence, restore drill, provider rotation, infrastructure/monitoring and UAT remain pending.

## D-038 — Degraded-health HTTP semantics

**Decision:** `/api/v1/health/` returns HTTP 200 when database and cache checks are healthy and HTTP 503 when either dependency is degraded. The JSON body remains authoritative for identifying the failing dependency. This is an implementation/semantics decision only; production synthetic probes, dashboards, alert routing, and availability SLA evidence remain separate gates.

**Owner:** Backend / Operations
**Approval:** Recorded locally by owner instruction on 2026-11-27 under the standing "PROCEED" direction. This closes the degraded-health semantics gate in `docs/phase7/RELEASE_CHECKLIST.md` but does not approve production release.
**Evidence boundary:** Deterministic healthy, database-down, and cache-down tests pass locally (`3 passed`); backend ruff and Django check passed. Production monitoring implementation, alert drill, load/availability measurement, and remote CI evidence remain pending.

## D-039 — Automated WCAG scan foundation

**Decision:** Add `@axe-core/playwright` automated WCAG 2.2 AA scans to the mocked Playwright suite, covering login, public CMS, dashboard, all implemented workflow routes, operations dashboards/reconciliation/audit logs, CMS admin, and teacher portal. The gate fails on serious or critical violations; manual keyboard/screen-reader review remains a separate required gate before the full WCAG blocker can be closed.

**Owner:** Frontend / Accessibility
**Approval:** Recorded locally by owner instruction on 2026-11-27 under the standing "PROCEED" direction. This does not close the manual WCAG audit gate or approve production release.
**Evidence boundary:** Local `npm run test:e2e` passed with 17 tests, including the automated axe route scans with zero serious/critical violations; `npm run lint`, `npm test` (17 tests), and `npm run build` passed. Release CI evidence and manual accessibility review remain pending.

## D-040 — Phase 8 Inventory foundation

**Decision:** Begin Phase 8 with an `inventory` app that owns item catalogue, stores, stock balances, and stock movements. Stock balances are not directly writable; every balance change must flow through a transactional service that uses row locks, positive quantities, no negative stock by default, paired transfer movements, and explicit reason/approval for adjustments. Asset-controlled items are excluded from ordinary stock movements so inventory and future asset-management ownership remain distinct.

**Owner:** Backend / Product / Operations
**Approval:** Recorded locally by owner instruction on 2026-11-27 under the standing "PROCEED TO COMPLETE EVRYTHING ABOUT PHASE 7 AND THE PROCEED TO NEXT PHASE 8" direction. This is a development foundation decision only; it does not approve production acceptance, migration deployment, UAT, or full Phase 8 completion.
**Evidence boundary:** Local ruff, Django check, migration consistency (`No changes detected`, with the known local DB-absence warning), and targeted inventory/config/provider/throttling/health tests pass locally (`24 passed`). Full `pytest -q`, runtime verification, remote CI, migrations in deployed environments, UAT, and production acceptance remain pending. Procurement, valuation, batch/lot tracking, asset routing, library, transport, hostel, and maintenance remain pending; controlled reversals are recorded in D-041 and stock counts in D-042.

## D-041 — Controlled Inventory stock reversals

**Decision:** Posted stock movements are never deleted or overwritten. Authorized users reverse them through compensating ledger movements with a mandatory reason and approver. Reversing one leg of a transfer reverses both linked legs in a single transaction; already-reversed movements and reversals themselves cannot be reversed. Inventory uses the existing `reverse_or_refund` module verb.

**Owner:** Backend / Product / Operations
**Approval:** Recorded locally by owner instruction on 2026-11-27 under the standing "PROCEED" direction. This closes the reversal block for the Inventory foundation only; it does not approve production acceptance or complete stock-count/reconciliation work.
**Evidence boundary:** Local ruff, Django check, and the targeted suite pass (`29 passed`) including receipt reversal, paired transfer reversal, duplicate-reversal denial, reason/approval enforcement, and authorization denial. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-042 — Stock counts and reconciliation

**Decision:** Physical stock counts are recorded as draft `StockCount` records with scoped `StockCountLine` entries. Lines snapshot the expected ledger balance when added; completion refreshes the expected balance under row lock, posts only nonzero variances as approved `ADJUSTMENT` movements referencing the count, marks lines reconciled, and closes the count. Completed counts and their lines are immutable, and reconciliation uses the existing `approve` module verb.

**Owner:** Backend / Product / Operations
**Approval:** Recorded locally by owner instruction on 2026-11-27 under the standing "PROCEED" direction. This closes the stock-count/reconciliation block for the Inventory foundation only; it does not approve production acceptance or complete procurement/asset-routing work.
**Evidence boundary:** Local ruff, Django check, migration generation, and the targeted inventory suite pass (`20 passed`) including balance snapshots, positive and negative adjustments, duplicate-completion denial, completed-count immutability, and authorization denial. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-043 — Phase 8 procurement foundation

**Decision:** Procurement uses a separate `backend/apps/procurement/` app with supplier, requisition, quotation, purchase-order, and goods-received-note records. Purchase-order approval seals the order total. Goods receipt is the only implemented inventory Posting path from procurement: it creates immutable GRN records, enforces outstanding quantities under lock, posts consumable/stock-managed lines into inventory with `procurement-grn` references, and marks asset-controlled lines for future asset-management routing.

**Owner:** Backend / Product / Operations
**Approval:** Recorded locally by owner instruction on 2026-11-27 under the standing "PROCEED" direction. This is a development foundation decision only; it does not approve production acceptance, migration deployment, UAT, or full procurement workflow completion.
**Evidence boundary:** Local ruff, Django check, migration generation, and the targeted procurement suite pass (`6 passed`) including supplier authorization, order approval, inventory receipt posting, order completion, asset-routing flags, and over-receipt denial. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-044 — Asset-management handoff

**Decision:** Asset-controlled GRN lines are routed into `backend/apps/asset_management/` as serialized asset records rather than stock-balance movements. Each received unit receives an institution-scoped asset tag, links back to its GRN line, and starts in `IN_STORE`. Assignment history is immutable; assignment, return-to-store, and disposal are explicit module verbs. Asset creation from a GRN line is idempotent so repeated routing cannot duplicate records.

**Owner:** Backend / Product / Operations
**Approval:** Recorded locally by owner instruction on 2026-11-30 under the explicit approval waiver for the next Phase 8 step. This is a development foundation decision only; it does not approve production acceptance, migration deployment, UAT, depreciation, maintenance scheduling, barcode printing, or full Phase 8 completion.
**Evidence boundary:** Local ruff, Django check, migration generation, and the targeted asset-management/procurement suite pass (`11 passed`) including generated tags, GRN handoff, assignment/return lifecycle, disposal reason enforcement, and authorization denial. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-045 — Library foundation

**Decision:** Library operations use a separate `backend/apps/library/` app with catalogue records, physical copies, members, loans, reservations, and fines. Book issue and return are transactional service operations that enforce copy availability, active membership, borrowing limits, institution/campus scope, and copy status consistency. Overdue returns assess fines, while renewal, reservation cancellation, fine payment, and waiver are explicit module verbs.

**Owner:** Backend / Product / Operations
**Approval:** Recorded locally by owner instruction on 2026-11-30 under the explicit approval waiver for the next Phase 8 step. This is a development foundation decision only; it does not approve production acceptance, migration deployment, UAT, catalogue import, OPAC, barcode labels, notifications, or full Phase 8 completion.
**Evidence boundary:** Local ruff, Django check, migration generation, and the targeted library suite pass (`7 passed`) including catalogue creation, issue flow, on-time return, overdue fine assessment, fine payment, renewal, reservation cancellation, borrowing limits, and authorization denial. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-046 — Procurement requisition and quotation transitions

**Decision:** Procurement intake uses explicit requisition submit/approve/reject and quotation receive/accept/reject transitions. Requisitions require at least one line, may only be approved after submission, prevent self-approval, and require a reason for rejection. Quotations may only be accepted after being received, require an approved linked requisition when present, reject inactive suppliers, and allow only one accepted quotation per requisition. Decision users and timestamps are recorded on the records, and accept/reject are explicit module verbs seeded by `0016_seed_procurement_transition_permissions.py`.

**Owner:** Backend / Operations / Finance
**Approval:** Recorded locally by owner instruction on 2026-11-30 under the explicit approval waiver for the next Phase 8 step. This is a development foundation decision only; it does not approve production acceptance, migration deployment, UAT, purchase-order generation from quotations, invoicing, supplier returns, or full Phase 8 completion.
**Evidence boundary:** Local ruff, Django check, migration generation, and the targeted procurement suite pass (`10 passed`) including requisition submission/approval, self-approval denial, mandatory rejection reasons, quotation receive/accept ordering, approved-requisition enforcement, and single-accepted-quotation enforcement. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-047 — Purchase-order generation and supplier returns

**Decision:** An accepted quotation can create a draft purchase order with copied quotation lines and refreshed totals; creation is idempotent per quotation so repeated requests do not duplicate orders. Supplier returns are separate immutable records linked to a goods received note, enforce outstanding returned quantities per GRN line, and post outbound stock movements for stock-managed items so receiving and reverse logistics remain traceable. Asset-controlled and non-stock GRN lines cannot use stock-movement supplier returns, and `return_to_supplier` is an explicit procurement verb seeded by `0017_seed_procurement_return_permissions.py`.

**Owner:** Backend / Operations / Finance
**Approval:** Recorded locally by owner instruction on 2026-11-30 under the explicit approval waiver for the next Phase 8 step. This is a development foundation decision only; it does not approve production acceptance, migration deployment, UAT, invoicing, payment matching, asset supplier returns, or full Phase 8 completion.
**Evidence boundary:** Local ruff, Django check, migration generation, and the targeted procurement suite pass (`14 passed`) including idempotent order creation from accepted quotations, denial for unaccepted quotations, supplier-return stock reversal, over-return denial, asset-line denial, and return authorization denial. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-048 — Asset depreciation, maintenance scheduling, and barcode labels

**Decision:** Asset records carry straight-line depreciation settings, accumulated depreciation, and last-posted period; depreciation entries are immutable period records created through an explicit `depreciate` verb, enforce duplicate-period and residual-value limits, and expose current book value through the asset API. Maintenance schedules are scoped operational records with completion tracking and optional follow-up generation through an explicit `maintain` verb. Barcode labels are printable SVG labels generated from the asset tag through the existing `print` verb; this is a deterministic printable label implementation and does not claim a specific barcode symbology. New asset lifecycle verbs are seeded by `0018_seed_asset_lifecycle_permissions.py`.

**Owner:** Backend / Operations / Finance
**Approval:** Recorded locally by owner instruction on 2026-11-30 under the explicit approval waiver for the next Phase 8 step. This is a development foundation decision only; it does not approve production acceptance, migration deployment, UAT, general-ledger posting, accounting-policy configuration, disposal approvals, or full Phase 8 completion.
**Evidence boundary:** Local ruff, Django check, migration generation, and the targeted inventory/procurement/asset-management/library/config/provider/throttling/health suite pass (`65 passed`) including depreciation posting, duplicate-period denial, residual cap, maintenance completion/follow-up, barcode label generation, and authorization denial. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-049 — Library import, OPAC search, copy labels, and notifications

**Decision:** Catalogue import accepts JSON rows through an explicit `import` verb and records books, copies, counts, and per-row failures on an import batch; it does not claim file/MARC ingestion. OPAC search is an authenticated `view` action that returns active catalogue matches with campus-scoped available-copy counts; a public OPAC is not claimed. Copy barcode labels are printable SVG labels generated from the copy barcode through the existing `print` verb and are not a claimed barcode symbology. Issue, return, and reservation services create in-app notifications through the existing notifications app rather than introducing a separate messaging system. New library import/print verbs are seeded by `0019_seed_library_ops_permissions.py`.

**Owner:** Backend / Product / Library Operations
**Approval:** Recorded locally by owner instruction on 2026-11-30 under the explicit approval waiver for Phase 8 continuation. This is a development foundation decision only; it does not approve production acceptance, migration deployment, UAT, public OPAC, file/MARC import, digital resources, provider-delivered notifications, or full Phase 8 completion.
**Evidence boundary:** Local ruff, Django check, migration generation, and the targeted inventory/procurement/asset-management/library/config/provider/throttling/health suite pass (`69 passed`) including catalogue import with row errors, OPAC available-copy counts, copy barcode labels, in-app issue notification, and authorization denial. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-050 — Asset GL posting and disposal approval workflow

**Decision:** Asset depreciation and approved disposals can post balanced journal entries through the accounting module's idempotent `post_journal_entry` service. GL posting is disabled by default via `ASSET_GL_POSTING_ENABLED`; depreciation expense, accumulated depreciation, asset cost, and disposal loss accounts are configurable through settings/env. Depreciation journal entries use the depreciation entry ID as the idempotency key and are linked back to `AssetDepreciation`. Disposals use a separate `AssetDisposalRequest` workflow with pending/approved/rejected/disposed states, mandatory reasons for request and rejection, recorded requester/approver, and an asset-scoped pending-request uniqueness constraint. Approval performs the disposal and posts the disposal journal with the disposal request ID as the idempotency key. The legacy direct `dispose` action remains permission-gated and unchanged so existing operational usage is not broken; it does not post a GL entry. Disposal approval permission is seeded by `0020_seed_asset_disposal_approval_permission.py`.

**Owner:** Backend / Accounting / Operations
**Approval:** Recorded locally by owner instruction on 2026-11-30 under the explicit approval waiver for Phase 8 continuation. This is a development foundation decision only; it does not approve production GL go-live, migration deployment, UAT, ledger account governance, accounting-policy defaults, disposal proceeds/gain handling, or full Phase 8 completion.
**Evidence boundary:** Local ruff, Django check, migration generation, and the targeted inventory/procurement/asset-management/library/config/provider/throttling/health suite pass (`73 passed`) including balanced/idempotent depreciation posting, approved-disposal posting, rejection without disposal, and approval authorization denial. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-051 — Asset accounting policies and ledger-account governance

**Decision:** Asset accounting policy is an effective-dated, institution/campus-scoped `AssetAccountingPolicy` record that supplies default depreciation method, useful life, residual value, and ledger accounts. Resolution prefers the most recent campus-specific active policy, then institution-wide policy, then settings/env defaults; no policy is silently created during ordinary asset creation. An explicit `bootstrap` action creates a settings-backed policy for an institution/campus, and a `resolve` action exposes the effective policy. New asset creation applies resolved defaults only when the caller supplies no explicit depreciation method, useful life, or residual value. Depreciation and disposal GL postings prefer policy-linked active accounts in the same institution and fall back to settings codes. The `configure` verb is seeded by `0021_seed_asset_policy_permission.py`. Ledger accounts referenced by an active policy cannot be deactivated, recoded, retyped, or deleted through the accounting API; the policy FKs use `PROTECT` so direct deletion is also blocked. This does not add disposal proceeds/gain handling or claim production chart-of-accounts governance.

**Owner:** Backend / Accounting / Operations
**Approval:** Recorded locally by owner instruction on 2026-11-30 under the explicit approval waiver for Phase 8 continuation. This is a development foundation decision only; it does not approve production GL go-live, migration deployment, UAT, chart-of-accounts ownership, disposal proceeds/gain handling, or full Phase 8 completion.
**Evidence boundary:** Local ruff, Django check, migration generation, and the targeted inventory/procurement/asset-management/library/accounting/permissions/config/provider/throttling/health suite pass (`87 passed, 1 deselected`) including policy defaults, policy-driven GL posting, campus precedence, policy bootstrap/resolution, ledger-account governance, and authorization denial. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-052 — Library CSV catalogue import

**Decision:** Catalogue imports can be submitted as UTF-8 CSV files through `POST /api/v1/library/catalogue-imports/upload/` using the existing `library.import` verb; no new grant or migration is required. The parser accepts headers matching the JSON import row keys, supports semicolon/pipe-delimited `copy_barcodes`, enforces the configured upload size limit and row cap, rejects binary/non-UTF-8 content and missing `title` headers before creating a batch, and delegates row-level validation and idempotent book/copy creation to `import_catalogue()`. Uploaded files are not persisted in this slice, avoiding storage/scanning claims. This does not claim MARC21/MARCXML parsing, public OPAC access, digital resources, provider-delivered notifications, or production catalogue operations.

**Owner:** Backend / Product / Library Operations
**Approval:** Recorded locally by owner instruction on 2026-11-30 under the explicit approval waiver for Phase 8 continuation. This is a development foundation decision only; it does not approve production acceptance, migration deployment, UAT, MARC ingestion, public OPAC, digital resources, provider-delivered notifications, or full Phase 8 completion.
**Evidence boundary:** Local ruff, Django check, migration generation, and the targeted inventory/procurement/asset-management/library/accounting/permissions/config/provider/throttling/health suite pass (`90 passed, 1 deselected`) including CSV book/copy creation, row errors, invalid header rejection, and authorization denial. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-053 — Transport foundation

**Decision:** Transport records are implemented as a scoped backend foundation with vehicles, transport staff, routes, route stops, and student route assignments under `/api/v1/transport/`. Assignment service rules enforce institution/campus compatibility, active/enrolled student status, active route status, stop membership on the selected route, one active assignment per student, and unassignment before reassignment. Vehicle status changes and unassignment use explicit actions with existing update/assign permissions. A literal `Transport Officer` grant is seeded without introducing a new role model. This does not claim GPS/device integration, transport fees/billing, fuel logs, vehicle-maintenance integration, parent-facing live tracking, deployed migrations, UAT, or production transport operations.

**Owner:** Backend / Product / Transport Operations
**Approval:** Recorded locally by owner instruction on 2026-11-30 under the explicit approval waiver for Phase 8 continuation. This is a development foundation decision only; it does not approve production acceptance, migration deployment, UAT, GPS/device integration, transport billing, parent tracking, or full Phase 8 completion.
**Evidence boundary:** Local ruff, Django check, migration generation, and the targeted inventory/procurement/asset-management/library/transport/accounting/permissions/config/provider/throttling/health suite pass (`94 passed, 1 deselected`) including scoped CRUD, vehicle status changes, assignment lifecycle, duplicate-active denial, reassignment after cancellation, wrong-route stops, cross-institution students, and authorization denial. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-054 — Hostel foundation

**Decision:** Hostel records are implemented as a scoped backend foundation with hostels, rooms, beds, wardens, and student occupancies under `/api/v1/hostel/`. Allocation service rules enforce institution/campus compatibility, active/enrolled student status, active hostel/room status, available bed status, gender policy, room capacity, one active occupancy per student, and one active occupancy per bed. Check-out restores bed availability and records check-out time; bed maintenance status changes use an explicit action with existing update permissions. No new role or permission verb is introduced. This does not claim boarding attendance, roommate preference engines, hostel fees, incident workflows, SMS/email notifications, access-control integrations, deployed migrations, UAT, or production hostel operations.

**Owner:** Backend / Product / Hostel Operations
**Approval:** Recorded locally by owner instruction on 2026-11-30 under the explicit approval waiver for Phase 8 continuation. This is a development foundation decision only; it does not approve production acceptance, migration deployment, UAT, hostel billing, notifications, access-control integration, or full Phase 8 completion.
**Evidence boundary:** Local ruff, Django check, migration generation, and the targeted inventory/procurement/asset-management/library/transport/hostel/accounting/permissions/config/provider/throttling/health suite pass (`98 passed, 1 deselected`) including scoped CRUD, bed status changes, allocation lifecycle, duplicate-active denial, check-out, reallocation, gender/capacity denial, cross-institution students, and authorization denial. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-055 — Maintenance request/work-order foundation

**Decision:** Maintenance is implemented as a scoped request/work-order foundation with append-only status history under `/api/v1/maintenance/`. Request-to-work-order conversion is idempotent through a one-to-one request link, and assign/start/complete/cancel actions enforce ordered transitions, institution/campus scope, timestamps, plain-data costs, and linked request status synchronization. The foundation may reference existing assets but does not create a second preventive-maintenance schedule; `AssetMaintenanceSchedule` remains the scheduling source. This does not claim spare-part stock issue, GL/finance posting, provider dispatch, SLA engines, reminders, deployed migrations, UAT, or production maintenance operations.

**Owner:** Backend / Product / Maintenance Operations
**Approval:** Recorded locally by owner instruction on 2026-11-30 under the explicit approval waiver for Phase 8 continuation. This is a development foundation decision only; it does not approve production acceptance, migration deployment, UAT, spare-part/finance integration, provider dispatch, SLA/reminder workflows, or full Phase 8 completion.
**Evidence boundary:** Local ruff, Django check, migration generation, and the targeted inventory/procurement/asset-management/library/transport/hostel/maintenance/accounting/permissions/config/provider/throttling/health suite pass (`102 passed, 1 deselected`) including request creation, source/asset linkage, idempotent conversion, append-only history, transition ordering, cost recording, cancellation, cross-scope denial, and authorization denial. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-056 — Disposal proceeds/gain/loss handling

**Decision:** Disposal proceeds are recorded once on an approved/disposed `AssetDisposalRequest` through `POST /api/v1/assets/assets/{id}/record-proceeds/` using the existing `approve` asset verb. The original disposal journal remains unchanged and still posts the cost/accumulated-depreciation/loss entry; proceeds post a separate idempotent journal that debits the configured proceeds account, credits the posted loss up to its amount, and credits a configured gain account only for proceeds above book value. Policy-backed and settings-backed accounts cover proceeds and gains, and all active-policy-linked accounts remain protected from deactivation, recoding, retyping, or deletion through the accounting API. This does not claim production GL go-live, chart-of-accounts ownership, deployment, UAT, or operational acceptance.

**Owner:** Backend / Product / Accounting

**Approval:** Recorded locally by owner instruction on 2026-11-30 under the explicit approval waiver for Phase 8 continuation. This is a development foundation decision only; it does not approve production GL go-live, migration deployment, UAT, chart-of-accounts ownership, or full Phase 8 completion.

**Evidence boundary:** Local ruff, Django check, migration generation, and the targeted inventory/procurement/asset-management/library/transport/hostel/maintenance/accounting/permissions/config/provider/throttling/health suite pass (`105 passed, 1 deselected`) including loss offsets, gains above book value, idempotent repeated recording, conflicting amount denial, and authorization denial. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-057 � Library MARC import, public OPAC, digital resources, and notification webhooks

**Decision:** Library catalogue imports support MARCXML uploads through POST /api/v1/library/catalogue-imports/marc/ using the existing library.import verb. The parser extracts basic title/author/ISBN/publisher/year/subject/language/copy barcode fields from MARC21 slim XML and delegates row-level creation to the existing idempotent catalogue import service; ISO 2709 binary MARC is not claimed. Public OPAC is exposed through unauthenticated GET /api/v1/library/public/opac/?institution=<id> with optional campus filter and an allowlisted response (book/campus/available-count fields only). Digital resources are scoped records at /api/v1/library/digital-resources/ supporting either private uploaded files or validated public HTTPS external links; authenticated downloads are served by the existing private file service, and public metadata is exposed at GET /api/v1/library/public/digital-resources/?institution=<id> for ccess_level=public resources only. Provider-delivered notification status is ingested through signed POST /api/v1/library/notification-webhook/receive/ using X-Library-Signature HMAC-SHA256, provider+event idempotency, and notification status updates. No new permission verb is added.

**Owner:** Backend / Product / Library Operations
**Approval:** Recorded locally by owner instruction on 2026-11-30 under the explicit approval waiver for Phase 8 continuation. This is a development foundation decision only; it does not approve production acceptance, migration deployment, UAT, ISO 2709 MARC, malware-scanned digital-file workflows, public digital-file downloads, outbound provider adapters, or full Phase 8 completion.
**Evidence boundary:** Local ruff, Django check, migration generation, targeted library suite pass (18 passed) including MARCXML import, public OPAC allowlisting/institution requirement, digital-resource scope/URL validation, and signed webhook idempotency, and targeted cross-module suite pass (`109 passed, 1 deselected`) recorded after D-057. Remote CI, runtime verification, deployed migrations, UAT, and production acceptance remain pending.

## D-058 — Accounting-policy lifecycle and journal governance

**Decision:** `AssetAccountingPolicy` records now carry `draft`/`approved`/`retired` status, approver, and approval timestamp. API-created policies start as inactive drafts; only approved active policies participate in effective-dated resolution. Approval is exposed at `POST /api/v1/assets/asset-accounting-policies/{id}/approve/` using the existing `approve` asset verb and denies self-approval for non-superusers. Retirement is exposed at `POST /api/v1/assets/asset-accounting-policies/{id}/retire/` using the existing `configure` asset verb. Approval validates institution/campus scope and all six active ledger-account references and denies overlapping approved effective windows in the same scope. Approved and retired policies are immutable through the API. Existing active policies are backfilled to approved status by migration. Journal idempotency keys are bound to payload fingerprints so key reuse with a different payload is denied, posted journal entries are immutable through the API, and accounts referenced by any asset accounting policy or posted journal line are protected from accounting API changes. This is a local application-level governance slice; it does not claim PostgreSQL exclusion constraints, chart-of-accounts ownership, deployed migrations, UAT, production acceptance, or full finance GL go-live.

**Owner:** Backend / Product / Accounting

**Approval:** Recorded locally by owner instruction on 2026-12-01 under the explicit approval waiver for Phase 8 continuation. No new permission verb or role is introduced; no production acceptance is implied.

**Evidence boundary:** Local ruff, Django check, migration check (`No changes detected`), full bandit scan (`No issues identified`), CI config gate, and targeted cross-module suite pass (`117 passed, 1 deselected`) including draft-to-approval resolution, self-approval denial, approved-policy immutability, overlapping-window denial, retirement, account scope validation, idempotency-key conflict, posted-entry immutability, and posted-line account governance. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-059 — Maintenance work-order spare-part issue and parts-cost capture

**Decision:** Assigned and in-progress maintenance work orders can consume stock-managed or consumable inventory parts through `POST /api/v1/maintenance/work-orders/{id}/issue-part/` using the existing `maintain` maintenance verb. Each issue atomically records an inventory `issue` stock movement, decrements the source store balance, and creates an immutable `WorkOrderPartIssue` record linked one-to-one to that movement. Work-order responses expose computed `parts_cost` as the sum of issued quantity × unit cost. Item/store/work-order institution and campus scope is enforced, insufficient stock and non-stock item types are rejected, and parts cannot be issued to draft, completed, or cancelled work orders. Issue history is read-only at `/api/v1/maintenance/work-order-parts/`. No new permission verb or role is introduced. This slice does not claim finance/GL posting, external parts procurement, provider dispatch, SLA/reminder automation, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Maintenance Operations / Inventory

**Approval:** Recorded locally by owner instruction on 2026-12-02 under the explicit approval waiver for Phase 8 continuation. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local ruff, Django check, migration generation (`maintenance/0002_workorderpartissue.py`), full bandit scan (`No issues identified`), CI config gate, and targeted cross-module suite pass (`120 passed, 1 deselected`) including stock decrement, movement linkage, computed parts cost, read-only issue history, insufficient-stock denial, closed-work-order denial, cross-scope denial, and permission denial. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-060 - Maintenance work-order completion finance posting

**Decision:** Completing an assigned or in-progress maintenance work order can post a balanced journal through the accounting module's idempotent `post_journal_entry` service when `MAINTENANCE_GL_POSTING_ENABLED` is enabled. The posting debits the configured `MAINTENANCE_GL_EXPENSE_ACCOUNT` and credits the configured `MAINTENANCE_GL_PAYABLE_ACCOUNT` for the work-order amount, using the work-order ID as the idempotency key and linking the posted journal through `WorkOrder.journal_entry`. The amount is `actual_cost`; when actual cost is omitted, the computed parts cost is recorded as actual cost. Zero amounts, disabled posting, or missing configured active accounts skip posting without blocking completion. No new permission verb or role is introduced; completion continues to use the existing `maintain` verb. This slice does not claim provider dispatch, SLA/reminder automation, external parts procurement, chart-of-accounts ownership, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Maintenance Operations / Accounting

**Approval:** Recorded locally by owner instruction on 2026-12-02 under the explicit approval waiver for Phase 8 continuation. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local ruff, Django check, migration generation (`maintenance/0003_workorder_journal_entry.py`), full bandit scan, CI config gate, and targeted cross-module suite pass (`123 passed, 1 deselected`) including disabled-by-default posting, balanced linked journals, idempotent repeated posting, parts-cost fallback when actual cost is omitted, and missing-account skip behavior. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-061 - Maintenance provider dispatch and SLA/reminder foundation

**Decision:** Assigned and in-progress maintenance work orders can record external-provider dispatch through `POST /api/v1/maintenance/work-orders/{id}/dispatch/` using the existing `maintain` verb. Each work order has at most one `WorkOrderDispatch` provider/reference record; re-dispatching with the same provider/reference is idempotent, conflicting re-dispatch is denied, and acknowledgement records status, provider reference, notes, and acknowledgement time. Work orders receive `sla_due_at` from priority-based settings at creation and expose computed `sla_breached`. `POST /api/v1/maintenance/work-orders/send-sla-reminders/` selects assigned/in-progress work orders due within the requested window that have no prior reminder, creates an in-app notification for the assigned employee user when present, and marks `sla_reminder_at` so reminders are sent once per work order. Dispatch history is read-only at `/api/v1/maintenance/work-order-dispatches/`. No new permission verb or role is introduced. This slice does not claim outbound provider network delivery, provider callbacks, scheduled reminder execution, WhatsApp/SMS/email delivery, external operational evidence, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Maintenance Operations

**Approval:** Recorded locally by owner instruction on 2026-12-02 under the explicit approval waiver for Phase 8 continuation. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local ruff, Django check, migration generation (`maintenance/0004_workorder_sla_due_at_workorder_sla_reminder_at_and_more.py`), full bandit scan, CI config gate, maintenance suite (`13 passed`), and targeted cross-module suite pass (`126 passed, 1 deselected`) including provider dispatch/acknowledgement, idempotent re-dispatch, priority-based SLA due dates, one-shot in-app reminders, and closed-work-order skip behavior. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, provider network delivery, scheduled job execution, UAT, and production acceptance remain pending.

## D-062 - Scheduled maintenance SLA reminders

**Decision:** Celery beat schedules the `maintenance.send_sla_reminders` task every `MAINTENANCE_SLA_REMINDER_INTERVAL_MINUTES` minutes (default 15) when both `MAINTENANCE_SLA_ENABLED` and `MAINTENANCE_SLA_BEAT_ENABLED` are true. The task invokes the existing one-shot SLA reminder service without an API actor, so recipients remain assigned employee users and reminders remain in-app. No new API endpoint, permission verb, role, or database migration is introduced. This slice does not claim deployed Celery worker/beat execution, outbound WhatsApp/SMS/email delivery, provider callbacks, external operational evidence, UAT, or production acceptance.

**Owner:** Backend / Product / Maintenance Operations

**Approval:** Recorded locally by owner instruction on 2026-12-02 under the explicit approval waiver for Phase 8 continuation. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local ruff, Django check, migration check (`No changes detected`), full bandit scan, CI config gate, maintenance suite (`15 passed`), and targeted cross-module suite pass (`128 passed, 1 deselected`) including scheduled-task one-shot reminder behavior and beat-schedule registration. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed Celery worker/beat execution, outbound notification delivery, UAT, and production acceptance remain pending.

## D-063 - Outbound maintenance provider adapter delivery

**Decision:** When `MAINTENANCE_PROVIDER_DISPATCH_ENABLED` is true, the existing provider-dispatch action also posts a compact JSON work-order dispatch payload to the configured `MAINTENANCE_PROVIDER_DISPATCH_URL` using `urllib.request`, an optional bearer token from `MAINTENANCE_PROVIDER_DISPATCH_TOKEN`, a configurable timeout, and the dispatch ID as the idempotency key. The adapter rejects non-HTTPS, local-host, or credential-bearing URLs before any network request. Delivery outcomes are recorded on `WorkOrderDispatch.delivery_attempted_at`/`delivery_error`: successful 2xx delivery keeps `dispatched`; transport, HTTP, or configuration failures set `failed` without rolling back the local dispatch record. Re-dispatching the same provider/reference retries a failed delivery, while already dispatched or acknowledged records remain idempotent. The adapter is disabled by default and introduces no new API endpoint, permission verb, role, or outbound notification channel. This slice does not claim real provider network delivery, provider callbacks, deployed migration/worker execution, UAT, or production acceptance.

**Owner:** Backend / Product / Maintenance Operations

**Approval:** Recorded locally by owner instruction on 2026-12-02 under the explicit approval waiver for Phase 8 continuation. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local ruff, Django check, migration generation (`maintenance/0005_workorderdispatch_delivery_attempted_at_and_more.py`), full bandit scan, CI config gate, maintenance suite (`18 passed`), and targeted cross-module suite pass (`131 passed, 1 deselected`) including mocked adapter success/headers/payload/idempotency, failure recording and retry, unsafe-URL rejection without a network call, and disabled-by-default behavior. Adapter tests use a mocked transport; no real outbound provider network delivery is claimed. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, deployed Celery worker/beat execution, real provider delivery/callbacks, UAT, and production acceptance remain pending.

## D-064 - Signed maintenance provider callback ingestion

**Decision:** Maintenance providers can send signed dispatch-status callbacks to unauthenticated `POST /api/v1/maintenance/provider-webhook/receive/` using `X-Maintenance-Signature` HMAC-SHA256 over the raw request body with `MAINTENANCE_PROVIDER_CALLBACK_SECRET`, protected by the webhook throttle. Payloads require `event_id`, `dispatch`, and a status of `accepted`, `acknowledged`, `failed`, or `rejected`; optional `provider` must match the dispatch provider and optional `provider_reference` is recorded. Each callback creates one immutable `WorkOrderDispatchEvent` keyed by provider/event ID, updates the dispatch to acknowledged or failed, records an append-only `WorkOrderUpdate`, and writes an audit event. Invalid signatures, unknown dispatches, provider mismatches, and unsupported statuses are rejected without creating events. Event history is read-only at `/api/v1/maintenance/work-order-dispatch-events/` using the existing maintenance `view` verb. Callbacks do not complete work orders and no new permission verb or role is introduced. This slice does not claim real provider callback traffic, provider secrets in production, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Maintenance Operations

**Approval:** Recorded locally by owner instruction on 2026-12-02 under the explicit approval waiver for Phase 8 continuation. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local ruff, Django check, migration generation (`maintenance/0006_workorderdispatchevent.py`), full bandit scan, CI config gate, maintenance suite (`20 passed`), and targeted cross-module suite pass (`133 passed, 1 deselected`) including signed acknowledgement, event idempotency, invalid-signature rejection, provider-mismatch rejection, failure recording, update-history linkage, and scoped read-only event listing. Callback tests use locally signed requests only; no real provider callback traffic is claimed. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, real provider delivery/callback traffic, UAT, and production acceptance remain pending.

## D-065 - Library outbound notification provider delivery

**Decision:** When `LIBRARY_NOTIFICATION_DELIVERY_ENABLED` is true, library issue/return/reservation notifications also post a compact JSON delivery payload to the configured HTTPS `LIBRARY_NOTIFICATION_DELIVERY_URL` using `urllib.request`, an optional bearer token from `LIBRARY_NOTIFICATION_DELIVERY_TOKEN`, a configurable timeout, and the notification ID as the idempotency key. The adapter rejects non-HTTPS, local-host, or credential-bearing URLs before any network request and sends only delivery metadata (event name, notification/institution/campus IDs, template code, channel, status, configured provider, and sent timestamp), excluding recipients and message bodies. Delivery runs after the in-app notification is created outside library transaction blocks: success records the configured provider, notification-ID provider reference, sent time, and clears prior errors; transport, HTTP, or configuration failure marks the notification failed with a truncated error without rolling back the library action. The adapter is disabled by default and introduces no new API endpoint, permission verb, role, database migration, or outbound notification channel. The existing signed library webhook remains the provider-status reconciliation path. This slice does not claim real provider delivery traffic, WhatsApp/SMS/email go-live, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Library Operations

**Approval:** Recorded locally by owner instruction on 2026-12-02 under the explicit approval waiver for Phase 8 continuation. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local ruff, Django check, migration check (`No changes detected`), full bandit scan, CI config gate, library suite (`22 passed`), and targeted cross-module suite pass (`137 passed, 1 deselected`) including disabled-by-default behavior, mocked 2xx delivery headers/payload/idempotency, failure recording without rolling back the loan, unsafe-URL rejection without a network call, and existing signed webhook idempotency. Adapter tests use a mocked transport; no real outbound provider delivery is claimed. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, deployed Celery worker/beat execution, real provider delivery/callback traffic, UAT, and production acceptance remain pending.

## D-066 - Transport vehicle fuel-log foundation

**Decision:** Transport adds an API-immutable `VehicleFuelLog` record under `/api/v1/transport/fuel-logs/`. A fuel log derives institution/campus from the selected vehicle, records date, odometer, fuel type, litres, unit cost, computed total cost, station, receipt reference, and notes. Creation rejects future or out-of-order dates, odometer readings lower than the vehicle's latest log, non-positive litres/unit cost, negative odometer values, and vehicles outside the actor's institution/campus scope. Logs can be created, listed, and retrieved only; update and delete are not exposed because fuel records are operational history. The API reuses existing transport `view`/`create` grants and introduces no new permission verb, role, or settings adapter. This slice does not claim fuel-card integration, fuel-efficiency analytics, transport billing, vehicle-maintenance linkage, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Transport Operations

**Approval:** Recorded locally by owner instruction on 2026-12-03 under the explicit approval waiver for Phase 8 continuation. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local ruff, Django check, migration generation (`transport/0002_vehiclefuellog.py`), transport suite (`7 passed`), and targeted cross-module suite pass (`140 passed, 1 deselected`) including computed total cost, institution/campus derivation, API immutability, future/backdated date rejection, odometer regression rejection, non-positive amount rejection, cross-scope vehicle denial, and existing transport authorization. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-067 - Maintenance vehicle-link foundation

**Decision:** Maintenance requests and generated work orders gain an optional `vehicle` link to `transport.Vehicle`, with a derived request source of `manual`, `asset`, or `vehicle`. A request cannot reference both an asset and a vehicle. Vehicle links validate institution/campus scope on creation and conversion, and request-to-work-order conversion carries the vehicle into the work order. The existing maintenance request/work-order APIs accept and expose `vehicle`; no new endpoint, permission verb, role, or scheduling model is introduced. The existing `AssetMaintenanceSchedule` remains the preventive-maintenance scheduling source. This slice does not claim a full vehicle-maintenance workflow, odometer-based scheduling, fuel/efficiency analytics, external vendor integration, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Maintenance Operations / Transport Operations

**Approval:** Recorded locally by owner instruction on 2026-12-03 under the explicit approval waiver for Phase 8 continuation. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local ruff, Django check, migration generation (`maintenance/0007_maintenancerequest_vehicle_workorder_vehicle_and_more.py`), maintenance suite (`22 passed`), and targeted cross-module suite pass (`142 passed, 1 deselected`) including vehicle-source request creation, vehicle-to-work-order inheritance, conflicting asset/vehicle rejection, cross-scope vehicle denial, and existing maintenance transition/parts/dispatch/SLA coverage. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-068 - Hostel incident-reporting foundation

**Decision:** Hostel adds an API-created incident record under `/api/v1/hostel/incidents/` with optional room, bed, and student links. Incidents capture type, severity, description, reported timestamp/user, action taken, notes, and controlled `investigating`/`resolved`/`closed` status transitions. Creation derives institution/campus from the hostel and rejects mismatched room/bed/student links, cross-scope references, unknown types/severities, and blank descriptions. Incident records are create/list/retrieve only; updates and deletes are not exposed, and status changes go through `POST /api/v1/hostel/incidents/{id}/set_status/`. The slice reuses existing hostel `view`/`create`/`update` grants and introduces no new permission verb, role, notification adapter, or external integration. This slice does not claim boarding attendance, roommate preferences, hostel fees, SMS/email/access-control notifications, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Hostel Operations

**Approval:** Recorded locally by owner instruction on 2026-12-04 under the explicit approval waiver for Phase 8 continuation. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local ruff, Django check, migration generation (`hostel/0002_hostelincident.py`), hostel suite (`6 passed`), and targeted cross-module suite pass (`144 passed, 1 deselected`) including incident lifecycle transitions, reported/resolved actor and timestamp capture, API immutability, mismatched room/bed denial, cross-scope student denial, and existing hostel authorization. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-069 - Hostel boarding-attendance foundation

**Decision:** Hostel adds a boarding-attendance record under `/api/v1/hostel/attendance/` linked to an active occupancy. Records capture date, period, status, marking user/timestamp, and notes; creation derives hostel/institution/campus from the occupancy and rejects future dates, inactive occupancies, duplicate occupancy/date/period combinations, unknown periods/statuses, and cross-scope occupancies. Attendance records are create/list/retrieve only; updates and deletes are not exposed, and status corrections go through `POST /api/v1/hostel/attendance/{id}/set_status/`. The slice reuses existing hostel `view`/`create`/`update` grants and introduces no new permission verb, role, notification adapter, or access-control integration. This slice does not claim bulk roll-call, attendance analytics, hostel fees, SMS/email/access-control notifications, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Hostel Operations

**Approval:** Recorded locally by owner instruction on 2026-12-04 under the explicit approval waiver for Phase 8 continuation. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local ruff, Django check, migration generation (`hostel/0003_hostelattendance.py`), hostel suite (`8 passed`), and targeted cross-module suite pass (`146 passed, 1 deselected`) including attendance marking, hostel/scope derivation, duplicate denial, future-date denial, inactive-occupancy denial, cross-scope occupancy denial, status correction, API immutability, and existing hostel authorization. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-070 - Hostel roommate-preference foundation

**Decision:** Hostel records explicit student-to-student `prefer`/`avoid` roommate preferences under `/api/v1/hostel/roommate-preferences/`. Posting the same pair again is idempotent and updates the existing preference rather than creating a duplicate. Preferences validate active/enrolled students, same institution/campus scope, and no self-reference. `GET /api/v1/hostel/roommate-preferences/suggest/?student=<id>` suggests scoped candidates, limits candidates to the student's active hostel when the student has an active occupancy, excludes active `avoid` preferences in either direction, and ranks mutual `prefer` candidates first. The slice reuses existing hostel `view`/`create`/`delete_or_archive` grants and introduces no new permission verb, role, scoring model, notification, or access-control integration. This slice does not claim automated matching, fairness optimization, room assignment execution, hostel fees, SMS/email notifications, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Hostel Operations

**Approval:** Recorded locally by owner instruction on 2026-12-04 under the explicit approval waiver for Phase 8 continuation. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local ruff, Django check, migration generation (`hostel/0004_hostelroommatepreference.py`), hostel suite (`10 passed`), and targeted cross-module suite pass (`148 passed, 1 deselected`) including preference creation, idempotent prefer/avoid updates, self/cross-scope denial, active-hostel candidate scoping when occupied, mutual-prefer ranking, bidirectional avoidance, and existing hostel authorization. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-071 - Serialized asset supplier returns

**Decision:** Supplier returns now support asset-controlled GRN lines in addition to stock-managed lines. Asset-controlled return lines require explicit `asset_ids`, whole-number quantities matching the selected asset count, assets linked to the GRN line, and assets still `in_store`. Each returned serialized asset is linked through `SupplierReturnAsset`, marked `returned_to_supplier`, and excluded from assignment, disposal, and depreciation. Stock-managed returns continue to post outbound inventory movements; asset returns do not post stock movements. Read-only asset-return links are exposed under `/api/v1/procurement/supplier-return-assets/`, and supplier-return lines expose nested `returned_assets`. This slice reuses procurement `return_to_supplier` and view permissions and introduces no new permission verb, GL posting, supplier credit note, or external integration. This slice does not claim asset write-off accounting, supplier credit/receiving reconciliation, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Procurement / Asset Management

**Approval:** Recorded locally by owner instruction on 2026-12-04 under the explicit approval waiver for Phase 8 continuation. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local ruff, Django check, migration generation (`procurement/0005_supplierreturnasset.py`, `asset_management/0007_alter_asset_status.py`), procurement plus asset-management suite (`42 passed`), and targeted cross-module suite pass (`149 passed, 1 deselected`) including serialized asset selection, partial asset returns, duplicate-return denial, quantity/asset mismatch denial, non-store asset denial, nested returned-asset serialization, post-return assignment denial, and existing procurement authorization. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-072 - Parent portal read foundation

**Decision:** Add a read-only parent portal at `GET /api/v1/portal/parent/` and `GET /api/v1/portal/parent/children/{student_id}/`. The portal lists only children linked to the authenticated guardian through `StudentGuardian` rows with `portal_access=True`, limited to the guardian's institution and campus. Child detail is available only for a linked, portal-enabled student in scope and returns the student profile, relationship, current active class enrolment, attendance summary and recent attendance, issued/partially-paid/paid invoices, and outstanding balance. The API does not expose generic student or finance endpoints to parent accounts. A new `portals` module grants only `view` to `Parent/Guardian`, seeded by `app_permissions/0025_seed_portal_permissions.py`; no new role or verb is introduced. The frontend adds a permission-gated `/portal/parent` page for linked children, balances, invoices, and attendance. This slice does not claim LMS results/report cards, student portal, teacher-portal expansion, payment initiation, messaging, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Guardians / Finance

**Approval:** Recorded locally by owner instruction on 2026-12-05. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local ruff (`ruff check apps config`), Django check, migration check (`No changes detected` with the known local DB-absence warning), parent portal tests (`4 passed`), targeted cross-module suite including parent portal tests (`153 passed, 1 deselected`), frontend lint, frontend unit tests (`18 passed`), frontend production build, and the route accessibility spec (`16 passed`, including `/portal/parent`) all passed. Coverage includes linked-only child listing, portal-access filtering, same-campus scoping, enrolment/attendance/invoice detail, outstanding balance, non-parent denial, cross-campus denial, and portal-access denial. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-073 - Student portal read foundation

**Decision:** Add a read-only student portal at `GET /api/v1/portal/student/` and `GET /api/v1/portal/student/report-cards/{report_card_id}/download/`. The portal resolves the authenticated user through the nullable `Student.user` OneToOne link, limited to the user's institution and campus, and returns 404 when no linked student profile exists. The payload exposes the student profile including admission date, academic history, current active enrolment and subjects, the latest published timetable for the active class/arm, attendance summary and recent records, published results, and published report cards. Report-card download requires the card to belong to the linked student, be published, and have a stored file before `prepare_report_card_download` is called. `portals.view` is extended from Parent/Guardian-only to Parent/Guardian and Student by `app_permissions/0026_add_student_portal_access.py`; the frontend adds a permission-gated `/portal/student` page. This slice does not open generic student or finance APIs, and does not claim LMS expansion, assignments/materials, online exams, announcements, transcript requests, teacher-portal expansion, payment initiation, messaging, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Students / Academic Records

**Approval:** Recorded locally by owner instruction on 2026-12-06. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local ruff (`ruff check apps config`), Bandit (`no medium/high issues`), Django check, migration check (`No changes detected` with the known local DB-absence warning), CI deployment-config verification (expected DEBUG warning), portal tests (`7 passed`; parent `4`, student `3`), targeted cross-module suite including both portals (`156 passed, 1 deselected`), frontend lint, frontend unit tests (`19 passed`), frontend production build, and the route accessibility spec (`17 passed`, including `/portal/parent` and `/portal/student`) all passed. Coverage includes self-scoped student data, published-only result/report-card filtering, report-card ownership/download, missing/unlinked profile denial, cross-campus denial, and non-student role denial. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-074 - LMS classroom and learning-material foundation

**Decision:** Add an LMS foundation with `Classroom` (one-to-one `academics.SubjectOffering`, institution/campus inherited from the offering, title/description, draft/published status with publish actor/timestamp) and `LearningMaterial` (classroom, `file`/`link`/`note` source, private file storage, HTTPS-only public external links, draft/published status). Only published classrooms with published materials are exposed to students. Staff access is scoped by institution/campus and, for teacher-only users (teaching roles without a broad management role), restricted to active `TeacherAssignment` offerings. `link` materials reject `http`, localhost, `*.local`, and non-global IP hosts; `file` materials are validated through `prepare_document_upload` and stored in private media; `download` requires a stored file and is mapped to the `view` verb. A new `lms` module seeds `view`, `create`, `update`, `delete_or_archive`, `publish`, and `download` grants via `app_permissions/0027_seed_lms_permissions.py`. The student portal gains a published-only `materials` payload and `GET /api/v1/portal/student/materials/{material_id}/download/`; the staff frontend gains a permission-gated `/lms/materials` page. This slice does not claim assignments/submissions, quizzes/exams, discussions, announcements, grading integration, teacher-portal expansion, payment initiation, messaging, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Academics / Teachers

**Approval:** Recorded locally by owner instruction on 2026-12-07. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local ruff (`ruff check apps/lms apps/portals apps/permissions config`), Bandit (`no medium/high issues`), Django check, and migration check (`No changes detected` with the known local DB-absence warning) passed. LMS plus portal tests (`11 passed`) and a targeted cross-module suite (`lms`, `portals`, `permissions`, `academics`, `teaching`; `35 passed`) passed with `--reuse-db`. Frontend lint, production build, unit tests (`22 passed` with `--pool=threads`; the default forks pool timed out in this environment and the threads rerun passed), and the Playwright accessibility spec (`18 passed`, including `/lms/materials`) passed. `git diff --check` reported no whitespace errors (CRLF warnings only). Coverage includes teacher assignment scoping, unassigned-offering denial, draft/published filtering, student published-only materials, secure file download, HTTPS/public URL validation rejection, and non-teacher student portal downloads. The deselected accounting export test requires Redis at `localhost:6379`, which is unavailable locally. Full `pytest -q`, runtime verification, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-075 - Teacher portal read foundation

**Decision:** Expand the teacher portal at `GET /api/v1/portal/` from a minimal assignment list into a read-only teaching workspace. Access remains limited to teaching roles (`Class Teacher`, `Subject Teacher`) plus `Head of Department`, `Principal/Head Teacher`, and `Vice Principal/Deputy Head`; the frontend route and navigation item now enforce the same role set in addition to the teaching module gate. The payload includes the teacher profile (employee id/number/name/email/campus, assignment count, workload hours), active assignments with session/term/class/arm/subject, dates, workload, per-offering student count, and published-material count; unique active students from `ClassEnrolment` for the assigned session/class/arm; published timetable slots for assigned offerings; attendance summary plus recent sessions (last 14 days, up to 50) with per-session student status counts; teacher attendance status/approval summary plus recent records; and published-only materials in published classrooms for assigned offerings. All data is derived from `resolve_teacher_scope`, so unassigned offerings are excluded. The frontend `/portal/teacher` page renders structured profile, assignment, student, timetable, attendance, and material panels instead of raw JSON. This slice adds no writes, assignments/submissions, quizzes, discussions, messaging, payments, UAT, deployed migrations, or production acceptance.

**Owner:** Backend / Product / Teachers

**Approval:** Recorded locally by owner instruction on 2026-12-08. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local `ruff check apps/teaching apps/lms apps/portals apps/attendance`, Bandit (`no medium/high issues`), Django check, and migration check (`No changes detected` with the known local DB-absence warning) passed. Teaching, portal, LMS, attendance, permissions, and academics tests (`40 passed`) passed with `--reuse-db`, including new coverage for scoped students, published timetable, attendance counts, teacher-attendance summary, published-only materials, and unassigned-offering exclusion. Frontend lint, production build, unit tests (`24 passed`; the default Vitest worker start timed out in this environment and a temporary increased-start-timeout config rerun passed), and the Playwright accessibility spec (`18 passed`, including `/portal/teacher`) passed. `git diff --check` reported no whitespace errors (CRLF warnings only). Full `pytest -q`, remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-076 - LMS assignment and submission foundation

**Decision:** Extend the LMS beyond materials with teacher-authored assignments and student submissions. `Assignment` belongs to a published `Classroom`, carries title/description/instructions, optional `due_at`, `max_score` defaulting to 100, and draft/published/closed status with publish actor/timestamp; students see only published assignments in published classrooms for their active offerings. `AssignmentSubmission` is one-per-student-per-assignment (`uq_lms_assignment_submission_student`) and accepts a text response and/or a private stored file (`lms/submissions/%Y/%m/`), with a database check requiring at least one source (`ck_lms_submission_has_response`). Late submissions are accepted and flagged `is_late` at review time. Teacher review records status (`submitted`/`graded`/`returned`), an optional score bounded by `max_score`, a teacher comment, grading actor/timestamp, and audit events `lms.assignment_submitted`/`lms.submission_reviewed`. Staff APIs are `/api/v1/lms/assignments/` (including `publish`) and `/api/v1/lms/submissions/` (list/retrieve, `review`, `download`), scoped by institution/campus and teacher active-assignment offerings. The student portal payload gains `assignments` with nested submission summaries plus `POST /api/v1/portal/student/assignments/{assignment_id}/submit/` and `GET /api/v1/portal/student/submissions/{submission_id}/download/`; `portals.submit` is granted to `Student` only via `app_permissions/0028_seed_portal_submit_permission.py`. The frontend `/lms/materials` page adds assignment creation/publishing, submission review, and downloads, and `/portal/student` adds assignment submission and own-file download. This slice does not claim quizzes/exams, discussions, announcements, rubric grading, gradebook integration, teacher-portal writes, messaging, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Academics / Teachers / Students

**Approval:** Recorded locally by owner instruction on 2026-12-08. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local `ruff check apps/lms apps/portals apps/permissions`, Bandit (`-r apps config -ll`; `No issues identified`), and Django check passed; migration check (`No changes detected` with the known local DB-absence warning) passed. LMS tests (`7 passed`) and the targeted LMS/portal/permissions suite (`20 passed`) passed with `--reuse-db`, including assignment publishing, student published-only visibility, scoped submission creation, duplicate and ownership guards, late-submission flagging, teacher review score validation, and authenticated file download. Frontend lint, TypeScript build (`tsc -b && vite build`), unit tests (`24 passed` with `--pool=threads`; the default forks pool timed out in this environment), and the Playwright accessibility spec (`18 passed`, including `/lms/materials` and `/portal/student`) passed. A full `pytest -q` run was attempted but is not green locally because Redis at `localhost:6379` is unavailable; 16 throttle/cache/export tests failed with Redis connection errors while the targeted LMS/portal/permissions suite passed. Remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-077 - LMS announcement foundation

**Decision:** Add classroom announcements to the LMS. `Announcement` belongs to a `Classroom`, inherits institution/campus from the classroom's subject offering, and carries title/body plus draft/published status with publish actor/timestamp. Staff manage announcements at `/api/v1/lms/announcements/` (including `publish`) with the same institution/campus scoping and teacher-only active-`TeacherAssignment` offering restriction used by classrooms, materials, and assignments. The student portal payload gains `announcements` containing only published announcements in published classrooms for the student's active offerings, with title, body, subject, classroom, and published timestamp. No new permission verb, role, or grant is introduced; the slice reuses the existing `lms` `view`/`create`/`update`/`publish` permissions. The frontend `/lms/materials` page adds announcement creation, publishing, and listing, and `/portal/student` adds a published-announcement panel. This slice does not claim quizzes/exams, discussions, announcement attachments, read receipts, notifications/messaging, rubric grading, gradebook integration, teacher-portal writes, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Academics / Teachers / Students

**Approval:** Recorded locally by owner instruction on 2026-12-09 under the `PROCEED` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local `ruff check apps/lms apps/portals` and migration check (`No changes detected` with the known local DB-absence warning) passed; Django system check was attempted but did not complete locally because the configured PostgreSQL database is absent. Bandit on `apps/lms apps/portals` reported no medium/high issues; a whole-repository Bandit run still reports three pre-existing medium `B310` findings in `finance`, `library`, and `maintenance`. LMS/portal/permissions tests (`21 passed`) passed with a fresh test database (`--create-db`), including draft/hidden/published announcement filtering, student published-only portal visibility, publish status/actor updates, and student denial on staff announcement APIs. Frontend lint and production build (`tsc -b && vite build`) passed. Frontend unit tests passed in split isolated runs (`routes` 14, `permissions` 7, `workflows` 3; 24 total) because the default Vitest worker start timed out in this environment. The Playwright accessibility spec (`18 passed`, including `/lms/materials` and `/portal/student`) passed. A full `pytest -q` run remains blocked locally by missing Redis at `localhost:6379`. Remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-078 - LMS discussion foundation

**Decision:** Add classroom discussion threads and student replies to the LMS. `DiscussionThread` belongs to a `Classroom`, inherits institution/campus from the classroom's subject offering, and carries title/body plus `draft`/`published`/`locked` status with publish actor/timestamp. `DiscussionPost` belongs to a thread and records the authoring user, optional linked `Student`, institution/campus scope, and body; student-created posts are retained as discussion history. Staff manage threads at `/api/v1/lms/discussions/` with `publish/`, `lock/`, and read-only `posts/` actions, reusing the existing `lms` `view`/`create`/`update`/`publish` grants (`lock` maps to `update`; `posts` maps to `view`) and the same institution/campus plus teacher active-`TeacherAssignment` offering scoping as other LMS records. The student portal payload gains `discussions` containing only threads that are published or locked in published classrooms for the student's active offerings, with post counts. Authenticated students read thread posts at `GET /api/v1/portal/student/discussions/{thread_id}/posts/` and reply at `POST /api/v1/portal/student/discussions/{thread_id}/reply/` using the existing `portals.submit` grant; replies are rejected when the thread is locked or blank, and draft/hidden/out-of-scope threads return 404. No new permission verb, role, or module is introduced. The frontend `/lms/materials` page adds discussion creation, publishing, locking, and listing, and `/portal/student` adds published-discussion listing, post viewing, and replies. This slice does not claim threaded/nested replies, attachments, reactions, moderation queues, read receipts, notifications/messaging, quizzes/exams, rubric grading, gradebook integration, teacher-portal writes, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Academics / Teachers / Students

**Approval:** Recorded locally by owner instruction on 2026-12-09 under the `PROCEED` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local `ruff check apps/lms apps/portals`, Bandit on `apps/lms apps/portals` (`No issues identified`), and migration check (`No changes detected` with the known local DB-absence warning; checked with a temporary SQLite `DATABASE_URL` to avoid the absent local PostgreSQL database) passed. LMS/portal/permissions tests (`22 passed`) passed with a fresh test database (`--create-db`), including draft/hidden/published discussion filtering, student published-only portal visibility, student replies, locked-thread rejection, draft/hidden reply denial, post counts, and student denial on staff discussion APIs. Frontend lint and production build (`tsc -b && vite build`) passed. Frontend unit tests passed in split isolated runs (`routes` 14, `permissions` 7, `workflows` 3; 24 total) using the stable `--pool=threads --maxWorkers=1 --no-file-parallelism` invocation; the default forks pool timed out starting workers in this environment. The Playwright accessibility spec (`18 passed`, including `/lms/materials` and `/portal/student`) passed. A full `pytest -q` run remains blocked locally by missing Redis at `localhost:6379`. Remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-079 - LMS quiz foundation

**Decision:** Add single-choice classroom quizzes and auto-graded student attempts to the LMS. `Quiz` belongs to a `Classroom`, inherits institution/campus from the classroom's subject offering, and carries title/instructions plus `draft`/`published`/`closed` status with publish/close actor timestamps. `QuizQuestion` belongs to a quiz with a prompt, positive points, and display order; `QuizChoice` belongs to a question with text, order, and an `is_correct` flag. Publishing requires at least one question, at least two choices per question, and exactly one correct choice per question. `QuizAttempt` is one-per-student-per-quiz (`uq_lms_quiz_attempt_student`) and records score, max score, and submission time; `QuizAnswer` is one-per-attempt-per-question (`uq_lms_quiz_answer_question`) and records the selected choice, correctness, and awarded points. Staff manage quizzes at `/api/v1/lms/quizzes/` with `publish/` and `close/`, questions at `/api/v1/lms/quiz-questions/` with nested choice creation, and read-only attempts at `/api/v1/lms/quiz-attempts/`, reusing existing `lms` grants and institution/campus plus teacher active-`TeacherAssignment` offering scoping. The student portal payload gains `quizzes` containing published or closed quizzes in published classrooms for the student's active offerings, with choices stripped of correctness flags and the student's own attempt summary. Authenticated students submit all answers at `POST /api/v1/portal/student/quizzes/{quiz_id}/submit/` under the existing `portals.submit` grant; submissions are accepted only for published quizzes, require every question exactly once, reject duplicate attempts, and auto-grade selected choices. No new permission verb, role, or module is introduced. The frontend `/lms/materials` page adds quiz creation, question authoring, publishing/closing, and attempt review, and `/portal/student` adds quiz listing, taking, scoring, and attempt review. This slice does not claim timers, retakes, question banks/randomization, multi-select/free-text questions, exam security/proctoring, manual quiz grading, gradebook integration, teacher-portal writes, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Academics / Teachers / Students

**Approval:** Recorded locally by owner instruction on 2026-12-09 under the `PROCEED` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Local `ruff check apps/lms apps/portals`, targeted Bandit on `apps/lms apps/portals` (`No issues identified`), Django system check, and migration check (`No changes detected` with the known local `.env` BOM warning; checked with a temporary SQLite `DATABASE_URL`) passed. The quiz migration is `backend/apps/lms/migrations/0005_quiz_quizattempt_quizquestion_quizchoice_quizanswer_and_more.py`. LMS tests (`10 passed`) and the targeted LMS/portal/permissions suite (`23 passed`) passed with a fresh test database (`--create-db`), including empty-quiz publish rejection, nested choice authoring, published-only portal visibility, correct-answer hiding, incomplete and duplicate submission rejection, auto-grading, staff attempt visibility, and student denial on staff quiz APIs. Frontend lint and production build (`tsc -b && vite build`) passed. Frontend unit tests passed in split isolated runs (`routes` 14, `permissions` 7, `workflows` 3; 24 total) using the stable `--pool=threads --maxWorkers=1` invocation; the combined run still hit a Vitest worker-start timeout in this environment. The Playwright accessibility spec (`18 passed`, including `/lms/materials` and `/portal/student`) completed successfully; the shell command later timed out while waiting on the preview server. A full `pytest -q` run remains blocked locally by missing Redis at `localhost:6379`. Remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-080 - LMS quiz availability windows

**Decision:** Add optional quiz availability windows to the existing single-choice quiz foundation. `Quiz` gains nullable `available_from` and `available_until` timestamps; staff may set them when creating a quiz or update them through the existing `/api/v1/lms/quizzes/` API. Serializer validation rejects windows whose end precedes their start. A shared `quiz_is_open` service check requires `published` status and treats missing bounds as unbounded; `submit_quiz_attempt` now uses that check, so scheduled or expired quizzes remain visible in the student portal for review but reject submissions with `quiz_not_open`. The student portal `quizzes` payload exposes `available_from`, `available_until`, and computed `is_open`. The frontend `/lms/materials` quiz form accepts optional opens/closes datetimes and the quiz table shows the window; `/portal/student` shows the window, uses `open` status when currently available, and explains scheduled/expired quizzes without allowing submission. No new permission verb, role, module, scheduler, notification, timer, auto-close policy, retake behavior, or timezone selector is introduced. This slice does not claim exam security/proctoring, manual grading, question banks/randomization, multi-select/free-text questions, gradebook integration, teacher-portal writes, deployed migrations, UAT, or production acceptance.

**Owner:** Backend / Product / Academics / Teachers / Students

**Approval:** Recorded locally by owner instruction on 2026-12-10 under the `PROCEED` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** The availability migration is `backend/apps/lms/migrations/0006_quiz_available_from_quiz_available_until.py`. Local `ruff check apps/lms apps/portals`, Django system check, and migration check (`No changes detected`; the local `school_erp` database was created locally to clear the prior DB-absence blocker) passed. The targeted LMS/portal/permissions suite (`24 passed`) passed with `--reuse-db`, including invalid-window rejection, scheduled-quiz portal visibility, `is_open` state transitions, closed-window submission rejection, and successful submission after opening the window. Frontend lint, TypeScript build, and Vite production build passed. Frontend unit tests passed in split runs (`routes` 14, `permissions` 7, `workflows` 3; 24 total) using `--pool=threads --maxWorkers=1 --no-file-parallelism --no-isolate`. A full `pytest -q` run remains blocked locally by missing Redis at `localhost:6379`. Remote CI, deployed migrations, UAT, and production acceptance remain pending.

**Evidence boundary (accessibility):** The D-080 Playwright accessibility run completed 17 of 18 checks; the public-routes test timed out during axe analysis and the shell preview-server wait remains a local tooling limitation. The `/lms/materials` and `/portal/student` route checks passed.

## D-081 - Teacher portal read-only LMS activity expansion

**Decision:** Expand the existing read-only teacher portal payload with LMS activity for active assigned offerings in published classrooms: `announcements` (published notices), `lms_assignments` (published or closed assignments), `discussions` (published or locked threads), and `quizzes` (published or closed quizzes). Each row includes its classroom reference and relevant counts (`submission_count`/`graded_count`, `post_count`, `question_count`/`attempt_count`) plus the shared quiz `is_open` state. `lms_assignments` remains distinct from the existing `assignments` key, which represents `TeacherAssignment` records. This is a read-only expansion: it adds no teacher-portal writes, new permission verb/role/module, announcements/attachments, discussion moderation, quiz authoring, gradebook integration, notifications, messaging, UAT, or production acceptance.

**Owner:** Backend / Product / Academics / Teachers / Students

**Approval:** Recorded locally by owner instruction on 2026-12-10 under the `PROCEED TO NEXT` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** `backend/apps/teaching/services.py` derives announcements, classroom assignments, discussions, and quizzes from active `TeacherAssignment` records and published classrooms only. The new `test_teacher_portal_exposes_scoped_lms_activity` covers the populated payload and unassigned-offering exclusion. The teacher portal file passed (`4 passed`) and the targeted `apps/teaching apps/lms apps/portals apps/permissions` suite passed (`32 passed`). No model or migration change was introduced; Django system check and migration check (`No changes detected`) passed. Local `ruff check apps/teaching apps/lms apps/portals` and targeted Bandit at medium severity or higher (`-ll`) passed with no findings. Frontend lint, TypeScript build, and Vite production build passed; split Vitest passed (`routes` 14, `permissions` 7, `workflows` 3; 24 total). The `/portal/teacher` Playwright accessibility check passed (`1 passed`). A full `pytest -q` run remains blocked locally by missing Redis at `localhost:6379`. Remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-082 - Teacher portal read-only assignment submission visibility

**Decision:** Expand the existing read-only teacher portal payload with recent `submissions` for published/closed classroom assignments in the teacher's active assigned published classrooms. Each submission row includes student identity, assignment/classroom/subject context, text response, private-file presence/name, late flag, status, score, teacher comment, and submitted/graded timestamps. The frontend `/portal/teacher` shows these rows in a Student submissions panel and reuses the existing authenticated LMS submission download endpoint for attached files (already permission-checked by `lms.view`/download mapping). This is read-only visibility only: it adds no teacher-portal review/write actions, no new permission verb/role/module, no model/migration, no rubric/gradebook integration, no notifications/messaging, and no production acceptance.

**Owner:** Backend / Product / Academics / Teachers

**Approval:** Recorded locally by owner instruction on 2026-12-10 under the `PROCEED TO NEXT` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** `backend/apps/teaching/services.py` derives `submissions` from active `TeacherAssignment` offerings and published classrooms only, excluding unassigned offerings. `backend/apps/teaching/tests/test_teacher_portal.py` asserts the scoped submission payload and exclusion case. Local verification (this slice): `python -m ruff check apps/teaching` passed, `pytest apps/teaching/tests/test_teacher_portal.py -q --reuse-db` passed (`4 passed`), frontend `eslint .` passed, `tsc -b` passed, and split Vitest `routes` passed (`14 passed`) with the stable threads/no-isolate invocation. Frontend production build passed (`vite build`, `14.29s`) and `/portal/teacher` accessibility passed (`1 passed`); `git diff --check` reported only expected LF/CRLF warnings. Full `pytest -q` remains blocked locally by missing Redis at `localhost:6379`. Remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-083 - Teacher portal read-only quiz-attempt visibility

**Decision:** Expand the existing read-only teacher portal payload with recent `quiz_attempts` for published/closed quizzes in the teacher's active assigned published classrooms. Each attempt row includes student identity, quiz/classroom/subject context, quiz status/open state, score, max score, and submitted timestamp. The frontend `/portal/teacher` adds a Quiz attempts panel. This is read-only visibility only: it does not expose answer-level details, add manual quiz grading, teacher-portal writes, new permissions, a model, or a migration, and it does not claim rubric/gradebook integration, notifications, messaging, UAT, or production acceptance.

**Owner:** Backend / Product / Academics / Teachers

**Approval:** Recorded locally by owner instruction on 2026-12-10 under the `PROCEED TO NEXT` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** `backend/apps/teaching/services.py` derives `quiz_attempts` from active `TeacherAssignment` offerings and published classrooms with published/closed quizzes only. `backend/apps/teaching/tests/test_teacher_portal.py` extends the scoped LMS-activity assertion for student, quiz, score, and max-score fields. Local verification (this slice): `python -m ruff check apps/teaching` passed, `pytest apps/teaching/tests/test_teacher_portal.py -q --reuse-db` passed (`4 passed`), broader `pytest apps/teaching apps/lms apps/portals apps/permissions -q --reuse-db` passed (`32 passed`), targeted Bandit medium+ was clean, full frontend `eslint .` passed, `tsc -b` passed, split Vitest `routes` passed (`14 passed`), `vite build` passed, `/portal/teacher` accessibility passed (`1 passed`), and `git diff --check` reported only expected LF/CRLF warnings. Full `pytest -q` remains blocked locally by missing Redis at `localhost:6379`. Remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-084 - Teacher portal quiz-answer review

**Decision:** Add a read-only per-attempt answer review to `/portal/teacher`. The Quiz attempts panel can request the existing authenticated, scoped `GET /api/v1/lms/quiz-attempts/{id}/` detail endpoint under `lms.view` and display each question prompt, selected answer text, correctness, and awarded points inline. The action is available only for attempts already present in the scoped teacher portal `quiz_attempts` list. This adds no new API endpoint, permission verb/role/module, model, migration, manual grading, teacher-portal write, rubric/gradebook integration, notifications, messaging, UAT, or production acceptance.

**Owner:** Backend / Product / Academics / Teachers

**Approval:** Recorded locally by owner instruction on 2026-12-11 under the `PROCEED TO NEXT` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** The backend detail endpoint and answer serializer already existed under the scoped LMS quiz-attempt viewset; no backend production code changed. `backend/apps/lms/tests/test_lms.py::test_quiz_authoring_submission_and_scoring` now also asserts detail answer prompt, selected-answer text, and correctness. `frontend/src/pages/TeacherPortalPage.tsx` adds the toggle/fetch/render path, and `frontend/src/test/routes.test.tsx` exercises the review action with the fixture detail response. Local verification (this slice): `python -m ruff check apps/lms` passed; LMS quiz test passed (`1 passed`); teaching portal tests passed (`4 passed`); targeted ESLint and full `eslint .` passed; `tsc -b` passed; split Vitest `routes` passed (`14 passed`); `vite build` passed (`16.67s`); and `/portal/teacher` accessibility passed (`1 passed`). Full `pytest -q` remains blocked locally by missing Redis at `localhost:6379`. Remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-085 - Teacher portal scoped submission review

**Decision:** Add an inline review action to the `/portal/teacher` Student submissions panel for submissions already present in the scoped teacher portal payload. Users with `lms.update` can open a form for status (`graded` or `returned`), optional score, and teacher comment; submitting posts to the existing authenticated, scoped `POST /api/v1/lms/submissions/{id}/review/` endpoint and then refreshes the portal payload. This reuses the existing LMS review endpoint, serializer/service validation, audit path, and teacher active-assignment scoping. It adds no new API endpoint, permission verb/role/module, model, migration, manual quiz grading, rubric/gradebook integration, moderation, notifications, messaging, UAT, or production acceptance.

**Owner:** Backend / Product / Academics / Teachers

**Approval:** Recorded locally by owner instruction on 2026-12-11 under the `PROCEED TO NEXT` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** The backend review endpoint, serializer, service validation, and scoped review tests already existed; no backend production code changed. `frontend/src/pages/TeacherPortalPage.tsx` adds the `lms.update`-gated review action, form, success/error feedback, and portal refresh. `frontend/src/test/fixtures.tsx` provides the review response fixture, and `frontend/src/test/routes.test.tsx` saves a review and asserts the POST body. `frontend/e2e/accessibility.spec.ts` also scans the opened review form. Local verification (this slice): existing scoped LMS review tests passed (`2 passed`); full frontend `eslint .` passed; `tsc -b` passed; split Vitest `routes` passed (`14 passed`); `vite build` passed (`6.33s`); `/portal/teacher` route plus opened-review-form accessibility passed (`2 passed`); and `git diff --check` reported only expected LF/CRLF warnings. Full `pytest -q` remains blocked locally by missing Redis at `localhost:6379`. Remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-086 - Teacher portal material file download

**Decision:** Add a download action to the `/portal/teacher` Learning materials panel for published `file` materials with `has_download` when the user has `lms.download`. The action calls the existing authenticated, scoped `GET /api/v1/lms/materials/{id}/download/` endpoint, saves the response through the existing frontend blob helper, shows a scoped error on failure, and uses a material-specific accessible button name. This is read-only download only: it adds no new API endpoint, permission verb/role/module, model, migration, publish/write action, rubric/gradebook integration, moderation, notifications, messaging, UAT, or production acceptance.

**Owner:** Backend / Product / Academics / Teachers

**Approval:** Recorded locally by owner instruction on 2026-12-11 under the `PROCEED TO NEXT` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** The backend material download endpoint and scoped download test already existed; no backend production code changed. `frontend/src/pages/TeacherPortalPage.tsx` adds the `lms.download` check, download state/handler, and material download button. `frontend/src/test/fixtures.tsx` provides a blob response, `frontend/src/test/setup.ts` provides jsdom object-URL fallbacks, and `frontend/src/test/routes.test.tsx` clicks the material download and asserts the request. Local verification (this slice): existing material download test passed (`1 passed`); full frontend `eslint .` passed; `tsc -b` passed; split Vitest `routes` passed (`14 passed`); `vite build` passed (`42.05s`); `/portal/teacher` route plus opened-review-form accessibility passed (`2 passed`); and `git diff --check` reported only expected LF/CRLF warnings. Full `pytest -q` remains blocked locally by missing Redis at `localhost:6379`. Remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-087 - Teacher portal discussion post review

**Decision:** Add a read-only `View posts` action to the `/portal/teacher` Discussions panel for published or locked classroom discussions. It calls the existing authenticated, scoped `GET /api/v1/lms/discussions/{id}/posts/` endpoint under `lms.view` and shows author/student identity, post body, and posted date inline. This is read-only review only: it adds no new API endpoint, permission verb/role/module, model, migration, reply/write action, moderation, rubric/gradebook integration, notifications, messaging, UAT, or production acceptance.

**Owner:** Product / Academics / Teachers

**Approval:** Recorded locally by owner instruction on 2026-12-11 under the `PROCEED TO NEXT` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** The backend discussion-post listing endpoint and scoped discussion tests already existed; no backend production code changed. `frontend/src/pages/TeacherPortalPage.tsx` adds discussion-post state, loading/error handling, the posts action, and inline post rows. `frontend/src/test/fixtures.tsx` provides a discussion-post response, `frontend/src/test/routes.test.tsx` clicks the action and asserts the request, and `frontend/e2e/accessibility.spec.ts` opens posts plus the submission review form before scanning. Local verification (this slice): teaching portal LMS-activity and LMS discussion-post tests passed (`2 passed`); full frontend `eslint .` passed; `tsc -b` passed; split Vitest `routes` passed (`14 passed`); `vite build` passed (`23.04s`); `/portal/teacher` route accessibility passed (`1 passed`) and opened details accessibility passed (`1 passed`); and `git diff --check` reported only expected LF/CRLF warnings. Full `pytest -q` remains blocked locally by missing Redis at `localhost:6379`. Remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-088 - Staff LMS discussion post review

**Decision:** Add a read-only `View posts` action to the `/lms/materials` Discussions panel. Users who can already view the LMS page can expand the existing authenticated, scoped `GET /api/v1/lms/discussions/{id}/posts/` endpoint to inspect post author/student identity, body, and posted date without leaving the page. This is read-only review only: it adds no new API endpoint, permission verb/role/module, model, migration, reply/write action, moderation, notifications, messaging, UAT, or production acceptance.

**Owner:** Product / Academics / LMS administrators

**Approval:** Recorded locally by owner instruction on 2026-12-11 under the `PROCEED TO NEXT` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** The backend discussion-post listing endpoint and scoped discussion tests already existed; no backend production code changed. `frontend/src/pages/LmsMaterialsPage.tsx` adds discussion-post state, loading/error handling, the posts action, and an inline post list. The D-087 fixture and response mapping are reused, and `frontend/src/test/routes.test.tsx` adds an LMS-page test that opens the posts action and asserts the scoped request. Local verification (this slice): full frontend `eslint .` passed; `tsc -b` passed; split Vitest `routes` passed (`15 passed`); `vite build` passed (`8.74s`); `/lms/materials` accessibility passed (`1 passed`); and `git diff --check` reported only expected LF/CRLF warnings. Full `pytest -q` remains blocked locally by missing Redis at `localhost:6379`. Remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-089 - CMS admin/posts/menu frontend slice

**Decision:** Expand the existing CMS frontend from pages-only management to include posts and menu items using existing backend endpoints (`/api/v1/cms/pages/`, `/cms/posts/`, `/cms/menu-items/`, and publish actions), and expand `/public/site` to render published pages, posts, and menu items from existing public endpoints. This is a bounded frontend slice over existing CMS APIs/models; it adds no new backend endpoint, permission verb/role/module, model, migration, media/gallery workflow, revision/SEO/redirect/branding system, scheduling, or production acceptance.

**Owner:** Product / CMS / Communications

**Approval:** Recorded locally by owner instruction on 2026-12-11 under the `PROCEED TO NEXT`/phase continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** Backend CMS APIs/models/tests already existed; no backend production code changed. `frontend/src/pages/CmsAdminPage.tsx` now lists/creates pages, posts, and menu items and publishes pages/posts; `frontend/src/pages/PublicSitePage.tsx` renders published menu/pages/posts. `frontend/src/components/AppShell.tsx`, `frontend/src/test/fixtures.tsx`, `frontend/src/test/routes.test.tsx`, and `frontend/e2e/fixtures.ts` were updated for the expanded CMS surface. Local verification (this slice): existing CMS permission/create/publish tests passed (`3 passed`); CMS public published-filter tests are blocked locally by missing Redis throttling backend (`2 failed` with Redis connection refused, same environment blocker); full frontend `eslint .` passed; `tsc -b` passed; split Vitest `routes` passed (`16 passed`); `vite build` passed (`12.68s`); `/cms/pages` accessibility passed (`1 passed`); public routes accessibility passed (`1 passed`); and `git diff --check` reported only expected LF/CRLF warnings. Full CMS scope (media, events/gallery workflows beyond current models, revisions, SEO/metadata/redirects, branding, scheduling, full public-site composition) and production acceptance remain pending.

## D-090 - CMS event-date surfacing

**Decision:** Surface the existing `CmsPost.event_date` field in the CMS admin post list/create form and on `/public/site` so event posts display their scheduled date. This is a bounded frontend slice over the existing model/API serialization; it adds no backend endpoint, permission verb/role/module, model, migration, recurrence/scheduling workflow, gallery/media, or production acceptance.

**Owner:** Product / CMS / Communications

**Approval:** Recorded locally by owner instruction on 2026-12-11 under the commit/next continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** `CmsPost.event_date` and public post serialization already existed; no backend production code changed. `frontend/src/pages/CmsAdminPage.tsx` adds an event-date input, sends `event_date` (or null) on create, and shows an event-date table column; `frontend/src/pages/PublicSitePage.tsx` displays event dates for published posts. `frontend/src/test/fixtures.tsx` adds a published event post and public menu fixture, and `frontend/src/test/routes.test.tsx` adds CMS event-date control and public event-date render tests. Local verification (this slice): targeted frontend `eslint` clean; `tsc -b`/Vite build passed; split Vitest `routes` passed (`18 passed`); public-route accessibility passed (`1 passed`). CMS public-filter backend tests remain blocked locally by missing Redis; no backend test change was needed. Event recurrence, scheduling/calendar workflow, gallery/media, revisions, SEO/metadata/redirects, branding, and production acceptance remain pending.

## D-091 - Staff LMS discussion replies

**Decision:** Add a scoped staff reply action at `POST /api/v1/lms/discussions/{id}/reply/` under the existing `lms.update` grant. Replies are allowed only on published threads in published classrooms; draft/locked threads and blank bodies are rejected. The post records the authenticated staff user as `author`, leaves `student` null, inherits the thread institution/campus, and writes an audit event. The frontend adds inline reply forms to the `/portal/teacher` and `/lms/materials` Discussions panels for published threads. This reuses the existing discussion models, permission module/verb, and scoping; it adds no model, migration, new permission verb/role/module, threaded/nested replies, attachments/reactions, moderation queue, read receipts, notifications, messaging, UAT, remote CI, deployed migrations, or production acceptance.

**Owner:** Backend / Product / Academics / LMS administrators

**Approval:** Recorded locally by owner instruction on 2026-12-14 under the next-phase continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** `backend/apps/lms/services.py` adds `create_staff_discussion_post` with published-thread/classroom, blank-body, institution/campus inheritance, and audit handling; `backend/apps/lms/api.py` adds the `reply/` action and maps it to `lms.update`. `backend/apps/lms/tests/test_lms.py` covers draft rejection, successful staff reply, post-count update, student-null authoring, locked-thread rejection, and existing scoped teacher access. `frontend/src/pages/TeacherPortalPage.tsx` and `frontend/src/pages/LmsMaterialsPage.tsx` add `lms.update`-gated reply forms plus refresh/error/notice handling; `frontend/src/test/fixtures.tsx` and `frontend/src/test/routes.test.tsx` cover both pages. Local verification (this slice): `python -m ruff check apps/lms` passed; `pytest apps/lms -q --reuse-db` passed (`11 passed`); broader `pytest apps/lms apps/portals apps/teaching -q --reuse-db` passed (`26 passed`); targeted frontend ESLint and `tsc -b` passed; split Vitest `routes` passed (`18 passed`); Vite build passed (`5.41s`); `/portal/teacher` route plus opened-details accessibility passed (`2 passed`). Full `pytest -q` remains blocked locally by missing Redis at `localhost:6379`; remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-092 - Manual quiz score review

**Decision:** Add a scoped staff action at `POST /api/v1/lms/quiz-attempts/{id}/review/` under the existing `lms.update` grant. The service accepts an integer score from `0` to the attempt `max_score`, updates `score`/`updated_by`, writes an audit event, and rejects out-of-range or missing values. The frontend adds `lms.update`-gated review forms to the `/portal/teacher` and `/lms/materials` Quiz attempts panels. This reuses the existing quiz models, permission module/verb, and institution/campus plus active-assignment scoping; it adds no model, migration, new permission verb/role/module, retakes, rubric workflow, gradebook integration, moderation, notifications, UAT, remote CI, deployed migrations, or production acceptance.

**Owner:** Backend / Product / Academics / LMS administrators

**Approval:** Recorded locally by owner instruction on 2026-12-15 under the `PROCEED TO NEXT` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** `backend/apps/lms/services.py` adds `review_quiz_attempt`; `backend/apps/lms/serializers.py` adds `QuizAttemptReviewSerializer`; `backend/apps/lms/api.py` adds the `review/` action and maps it to `lms.update`. `backend/apps/lms/tests/test_lms.py` covers out-of-range rejection, successful score override, student denial, persisted detail/portal score, and the existing attempt answer-scope assertions. `frontend/src/pages/TeacherPortalPage.tsx` and `frontend/src/pages/LmsMaterialsPage.tsx` add review forms with refresh/error/notice handling; `frontend/src/components/FormControls.tsx` gains an optional `max` input attribute; `frontend/src/test/fixtures.tsx` and `frontend/src/test/routes.test.tsx` cover both pages; `frontend/e2e/accessibility.spec.ts` disambiguates the submission-review button from the new score-review button. Local verification (this slice): `python -m ruff check apps/lms` passed; targeted quiz test passed; broader `pytest apps/lms apps/portals apps/teaching -q --reuse-db` passed (`26 passed`); full frontend ESLint and `tsc -b` passed; split Vitest `routes` passed (`18 passed`) and full Vitest passed (`28 passed`); Vite build passed (`12.50s`); `/portal/teacher` accessibility passed (`2 passed`) and `/lms/materials` accessibility passed (`1 passed`); `git diff --check` reported only expected LF/CRLF warnings. Full `pytest -q` remains blocked locally by missing Redis at `localhost:6379`; remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-093 - Discussion post moderation

**Decision:** Add `POST /api/v1/lms/discussions/{id}/posts/{post_id}/moderate/` under the existing `lms.update` grant for posts in threads already resolved by the staff visible queryset. Staff can hide or restore a post; hidden posts retain staff visibility with moderation state, are excluded from student post listings, and record `hidden_by`/`hidden_at` plus an audit event. The frontend adds hide/restore actions to the `/portal/teacher` and `/lms/materials` discussion-post panels. This reuses the existing discussion models, scopes, and permission module/verb; it adds model fields via `lms/0007_discussion_post_moderation.py` but no new permission verb/role/module, threaded replies, attachments, reactions, moderation queue/report workflow, notifications, UAT, remote CI, deployed migrations, or production acceptance.

**Owner:** Backend / Product / Academics / Moderation administrators

**Approval:** Recorded locally by owner instruction on 2026-12-15 under the `proceed to next` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** `backend/apps/lms/models.py` and `backend/apps/lms/migrations/0007_discussion_post_moderation.py` add `is_hidden`, `hidden_by`, and `hidden_at` to `DiscussionPost`; `backend/apps/lms/serializers.py` exposes moderation state and validates the `hidden` flag; `backend/apps/lms/services.py` implements scoped moderation with audit logging; `backend/apps/lms/api.py` adds the nested `moderate_post/` action mapped to `lms.update`; `backend/apps/portals/api.py` filters hidden posts from student listings. `backend/apps/lms/tests/test_lms.py` covers staff hide/restore, staff visibility of state, student exclusion, student denial, and existing discussion workflows. `frontend/src/pages/TeacherPortalPage.tsx` and `frontend/src/pages/LmsMaterialsPage.tsx` add `lms.update`-gated hide/restore actions with refresh/error/notice handling; `frontend/src/test/fixtures.tsx` and `frontend/src/test/routes.test.tsx` cover both pages. Local verification (this slice): `python -m ruff check apps/lms apps/portals` passed; `python manage.py makemigrations --check --dry-run` reported no changes; targeted discussion tests passed; broader `pytest apps/lms apps/portals apps/teaching -q --reuse-db` passed (`26 passed`); full frontend ESLint and `tsc -b` passed; full Vitest passed (`28 passed`); Vite build passed (`22.68s`); `/portal/teacher` accessibility passed (`2 passed`) and `/lms/materials` accessibility passed (`1 passed`); `git diff --check` reported only expected LF/CRLF warnings. Full `pytest -q` remains blocked locally by missing Redis at `localhost:6379`; remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-094 - CMS publication lifecycle controls

**Decision:** Add `POST /api/v1/cms/pages/{id}/unpublish/`, `POST /api/v1/cms/pages/{id}/archive/`, `POST /api/v1/cms/posts/{id}/unpublish/`, and `POST /api/v1/cms/posts/{id}/archive/` under the existing `cms.publish` grant. `unpublish` returns content to draft, `archive` moves content to archived, and both clear `published_at` and set `updated_by`. The CMS admin page exposes permission-gated unpublish/archive controls with notices for pages and posts. This reuses existing models/serializers/status choices/permission module and verb; it adds no new permission verb, role, module, model, migration, revision/approval workflow, scheduling, media/events/gallery, SEO/redirects, branding, UAT, remote CI, deployed migrations, or production acceptance.

**Owner:** Product / CMS / Communications

**Approval:** Recorded locally by owner instruction on 2026-12-15 under the `proceed to next phase` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** `backend/apps/cms/api.py` maps `unpublish` and `archive` to the `publish` verb and adds shared status-transition handling plus actions on page/post viewsets; `backend/apps/cms/tests/test_cms.py` covers admin unpublish/archive, persisted status changes, and parent-role denial. `frontend/src/pages/CmsAdminPage.tsx` adds action-gated unpublish/archive buttons with refresh/error/notice handling; `frontend/src/test/fixtures.tsx` adds lifecycle handlers and the missing admin menu-items fixture; `frontend/src/test/routes.test.tsx` covers page unpublish and post archive requests/notices. Local verification (this slice): `python -m ruff check apps/cms` passed; targeted lifecycle test passed; full CMS backend file `4 passed` with `2` pre-existing public-filter failures from missing Redis at `localhost:6379`; full frontend ESLint and `tsc -b` passed; full Vitest `29 passed`; Vite build passed (`10.63s`); public and CMS accessibility `2 passed`. `git diff --check` reported only expected LF/CRLF warnings; remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-095 - CMS review state

**Decision:** Add `review` to the `CmsPage.Status` and `CmsPost.Status` choices and expose `POST /api/v1/cms/pages/{id}/submit_for_review/` and `POST /api/v1/cms/posts/{id}/submit_for_review/` under the existing `cms.update` grant. Submitting a draft moves it to review, clears `published_at`, and sets `updated_by`; publishing remains under `cms.publish`, and public read endpoints still expose only published content. The CMS admin page adds permission-gated submit-for-review controls for drafts. This adds a status-choice migration via `cms/0002_alter_cmspage_status_alter_cmspost_status.py` but no new permission verb, role, module, revision/approval-history model, scheduled publishing, media/events/gallery, SEO/redirects, branding, UAT, remote CI, deployed migrations, or production acceptance.

**Owner:** Product / CMS / Communications

**Approval:** Recorded locally by owner instruction on 2026-12-15 under the `proceed to next` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** `backend/apps/cms/models.py` adds `REVIEW` status choices; `backend/apps/cms/migrations/0002_alter_cmspage_status_alter_cmspost_status.py` records the field changes; `backend/apps/cms/api.py` maps `submit_for_review` to `update`, renames the shared status-transition helper to cover review/draft/archived states, and adds page/post actions. `backend/apps/cms/tests/test_cms.py` covers admin submit, persisted review status, publication timestamp clearing, and parent-role denial. `frontend/src/pages/CmsAdminPage.tsx` adds `cms.update`-gated submit-for-review buttons with accessible names containing the visible label; `frontend/src/test/fixtures.tsx` and `frontend/src/test/routes.test.tsx` cover page/post review requests and notices. Local verification (this slice): `python -m ruff check apps/cms` passed; `python manage.py makemigrations --check --dry-run` reported no changes; targeted review test passed; full CMS backend file `5 passed` with `2` pre-existing public-filter failures from missing Redis at `localhost:6379`; full frontend ESLint and `tsc -b` passed; full Vitest `30 passed`; Vite build passed (`10.70s`); public and CMS accessibility `2 passed`. `git diff --check` reported only expected LF/CRLF warnings; remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-096 - CMS review decisions and lifecycle audit

**Decision:** Add `POST /api/v1/cms/pages/{id}/approve|reject/` and `POST /api/v1/cms/posts/{id}/approve|reject/` under the existing `cms.publish` grant. Both actions require `review` status and return HTTP 400 otherwise; approval publishes and sets `published_at`, while rejection returns content to draft and clears `published_at`. All page/post lifecycle transitions now write audit events through `apps.audit.services.log_event` with from/to status, slug, title, actor, institution/campus scope, and request metadata. The CMS admin page exposes `cms.publish`-gated approve/reject controls with accessible names containing the visible label and notices for pages and posts. This reuses existing models, serializers, status choices, permission module/verb, migration, and public published-filtering; it adds no new permission verb, role, module, model, migration, revision/approval-history model, scheduled publishing, media/events/gallery, SEO/redirects, branding, UAT, remote CI, deployed migrations, or production acceptance.

**Owner:** Product / CMS / Communications

**Approval:** Recorded locally by owner instruction on 2026-12-15 under the `let's proceed to next` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** `backend/apps/cms/api.py` maps `approve` and `reject` to `publish`, adds review-state guards, consolidates lifecycle transitions through a shared helper, and logs `cms.page.*`/`cms.post.*` audit actions. `backend/apps/cms/tests/test_cms.py` covers admin approval/rejection, persisted status and publication timestamp changes, 400 non-review guards, audit entries, and parent-role denial. `frontend/src/pages/CmsAdminPage.tsx` adds review-only approve/reject buttons with refresh/error/notice handling; `frontend/src/test/fixtures.tsx`, `frontend/src/test/routes.test.tsx`, and `frontend/e2e/fixtures.ts` add review rows, action handlers, and route coverage. Local verification (this slice): `python -m ruff check apps/cms` passed; `python manage.py makemigrations --check --dry-run` reported no changes; targeted review-decision test passed; full CMS backend file `6 passed` with `2` pre-existing public-filter failures from missing Redis at `localhost:6379`; targeted frontend ESLint and `tsc -b` passed; full Vitest `31 passed`; Vite build passed (`9.49s`); public and CMS accessibility `2 passed`. `git diff --check` reported only expected LF/CRLF warnings; remote CI, deployed migrations, UAT, and production acceptance remain pending.

## D-097 - CMS lifecycle history

**Decision:** Add `GET /api/v1/cms/pages/{id}/history/` and `GET /api/v1/cms/posts/{id}/history/` under the existing `cms.view` grant. Each response reads `AuditLog` entries scoped to the object's institution, target type, and target id, ordered newest first, and returns action, actor email, change summary, reason, and timestamps. The CMS admin page adds a permission-gated lifecycle-history panel for pages and posts. This is lifecycle-event history backed by existing audit entries, not content revision snapshots; it adds no new permission verb, role, module, model, migration, scheduled publishing, media/events/gallery, SEO/redirects, branding, UAT, remote CI, deployed migrations, or production acceptance.

**Owner:** Product / CMS / Communications

**Approval:** Recorded locally by owner instruction on 2026-12-15 under the `commit, push and proceed to next` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** `backend/apps/cms/api.py` imports `AuditLog`, adds `CmsHistorySerializer`, maps `history` to `view`, and scopes the read to `target_type=type(obj).__name__`, `target_id=str(obj.id)`, and `obj.institution_id`. `backend/apps/cms/tests/test_cms.py` covers page/post lifecycle histories, actor/change metadata, ordering inputs, and parent-role denial. `frontend/src/pages/CmsAdminPage.tsx` adds History buttons and a Lifecycle history table; `frontend/src/test/fixtures.tsx`, `frontend/src/test/routes.test.tsx`, and `frontend/e2e/fixtures.ts` add history fixtures, route coverage, and a plain-array Playwright handler. Local verification (this slice): `python -m ruff check apps/cms` passed; targeted history test passed; full CMS backend file `7 passed` with `2` pre-existing public-filter failures from missing Redis at `localhost:6379`; full frontend ESLint and `tsc -b` passed; full Vitest `32 passed`; Vite build passed (`6.49s`); Playwright `21 passed`, including `/cms/pages` accessibility; `git diff --check` reported only expected LF/CRLF warnings. Full content revision snapshots, scheduled publishing, media, events/gallery, SEO/redirects, branding, deployed migrations, UAT, remote CI, and production acceptance remain pending.

## D-098 - CMS content revision snapshots

**Decision:** Add `CmsPageRevision` and `CmsPostRevision` snapshot models and `GET /api/v1/cms/pages/{id}/revisions/` and `GET /api/v1/cms/posts/{id}/revisions/` under the existing `cms.view` grant. A scoped revision snapshot is created on page/post create, update, and lifecycle transitions (submit/publish/approve/reject/unpublish/archive), storing version, author, timestamp, and content/status fields including published/event metadata. The CMS admin page adds a permission-gated content-revisions panel for pages and posts. This provides revision history snapshots, not restore/compare, scheduled publishing, media/events/gallery, SEO/redirects, branding, UAT, remote CI, deployed migrations, or production acceptance.

**Owner:** Product / CMS / Communications

**Approval:** Recorded locally by owner instruction on 2026-12-15 under the `proceed to next` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** `backend/apps/cms/models.py` adds revision models; `backend/apps/cms/migrations/0003_cmspagerevision_cmspostrevision.py` creates them. `backend/apps/cms/api.py` snapshots on create/update/lifecycle transitions and exposes scoped `revisions` actions mapped to `view`. `backend/apps/cms/tests/test_cms.py` covers create/update/lifecycle snapshots, scoped reads, ordering, and parent-role denial. `frontend/src/pages/CmsAdminPage.tsx` adds Revisions buttons/panel; fixtures and route tests cover revision payloads. Local verification (this slice): `python -m ruff check apps/cms` passed; migration check no changes after generation; targeted revision test passed; full CMS backend file `8 passed` with `2` pre-existing public-filter failures from missing Redis at `localhost:6379`; frontend ESLint/`tsc`/build clean; full Vitest `33 passed`. `git diff --check` reported only expected LF/CRLF warnings. Revision restore/compare, scheduled publishing, media, events/gallery, SEO/redirects, branding, deployed migrations, UAT, remote CI, and production acceptance remain pending.

## D-099 - CMS revision restore

**Decision:** Add `POST /api/v1/cms/pages/{id}/revisions/{revision_id}/restore/` and `POST /api/v1/cms/posts/{id}/revisions/{revision_id}/restore/` under the existing `cms.update` grant. Restore resolves only a revision belonging to the same institution and target object, applies the stored snapshot to the live page/post, writes a `*.revision_restored` audit event, and creates a new revision snapshot of the restored state. The CMS admin revisions panel adds a `cms.update`-gated Restore action. This adds no new permission verb, role, module, model, migration, revision compare UI, scheduled publishing, media/events/gallery, SEO/redirects, branding, UAT, remote CI, deployed migrations, or production acceptance.

**Owner:** Product / CMS / Communications

**Approval:** Recorded locally by owner instruction on 2026-12-15 under the `proceed to next` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** `backend/apps/cms/api.py` maps `restore_revision` to `update`, applies scoped snapshots, logs restore audit events, and snapshots the restored state. `backend/apps/cms/tests/test_cms.py` covers page/post restore, new revision creation, restore audit event, and parent-role denial. `frontend/src/pages/CmsAdminPage.tsx` adds restore controls in the revisions panel; fixtures and route tests cover the restore request/notice. Local verification (this slice): `python -m ruff check apps/cms` passed; targeted restore/revisions tests passed; frontend ESLint/`tsc` clean; targeted Vitest routes passed. Revision compare, scheduled publishing, media, events/gallery, SEO/redirects, branding, deployed migrations, UAT, remote CI, and production acceptance remain pending.

## D-100 - CMS revision compare

**Decision:** Add a frontend-only revision compare view in the CMS admin revisions panel. Users can select two loaded revision snapshots for the same page/post and see changed snapshot fields (title/slug/status/body/excerpt/kind/event_date/published_at/is_public). This uses the existing scoped `GET /api/v1/cms/pages|posts/{id}/revisions/` payload and adds no backend endpoint, permission verb, role, module, model, migration, restore-flow change, scheduled publishing, media/events/gallery, SEO/redirects, branding, UAT, remote CI, deployed migrations, or production acceptance.

**Owner:** Product / CMS / Communications

**Approval:** Recorded locally by owner instruction on 2026-12-15 under the `proceed to next` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** `frontend/src/pages/CmsAdminPage.tsx` adds compare selectors and a field-diff table within the existing revisions panel; `frontend/src/test/routes.test.tsx` asserts compare controls and changed-field rendering. Local verification (this slice): frontend ESLint/`tsc` clean, targeted Vitest routes passed, full Vitest passed, Vite build passed. Backend unchanged. Scheduled publishing, media, events/gallery, SEO/redirects, branding, UAT, remote CI, deployed migrations, and production acceptance remain pending.

## D-101 - CMS scheduled publishing

**Decision:** Add `scheduled` status and nullable `scheduled_publish_at` to `CmsPage` and `CmsPost`. `POST /api/v1/cms/pages|posts/{id}/schedule/` accepts a future `scheduled_publish_at` for draft/review/scheduled content, clears `published_at`, writes a lifecycle audit event, and creates a revision snapshot. `POST /api/v1/cms/pages|posts/{id}/cancel_schedule/` returns scheduled content to draft and also writes an audit event and revision snapshot. Both actions use the existing `cms.publish` grant; no new permission verb or role is introduced. Public read endpoints remain published-only, so scheduled content is not exposed before publication. Celery beat may run `cms.publish_due_content` every `CMS_SCHEDULED_PUBLISH_INTERVAL_MINUTES` (default 5) when `CMS_SCHEDULED_PUBLISH_ENABLED` is true; the task publishes due items with an audit event and revision snapshot. The admin page adds schedule/cancel controls, a scheduled-time column, and a datetime-local scheduling panel. No media/events/gallery workflow, SEO/redirects, branding, deployed worker/beat evidence, UAT, remote CI, deployed migrations, or production acceptance is claimed.

**Owner:** Product / CMS / Communications

**Approval:** Recorded locally by owner instruction on 2026-12-16 under the `Continue if you have next steps` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** `backend/apps/cms/models.py`, `backend/apps/cms/api.py`, `backend/apps/cms/services.py`, `backend/apps/cms/tasks.py`, `backend/config/settings.py`, and `backend/apps/cms/migrations/0004_scheduled_publishing.py` implement the backend slice. `frontend/src/pages/CmsAdminPage.tsx`, `frontend/src/test/fixtures.tsx`, `frontend/src/test/routes.test.tsx`, and `frontend/e2e/fixtures.ts` cover the admin UI. Local verification (this slice): `python -m ruff check apps/cms config/settings.py` passed; targeted schedule/task/beat tests passed; the full CMS backend file reported `12 passed` with `2` pre-existing public-filter failures from missing Redis at `localhost:6379`; frontend ESLint/`tsc` clean; split Vitest `routes` (`25`), `permissions` (`7`), and `workflows` (`3`) passed; Vite build passed; `/cms/pages` accessibility passed; `git diff --check` reported only expected LF/CRLF warnings. `makemigrations cms --check --dry-run --noinput --skip-checks` remains locally blocked by the BOM-prefixed `.env` line and timeout, so `0004_scheduled_publishing.py` was authored manually. UAT, remote CI, deployed migrations, deployed worker/beat execution, and production acceptance remain pending.

## D-102 - CMS content preview

**Decision:** Add a frontend-only content preview panel to `/cms/pages`. Users with existing `cms.view` access can preview the currently loaded page or post row, including title, slug, status, body, excerpt, post kind, event date, visibility, and scheduled time. This is a staff-side preview of loaded admin list data, not a published public rendering, WYSIWYG editor, draft-specific API, media/gallery preview, SEO/redirects/branding workflow, backend change, permission change, UAT, remote CI, deployed migration, or production acceptance.

**Owner:** Product / CMS / Communications

**Approval:** Recorded locally by owner instruction on 2026-12-16 under the `Continue if you have next steps` continuation instruction. Development foundation only; no production acceptance is implied.

**Evidence boundary:** `frontend/src/pages/CmsAdminPage.tsx` adds Preview actions and a closable Content preview panel; `frontend/src/test/routes.test.tsx` covers page/post preview and close behavior. No backend or e2e fixture changes were required. Local verification (this slice): frontend ESLint/`tsc` clean, targeted Vitest `routes` passed (`26`), Vite build passed, and `/cms/pages` accessibility passed. Full Vitest remains flaky locally with worker startup timeouts; split runs are the stable verification path. Media/events/gallery, SEO/metadata/redirects, branding, UAT, remote CI, deployed migrations, and production acceptance remain pending.

## D-103 - CMS SEO metadata and redirects

- **Date:** 2026-12-17
- **Status:** Accepted
- **Context:** CMS still lacked basic SEO metadata and slug/URL redirect management from the master spec. The smallest safe slice is metadata fields plus admin-managed internal redirects.
- **Decision:** Add SEO/OG fields to `CmsPage`/`CmsPost` and `CmsRedirect` (`from_path` -> `to_path`, permanent/temporary) under the existing CMS admin permission boundary (`cms.view` read, `cms.create/update` for writes, no new permission verb). Public CMS payloads expose SEO metadata; public redirect lookup resolves a path to a target path (frontend lookup, no server-side rewrite). `/cms/pages` adds SEO inputs and a Redirects panel. Redirect validation requires absolute internal paths and prevents self-targets.
- **Consequence:** Staff can manage basic SEO and internal redirects without changing public visibility rules. Revision snapshots now include SEO fields. External search-console/sitemap/analytics and media-based OG assets remain pending.
- **Verification:** `python -m ruff check apps/cms config/settings.py` passed. Targeted backend `pytest apps/cms/tests/test_cms.py -q -p no:cacheprovider --reuse-db -k "seo or redirect"` passed (`4 passed`). Frontend ESLint passed, `tsc -b` passed, targeted Vitest `routes` passed (`27`), Vite build passed.

## D-104 - CMS menu item management

- **Date:** 2026-12-17
- **Status:** Accepted
- **Context:** CMS menu items could be created/listed but not edited/deleted from the admin UI, leaving a small gap in the menu-management slice.
- **Decision:** Add menu-item edit/delete controls to `/cms/pages` using existing CMS endpoints and permission boundaries (`cms.update` for edit; `cms.publish`-gated UI delete action, backend remains `cms.delete_or_archive`). Frontend-only; no backend/API/permission/model/migration change.
- **Consequence:** Staff can maintain menu items without API workarounds. Full menu ordering/placement workflows and broader CMS scope remain pending.
- **Verification:** Frontend ESLint passed, `tsc -b` passed, targeted Vitest `routes` passed (`28`).

## D-105 - CMS redirect edit management

- **Date:** 2026-12-17
- **Status:** Accepted
- **Context:** Redirects could be created/deleted but not edited from the admin UI, making path corrections require delete/recreate.
- **Decision:** Add redirect edit controls to `/cms/pages` using the existing redirect PATCH endpoint and existing permission boundaries (`cms.update` for edit; `cms.publish`-gated UI delete action remains, backend enforces `delete_or_archive`). Frontend-only; no backend/API/permission/model/migration change.
- **Consequence:** Staff can correct redirect targets/paths safely in place. External sitemap/search-console and bulk redirect tooling remain pending.
- **Verification:** Frontend ESLint passed, `tsc -b` passed, targeted Vitest `routes` passed (`28`).

## D-106 - CMS page/post editing

- **Date:** 2026-12-17
- **Status:** Accepted
- **Context:** CMS pages/posts could be created and transitioned but not edited from the admin UI, forcing API/manual fixes for content corrections.
- **Decision:** Add page/post edit controls to `/cms/pages` using existing PATCH endpoints under existing `cms.update` permission. Frontend-only; no backend/API/permission/model/migration change.
- **Consequence:** Staff can correct page/post content and SEO fields in place while existing review/publish/schedule flows remain unchanged. Rich media/editor and broader CMS workflows remain pending.
- **Verification:** Frontend ESLint passed, `tsc -b` passed, targeted Vitest `routes` passed (`29`).

## D-107 - Public CMS sitemap

- **Date:** 2026-12-17
- **Status:** Accepted
- **Context:** Published public CMS content had no machine-readable sitemap for discovery, while search-console submission remains an external operational step.
- **Decision:** Add anonymous `GET /api/v1/cms/public/sitemap/` returning XML for published public pages and published posts, with optional `institution` scoping, `lastmod` from publish times, existing public throttling, and a `CMS_PUBLIC_SITE_URL` setting for canonical frontend base URLs (falling back to the request host). No new permission verb, role, model, or migration is introduced.
- **Consequence:** Search engines can discover published public URLs once the sitemap is submitted or fetched; drafts, private pages, archived content, and ERP-private data remain excluded. Media, events/gallery, branding, and external search-console automation remain pending.
- **Verification:** Backend ruff clean, targeted sitemap tests `2 passed`, full CMS backend file `18 passed` with `2` pre-existing Redis-dependent public-filter failures.

## D-108 - Public CMS RSS feed

- **Date:** 2026-12-17
- **Status:** Accepted
- **Context:** Published CMS posts had no machine-readable feed for subscribers/aggregators.
- **Decision:** Add anonymous `GET /api/v1/cms/public/feed/` returning RSS XML for published posts, with optional `institution` scoping, canonical public URLs, and existing public throttling. No new permission verb, role, model, or migration is introduced.
- **Consequence:** Public posts can be syndicated/discovered via RSS; drafts and unpublished content remain excluded. External feed submission automation and richer CMS workflows remain pending.
- **Verification:** Backend ruff clean, targeted sitemap/feed tests `3 passed`, full CMS backend file `19 passed` with `2` pre-existing Redis-dependent public-filter failures.

## D-109 - Public CMS robots and discovery metadata

- **Date:** 2026-12-18
- **Status:** Accepted
- **Context:** Public sitemap and RSS endpoints existed, but crawlers and visitors had no robots guidance or in-app discovery metadata for those endpoints.
- **Decision:** Add anonymous, public-rate-throttled `GET /robots.txt` with a sitemap directive and advisory disallows for admin/private API paths. Add sitemap/RSS `<link>` metadata and visible discovery links to `/public/site` using the configured API base URL and optional `institution` scoping. No new permission verb, role, module, model, or migration is introduced.
- **Consequence:** Crawlers and visitors can discover public sitemap/feed endpoints while private ERP/admin paths are advisory-disallowed; server-side authorization remains authoritative. External search-console/feed submission automation, media/events/gallery, branding, UAT, remote CI, and production acceptance remain pending.
- **Verification:** Backend ruff clean, targeted sitemap/feed/robots tests `5 passed`, full CMS backend file `21 passed` with `2` pre-existing Redis-dependent public-filter failures, frontend ESLint and `tsc -b` clean, targeted Vitest `routes` `30 passed`.

## D-110 - Local CMS media library foundation

- **Date:** 2026-12-18
- **Status:** Accepted
- **Context:** CMS scope requires staff upload and management of images/documents; no local media asset record or admin upload workflow existed.
- **Decision:** Add `CmsMediaAsset` with a private-storage `FileField`, original filename/content type/size metadata, institution/audit bases, and manual `cms/0006_cmsmediaasset.py` migration. Add scoped list/create/delete API endpoints using existing CMS `view`/`create`/`delete_or_archive` grants, `prepare_document_upload`, `scan_document`, and audit events. `/cms/pages` adds a media upload form and media list with publish-gated delete; no new frontend permission verb is introduced.
- **Consequence:** Staff can upload allowed PDF/image/document types and list/delete institution-scoped assets; serialized responses do not expose stored file paths or URLs. Malware-scan hook state is audit metadata only. Public media serving, reuse in pages/posts, events/gallery, branding, production storage policy, UAT, remote CI, and production acceptance remain pending.
- **Verification:** Backend ruff clean, targeted CMS media tests `3 passed`, full CMS backend file `24 passed` with `2` pre-existing Redis-dependent public-filter failures, frontend ESLint and `tsc -b` clean, targeted Vitest `routes` `31 passed`.

## D-111 - CMS homepage sections

- **Date:** 2026-12-21
- **Status:** Accepted
- **Context:** CMS scope includes configurable homepage sections, but no model/API/UI existed.
- **Decision:** Add institution-scoped `CmsHomeSection` (title/body/link/order/public/active) with manual `cms/0007_cmshomesection.py`, admin CRUD under existing CMS verbs, and anonymous public read endpoint `GET /api/v1/cms/public/home-sections/`. `/cms/pages` adds homepage-section management; `/public/site` renders published active sections.
- **Consequence:** Staff can configure public homepage sections without exposing private data. Rich layout/branding/media embedding and full homepage builder remain pending.
- **Verification:** Backend ruff clean, targeted homepage-section tests `2 passed`, full CMS backend file `26 passed` with `2` pre-existing Redis-dependent public-filter failures, frontend ESLint and `tsc -b` clean, targeted Vitest `routes` `32 passed`.

## D-112 - Public CMS news/events/announcements sections

- **Date:** 2026-12-21
- **Status:** Accepted
- **Context:** CMS scope includes news, announcements, and events, but the public site rendered posts as one generic list.
- **Decision:** Split `/public/site` published posts into News, Events (event-date ordered), and Announcements sections using existing public post payload (`kind`, `event_date`); keep backend/API/permissions unchanged.
- **Consequence:** Public users can browse published news/events/announcements separately without exposing private data. Dedicated calendar/gallery/archive pages and richer event workflows remain pending.
- **Verification:** Frontend ESLint and `tsc -b` clean; targeted Vitest `routes` `32 passed`.

## D-113 - Public CMS media gallery foundation

- **Date:** 2026-12-22
- **Status:** Accepted
- **Context:** D-110 stored uploaded CMS media in private storage, but the public site had no approved way to display images.
- **Decision:** Add `CmsMediaAsset.is_public` and `alt_text` via manual `cms/0008_cmsmediaasset_public_fields.py`, support scoped `PATCH /api/v1/cms/media/{id}/` under `cms.update` with visibility-change auditing, and expose anonymous `GET /api/v1/cms/public/media/` plus `GET /api/v1/cms/public/media/{id}/content/` for `is_public` `image/png`/`image/jpeg` assets only. Public responses contain approved fields (`id`, `title`, `alt_text`, `content_type`, `src`) and stream private-storage files via `FileResponse` with `nosniff` and cache headers; `robots.txt` disallows `/api/v1/cms/public/media/`. `/cms/pages` manages public/alt-text fields; `/public/site` renders the public gallery.
- **Consequence:** Staff can publish approved images without exposing private storage paths or non-image/document assets. Reuse of media inside page/post content, full gallery/calendar/branding workflows, production storage policy, UAT, remote CI, and production acceptance remain pending.
- **Verification:** Backend ruff clean, targeted CMS media tests `5 passed`, full CMS backend file `28 passed` with `2` pre-existing Redis-dependent public-filter failures, `manage.py check` clean with known BOM env warning, frontend ESLint and `tsc -b` clean, targeted Vitest `routes` `32 passed` (`vmThreads` fallback after repeated threads/forks worker-start timeouts).

## D-114 - Approved featured public media on CMS pages/posts

- **Date:** 2026-12-22
- **Status:** Accepted
- **Context:** D-113 exposed an approved public media gallery, but pages and posts had no way to reuse a public image as a featured visual.
- **Decision:** Add `CmsPage.featured_media` and `CmsPost.featured_media` FKs to `CmsMediaAsset` with manual `cms/0009_cmspage_featured_media_cmspost_featured_media.py`. Admin serializers scope the media queryset by institution and validate that non-null featured media belongs to the same institution and is an `is_public` `image/png`/`image/jpeg` asset; revision snapshots include `featured_media_id`. Anonymous public `/api/v1/cms/public/pages/` and `/api/v1/cms/public/posts/` expose only approved public-media fields via `public_media_payload`, returning `None` for private, foreign-institution, or non-image targets. `/cms/pages` adds featured-media selects and `/public/site` renders featured images with `API_BASE_URL`-prefixed `src`.
- **Consequence:** Staff can reuse approved public images without exposing private storage paths or private/non-image assets. Inline rich-content media embedding, full gallery/branding workflows, production storage policy, UAT, remote CI, and production acceptance remain pending.
- **Verification:** Backend ruff clean, targeted featured-media tests `2 passed`, full CMS backend file `30 passed` with `2` pre-existing Redis-dependent public-filter failures, `manage.py check` clean with known BOM env warning, frontend ESLint and `tsc -b` clean, targeted Vitest `routes` `32 passed` (`vmThreads` fallback).

## D-115 - Public CMS events calendar month view

- **Date:** 2026-12-22
- **Status:** Accepted
- **Context:** D-112 split published posts into News, Events, and Announcements, but the public site still showed events only as a date-ordered list rather than a calendar.
- **Decision:** Add a Calendar panel to `/public/site` built from already-published `kind=event` posts with valid `event_date`. The panel renders a Sunday-first month grid defaulting to the earliest event month, Previous/Next month controls, and in-cell event links to anchored event cards; months with no dated events show an explicit empty message. No backend, API, permission, model, or migration change is introduced.
- **Consequence:** Public visitors can browse scheduled events by calendar date using only approved public post fields. Dedicated calendar/gallery pages, event recurrence, full gallery/branding workflows, production storage policy, UAT, remote CI, and production acceptance remain pending.
- **Verification:** Frontend ESLint and `tsc -b` clean; targeted Vitest `routes` `32 passed` (`vmThreads` fallback).

## D-116 - Dedicated public CMS events and gallery pages

- **Date:** 2026-12-23
- **Status:** Accepted
- **Context:** D-115 added a calendar month view and D-113/D-114 exposed approved public images, but the public site still exposed them only inside the mixed `/public/site` page.
- **Decision:** Add dedicated `/public/events` and `/public/gallery` routes that reuse `PublicSitePage` with a focus mode and the same approved public CMS payloads. `/public/events` renders the Calendar and Events sections; `/public/gallery` renders approved public images. No backend, API, permission, model, or migration change is introduced.
- **Consequence:** Public visitors can navigate to dedicated events/calendar and gallery pages without exposing private data. Event recurrence, full gallery/branding workflows, production storage policy, UAT, remote CI, and production acceptance remain pending.
- **Verification:** Frontend ESLint and `tsc -b` clean; targeted Vitest `routes` `34 passed` (`vmThreads` fallback).

## D-117 - Public CMS discovery navigation links

- **Date:** 2026-12-23
- **Status:** Accepted
- **Context:** D-116 added dedicated public events and gallery routes, but discovery/navigation between public site, events, and gallery was not exposed in the public UI.
- **Decision:** Add context-appropriate discovery links on `/public/site`, `/public/events`, and `/public/gallery` for public site home, events calendar, and gallery, preserving the optional `institution` query; keep sitemap/RSS links unchanged. No backend, API, permission, model, or migration change is introduced.
- **Consequence:** Public visitors can navigate between approved public CMS pages without exposing private data. Event recurrence, full gallery/branding workflows, production storage policy, UAT, remote CI, and production acceptance remain pending.
- **Verification:** Targeted ESLint and `tsc -b` clean; targeted Vitest `routes` `34 passed` (`vmThreads` fallback).

## D-118 - Safe public CMS navigation links

- **Date:** 2026-12-24
- **Status:** Accepted
- **Context:** D-117 added public discovery navigation links, but `CmsMenuItem.url` and `CmsHomeSection.link_url` had no URL scheme validation and `/public/site` rendered stored link URLs directly in `<a href>`, allowing unsafe schemes such as `javascript:` or `data:` if entered by a CMS editor.
- **Decision:** Add `validate_public_link` in `backend/apps/cms/api.py` and use it in `CmsMenuItemSerializer.validate_url` and `CmsHomeSectionSerializer.validate_link_url` (relative paths starting with a single `/` excluding backslashes, or `http(s)` absolute URLs; blank allowed only for homepage section links). Add `safePublicHref` in `frontend/src/pages/PublicSitePage.tsx` to render safe internal links (preserving optional `institution` query and routing non-public relative paths through the existing redirect lookup), `http(s)` links, or plain text for unsafe values. No new permission verb, role, module, model, or migration is introduced.
- **Consequence:** Public menu and homepage-section links cannot execute unsafe URL schemes, while approved relative and `http(s)` links remain usable. Event recurrence, full gallery/branding workflows, production storage policy, UAT, remote CI, and production acceptance remain pending.
- **Verification:** Backend ruff clean; targeted `test_cms_navigation_links_reject_unsafe_schemes` `1 passed`; full CMS backend file `31 passed` with `2` pre-existing Redis failures; `manage.py check` clean with known BOM warning; frontend ESLint and `tsc -b` clean; targeted Vitest `routes` `35 passed` (`vmThreads` fallback).

## D-119 - Approved public CMS PDF documents

- **Date:** 2026-12-24
- **Status:** Accepted
- **Context:** D-113 exposed only `is_public` `image/png`/`image/jpeg` assets, so already-uploaded approved PDF policies/handbooks could not be downloaded from the public website despite Phase 6 scope for policies and downloadable documents.
- **Decision:** Split approved public asset types in `backend/apps/cms/api.py` into `PUBLIC_IMAGE_CONTENT_TYPES` (`image/png`, `image/jpeg`) and `PUBLIC_DOCUMENT_CONTENT_TYPES` (`application/pdf`) with union `PUBLIC_MEDIA_CONTENT_TYPES`. Anonymous `/api/v1/cms/public/media/` and `.../content/` remain published-only, institution-scoped, and throttled; PDF responses force safe attachment filename sanitization, `Content-Security-Policy: sandbox`, and `X-Content-Type-Options: nosniff`. Featured page/post media validation remains image-only. `/public/site` and `/public/gallery` render approved images in Gallery and PDFs as `download` links in a Documents panel; `/public/events` shows neither. No new permission verb, role, module, model, or migration is introduced.
- **Consequence:** Editors can publish approved downloadable PDF documents without exposing private documents or unsafe inline rendering. Inline rich-content media embedding, full gallery/branding workflows, production storage policy, UAT, remote CI, and production acceptance remain pending.
- **Verification:** Backend ruff clean; targeted public/featured media tests `3 passed`; full CMS backend file `31 passed` with `2` pre-existing Redis failures; `manage.py check` clean with known BOM warning; frontend ESLint and `tsc -b` clean; targeted Vitest `routes` `35 passed` (`vmThreads` fallback).
