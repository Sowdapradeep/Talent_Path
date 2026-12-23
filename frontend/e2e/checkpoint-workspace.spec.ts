import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { test, expect, type Page, type Route } from "@playwright/test";

// A section checkpoint as the server sends it (recorded from the backend: one multiple-choice question and the
// mandatory coding question, an Exercism problem), with the server's answers to Run and Submit.
const fixture = JSON.parse(readFileSync(resolve("e2e/checkpoint-fixture.json"), "utf-8"));
const ID = 876543;
const check = { ...fixture.check, id: ID };
const coding = check.questions.find((q: { type: string }) => q.type === "coding");

async function signIn(page: Page) {
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
}

test("a checkpoint starts from its instructions and codes in the assessment workspace", async ({ page }) => {
  await signIn(page);
  const posted: Record<string, unknown> = {};
  await page.route(`**/api/checks/${ID}`, (r) => r.fulfill({ json: check }));
  await page.route(`**/api/checks/${ID}/integrity`, (r) => r.fulfill({ json: { ...check.integrity, total: 1 } }));
  for (const action of ["run", "submit"] as const) {
    await page.route(`**/api/checks/${ID}/${action}`, (r: Route) => {
      posted[action] = r.request().postDataJSON();
      return r.fulfill({ json: fixture[action] });
    });
  }
  await page.goto(`/check/${ID}`);

  // instructions first: the checkpoint's own rules, the microphone too, Start only after agreeing
  await expect(page.getByTestId("assessment-instructions")).toContainText("The coding question is mandatory");
  await expect(page.getByTestId("system-check")).toContainText("Microphone allowed");
  const start = page.getByTestId("begin-assessment");
  await expect(start).toHaveText("Start checkpoint");
  await expect(start).toBeDisabled();
  await page.getByTestId("agree-instructions").check();
  await start.click();

  // the multiple-choice question as before; the coding question opens the workspace
  await expect(page.getByTestId("check-taking")).toBeVisible();
  await expect(page.getByTestId("check-taking")).toContainText("the coding question must pass every test");
  await page.getByRole("button", { name: "Question 2, coding" }).click();
  const ws = page.getByTestId("check-workspace");
  await expect(ws).toBeVisible();
  await expect(page.getByTestId("check-taking")).toHaveCount(0);
  await expect(ws).toContainText(check.title);
  await expect(ws.getByTestId("problem-source")).toContainText("Exercism");
  await expect(ws).toContainText(`${coding.problem.tests.length} sample + ${coding.problem.hidden_test_count} hidden tests`);

  // Run and Submit go to the checkpoint's own endpoints, with this question's id
  await ws.getByTestId("assessment-run").click();
  await expect(ws.getByTestId("assessment-run-output")).toBeVisible();
  expect(posted.run).toMatchObject({ problem_id: coding.id });
  await ws.getByTestId("assessment-submit").click();
  await expect(ws.getByTestId("assessment-submit-output")).toBeVisible();
  expect(posted.submit).toMatchObject({ problem_id: coding.id });
  await expect(ws.getByRole("status").filter({ hasText: "tests (incl. hidden)" }))
    .toContainText(`${fixture.submit.run.passed}/${fixture.submit.run.total}`);

  // back to the questions, and the coding question counts as answered
  await ws.getByTestId("check-back-to-questions").click();
  await expect(page.getByTestId("check-taking")).toContainText("1 of 2 answered");
});

test("leaving a checkpoint a second time ends it and shows why", async ({ page }) => {
  await signIn(page);
  let ended = false;
  await page.route(`**/api/checks/${ID}`, (r) => r.fulfill({
    json: ended ? {
      ...check, status: "completed", questions: undefined,
      result: {
        title: check.title, score: 0.5, passed: false, counted: false, pass_mark: 0.7, help_used: 0, unaided_correct: 1,
        strengths: [], weaknesses: [], analysis: "Ended early.", by_concept: [], review: [], doubts: [], reteach: [],
        coding_required: true, coding_cleared: false, ended: "left_limit",
      },
    } : check,
  }));
  await page.route(`**/api/checks/${ID}/integrity`, (r) => { ended = true; return r.fulfill({ json: { ...check.integrity, ended: true } }); });
  await page.goto(`/check/${ID}`);
  await page.getByTestId("agree-instructions").check();
  await page.getByTestId("begin-assessment").click();
  await expect(page.getByTestId("check-taking")).toBeVisible();
  // the proctor reports leaving (here: the tab is hidden); the server says the checkpoint is over
  await page.evaluate(() => {
    Object.defineProperty(document, "visibilityState", { value: "hidden", configurable: true });
    Object.defineProperty(document, "hidden", { value: true, configurable: true });
    document.dispatchEvent(new Event("visibilitychange"));
  });
  await expect(page.getByTestId("check-ended")).toBeVisible();
  await expect(page.getByTestId("coding-required")).toHaveCount(0);
});
