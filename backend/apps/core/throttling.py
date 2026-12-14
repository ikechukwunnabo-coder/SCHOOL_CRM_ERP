from rest_framework.throttling import SimpleRateThrottle, UserRateThrottle

EXPORT_THROTTLE_ACTIONS = frozenset(
    {
        "export_csv",
        "export_invoices",
        "export_payments",
        "export_journal_entries",
        "export_logs",
    }
)


class IPRateThrottle(SimpleRateThrottle):
    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }


class AuthAnonRateThrottle(IPRateThrottle):
    scope = "auth_anon"


class PublicRateThrottle(IPRateThrottle):
    scope = "public"


class WebhookRateThrottle(IPRateThrottle):
    scope = "webhook"


class ExportUserRateThrottle(UserRateThrottle):
    scope = "export"


class ExportActionThrottleMixin:
    export_throttle_actions = EXPORT_THROTTLE_ACTIONS

    def get_throttles(self):
        if getattr(self, "action", None) in self.export_throttle_actions:
            return [ExportUserRateThrottle()]
        return super().get_throttles()
