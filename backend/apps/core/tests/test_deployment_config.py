from io import StringIO
from unittest.mock import patch

import pytest
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

CI_SETTINGS = {
    "DJANGO_ENV": "development",
    "SECRET_KEY": "ci-secret-key",
    "DEBUG": True,
    "CELERY_BROKER_URL": "redis://localhost:6379/1",
    "CELERY_RESULT_BACKEND": "redis://localhost:6379/2",
    "PAYMENT_PROVIDER": "mock",
}
CI_DATABASE = {"PASSWORD": "school_erp", "HOST": "localhost"}
CI_CACHE = {"LOCATION": "redis://localhost:6379/0"}

HARDENED_SETTINGS = {
    "DJANGO_ENV": "production",
    "SECRET_KEY": "z" * 64,
    "DEBUG": False,
    "ALLOWED_HOSTS": ["erp.example.edu.ng"],
    "CELERY_BROKER_URL": "redis://redis.internal:6379/1",
    "CELERY_RESULT_BACKEND": "redis://redis.internal:6379/2",
    "CSRF_TRUSTED_ORIGINS": ["https://erp.example.edu.ng"],
    "CORS_ALLOWED_ORIGINS": ["https://erp.example.edu.ng"],
    "SECURE_SSL_REDIRECT": True,
    "SESSION_COOKIE_SECURE": True,
    "CSRF_COOKIE_SECURE": True,
    "SECURE_PROXY_SSL_HEADER": ("HTTP_X_FORWARDED_PROTO", "https"),
    "STORAGE_BACKEND": "s3",
    "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
    "PAYMENT_PROVIDER": "flutterwave",
    "PAYMENT_FLUTTERWAVE_SECRET_KEY": "provider-secret",
    "PAYMENT_FLUTTERWAVE_PUBLIC_KEY": "provider-public",
    "PAYMENT_WEBHOOK_SECRETS": {"flutterwave": "webhook-secret"},
}
HARDENED_DATABASE = {"PASSWORD": "strong-db-password", "HOST": "db.internal"}
HARDENED_CACHE = {"LOCATION": "redis://redis.internal:6379/0"}


def test_verify_deployment_config_development_reports_warnings_without_failing():
    output = StringIO()

    call_command("verify_deployment_config", "--environment", "development", stdout=output)

    result = output.getvalue()
    assert "[WARN]" in result
    assert "Deployment configuration verified (development)" in result


def test_verify_deployment_config_ci_accepts_ci_profile():
    output = StringIO()

    with (
        override_settings(**CI_SETTINGS),
        patch.dict(settings.DATABASES["default"], CI_DATABASE),
        patch.dict(settings.CACHES["default"], CI_CACHE),
    ):
        call_command("verify_deployment_config", "--environment", "ci", stdout=output)

    result = output.getvalue()
    assert "[FAIL]" not in result
    assert "Deployment configuration verified (ci)" in result


def test_verify_deployment_config_production_rejects_insecure_defaults():
    output = StringIO()

    with (
        override_settings(**CI_SETTINGS),
        patch.dict(settings.DATABASES["default"], CI_DATABASE),
        patch.dict(settings.CACHES["default"], CI_CACHE),
        pytest.raises(CommandError) as exc_info,
    ):
        call_command("verify_deployment_config", "--environment", "production", stdout=output)

    result = output.getvalue()
    assert "DEBUG" in result
    assert "ALLOWED_HOSTS" in result
    assert "SECURE_SSL_REDIRECT" in result
    assert "STORAGE_BACKEND" in result
    assert "PAYMENT_PROVIDER" in result
    assert "error(s)" in str(exc_info.value)


def test_verify_deployment_config_production_accepts_hardened_settings():
    output = StringIO()

    with (
        override_settings(**HARDENED_SETTINGS),
        patch.dict(settings.DATABASES["default"], HARDENED_DATABASE),
        patch.dict(settings.CACHES["default"], HARDENED_CACHE),
    ):
        call_command("verify_deployment_config", "--environment", "production", stdout=output)

    result = output.getvalue()
    assert "[FAIL]" not in result
    assert "Deployment configuration verified (production)" in result
    assert HARDENED_SETTINGS["SECRET_KEY"] not in result
    assert HARDENED_DATABASE["PASSWORD"] not in result
