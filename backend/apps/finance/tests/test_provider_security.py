import json
import urllib.request

import pytest
from django.test import override_settings

from apps.finance.services import FlutterwavePaymentProvider


class FakeResp:
    def __init__(self, body):
        self.body = body

    def read(self):
        return json.dumps(self.body).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


@pytest.mark.parametrize(
    "base_url",
    ["http://api.flutterwave.test/v3", "https://localhost/v3", "https://user:pass@api.test/v3"],
)
def test_flutterwave_rejects_unsafe_base_url(monkeypatch, base_url):
    def unexpected_request(*args, **kwargs):
        raise AssertionError("urlopen must not be called for unsafe provider URLs")

    monkeypatch.setattr(urllib.request, "urlopen", unexpected_request)

    with override_settings(
        PAYMENT_FLUTTERWAVE_SECRET_KEY="flw-secret",
        PAYMENT_FLUTTERWAVE_BASE_URL=base_url,
    ):
        result = FlutterwavePaymentProvider().verify_transaction(provider_ref="tx-1")

    assert result["verified"] is False
    assert result["status"] == "unsafe_provider_base_url"


def test_flutterwave_encodes_provider_reference(monkeypatch):
    captured = {}

    def fake_urlopen(req, timeout=10):
        captured["url"] = req.full_url
        return FakeResp(
            {
                "status": "success",
                "data": {"status": "successful", "tx_ref": "tx/ref with spaces?&"},
            }
        )

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    with override_settings(
        PAYMENT_FLUTTERWAVE_SECRET_KEY="flw-secret",
        PAYMENT_FLUTTERWAVE_BASE_URL="https://api.flutterwave.test/v3",
    ):
        result = FlutterwavePaymentProvider().verify_transaction(
            provider_ref="tx/ref with spaces?&"
        )

    assert captured["url"].endswith("tx_ref=tx%2Fref%20with%20spaces%3F%26")
    assert result["verified"] is True
