from django.core.cache import cache
from django.test import override_settings
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView

from apps.accounting.api import AccountingDashboardViewSet
from apps.accounts.views import CsrfView, LoginView
from apps.audit.api import AuditLogViewSet
from apps.cms.api import PublicCmsViewSet
from apps.core.throttling import (
    AuthAnonRateThrottle,
    ExportUserRateThrottle,
    PublicRateThrottle,
    WebhookRateThrottle,
)
from apps.finance.api import FinanceDashboardViewSet, PaymentWebhookViewSet
from apps.notifications.api import NotificationDashboardViewSet
from apps.transcripts.api import TranscriptViewSet

LOCMEM_CACHE = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "throttle-tests",
    }
}


class ProbeAuthAnonRateThrottle(AuthAnonRateThrottle):
    rate = "2/min"


class AuthThrottleProbeView(APIView):
    authentication_classes = []
    permission_classes = []
    throttle_classes = [ProbeAuthAnonRateThrottle]

    def get(self, request):
        return Response({"ok": True})


@override_settings(CACHES=LOCMEM_CACHE)
def test_auth_rate_throttle_blocks_requests_over_limit(monkeypatch):
    monkeypatch.setattr(AuthAnonRateThrottle, "cache", cache)
    cache.clear()
    factory = APIRequestFactory()
    view = AuthThrottleProbeView.as_view()

    assert view(factory.get("/probe/")).status_code == 200
    assert view(factory.get("/probe/")).status_code == 200
    assert view(factory.get("/probe/")).status_code == 429


def test_sensitive_public_views_declare_throttles():
    assert AuthAnonRateThrottle in CsrfView.throttle_classes
    assert AuthAnonRateThrottle in LoginView.throttle_classes
    assert PublicRateThrottle in PublicCmsViewSet.throttle_classes
    assert WebhookRateThrottle in PaymentWebhookViewSet.throttle_classes


def test_transcript_public_verify_action_is_throttled():
    view = TranscriptViewSet()

    view.action = "verify"
    assert any(isinstance(throttle, PublicRateThrottle) for throttle in view.get_throttles())

    view.action = "list"
    assert not any(isinstance(throttle, PublicRateThrottle) for throttle in view.get_throttles())


def test_export_actions_are_throttled():
    cases = (
        (AuditLogViewSet(), "export_csv"),
        (FinanceDashboardViewSet(), "export_invoices"),
        (FinanceDashboardViewSet(), "export_payments"),
        (AccountingDashboardViewSet(), "export_journal_entries"),
        (NotificationDashboardViewSet(), "export_logs"),
        (TranscriptViewSet(), "list"),
    )
    for view, action in cases:
        view.action = action
        throttles = view.get_throttles()
        if action.startswith("export_"):
            assert any(isinstance(throttle, ExportUserRateThrottle) for throttle in throttles)
        else:
            assert not any(isinstance(throttle, ExportUserRateThrottle) for throttle in throttles)
