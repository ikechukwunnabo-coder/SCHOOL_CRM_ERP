# Production Orchestration Templates

These files are templates only. They are not deployable without owner-provided secrets, domains, TLS certificates, object storage settings, and operations approval.

## Files

- `docker-compose.prod.yml.example`: production service topology for web, nginx, PostgreSQL, Redis, Celery worker, and Celery beat.
- `.env.production.example`: non-secret environment template with `CHANGE_ME` placeholders.
- `nginx.conf.example`: TLS termination and reverse-proxy template.

## Preconditions

- A dedicated `backend/Dockerfile` must exist and be reviewed before using the Compose templates.
- Production secrets must come from the owner-approved secret manager; never commit `.env`, TLS keys, or provider keys.
- `verify_deployment_config --environment production` must pass before starting services.
- Database migrations, static collection, health checks, and backups must be verified by the operations owner.
- Monitoring and alerts must be connected using `infrastructure/monitoring/health_probe.py` and `infrastructure/monitoring/alerts.yml`.

## Validation gate

No production claim is recorded until the owner supplies sanitized evidence for deploy, health probe, backup/restore, monitor alerting, and rollback rehearsal.
