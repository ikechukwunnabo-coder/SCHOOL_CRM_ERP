import http from "k6/http";
import { check, sleep } from "k6";
import { Rate } from "k6/metrics";

const BASE_URL = __ENV.BASE_URL || "http://127.0.0.1:8000";
const SESSION_COOKIE = __ENV.K6_SESSION_COOKIE || "";
const errorRate = new Rate("errors");
const headers = {
  Accept: "application/json",
  ...(SESSION_COOKIE ? { Cookie: SESSION_COOKIE } : {}),
};

export const options = {
  stages: [
    { duration: "2m", target: 25 },
    { duration: "5m", target: 100 },
    { duration: "10m", target: 100 },
    { duration: "2m", target: 0 },
  ],
  thresholds: {
    http_req_duration: ["p(95)<2000"],
    errors: ["rate<0.01"],
    checks: ["rate>0.99"],
  },
};

const publicPaths = ["/api/v1/health/", "/api/v1/cms/public/pages/", "/api/schema/"];
const authenticatedPaths = [
  "/api/v1/academic-sessions/",
  "/api/v1/teachers/",
  "/api/v1/students/",
  "/api/v1/examinations/results/",
  "/api/v1/finance/invoices/",
];

export default function () {
  const paths = SESSION_COOKIE ? [...publicPaths, ...authenticatedPaths] : publicPaths;
  const path = paths[Math.floor(Math.random() * paths.length)];
  const response = http.get(`${BASE_URL}${path}`, { headers, tags: { endpoint: path } });
  const ok = check(response, {
    "status is 2xx": (res) => res.status >= 200 && res.status < 300,
  });
  errorRate.add(!ok);
  sleep(1);
}
