import json
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from django.conf import settings

LOCAL_HOST_MARKERS = ("localhost", "127.0.0.1", "::1", ".".join(["0", "0", "0", "0"]))


def _delivery_url_error(url):
    try:
        parsed = urlparse(url)
        hostname = parsed.hostname
    except ValueError:
        return "notification_delivery_url_invalid"
    if (
        parsed.scheme != "https"
        or not hostname
        or parsed.username
        or parsed.password
        or any(marker in hostname.lower() for marker in LOCAL_HOST_MARKERS)
    ):
        return "notification_delivery_url_unsafe"
    return ""


def _delivery_provider():
    provider = str(
        getattr(settings, "LIBRARY_NOTIFICATION_DELIVERY_PROVIDER", "")
        or "library-provider"
    ).strip()
    return provider or "library-provider"


def _delivery_payload(notification, provider):
    return {
        "event": "library.notification.delivery",
        "notification_id": str(notification.pk),
        "institution_id": str(notification.institution_id),
        "campus_id": str(notification.campus_id) if notification.campus_id else None,
        "template_code": notification.template_code,
        "channel": notification.channel,
        "status": notification.status,
        "provider": provider,
        "sent_at": notification.sent_at.isoformat() if notification.sent_at else None,
    }


def deliver_library_notification(*, notification):
    if not getattr(settings, "LIBRARY_NOTIFICATION_DELIVERY_ENABLED", False):
        return None

    provider = _delivery_provider()
    url = str(
        getattr(settings, "LIBRARY_NOTIFICATION_DELIVERY_URL", "") or ""
    ).strip()
    url_error = _delivery_url_error(url)
    if url_error:
        return {
            "delivered": False,
            "error": url_error,
            "provider": provider,
        }

    token = str(
        getattr(settings, "LIBRARY_NOTIFICATION_DELIVERY_TOKEN", "") or ""
    ).strip()
    timeout = max(
        int(getattr(settings, "LIBRARY_NOTIFICATION_DELIVERY_TIMEOUT_SECONDS", 10)),
        1,
    )
    body = json.dumps(_delivery_payload(notification, provider)).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "school-crm-erp-library-notifications/1.0",
        "Idempotency-Key": str(notification.pk),
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        request = Request(url, data=body, headers=headers, method="POST")
        with urlopen(request, timeout=timeout) as response:
            status_code = getattr(response, "status", 200)
    except Exception as exc:
        message = str(exc).strip() or exc.__class__.__name__
        return {
            "delivered": False,
            "error": message[:500],
            "provider": provider,
        }

    if 200 <= status_code < 300:
        return {"delivered": True, "error": "", "provider": provider}
    return {
        "delivered": False,
        "error": f"provider returned HTTP {status_code}",
        "provider": provider,
    }
