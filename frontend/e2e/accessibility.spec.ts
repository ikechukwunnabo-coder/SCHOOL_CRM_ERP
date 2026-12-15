import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { login, mockApi } from "./fixtures.js";

const WCAG_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
const ROUTES = [
  "/",
  "/academics/calendar",
  "/academics/timetable",
  "/teaching/workload",
  "/attendance/students",
  "/attendance/teachers",
  "/examinations/results",
  "/examinations/report-cards",
  "/transcripts",
  "/operations/dashboards",
  "/operations/reconciliation",
  "/operations/audit-logs",
  "/cms/pages",
  "/lms/materials",
  "/portal/parent",
  "/portal/student",
  "/portal/teacher",
] as const;

async function expectNoSeriousViolations(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(WCAG_TAGS).analyze();
  const serious = results.violations.filter(
    (violation) => violation.impact === "serious" || violation.impact === "critical",
  );
  expect(
    serious.map((violation) => ({
      id: violation.id,
      impact: violation.impact,
      nodes: violation.nodes.map((node) => node.target),
    })),
  ).toEqual([]);
}

test("public routes have no serious WCAG 2.2 AA violations", async ({ page }) => {
  await mockApi(page);

  await page.goto("/login");
  await expect(page.getByRole("heading", { name: "School CRM & ERP", level: 1 })).toBeVisible();
  await expectNoSeriousViolations(page);

  await page.goto("/public/site");
  await expect(page.getByRole("heading", { name: "Public website", level: 2 })).toBeVisible();
  await expectNoSeriousViolations(page);
});

for (const route of ROUTES) {
  test(`${route} has no serious WCAG 2.2 AA violations`, async ({ page }) => {
    await login(page);
    await page.goto(route);
    await expect(page.getByRole("navigation", { name: "Main navigation" })).toBeVisible();
    await expectNoSeriousViolations(page);
  });
}

test("/portal/teacher open details have no serious WCAG 2.2 AA violations", async ({ page }) => {
  await login(page);
  await page.goto("/portal/teacher");
  await page.getByRole("button", { name: "View posts" }).click();
  await expect(page.getByText("I used equivalent fractions.")).toBeVisible();
  await page.getByRole("button", { name: "Review", exact: true }).click();
  await expect(page.getByRole("heading", { name: /Review submission/ })).toBeVisible();
  await expectNoSeriousViolations(page);
});
