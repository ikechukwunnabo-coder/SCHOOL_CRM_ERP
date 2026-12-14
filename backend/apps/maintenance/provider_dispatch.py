import json
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from django.conf import settings

LOCAL_HOST_MARKERS = ("localhost", "127.0.0.1", "::1", ".".join(["0", "0", "0", "0"]))


def _dispatch_url_error(url):
    try:
        parsed = urlparse(url)
        hostname = parsed.hostname
    except ValueError:
        return "provider_dispatch_url_invalid"
    if (
        parsed.scheme != "https"
        or not hostname
        or parsed.username
        or parsed.password
        or any(marker in hostname.lower() for marker in LOCAL_HOST_MARKERS)
    ):
        return "provider_dispatch_url_unsafe"
    return ""


def _dispatch_payload(dispatch, work_order):
    return {
        "event": "maintenance.work_order.dispatched",
        "work_order_id": str(work_order.pk),
        "institution_id": str(work_order.institution_id),
        "campus_id": str(work_order.campus_id) if work_order.campus_id else None,
        "title": work_order.title,
        "priority": work_order.request.priority,
        "sla_due_at": (
            work_order.sla_due_at.isoformat() if work_order.sla_due_at else None
        ),
        "provider": dispatch.provider,
        "provider_reference": dispatch.provider_ref,
        "dispatch_id": str(dispatch.pk),
        "dispatched_at": dispatch.dispatched_at.isoformat(),
    }


def deliver_work_order_dispatch(*, dispatch, work_order):
    if not getattr(settings, "MAINTENANCE_PROVIDER_DISPATCH_ENABLED", False):
        return None

    url = str(
        getattr(settings, "MAINTENANCE_PROVIDER_DISPATCH_URL", "") or ""
    ).strip()
    url_error = _dispatch_url_error(url)
    if url_error:
        return {"delivered": False, "error": url_error}

    token = str(
        getattr(settings, "MAINTENANCE_PROVIDER_DISPATCH_TOKEN", "") or ""
    ).strip()
    timeout = max(
        int(getattr(settings, "MAINTENANCE_PROVIDER_DISPATCH_TIMEOUT_SECONDS", 10)),
        1,
    )
    body = json.dumps(_dispatch_payload(dispatch, work_order)).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "school-crm-erp-maintenance/1.0",
        "Idempotency-Key": str(dispatch.pk),
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        request = Request(url, data=body, headers=headers, method="POST")
        with urlopen(request, timeout=timeout) as response:
            status_code = getattr(response, "status", 200)
    except Exception as exc:
        message = str(exc).strip() or exc.__class__.__name__
        return {"delivered": False, "error": message[:500]}

    if 200 <= status_code < 300:
        return {"delivered": True, "error": ""}
    return {
        "delivered": False,
        "error": f"provider returned HTTP {status_code}",
    }
