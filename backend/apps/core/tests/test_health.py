from unittest.mock import patch

from django.db.utils import OperationalError
from redis.exceptions import RedisError
from rest_framework.test import APIRequestFactory

from apps.core.views import health_check


@patch("apps.core.views.cache")
@patch("apps.core.views.connections")
def test_health_endpoint_ok(mock_connections, mock_cache):
    mock_cache.get.return_value = "ok"

    response = health_check(APIRequestFactory().get("/api/v1/health/"))

    assert response.status_code == 200
    assert response.data == {
        "status": "ok",
        "database": "ok",
        "cache": "ok",
    }
    mock_connections.__getitem__.assert_called_once_with("default")


@patch("apps.core.views.cache")
@patch("apps.core.views.connections")
def test_health_endpoint_degraded_when_database_unavailable(mock_connections, mock_cache):
    mock_connections.__getitem__.return_value.cursor.side_effect = OperationalError("db down")
    mock_cache.get.return_value = "ok"

    response = health_check(APIRequestFactory().get("/api/v1/health/"))

    assert response.status_code == 503
    assert response.data == {
        "status": "degraded",
        "database": "unavailable",
        "cache": "ok",
    }


@patch("apps.core.views.cache")
@patch("apps.core.views.connections")
def test_health_endpoint_degraded_when_cache_unavailable(mock_connections, mock_cache):
    mock_cache.set.side_effect = RedisError("cache down")

    response = health_check(APIRequestFactory().get("/api/v1/health/"))

    assert response.status_code == 503
    assert response.data == {
        "status": "degraded",
        "database": "ok",
        "cache": "unavailable",
    }
