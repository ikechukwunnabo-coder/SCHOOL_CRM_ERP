import http from "k6/http";
import { check } from "k6";
import { Rate, Trend } from "k6/metrics";

const BASE_URL = __ENV.BASE_URL || "http://127.0.0.1:8000";
const SESSION_COOKIE = __ENV.K6_SESSION_COOKIE || "";
const REPORT_URLS = (__ENV.K6_REPORT_URLS || "/api/v1/health/").split(",");
const reportDuration = new Trend("report_duration_ms", true);
const errorRate = new Rate("errors");

export const options = {
  vus: 1,
  duration: __ENV.K6_DURATION || "10m",
  thresholds: {
    report_duration_ms: ["p(95)<10000"],
    errors: ["rate<0.01"],
  },
};

export default function () {
  const path = REPORT_URLS[Math.floor(Math.random() * REPORT_URLS.length)];
  const response = http.get(`${BASE_URL}${path}`, {
    headers: {
      Accept: "application/pdf",
      ...(SESSION_COOKIE ? { Cookie: SESSION_COOKIE } : {}),
    },
    tags: { endpoint: path },
  });
  const ok = check(response, {
    "report request succeeded": (res) => res.status === 200,
  });
  reportDuration.add(response.timings.duration);
  errorRate.add(!ok);
}
