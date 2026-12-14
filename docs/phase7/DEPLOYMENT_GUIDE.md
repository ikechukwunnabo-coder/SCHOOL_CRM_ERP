# Phase 7 Deployment Guide

**Status:** dev/CI instructions documented; staging/production template **pending approval**.  
**Last updated:** 2026-11-27  
**Production acceptance:** not accepted. This guide is a packaging document; it does not implement infrastructure or change CI/settings.

## 1. Environments

| Environment | Purpose | Data | Access | Status |
|---|---|---|---|---|
| Development (local) | Feature development and local validation | Synthetic/seed only | Developers | Documented from `README.md` |
| CI/Test | Automated backend/frontend checks | Ephemeral test fixtures | CI system | Documented from `.github/workflows/ci.yml` |
| Staging | UAT, integration/sandbox providers | Sanitized/synthetic; no shared production secrets | Authorized testers/ops | Template pending approval |
| Production | Live operation | Real institutional data | Authorized ops/admins only | Template pending approval; not implemented |

## 2. Required environment groups

Values come from `.env.example` and `backend/config/settings.py`. Use placeholders only in the repository; staging/production values must come from an approved secret source, which is not yet implemented.

| Group | Representative variables | Notes |
|---|---|---|
| Core Django | `DJANGO_ENV`, `DJANGO_DEBUG`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` | Production must not use insecure defaults/fallbacks. |
| Database | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`, `DATABASE_URL` | Compose uses `DJANGO_ENV=docker` and `POSTGRES_HOST=db`; non-docker uses `DATABASE_URL` when set. |
| Redis/Celery | `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`, `CELERY_TASK_ALWAYS_EAGER`, `CELERY_TASK_ACKS_LATE`, `CELERY_WORKER_PREFETCH_MULTIPLIER`, `CELERY_BEAT_SCHEDULE_FILENAME` | Worker pool/sizing is not approved for production. |
| CORS/frontend | `CORS_ALLOWED_ORIGINS`, `FRONTEND_URL`, `VITE_API_BASE_URL` | Restrict origins explicitly per environment. |
| Security/TLS cookies | `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_SSL_REDIRECT` | Dev defaults are false; config gate must fail insecure staging/production values. |
| Storage/documents | `STORAGE_BACKEND`, `PRIVATE_MEDIA_ROOT`, `PUBLIC_MEDIA_ROOT`, `AWS_PRIVATE_STORAGE_BUCKET`, `AWS_PRIVATE_STORAGE_LOCATION`, `AWS_S3_REGION_NAME`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_S3_ENDPOINT_URL`, `DOCUMENT_UPLOAD_MAX_BYTES`, `DOCUMENT_MALWARE_SCAN_HOOK`, `TRANSCRIPT_VERIFICATION_BASE_URL` | Keep private and public media separated; production bucket policy/encryption pending. |
| Email | `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL` | Dev uses console backend. |
| Providers | `PAYMENT_PROVIDER`, `PAYMENT_FLUTTERWAVE_PUBLIC_KEY`, `PAYMENT_FLUTTERWAVE_SECRET_KEY`, `PAYMENT_FLUTTERWAVE_WEBHOOK_SECRET_HASH`, `PAYMENT_FLUTTERWAVE_BASE_URL`, `PAYMENT_WEBHOOK_SECRET_MOCK`, `SMS_PROVIDER`, `SMS_API_KEY`, `SMS_SENDER_ID` | Rotate exposed test keys; provider go-live pending. |
| Finance posting | `FINANCE_POSTING_ENABLED`, `FINANCE_CASH_ACCOUNT_CODE`, `FINANCE_INCOME_ACCOUNT_CODE` | Posting disabled by default; approval required before enabling. |
| Institution defaults | `DEFAULT_TIME_ZONE`, `DEFAULT_LANGUAGE_CODE`, `DEFAULT_CURRENCY`, `DEFAULT_DATE_FORMAT` | Baseline `Africa/Lagos`, `en-ng`, `NGN`, `DD/MM/YYYY`. |
| Domain tuning (as applicable) | `TEACHING_DEFAULT_WORKLOAD_MAX_HOURS`, `EXAMINATIONS_DEFAULT_GRADING_SCALE_*`, `EXAMINATIONS_DEFAULT_GRADING_POLICY_*`, `EXAMINATIONS_DEFAULT_PASS_MARK` | Present in `backend/config/settings.py`; record approved institutional values. |

## 3. Development setup

From the repository root (`README.md:28-39`):

1. Copy env: `Copy-Item .env.example .env` and adjust local values.
2. Start services when Docker daemon is available: `docker compose up -d --build backend celery celery_beat`. Add `frontend` for the dev UI.
3. Backend (manual alternative): activate `school_erp_venv`, run `pip install -r backend/requirements.txt`, then `python manage.py migrate` and `python manage.py runserver`.
4. Frontend (manual alternative): `cd frontend; npm install; npm run dev`.

Local validation commands from `README.md`:

- `ruff check apps config`
- `bandit -r apps config -ll --config bandit.yaml`
- `pip-audit -r requirements.txt`
- `python manage.py check`
- `python manage.py makemigrations --check --dry-run`
- `pytest -q`
- `python manage.py verify_runtime`
- `python manage.py verify_audit_chain`

## 4. CI checks

Current automated checks (`.github/workflows/ci.yml`):

| Side | Commands |
|---|---|
| Backend | `ruff check apps config`; `bandit -r apps config -ll --config bandit.yaml`; `pip-audit -r requirements.txt`; `python manage.py check`; `python manage.py makemigrations --check --dry-run`; `python manage.py migrate --noinput`; `pytest -q`; `python manage.py verify_runtime`; `python manage.py verify_audit_chain` |
| Frontend | `npm ci`; `npm run lint`; `npm run build`; `npm test --if-present`; `npx playwright install --with-deps chromium`; `npm run test:e2e` |
| Configuration gate | `python manage.py verify_deployment_config --environment ci` |

The `--environment ci` profile validates minimal CI config only. It must not be used as evidence that staging/production configuration is safe.

## 5. Staging / production template (pending approval)

Do not execute this template as a production deployment until platform, region, secrets source, TLS, storage, sizing, and approvers are recorded.

1. **Preconditions**
   - Approved release tag/artifact from pinned dependencies and lockfiles.
   - Approved environment inventory and secret source; no secrets committed.
   - Recent verified backup and reviewed migration plan (`docs/phase7/runbooks/BACKUP.md`).
   - Rollback owner and plan recorded (`docs/phase7/runbooks/ROLLBACK.md`).
   - Configuration gate passes: `python manage.py verify_deployment_config --environment staging` or `--environment production`.
2. **Build**
   - Backend image built from `backend/Dockerfile` with pinned `backend/requirements.txt`.
   - Frontend static build: `cd frontend && npm ci && npm run build` (serve `frontend/dist` via the approved static host/reverse proxy).
3. **Database and static assets**
   - `python manage.py migrate --noinput`
   - `python manage.py collectstatic --noinput`
4. **Application targets**
   - Web/Gunicorn target: `gunicorn config.wsgi:application --bind 0.0.0.0:8000` behind the approved TLS-terminating proxy.
   - Celery worker target: `celery -A config worker -l info --pool=<approved-pool> <approved-sizing-flags>`.
   - Celery beat target: `celery -A config beat -l info` with a durable schedule path.
5. **Verification**
   - Run `python manage.py verify_deployment_config --environment <env>` again against the deployed config source.
   - Run `python manage.py verify_runtime` and `python manage.py verify_audit_chain`.
   - Confirm `/api/v1/health/` returns HTTP 200 with `database: ok` and `cache: ok`; HTTP 503 with `status: degraded` is a dependency failure signal (D-038).
   - Execute route-level smoke checks from `docs/phase7/guides/ADMIN_GUIDE.md` and `docs/phase7/guides/USER_GUIDE.md`.
   - Record deploy owner, timestamp, artifact digest/tag, migration result, and evidence links.

## 6. Compute orchestration boundary

- `docker-compose.yml` remains a **local/dev** runtime only. It is not a production orchestration manifest.
- The local Compose worker uses `--pool=solo` because prefork hung in the local Docker Desktop/WSL2 validation environment (`README.md:42`).
- Production worker concurrency/prefork sizing remains pending and must be set from load-test and capacity evidence, not copied from Compose.
- Unexecuted production templates are packaged in `infrastructure/production/`: `docker-compose.prod.yml.example`, `.env.production.example`, and `nginx.conf.example`.
- Health-probe and alert templates are packaged in `infrastructure/monitoring/`: `health_probe.py`, `health-probe.yml`, and `alerts.yml`.
- TLS certificates, secrets manager integration, monitoring/alerting delivery, and backup scheduling are still owner-provided implementation work; templates do not evidence them.

## 7. Evidence placeholders

- Deployment owner: `TBD`
- Approver: `TBD`
- Release tag/artifact digest: `TBD`
- Config gate output: `TBD`
- Migration/collectstatic output: `TBD`
- Smoke-test evidence: `TBD`
- Monitoring/alert confirmation: `TBD`
