import json
import os
import sys
import urllib.error
import urllib.request

url = os.environ.get("HEALTH_URL", "http://127.0.0.1:8000/api/v1/health/")
timeout = float(os.environ.get("HEALTH_TIMEOUT", "5"))
alert_webhook = os.environ.get("ALERT_WEBHOOK_URL", "")

try:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        payload = json.load(response)
        status_code = response.status
except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
    message = f"health probe failed: {type(exc).__name__}"
    if alert_webhook:
        urllib.request.urlopen(
            urllib.request.Request(
                alert_webhook,
                data=json.dumps({"text": message}).encode(),
                headers={"Content-Type": "application/json"},
            ),
            timeout=timeout,
        ).close()
    print(message, file=sys.stderr)
    raise SystemExit(1)

if status_code != 200 or payload.get("status") != "ok":
    message = f"health probe degraded: status={status_code} body={payload}"
    if alert_webhook:
        urllib.request.urlopen(
            urllib.request.Request(
                alert_webhook,
                data=json.dumps({"text": message}).encode(),
                headers={"Content-Type": "application/json"},
            ),
            timeout=timeout,
        ).close()
    print(message, file=sys.stderr)
    raise SystemExit(1)

print(f"health probe ok: {payload}")
