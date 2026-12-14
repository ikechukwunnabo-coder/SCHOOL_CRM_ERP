from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

PROFILE_CHOICES = ("development", "ci", "staging", "production")
PLACEHOLDER_VALUES = {
    "",
    "secret",
    "password",
    "admin",
    "changeme",
    "change-me",
    "insecure",
    "insecure-dev-key-change-me",
}
LOCAL_MARKERS = ("localhost", "127.0.0.1", "::1", ".".join(["0", "0", "0", "0"]))
INSECURE_EMAIL_BACKENDS = {
    "django.core.mail.backends.console.EmailBackend",
    "django.core.mail.backends.locmem.EmailBackend",
    "django.core.mail.backends.filebased.EmailBackend",
}


def is_placeholder(value):
    text = str(value or "").strip().lower()
    return text in PLACEHOLDER_VALUES or text.startswith("change-me") or text.startswith("insecure")


def contains_local(value):
    text = str(value or "").lower()
    return any(marker in text for marker in LOCAL_MARKERS)


def record(checks, name, ok, ok_message, fail_message, failure_level="FAIL"):
    if ok:
        checks.append((name, "PASS", ok_message))
    else:
        checks.append((name, failure_level, fail_message))


class Command(BaseCommand):
    help = "Verify environment configuration for a deployment profile."

    def add_arguments(self, parser):
        parser.add_argument(
            "--environment",
            choices=PROFILE_CHOICES,
            default="development",
            help="Configuration profile to validate.",
        )

    def handle(self, *args, **options):
        profile = options["environment"]
        checks = self.collect_checks(profile)
        failures = []
        warnings = []

        for name, level, message in checks:
            if level == "FAIL":
                failures.append(name)
            elif level == "WARN":
                warnings.append(name)
            self.stdout.write(f"[{level}] {name}: {message}")

        if failures:
            raise CommandError(
                f"Deployment configuration verification failed with {len(failures)} error(s): "
                f"{', '.join(failures)}"
            )

        self.stdout.write(
            self.style.WARNING(f"Warnings: {', '.join(warnings)}")
            if warnings
            else self.style.SUCCESS("No warnings")
        )
        self.stdout.write(self.style.SUCCESS(f"Deployment configuration verified ({profile})"))

    def collect_checks(self, profile):
        checks = []
        strict = profile in {"staging", "production"}
        failure_level = "WARN" if profile == "development" else "FAIL"

        secret_key = str(getattr(settings, "SECRET_KEY", "") or "")
        secret_min_length = 32 if strict else 12
        secret_ok = not is_placeholder(secret_key) and len(secret_key) >= secret_min_length
        if profile == "development":
            record(
                checks,
                "SECRET_KEY",
                secret_ok,
                "configured",
                "placeholder or short secret in development",
                failure_level,
            )
        else:
            record(
                checks,
                "SECRET_KEY",
                secret_ok,
                "configured",
                f"missing, placeholder, or shorter than {secret_min_length} characters",
            )

        debug = bool(getattr(settings, "DEBUG", False))
        if strict:
            record(checks, "DEBUG", not debug, "disabled", "must be disabled")
        else:
            record(
                checks,
                "DEBUG",
                not debug,
                "disabled",
                "enabled; acceptable only for local/CI use",
                "WARN",
            )

        runtime_env = str(getattr(settings, "DJANGO_ENV", "development") or "").lower()
        if strict:
            record(
                checks,
                "DJANGO_ENV",
                runtime_env == profile,
                "matches profile",
                "does not match the selected profile",
            )

        database = getattr(settings, "DATABASES", {}).get("default", {})
        db_password = database.get("PASSWORD", "")
        db_host = database.get("HOST", "")
        if profile == "development":
            record(
                checks,
                "DATABASE_PASSWORD",
                not is_placeholder(db_password),
                "configured",
                "placeholder database password in development",
                "WARN",
            )
        else:
            record(
                checks,
                "DATABASE_PASSWORD",
                not is_placeholder(db_password),
                "configured",
                "missing or placeholder database password",
            )
        if strict:
            record(
                checks,
                "DATABASE_HOST",
                bool(db_host) and not contains_local(db_host),
                "non-local host configured",
                "must be a non-local database host",
            )

        cache_location = getattr(settings, "CACHES", {}).get("default", {}).get("LOCATION", "")
        broker_url = getattr(settings, "CELERY_BROKER_URL", "")
        result_backend = getattr(settings, "CELERY_RESULT_BACKEND", "")
        if strict:
            for name, value in (
                ("CACHE_URL", cache_location),
                ("CELERY_BROKER_URL", broker_url),
                ("CELERY_RESULT_BACKEND", result_backend),
            ):
                record(
                    checks,
                    name,
                    bool(value) and not contains_local(value),
                    "non-local endpoint configured",
                    "must be a non-local endpoint",
                )

        provider = str(getattr(settings, "PAYMENT_PROVIDER", "mock") or "mock").lower()
        if strict:
            record(
                checks,
                "PAYMENT_PROVIDER",
                provider != "mock",
                "configured",
                "mock provider cannot be used for staging/production",
            )
        if provider != "mock":
            provider_ok = provider == "flutterwave"
            if not strict and profile != "ci":
                record(
                    checks,
                    "PAYMENT_PROVIDER",
                    provider_ok,
                    "configured",
                    "unsupported provider adapter",
                    "WARN",
                )
            else:
                record(
                    checks,
                    "PAYMENT_PROVIDER",
                    provider_ok,
                    "configured",
                    "unsupported provider adapter",
                )
            secret_key_configured = not is_placeholder(
                getattr(settings, "PAYMENT_FLUTTERWAVE_SECRET_KEY", "")
            )
            public_key_configured = not is_placeholder(
                getattr(settings, "PAYMENT_FLUTTERWAVE_PUBLIC_KEY", "")
            )
            webhook_secrets = getattr(settings, "PAYMENT_WEBHOOK_SECRETS", {}) or {}
            webhook_secret_configured = not is_placeholder(
                webhook_secrets.get("flutterwave")
                or getattr(settings, "PAYMENT_FLUTTERWAVE_WEBHOOK_SECRET_HASH", "")
            )
            for name, configured in (
                ("PAYMENT_FLUTTERWAVE_SECRET_KEY", secret_key_configured),
                ("PAYMENT_FLUTTERWAVE_PUBLIC_KEY", public_key_configured),
                ("PAYMENT_WEBHOOK_SECRET", webhook_secret_configured),
            ):
                if profile == "development":
                    record(
                        checks,
                        name,
                        configured,
                        "configured",
                        "missing provider credential in development",
                        "WARN",
                    )
                else:
                    record(
                        checks,
                        name,
                        configured,
                        "configured",
                        "missing provider credential",
                    )

        if strict:
            allowed_hosts = getattr(settings, "ALLOWED_HOSTS", []) or []
            record(
                checks,
                "ALLOWED_HOSTS",
                bool(allowed_hosts)
                and "*" not in allowed_hosts
                and not any(contains_local(host) for host in allowed_hosts),
                "non-local hosts configured",
                "must contain non-local hosts and no wildcard",
            )

            csrf_origins = getattr(settings, "CSRF_TRUSTED_ORIGINS", []) or []
            cors_origins = getattr(settings, "CORS_ALLOWED_ORIGINS", []) or []
            for name, origins in (
                ("CSRF_TRUSTED_ORIGINS", csrf_origins),
                ("CORS_ALLOWED_ORIGINS", cors_origins),
            ):
                origins_ok = (
                    bool(origins)
                    and not any("*" in str(origin) for origin in origins)
                    and all(str(origin).startswith("https://") for origin in origins)
                    and not any(contains_local(origin) for origin in origins)
                )
                record(
                    checks,
                    name,
                    origins_ok,
                    "HTTPS origins configured",
                    "must contain non-local HTTPS origins and no wildcard",
                )

            record(
                checks,
                "SECURE_SSL_REDIRECT",
                bool(getattr(settings, "SECURE_SSL_REDIRECT", False)),
                "enabled",
                "must be enabled behind the TLS terminator",
            )
            record(
                checks,
                "SESSION_COOKIE_SECURE",
                bool(getattr(settings, "SESSION_COOKIE_SECURE", False)),
                "enabled",
                "must be enabled",
            )
            record(
                checks,
                "CSRF_COOKIE_SECURE",
                bool(getattr(settings, "CSRF_COOKIE_SECURE", False)),
                "enabled",
                "must be enabled",
            )
            record(
                checks,
                "SECURE_PROXY_SSL_HEADER",
                getattr(settings, "SECURE_PROXY_SSL_HEADER", None)
                == ("HTTP_X_FORWARDED_PROTO", "https"),
                "configured",
                "must trust HTTPS from the reverse proxy",
            )
            record(
                checks,
                "BASE_SECURITY_FLAGS",
                bool(getattr(settings, "SESSION_COOKIE_HTTPONLY", False))
                and bool(getattr(settings, "SECURE_CONTENT_TYPE_NOSNIFF", False))
                and getattr(settings, "X_FRAME_OPTIONS", "") == "DENY"
                and getattr(settings, "SECURE_REFERRER_POLICY", "") == "same-origin",
                "configured",
                "cookie/clickjacking/content-type/referrer protections must be enabled",
            )

            record(
                checks,
                "STORAGE_BACKEND",
                str(getattr(settings, "STORAGE_BACKEND", "local")).lower() == "s3",
                "object storage configured",
                "must use s3-compatible private storage",
            )
            email_backend = str(getattr(settings, "EMAIL_BACKEND", ""))
            record(
                checks,
                "EMAIL_BACKEND",
                email_backend not in INSECURE_EMAIL_BACKENDS and bool(email_backend),
                "delivery backend configured",
                "console, locmem and filebased backends are not valid for staging/production",
            )

        return checks
