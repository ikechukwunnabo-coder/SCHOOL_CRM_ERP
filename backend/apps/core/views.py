from django.core.cache import cache
from django.db import connections
from django.db.utils import OperationalError
from redis.exceptions import RedisError
from rest_framework import status as http_status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    db_ok = True
    try:
        with connections["default"].cursor():
            pass
    except OperationalError:
        db_ok = False

    cache_key = "health-check"
    cache_ok = True
    try:
        cache.set(cache_key, "ok", timeout=5)
        cache_ok = cache.get(cache_key) == "ok"
        cache.delete(cache_key)
    except RedisError:
        cache_ok = False

    health_status = "ok" if db_ok and cache_ok else "degraded"
    response_status = (
        http_status.HTTP_200_OK
        if health_status == "ok"
        else http_status.HTTP_503_SERVICE_UNAVAILABLE
    )
    return Response(
        {
            "status": health_status,
            "database": "ok" if db_ok else "unavailable",
            "cache": "ok" if cache_ok else "unavailable",
        },
        status=response_status,
    )
