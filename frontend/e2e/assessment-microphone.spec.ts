import { test, expect } from "@playwright/test";

// The viva after an assessment is answered by voice only, so the microphone is allowed before the test starts.
test.use({ permissions: [] }); // not allowed yet: the browser has to ask

test("the assessment asks for the microphone before it can start", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-associate").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/assessment");
  await page.getByTestId("start-python").click();
  const check = page.getByTestId("system-check");
  await expect(check).toContainText("Microphone allowed (for the voice viva)");
  await page.getByTestId("agree-instructions").check();
  await expect(page.getByTestId("begin-assessment")).toBeDisabled();
  await page.getByTestId("allow-mic").click(); // the fake browser prompt accepts
  await expect(page.getByTestId("allow-mic")).toHaveCount(0);
  await expect(page.getByTestId("begin-assessment")).toBeEnabled();
});

test("a checkpoint asks for the microphone before it can start too", async ({ page }) => {
  const { readFileSync } = await import("node:fs");
  const check = { ...JSON.parse(readFileSync("e2e/checkpoint-fixture.json", "utf-8")).check, id: 876544 };
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.route("**/api/checks/876544", (r) => r.fulfill({ json: check }));
  await page.goto("/check/876544");
  await expect(page.getByTestId("system-check")).toContainText("Microphone allowed");
  await page.getByTestId("agree-instructions").check();
  await expect(page.getByTestId("begin-assessment")).toBeDisabled();
  await page.getByTestId("allow-mic").click();
  await expect(page.getByTestId("begin-assessment")).toBeEnabled();
});
