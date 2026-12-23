import { expect, test, type Page } from "@playwright/test";
import { signInAdmin } from "../qa/lib";

// A few critical journeys (agreed test seam 3). Run: npm run test:e2e

/** Answer an open diagnostic to the end: first option for choices, starter code for coding items. */
async function finishDiagnostic(page: Page) {
  const complete = page.getByText("Diagnostic complete");
  const heading = page.getByRole("heading", { name: /^Question \d+$/ });
  for (let n = 1; n <= 20; n++) {
    // Wait for the server's response to render: either a question or the result.
    await expect(heading.or(complete)).toBeVisible();
    if (await complete.isVisible()) break;
    const current = await heading.textContent();
    // Option items: pick the first option. Coding items: the full problem and a real editor are shown;
    // submit the starter code as it is. The second question is answered "I haven't learned this yet".
    if (n === 2) {
      await page.getByRole("button", { name: "I haven't learned this yet" }).click();
    } else if (await page.getByTestId("diagnostic-editor").isVisible()) {
      await expect(page.getByTestId("diagnostic-editor").locator(".monaco-editor")).toBeVisible();
      await expect(page.getByRole("region", { name: "Input format" })).toBeVisible();
      await expect(page.getByTestId("spec-example").first()).toContainText("Explanation");
      await page.getByRole("button", { name: "Run and submit" }).click();
    } else {
      await page.locator("button.block").first().click();
      await page.getByRole("button", { name: "Submit answer" }).click();
    }
    // the next question has a new number; do not read the old one again
    await expect(page.getByRole("heading", { name: current ?? "", exact: true })).toHaveCount(0);
  }
}

test("student: choose a technology, take the diagnostic, get a roadmap", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.getByRole("link", { name: "Explore technologies" }).click();
  await page.getByRole("tab", { name: /Technology stack/ }).click();
  await page.getByRole("button", { name: "Choose Python" }).click();
  await page.getByRole("button", { name: /Start with 1/ }).click();
  await page.getByTestId("know-it-yes").click();
  await expect(page.getByRole("heading", { name: "Diagnostic assessment" })).toBeVisible();
  await finishDiagnostic(page);
  await expect(page.getByText("Diagnostic complete")).toBeVisible();
  await page.getByRole("button", { name: "See my personalised roadmap" }).click();
  await expect(page.getByText("Gap analysis")).toBeVisible();
  await expect(page.getByText(/Independent assessment: Python/)).toBeVisible();
  // the Studio opens on a "what is in progress" page; Continue goes to the next roadmap topic
  await page.getByRole("link", { name: "Learning Studio" }).first().click();
  await expect(page.getByText("Current goal")).toBeVisible();
  await page.getByTestId("studio-continue").click();
  await expect(page).toHaveURL(/\/studio\/python\./);
  await expect(page.getByText("AI Tutor").first()).toBeVisible({ timeout: 15_000 });
  await page.getByTestId("studio-back").click(); // back to the Studio home to pick something else
  await expect(page.getByText("Current goal").first()).toBeVisible();
});

test("student: studio tutor understands the failing code", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible(); // signed in before navigating
  await page.goto("/studio/python.dicts");
  await expect(page.getByText("AI Tutor").first()).toBeVisible({ timeout: 15_000 }); // Monaco loads on first visit
  await page.getByTestId("run-code").click();
  await expect(page.getByText(/tests passed/)).toBeVisible();
  await page.getByPlaceholder(/Ask E\.D\.I\.T\.H\./).fill("why does my code fail?");
  await page.getByRole("button", { name: "Ask" }).click();
  await expect(page.getByText(/What happened|Explanation:/).first()).toBeVisible();
});

test("student: the tutor opens a new topic by name and the Learn tab gives theory and the task", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/studio/python.lists");
  await expect(page.getByText(/Let's start/).first()).toBeVisible({ timeout: 15_000 });
  // the tutor teaches in short steps: the idea first, then the next step on request
  await page.getByTestId("tutor-next-step").click();
  await expect(page.getByText(/Step 2 of \d+/).first()).toBeVisible({ timeout: 15_000 });
  await expect(page.getByRole("heading", { name: "Theory" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Key points" })).toBeVisible();
  const task = page.getByTestId("lesson-task");
  await expect(task).toContainText("Your task in the editor");
  await page.waitForTimeout(500);
});

test("student: a Java beginner gets step-by-step syntax and the quiz moves on", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/studio/java.basics");
  const steps = page.getByTestId("lesson-steps");
  await expect(steps).toContainText("1. Your first program", { timeout: 15_000 });
  await expect(steps).toContainText("public static void main(String[] args)");
  // Java runs in the editor now, so the task is a real exercise with tests
  await expect(page.getByTestId("lesson-task")).toContainText("Sum the numbers");
  await expect(page.getByTestId("lesson-task")).toContainText("Open in the editor");
  await page.getByRole("tab", { name: "Quiz", exact: true }).click();
  await expect(page.getByTestId("quiz-progress")).toHaveText(/Question 1 of [5-9]/);
  await page.getByRole("radio").first().check();
  await page.getByRole("button", { name: "Check", exact: true }).click();
  await page.getByTestId("quiz-next").click();
  await expect(page.getByTestId("quiz-progress")).toHaveText(/Question 2 of/);
  await page.getByRole("tab", { name: "Learn", exact: true }).click();
  await expect(page.getByTestId("lesson-why")).toContainText("Why we use it");
  // the topics discussed with the tutor download as notes
  await page.getByTestId("notes-download").click();
  const [file] = await Promise.all([page.waitForEvent("download"), page.getByTestId("notes-topic").click()]);
  expect(file.suggestedFilename()).toBe("talentpath-java-syntax-and-types-notes.pdf");
});

test("manager: candidates are ranked on verified skills", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-manager").click();
  await page.getByRole("link", { name: "Project talent selection" }).click();
  await expect(page.getByText(/SYNTHETIC: Retail Analytics Portal/).first()).toBeVisible();
  await expect(page.getByText(/verified/).first()).toBeVisible();
  await expect(page.getByText(/claims L2 \(unverified\)/).first()).toBeVisible();
});

test("mentor: sees only own college", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-mentor").click();
  await page.getByRole("link", { name: "College monitoring" }).click();
  await expect(page.getByText("Asha (synthetic student)")).toBeVisible();
  await expect(page.getByText("Chitra (synthetic student)")).toHaveCount(0);
});

test("an assessment opens only after the roadmap topics are learned", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-mentor").click();
  await expect(page).not.toHaveURL(/\/login/);
  await page.goto("/assessment");
  await expect(page.getByTestId("assessments-locked")).toBeVisible();
  await expect(page.getByRole("button", { name: "Start" })).toHaveCount(0);
});

test("learner: proctored assessment and viva can be ended early", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-associate").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/assessment");
  await page.getByTestId("start-python").click();
  // instructions and a simple system check come first; the test starts only after agreeing
  await expect(page.getByTestId("assessment-instructions")).toContainText("Leaving a second time ends the assessment");
  await expect(page.getByTestId("system-check")).toContainText("Full screen available");
  await expect(page.getByTestId("proctored")).toHaveCount(0);
  await expect(page.getByTestId("begin-assessment")).toBeDisabled();
  await page.getByTestId("agree-instructions").check();
  await page.getByTestId("begin-assessment").click();
  const shell = page.getByTestId("proctored");
  await expect(shell).toBeVisible();
  await expect.poll(() => page.evaluate(() => !!document.fullscreenElement)).toBe(true);
  // each problem reads as a question: the task, how input and output work, and a worked example
  await expect(page.getByRole("heading", { name: "Problem description" }).first()).toBeVisible();
  const spec = page.getByTestId("problem-spec").first();
  for (const part of ["Input format", "Output format", "Explanation"]) await expect(spec).toContainText(part);
  // three problems from Exercism, easy to hard, with the source and licence shown
  for (const [i, level] of ["Easy", "Medium", "Hard"].entries()) await expect(page.getByTestId(`problem-tab-${i + 1}`)).toContainText(level);
  await expect(page.getByTestId("problem-source")).toContainText("Exercism");

  // paste into the editor is blocked and recorded
  await page.locator(".monaco-editor").first().click();
  await page.keyboard.press("Control+V");
  await expect(page.getByText("Pasting is disabled during this test")).toBeVisible();
  // a blocked paste is recorded but is not leaving the test
  await expect(page.getByTestId("leave-count")).toHaveText("Left the test 0 of 2 times");

  // Run checks the examples only and saves nothing; Submit runs the hidden tests too
  await page.getByTestId("assessment-run").first().click();
  await expect(page.getByTestId("assessment-run-output").first()).toContainText(/examples? passed|did not compile|Time limit/, { timeout: 20_000 });
  await expect(page.getByTestId("assessment-run-output").first()).toContainText("Expected");
  // the learner can add their own input: Run shows what the program prints for it, unchecked
  await page.getByRole("tab", { name: "Testcase" }).click();
  await page.getByTestId("add-case").click();
  // an own case is written like the examples (name = value); change the value to something new
  const sample = await page.getByTestId("case-input").inputValue();
  const [name, value] = [sample.split(" = ")[0], sample.split(" = ").slice(1).join(" = ")];
  await page.getByTestId("case-input").fill(`${name} = ${value.startsWith('"') ? '"my own input"' : "7"}`);
  await expect(page.getByText("Your own input: Run shows what your program prints")).toBeVisible();
  await page.getByTestId("assessment-run").first().click();
  await expect(page.getByTestId("assessment-run-output").first()).toContainText("Input (your own)", { timeout: 20_000 });
  await page.getByTestId("assessment-submit").first().click();
  await expect(page.getByText(/tests \(incl. hidden\)/).first()).toBeVisible({ timeout: 20_000 });
  await expect(page.getByTestId("assessment-submit-output").first()).toContainText("Hidden tests");
  await page.getByTestId("finish-assessment").click();
  await page.getByTestId("confirm-finish").click();

  await expect(page.getByText("AI technical viva")).toBeVisible();
  await expect(page.getByTestId("leave-count")).toHaveText("Never left the test"); // the paste was not a leave
  await expect(page.getByTestId("viva-progress")).toContainText(/Question 1 of 15 · Round 1 of 6/);
  await page.getByTestId("end-viva").click();
  await page.getByTestId("confirm-end-viva").click();
  await expect(page.getByText("Competency verification")).toBeVisible();
  await expect(page.getByText(/1 blocked copy\/paste attempt/)).toBeVisible();
  await expect(page.getByTestId("proctored")).toHaveCount(0);
  await expect.poll(() => page.evaluate(() => !!document.fullscreenElement)).toBe(false);
  // below the pass mark: round scores, a re-teach of the weak rounds, then a retake with new questions
  await expect(page.getByTestId("viva-rounds")).toContainText("Viva not passed yet");
  await expect(page.getByTestId("reteach")).toContainText("Why we use it");
  while (await page.getByTestId("reteach-next").count()) await page.getByTestId("reteach-next").click();
  await page.getByTestId("reteach-retake").click();
  await expect(page.getByTestId("viva-progress")).toContainText("Question 1 of 15");
});

test("learner: a stack assessment is three projects that build an app until the tests pass", async ({ page }) => {
  // A speech recogniser like Chrome's in continuous mode: stop() does not report the end by itself.
  await page.addInitScript(() => {
    class FakeRecognizer { lang = ""; continuous = false; interimResults = false; onresult: ((e: unknown) => void) | null = null;
      onend: (() => void) | null = null; onerror: (() => void) | null = null;
      start() { setTimeout(() => this.onresult?.({ results: [[{ transcript: "It builds a small SQL schema" }]] }), 100); }
      stop() { /* Chrome may not call onend for seconds */ } abort() { this.onend?.(); } }
    (window as unknown as { SpeechRecognition: unknown }).SpeechRecognition = FakeRecognizer;
  });
  await page.goto("/login");
  await page.getByTestId("demo-associate").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/assessment");
  await page.getByTestId("start-sql").click();
  await page.getByTestId("agree-instructions").check();
  await page.getByTestId("begin-assessment").click();
  await expect(page.getByTestId("proctored")).toBeVisible();
  for (const [i, level] of ["Easy", "Medium", "Hard"].entries()) await expect(page.getByTestId(`problem-tab-${i + 1}`)).toContainText(level);
  await expect(page.getByTestId("problem-source")).toContainText("Project written by TalentPath");
  // the project's files are tabs of the editor; the visible tests are listed with their steps
  await expect(page.getByRole("tab", { name: "schema.sql" })).toBeVisible();
  await page.getByRole("tab", { name: "queries.sql" }).click();
  await expect(page.getByRole("tab", { name: "queries.sql" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByTestId("project-tests")).toContainText("Test 1:");
  await expect(page.getByTestId("project-tests")).toContainText("hidden tests check the remaining rules");
  // the starter files don't pass yet: Run says which test fails and why
  await page.getByTestId("assessment-run").click();
  await expect(page.getByTestId("assessment-run-output")).toContainText("Expected", { timeout: 20_000 });
  await page.getByTestId("assessment-submit").click();
  await expect(page.getByText(/tests \(incl. hidden\)/).first()).toBeVisible({ timeout: 20_000 });
  await page.getByTestId("finish-assessment").click();
  await page.getByTestId("confirm-finish").click();
  // the viva asks about the project that was written, and is answered by voice only
  await expect(page.getByText("AI technical viva")).toBeVisible();
  await expect(page.getByTestId("viva-answer")).toBeVisible();
  await expect(page.getByRole("textbox", { name: /your answer/i })).toHaveCount(0);
  // Stop works at once: the button changes back while the browser has not reported the end yet
  await page.getByTestId("viva-mic").click();
  await expect(page.getByTestId("viva-mic")).toContainText("Stop");
  await expect(page.getByTestId("viva-answer")).toContainText("It builds a small SQL schema");
  await page.getByTestId("viva-mic").click();
  await expect(page.getByTestId("viva-mic")).toContainText("Record again", { timeout: 500 });
  await expect(page.getByTestId("viva-send")).toBeEnabled({ timeout: 3_000 });
  await page.getByTestId("end-viva").click();
  await page.getByTestId("confirm-end-viva").click();
  await expect(page.getByText("Competency verification")).toBeVisible();
  await expect(page.getByTestId("proctored")).toHaveCount(0);
});

test("student: two goals run side by side, each with its own roadmap", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  for (const tech of ["Python", "JavaScript"]) {
    await page.goto("/start?tab=technology");
    await page.getByRole("button", { name: `Choose ${tech}` }).click();
    await page.getByRole("button", { name: /Start with 1/ }).click();
    await page.getByTestId("know-it-yes").click();
    // a new goal opens its diagnostic; a goal already in progress opens its roadmap instead of starting twice
    await expect(page.getByRole("heading", { name: "Diagnostic assessment" }).or(page.getByRole("heading", { name: "My roadmaps" }))).toBeVisible();
  }
  await page.goto("/roadmap");
  await expect(page.getByRole("tab", { name: "Overall" })).toBeVisible();
  await expect(page.getByRole("tab", { name: "Python" })).toBeVisible();
  await expect(page.getByRole("tab", { name: "JavaScript" })).toBeVisible();
  await page.getByRole("tab", { name: "JavaScript" }).click();
  await expect(page.getByText("Gap analysis")).toBeVisible();
  await page.goto("/studio");
  await expect(page.getByText(/Technology stacks · [2-9]/)).toBeVisible();
  await expect(page.getByText(/Career roles · \d/)).toBeVisible();
});

test("learner: leaving the proctored assessment twice ends it, and it does not count", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-associate").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/assessment");
  await page.getByTestId("start-javascript").click();
  await page.getByTestId("agree-instructions").check();
  await page.getByTestId("begin-assessment").click();
  await expect(page.getByTestId("proctored")).toBeVisible();
  await expect.poll(() => page.evaluate(() => !!document.fullscreenElement)).toBe(true);
  await expect(page.getByTestId("leave-count")).toHaveText("Left the test 0 of 2 times");

  // leaving full screen is one leave, however many signals the browser sends
  await page.evaluate(() => document.exitFullscreen());
  await expect(page.getByTestId("leave-count")).toHaveText("Left the test 1 of 2 times");
  await expect(page.getByTestId("proctor-warning")).toContainText("If you leave once more, the assessment ends");
  await page.getByTestId("enter-fullscreen").click();
  await expect.poll(() => page.evaluate(() => !!document.fullscreenElement)).toBe(true);
  await expect(page.getByTestId("leave-count")).toHaveText("Left the test 1 of 2 times");

  // the second leave ends the attempt
  await page.evaluate(() => document.exitFullscreen());
  await expect(page.getByTestId("assessment-ended")).toBeVisible();
  await expect(page.getByRole("heading", { name: /Assessment ended/ })).toBeVisible();
  await expect(page.getByTestId("proctored")).toHaveCount(0);
  await expect(page.getByTestId("retake-assessment")).toBeVisible();
  // a retake shows the instructions again before starting
  await page.getByTestId("retake-assessment").click();
  await expect(page.getByTestId("assessment-instructions")).toBeVisible();
});

test("student: asking the chatbot in a topic check makes it practice, with an analysis and a re-teach", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/start?tab=technology");
  await page.getByRole("button", { name: "Choose Python" }).click();
  await page.getByRole("button", { name: /Start with 1/ }).click();
  await page.getByTestId("know-it-yes").click();
  await expect(page.getByRole("heading", { name: "Diagnostic assessment" }).or(page.getByRole("heading", { name: "My roadmaps" }))).toBeVisible();
  await page.goto("/roadmap");
  await page.getByRole("tab", { name: /Python/ }).click();
  await expect(page.getByText("What Python needs, by technology")).toBeVisible();
  // the roadmap is built from the diagnostic: finish it first if this database has not yet
  const pending = page.getByRole("button", { name: "Continue the diagnostic" }).first();
  await expect(pending.or(page.getByTestId("take-check").first())).toBeVisible();
  if (await pending.isVisible()) {
    await pending.click();
    await finishDiagnostic(page);
    await page.goto("/roadmap");
    await page.getByRole("tab", { name: /Python/ }).click();
    await expect(page.getByText("What Python needs, by technology")).toBeVisible();
  }
  await page.getByTestId("take-check").first().click();
  // the check is proctored, in three panels: chatbot, answer or editor, task
  await expect(page.getByTestId("proctored")).toBeVisible();
  await expect.poll(() => page.evaluate(() => !!document.fullscreenElement)).toBe(true);
  for (const name of ["Chatbot", "Task"]) await expect(page.getByRole("region", { name })).toBeVisible();
  await expect(page.getByText(/this attempt will not complete the topic/)).toBeVisible();
  // the chatbot is there, but using it turns the attempt into practice
  await page.getByLabel("Ask the chatbot").fill("What does this question mean?");
  await page.getByTestId("check-help").click();
  await expect(page.getByText(/this attempt is now practice/)).toBeVisible();
  // answer every multiple-choice question; a coding task is left for the finish warning
  for (let n = 0; n < 8; n++) {
    const option = page.getByRole("radio").first();
    // stop on a coding task, or when every question is answered (the page stays on an answered one)
    if (!(await option.isVisible()) || (await option.getAttribute("aria-checked")) === "true") break;
    await option.click();
    await page.getByTestId("check-submit").click();
    await page.waitForTimeout(300);
  }
  await page.getByTestId("check-finish").click();
  await page.getByTestId("check-confirm-finish").click();
  await expect(page.getByTestId("check-score")).toBeVisible();
  await expect.poll(() => page.evaluate(() => !!document.fullscreenElement)).toBe(false);
  await expect(page.getByTestId("check-analysis")).not.toBeEmpty();
  await expect(page.getByTestId("topic-summary")).toContainText(/Strong|Needs practice|Weak/);
  await expect(page.getByText("Practice attempt: the chatbot was used")).toBeVisible();
  // the re-teach goes one topic at a time, then offers the retake
  await expect(page.getByTestId("reteach")).toContainText("Why we use it");
  for (let n = 0; n < 8 && (await page.getByTestId("reteach-next").isVisible()); n++) await page.getByTestId("reteach-next").click();
  await expect(page.getByTestId("reteach-retake")).toBeVisible();
});

test("mentor invites a student who accepts the privacy notice and joins", async ({ page, browser }) => {
  await page.goto("/login");
  await page.getByTestId("demo-mentor").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/people");
  await expect(page.getByRole("heading", { name: "Invite students" })).toBeVisible();
  const email = `new.student.${Date.now()}@college.example`;
  await page.getByTestId("invite-email").fill(email);
  await page.getByTestId("send-invite").click();
  const link = await page.getByTestId("one-time-link").inputValue();
  expect(link).toContain("/invite/");

  const ctx = await browser.newContext();
  const student = await ctx.newPage();
  await student.goto(new URL(link).pathname);
  await expect(student.getByRole("heading", { name: "Set up your account" })).toBeVisible();
  // wrong input shows an error under the field as you type, and the button stays off
  // numbers and symbols never appear in a name box
  await student.getByLabel("Full name").fill("Student123");
  await expect(student.getByLabel("Full name")).toHaveValue("Student");
  await student.getByLabel("Full name").fill("R");
  await expect(student.getByRole("alert").filter({ hasText: "at least 2 letters" })).toBeVisible();
  await student.getByLabel("Password", { exact: true }).fill("aaaaaaaa");
  await expect(student.getByRole("alert").filter({ hasText: "one letter and one number" })).toBeVisible();
  await student.getByTestId("consent").check();
  await expect(student.getByRole("button", { name: "Create account" })).toBeDisabled();
  await student.getByTestId("consent").uncheck();
  await student.getByLabel("Full name").fill("New Student");
  await expect(student.getByRole("alert").filter({ hasText: "Use letters only" })).toHaveCount(0);
  await student.getByLabel("Password", { exact: true }).fill("new-student-pass1");
  // the eye button shows and hides what was typed
  await expect(student.getByLabel("Password", { exact: true })).toHaveAttribute("type", "password");
  await student.getByRole("button", { name: "Show password" }).first().click();
  await expect(student.getByLabel("Password", { exact: true })).toHaveAttribute("type", "text");
  await student.getByRole("button", { name: "Hide password" }).click();
  await expect(student.getByLabel("Password", { exact: true })).toHaveAttribute("type", "password");
  await student.getByLabel("Confirm password").fill("new-student-pass1");
  await expect(student.getByRole("button", { name: "Create account" })).toBeDisabled();
  await student.getByTestId("consent").check();
  await student.getByRole("button", { name: "Create account" }).click();
  await expect(student.getByText("Welcome,")).toBeVisible();
  await ctx.close();

  await page.getByRole("link", { name: "My students" }).click();
  await expect(page.getByRole("cell", { name: /New Student/ })).toBeVisible();
  // the student's name opens their profile
  await page.getByRole("link", { name: "New Student" }).click();
  await expect(page.getByRole("heading", { name: "New Student" })).toBeVisible();
  await expect(page.getByText(email).first()).toBeVisible();
  await expect(page.getByText("Privacy notice")).toBeVisible();
  await expect(page.getByText("No learning goal chosen yet.")).toBeVisible();
  await page.getByRole("link", { name: "Invites", exact: true }).click();
  await expect(page.getByRole("cell", { name: email })).toBeVisible();
});

test("a learner raises a query and sees it waiting for a reply", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-associate").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.getByRole("link", { name: "Help & queries" }).click();
  await page.getByTestId("query-subject").fill("Cannot see my roadmap");
  await page.getByTestId("query-body").fill("The roadmap page is empty after the diagnostic.");
  await page.getByTestId("send-query").click();
  await expect(page.getByRole("heading", { name: "Cannot see my roadmap" })).toBeVisible();
  await expect(page.getByText("Waiting for reply")).toBeVisible();
  await page.getByTestId("query-reply").fill("It is still empty today.");
  await page.getByTestId("send-reply").click();
  await expect(page.getByText("It is still empty today.")).toBeVisible();
  // marking it resolved goes back to the list, on the Resolved tab, where the query now is
  await page.getByTestId("mark-resolved").click();
  await expect(page).toHaveURL(/\/queries\?status=resolved$/);
  await expect(page.getByRole("tab", { name: "Resolved" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByRole("link", { name: /Cannot see my roadmap/ }).first()).toBeVisible();
});

test("manager chooses the role, invites an associate and a mentor for a new college", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-manager").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/people");
  await expect(page.getByRole("heading", { name: "Invite people" })).toBeVisible();

  // an associate: no college needed
  const assoc = `new.assoc.${Date.now()}@virtusa.example`;
  await page.getByTestId("invite-role").selectOption("associate");
  await expect(page.getByTestId("invite-college")).toHaveCount(0);
  await page.getByTestId("invite-email").fill(assoc);
  await page.getByTestId("send-invite").click();
  await expect(page.getByTestId("one-time-link")).toBeVisible();

  // a mentor for a college that is not in the list yet: it is saved and assigned to this manager
  const email = `new.mentor.${Date.now()}@college.example`;
  const college = `New College ${Date.now()}`;
  await page.getByTestId("invite-role").selectOption("mentor");
  await page.getByTestId("invite-email").fill(email);
  await page.getByTestId("invite-college").selectOption("new");
  await page.getByTestId("new-college-name").fill(college);
  await page.getByTestId("new-college-city").fill("Coimbatore");
  await page.getByTestId("send-invite").click();
  await expect(page.getByText(`College "${college}" added`)).toBeVisible();
  await expect(page.getByTestId("invite-college").locator("option", { hasText: college })).toHaveCount(1);
  await page.getByRole("link", { name: "Invites", exact: true }).click();
  await expect(page.getByRole("cell", { name: email })).toBeVisible();
  await expect(page.getByRole("cell", { name: assoc })).toBeVisible();
});

test("mentor invites a whole class at once from a pasted list and a CSV file", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-mentor").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/people");
  await page.getByTestId("invite-many").click();
  const t = Date.now();
  await page.getByTestId("invite-emails").fill(`a.${t}@college.example, b.${t}@college.example\nnot-an-email`);
  await page.getByTestId("invite-csv").setInputFiles({
    name: "class.csv", mimeType: "text/csv", buffer: Buffer.from(`email\nc.${t}@college.example\n`) });
  await expect(page.getByTestId("invite-count")).toHaveText("3 emails found");
  await page.getByTestId("send-invite").click();
  const result = page.getByTestId("bulk-result");
  await expect(result).toContainText("3 invited, 1 not an email");
  await expect(result.getByRole("button", { name: "Copy link" })).toHaveCount(3);
  await expect(result.getByRole("button", { name: "Download links (CSV)" })).toBeVisible();
});

test("selecting your own name opens your profile", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.getByTestId("my-profile").first().click();
  await expect(page).toHaveURL(/\/profile$/);
  await expect(page.getByText("student@demo.talentpath.dev").first()).toBeVisible();
  // Edit profile: change the department and see it on the profile
  await page.getByTestId("edit-profile").click();
  await page.getByLabel("Department").fill("ECE");
  await page.getByTestId("save-profile").click();
  await expect(page.getByText("Profile saved")).toBeVisible();
  await expect(page.getByText("ECE")).toBeVisible();
});

test("My skills opens the verified skill profile, and your own profile has no monitoring-only link", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.getByRole("link", { name: "My skills" }).first().click();
  await expect(page).toHaveURL(/\/skills$/);
  await expect(page.getByRole("heading", { name: "Verified skill profile" })).toBeVisible();
  // "Full learning details" is the mentors' and managers' monitoring screen: a student would get "not allowed"
  await page.getByTestId("my-profile").first().click();
  await expect(page.getByText("student@demo.talentpath.dev").first()).toBeVisible();
  await expect(page.getByText("roadmap done", { exact: true })).toBeVisible();
  await expect(page.getByRole("link", { name: "Full learning details" })).toHaveCount(0);
});

test("in the people list, View profile and a click on the row both open the profile", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-mentor").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/people/directory");
  const row = page.getByTestId("person-row").first();
  await row.getByTestId("view-profile").click();
  await expect(page).toHaveURL(/\/people\/\d+$/);
  await expect(page.getByText("Joined")).toBeVisible();
  await page.goBack();
  await page.getByTestId("person-row").first().locator("td").nth(1).click();
  await expect(page).toHaveURL(/\/people\/\d+$/);
});

test("student: the quiz has a set of questions, offers a new set and moves on to the next topic", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/studio/python.lists");
  await page.getByRole("tab", { name: "Quiz", exact: true }).click();
  await expect(page.getByTestId("quiz-progress")).toHaveText("Question 1 of 5");
  for (let n = 1; n <= 5; n++) {
    await page.getByRole("radio").first().check();
    await page.getByRole("button", { name: "Check", exact: true }).click();
    await page.getByTestId("quiz-next").click();
  }
  await expect(page.getByTestId("quiz-done")).toBeVisible();
  await page.getByTestId("quiz-again").click();
  await expect(page.getByTestId("quiz-progress")).toHaveText("Question 1 of 5");
  for (let n = 1; n <= 5; n++) {
    await page.getByRole("radio").first().check();
    await page.getByRole("button", { name: "Check", exact: true }).click();
    await page.getByTestId("quiz-next").click();
  }
  // On a roadmap the next topic stays locked until this topic's check is passed (the quiz alone does not clear it),
  // and the panel says so; without a roadmap for this topic the learner moves straight on.
  const next = page.getByTestId("quiz-next-topic");
  const lockedNote = page.getByTestId("quiz-next-locked");
  await expect(next.or(lockedNote)).toBeVisible();
  if (await lockedNote.isVisible()) {
    await expect(lockedNote).toContainText("Pass this topic's check");
  } else {
    await next.click();
    await expect(page).not.toHaveURL(/python\.lists$/);
  }
});

test("student: new to a stack skips the diagnostic and gets a roadmap from the basics", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.getByRole("link", { name: "Explore technologies" }).click();
  await page.getByRole("tab", { name: /Technology stack/ }).click();
  await page.getByRole("button", { name: "Choose Django" }).click();
  await page.getByRole("button", { name: /Start with 1/ }).click();
  await expect(page.getByTestId("know-it-dialog")).toContainText("Do you already know Django?");
  await page.getByTestId("know-it-no").click();
  await expect(page).toHaveURL(/\/roadmap/);
  await expect(page.getByRole("heading", { name: "Diagnostic assessment" })).toHaveCount(0);
});

test("roadmap: plan tips pop up once, hide, and come back from the Plan tips button", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-associate").click(); // an associate has bench days, so the plan gets a fit note
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/start?tab=technology");
  await page.getByRole("button", { name: "Choose Angular" }).click();
  await page.getByRole("button", { name: /Start with 1/ }).click();
  const known = page.getByTestId("know-it-no");
  if (await known.isVisible().catch(() => false)) await known.click();
  await expect(page).toHaveURL(/\/roadmap/);
  await page.getByRole("tab", { name: /Angular/ }).click();
  const popup = page.getByTestId("plan-tips-popup");
  await expect(popup).toContainText("bench days");
  await popup.getByRole("button", { name: "Hide plan tips" }).click();
  await expect(popup).toHaveCount(0);
  await page.reload();
  await page.getByRole("tab", { name: /Angular/ }).click();
  await expect(page.getByTestId("plan-tips")).toBeVisible();
  await expect(popup).toHaveCount(0); // stays hidden after a reload
  await page.getByTestId("plan-tips").click();
  await expect(popup).toContainText("bench days");
});

test("student: Create with AI matches a listed stack instead of creating it twice", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.getByRole("link", { name: "Explore technologies" }).click();
  await page.getByRole("tab", { name: /Technology stack/ }).click();
  const box = page.getByTestId("create-technology");
  await expect(box).toContainText("Create it with AI");
  await box.getByLabel("New technology stack").fill("python");
  await box.getByRole("button", { name: /Create with AI/ }).click();
  await expect(page.getByText("Python is already listed")).toBeVisible();
  await expect(page.getByRole("button", { name: "Python selected" })).toHaveAttribute("aria-pressed", "true");
});

test("mentor messages a student, who reads it in Messages; follow-up lists who needs attention", async ({ page, browser }) => {
  await page.goto("/login");
  await page.getByTestId("demo-mentor").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/messages/send");
  await expect(page.getByRole("heading", { name: "Send a message" })).toBeVisible();
  const subject = `Checkpoint due ${Date.now()}`;
  await page.getByTestId("choose-people").check();
  await page.getByLabel("Search people").fill("Asha");
  await page.getByRole("checkbox", { name: /Asha/ }).check();
  await page.getByTestId("message-subject").fill(subject);
  await page.getByTestId("message-body").fill("Please finish the Python checkpoint by Friday.");
  await page.getByRole("checkbox", { name: "Also send it by email" }).uncheck();
  await page.getByTestId("send-message").click();
  await expect(page.getByText("Sent to 1 person")).toBeVisible();
  await page.goto("/messages/sent");
  await expect(page.getByText(subject)).toBeVisible();
  await page.goto("/follow-up");
  await expect(page.getByRole("heading", { name: "Follow-up" })).toBeVisible();

  const ctx = await browser.newContext();
  const student = await ctx.newPage();
  await student.goto("/login");
  await student.getByTestId("demo-student").click();
  await expect(student.getByText("Welcome,")).toBeVisible();
  await expect(student.getByRole("link", { name: /Messages/ }).getByLabel(/unread/)).toBeVisible();
  await student.getByRole("link", { name: /Messages/ }).click();
  await student.getByTestId("inbox").getByRole("button", { name: new RegExp(subject) }).click();
  await expect(student.getByText("Please finish the Python checkpoint by Friday.")).toBeVisible();
  await ctx.close();
});

test("chat: a student starts a chat with their mentor, who replies; both see one conversation", async ({ page, browser }) => {
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.getByRole("link", { name: /Messages/ }).click();
  await page.getByTestId("new-chat").click();
  // a student can write to their college's mentor, never to another student
  const contacts = page.getByTestId("contact-list");
  await expect(contacts.getByText("Mentor", { exact: true }).first()).toBeVisible();
  await expect(contacts.getByText("Student", { exact: true })).toHaveCount(0);
  const mentorName = (await contacts.getByRole("button").first().locator("span span").first().textContent())!.trim();
  await contacts.getByRole("button").first().click();
  await expect(page.getByTestId("chat-with")).toHaveText(mentorName);
  const question = `Can you check my roadmap? ${Date.now()}`;
  await page.getByTestId("chat-input").fill(question);
  await page.getByTestId("chat-input").press("Enter");
  await expect(page.getByTestId("chat-thread").getByText(question)).toBeVisible();
  await expect(page.getByTestId("chat-input")).toHaveValue("");

  const ctx = await browser.newContext();
  const mentor = await ctx.newPage();
  await mentor.goto("/login");
  await mentor.getByTestId("demo-mentor").click();
  await expect(mentor.getByText("Welcome,")).toBeVisible();
  await mentor.goto("/messages");
  const row = mentor.getByTestId("chat-list").getByRole("button", { name: new RegExp(question.replace(/[?]/g, "\\?")) });
  await expect(row).toBeVisible();
  await row.click();
  await expect(mentor.getByTestId("chat-thread").getByText(question)).toBeVisible();
  await mentor.getByTestId("chat-input").fill("Yes, after class today.");
  await mentor.getByTestId("chat-send").click();
  await expect(mentor.getByTestId("chat-thread").getByText("Yes, after class today.")).toBeVisible();
  await ctx.close();

  // the student's open chat picks up the reply without a reload, and their message shows as read
  await expect(page.getByTestId("chat-thread").getByText("Yes, after class today.")).toBeVisible({ timeout: 15_000 });
  await expect(page.getByTestId("chat-thread").getByLabel("Read").first()).toBeVisible();
});

test("tester: view as a student, report an issue with a marked-up screenshot, see it in Help & queries", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-tester").click();
  await expect(page.getByRole("heading", { name: "Testing" })).toBeVisible();
  await page.getByTestId("view-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await expect(page.getByTestId("back-to-tester")).toBeVisible();
  await expect(page.getByText("Test data only")).toHaveCount(0); // the old testing bar is gone

  await page.getByTestId("report-issue").click();
  const canvas = page.getByTestId("report-canvas");
  await expect(canvas).toBeVisible();
  // draw a box on the screenshot
  const box = (await canvas.boundingBox())!;
  await page.mouse.move(box.x + 20, box.y + 20);
  await page.mouse.down();
  await page.mouse.move(box.x + 120, box.y + 80, { steps: 5 });
  await page.mouse.up();
  await expect(page.getByRole("button", { name: "Undo" })).toBeEnabled();
  await page.getByTestId("report-title").fill("Overview card text is cut off");
  await page.getByTestId("report-description").fill("On the overview, the roadmap card's text is cut off at the right.");
  await page.getByTestId("report-send").click();
  await expect(page.getByText("Your report is in Help & queries")).toBeVisible();

  // back to the tester account: the report is listed with its screenshot
  await page.getByTestId("back-to-tester").click();
  await expect(page.getByRole("heading", { name: "Testing" })).toBeVisible();
  await page.getByRole("link", { name: "My reports" }).first().click();
  await page.getByText("Overview card text is cut off").click();
  await expect(page.getByText("Issue report (testing)")).toBeVisible();
  await expect(page.getByTestId("query-screenshot")).toBeVisible();
  await expect(page.getByText("Viewing as: Student")).toBeVisible();
});

test("manager: search the people they manage", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-manager").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/people/directory");
  const rows = page.getByTestId("person-row");
  await expect(rows.first()).toBeVisible();
  const all = await rows.count();
  await page.getByTestId("people-search").fill("ravi");
  await expect(rows).toHaveCount(1);
  await expect(rows.first()).toContainText("Ravi");
  await page.getByTestId("people-search").fill("nobody-matches-this");
  await expect(page.getByText(/No one matches/)).toBeVisible();
  await page.getByRole("button", { name: "Clear search" }).click();
  await expect(rows).toHaveCount(all);
});

test("forgot password tells you when an email isn't registered", async ({ page }) => {
  await page.goto("/forgot");
  await page.getByLabel("Email").fill("nobody.here@nowhere.example");
  await page.getByRole("button", { name: "Send reset link" }).click();
  await expect(page.getByText("No TalentPath account uses this email")).toBeVisible();
  await expect(page.getByLabel("Email")).toHaveValue("nobody.here@nowhere.example"); // the form stays, to correct it
});

test("admin re-invites a removed account with a new role, and changes a role", async ({ page, browser }) => {
  await signInAdmin(page);
  // a mentor invites a student who joins
  const email = `role.change.${Date.now()}@college.example`;
  const ctx = await browser.newContext();
  const m = await ctx.newPage();
  await m.goto("/login");
  await m.getByTestId("demo-mentor").click();
  await expect(m.getByText("Welcome,")).toBeVisible();
  await m.goto("/people");
  await m.getByTestId("invite-email").fill(email);
  await m.getByTestId("send-invite").click();
  const join = async (link: string, name: string, password: string) => {
    const p = await (await browser.newContext()).newPage();
    await p.goto(new URL(link).pathname);
    await p.getByLabel("Full name").fill(name);
    await p.getByLabel("Password", { exact: true }).fill(password);
    await p.getByLabel("Confirm password").fill(password);
    await p.getByTestId("consent").check();
    await p.getByRole("button", { name: "Create account" }).click();
    await expect(p).not.toHaveURL(/\/invite\//);   // signed in (a student lands on Overview, a tester on Testing)
    await expect(p.getByRole("button", { name: "Sign out" })).toBeVisible();
  };
  await join(await m.getByTestId("one-time-link").inputValue(), "Role Change", "first-pass-1");
  await ctx.close();

  // the admin changes the student to an associate
  await page.goto("/people/directory");
  await page.getByTestId("people-search").fill(email);
  const row = page.getByTestId("person-row");
  await expect(row).toHaveCount(1);
  await row.getByTestId("change-role").click();
  await page.getByTestId("role-editor-role").selectOption("manager");
  await page.getByTestId("role-editor-save").click();
  await expect(page.getByTestId("role-editor").getByText("Choose at least one college this manager can see")).toBeVisible();
  await page.getByTestId("role-editor-role").selectOption("associate");
  await page.getByTestId("role-editor-save").click();
  await expect(page.getByTestId("role-editor")).toHaveCount(0);
  await expect(row).toContainText(/associate/i);

  // removed, then invited again as a tester: accepting brings the same account back with the new role
  page.once("dialog", (d) => void d.accept());
  await row.getByRole("button", { name: "Remove" }).click();
  await expect(row).toContainText("removed");
  await page.goto("/people");
  await page.getByTestId("invite-email").fill(email);
  await page.getByTestId("invite-role").selectOption("tester");
  await page.getByTestId("send-invite").click();
  await expect(page.getByText(/account was removed: when they accept, the same account comes back/)).toBeVisible();
  await join(await page.getByTestId("one-time-link").inputValue(), "Role Change", "second-pass-2");
  await page.goto("/people/directory");
  await page.getByTestId("people-search").fill(email);
  await expect(row).toHaveCount(1);
  await expect(row).toContainText(/tester/i);
  await expect(row).toContainText("active");
});

test("the TalentPath logo opens each role's home page, also from Testing and on a phone", async ({ page, browser }) => {
  // a student: Overview
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/profile");
  await page.getByTestId("brand-home").click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByText("Welcome,")).toBeVisible();

  // a tester: Testing, even when already on Testing or another page
  const t = await (await browser.newContext()).newPage();
  await t.goto("/login");
  await t.getByTestId("demo-tester").click();
  await expect(t).toHaveURL(/\/testing$/);
  await t.goto("/queries");
  await t.getByTestId("brand-home").click();
  await expect(t).toHaveURL(/\/testing$/);
  await t.getByTestId("brand-home").click();
  await expect(t).toHaveURL(/\/testing$/);
  await expect(t.getByRole("heading", { name: "Choose a view to test" })).toBeVisible();

  // a phone: the header logo is a link too
  const m = await (await browser.newContext({ viewport: { width: 390, height: 844 } })).newPage();
  await m.goto("/login");
  await m.getByTestId("demo-mentor").click();
  await expect(m.getByText("Welcome,")).toBeVisible();
  await m.goto("/college");
  await m.getByTestId("brand-home-mobile").click();
  await expect(m).toHaveURL(/\/$/);
});

test("mentor sees a student's activity, stage, mistakes and improvement, with empty states for a new student", async ({ page, browser }) => {
  await page.goto("/login");
  await page.getByTestId("demo-mentor").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  // a student with practice history
  await page.goto("/people/directory");
  await page.getByTestId("people-search").fill("Bala");
  await page.getByTestId("person-row").first().getByTestId("view-profile").click();
  const activity = page.getByTestId("activity-card");
  await expect(activity).toBeVisible();
  await expect(activity.getByText("Last practice")).toBeVisible();
  await expect(activity.getByText("No practice yet")).toHaveCount(0);
  const progress = page.getByTestId("progress-card");
  await expect(progress.getByTestId("stage-detail")).toBeVisible();
  await expect(progress.getByTestId("mistakes")).toContainText(/Dictionar/i);
  await expect(progress.getByTestId("improvement-empty")).toBeVisible(); // practice in one week only

  // a student who has just joined: clear empty states
  await page.goto("/people");
  const email = `quiet.${Date.now()}@college.example`;
  await page.getByTestId("invite-email").fill(email);
  await page.getByTestId("send-invite").click();
  const link = await page.getByTestId("one-time-link").inputValue();
  const s = await (await browser.newContext()).newPage();
  await s.goto(new URL(link).pathname);
  await s.getByLabel("Full name").fill("Quiet Student");
  await s.getByLabel("Password", { exact: true }).fill("quiet-pass-1");
  await s.getByLabel("Confirm password").fill("quiet-pass-1");
  await s.getByTestId("consent").check();
  await s.getByRole("button", { name: "Create account" }).click();
  await expect(s.getByText("Welcome,")).toBeVisible();
  await page.goto("/people/directory");
  await page.getByTestId("people-search").fill(email);
  await page.getByTestId("person-row").first().getByTestId("view-profile").click();
  await expect(page.getByTestId("activity-card").getByText("No practice yet")).toBeVisible();
  await expect(page.getByTestId("activity-card").getByText("Last sign-in")).toBeVisible();
  await expect(page.getByTestId("progress-card").getByText("Not started")).toBeVisible();
  await expect(page.getByTestId("mistakes-empty")).toBeVisible();
  await expect(page.getByTestId("improvement-empty")).toBeVisible();
});

test("mentor changes their profile picture: wrong files are refused, the picture is previewed, saved and kept after reload", async ({ page }) => {
  // an 8×8 PNG, red on the left and blue on the right, so moving it in the frame changes what is saved
  const png = Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAFElEQVR4nGP4z8AAR0jM/wxDSwIA6TA/wRjsoYgAAAAASUVORK5CYII=", "base64");
  await page.goto("/login");
  await page.getByTestId("demo-mentor").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/profile");
  await page.getByTestId("edit-profile").click();
  const editor = page.getByTestId("avatar-editor");
  await page.getByTestId("avatar-file").setInputFiles({ name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("hello") });
  await expect(editor.getByText("Choose a PNG, JPEG or WebP image")).toBeVisible();
  await page.getByTestId("avatar-file").setInputFiles({ name: "broken.png", mimeType: "image/png", buffer: Buffer.from("not an image") });
  await expect(editor.getByText(/could not be read/)).toBeVisible();
  await page.getByTestId("avatar-file").setInputFiles({ name: "me.png", mimeType: "image/png", buffer: png });
  await expect(editor.getByText("Preview only")).toBeVisible();
  await expect(editor.getByTestId("avatar-image")).toBeVisible();
  // adjust before saving: zoom in, drag the picture, and the preview follows; Reset puts it back
  await expect(editor.getByTestId("avatar-cropper")).toBeVisible();
  const before = await editor.getByTestId("avatar-image").getAttribute("src");
  await editor.getByTestId("avatar-zoom").fill("2.5");
  const frame = editor.getByTestId("avatar-crop-frame");
  const box = (await frame.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 60, box.y + box.height / 2 + 30, { steps: 5 });
  await page.mouse.up();
  await expect.poll(() => editor.getByTestId("avatar-image").getAttribute("src")).not.toBe(before);
  await editor.getByTestId("avatar-crop-reset").click();
  await expect(editor.getByTestId("avatar-zoom")).toHaveValue("1");
  await page.getByTestId("avatar-save").click();
  await expect(editor.getByTestId("avatar-cropper")).toHaveCount(0);
  await expect(page.getByText("Profile picture saved")).toBeVisible();
  await page.reload();
  await expect(page.getByTestId("avatar-image").first()).toBeVisible();
  await expect(page.getByTestId("sidebar-avatar")).toBeVisible();
  // remove it again so other tests see the initials
  await page.getByTestId("edit-profile").click();
  await page.getByTestId("avatar-remove").click();
  await expect(page.getByText("Profile picture removed")).toBeVisible();
  await expect(page.getByTestId("sidebar-avatar")).toHaveCount(0);
});

test("clearing a number box leaves it empty instead of showing 0", async ({ page }) => {
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/start?tab=recommendation");
  const hours = page.getByLabel("Learning hours per day");
  if (!(await hours.isVisible().catch(() => false))) await page.getByRole("button", { name: "Edit", exact: true }).first().click();
  await hours.fill("");
  await expect(hours).toHaveValue("");
  await expect(page.getByText("Enter a value between 1 and 24")).toHaveCount(0);
  await expect(hours).not.toHaveAttribute("aria-invalid", "true");
  await hours.fill("30");
  await expect(page.getByText("Enter a value between 1 and 24")).toBeVisible();
  await hours.fill("3");
  await expect(page.getByText("Enter a value between 1 and 24")).toHaveCount(0);
  // number boxes take digits only: e, E, + and - are never typed in
  await hours.fill("");
  await hours.pressSequentially("e+-E1");
  await expect(hours).toHaveValue("1");
});

test("a skill claimed from a certificate gets an uploaded or existing certificate", async ({ page }) => {
  const pdf = Buffer.from("JVBERi0xLjMKJeLjz9MKMSAwIG9iago8PAovUHJvZHVjZXIgKHB5cGRmKQo+PgplbmRvYmoKMiAwIG9iago8PAovVHlwZSAvUGFnZXMKL0NvdW50IDEKL0tpZHMgWyA0IDAgUiBdCj4+CmVuZG9iagozIDAgb2JqCjw8Ci9UeXBlIC9DYXRhbG9nCi9QYWdlcyAyIDAgUgo+PgplbmRvYmoKNCAwIG9iago8PAovVHlwZSAvUGFnZQovUmVzb3VyY2VzIDw8Cj4+Ci9NZWRpYUJveCBbIDAuMCAwLjAgMTAwIDEwMCBdCi9QYXJlbnQgMiAwIFIKPj4KZW5kb2JqCnhyZWYKMCA1CjAwMDAwMDAwMDAgNjU1MzUgZiAKMDAwMDAwMDAxNSAwMDAwMCBuIAowMDAwMDAwMDU0IDAwMDAwIG4gCjAwMDAwMDAxMTMgMDAwMDAgbiAKMDAwMDAwMDE2MiAwMDAwMCBuIAp0cmFpbGVyCjw8Ci9TaXplIDUKL1Jvb3QgMyAwIFIKL0luZm8gMSAwIFIKPj4Kc3RhcnR4cmVmCjI1NgolJUVPRgo=", "base64");
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/start?tab=recommendation");
  const add = page.getByRole("combobox", { name: "Add a skill" });
  if (!(await add.isVisible().catch(() => false))) await page.getByRole("button", { name: "Edit", exact: true }).first().click();
  const source = page.getByLabel("Angular source");
  if (!(await source.isVisible().catch(() => false))) {
    await add.fill("Angular");
    await add.press("Enter");
  }
  await source.selectOption("certificate");
  await expect(page.getByText("No certificate attached yet")).toBeVisible();
  await page.getByTestId("certificate-choose").click();
  const panel = page.getByTestId("certificate-panel");
  // Nothing filled in: each field says what's missing.
  await panel.getByTestId("certificate-upload").click();
  await expect(panel.getByText("Choose a certificate file")).toBeVisible();
  await expect(panel.getByText("Enter the certificate name")).toBeVisible();
  await panel.getByTestId("certificate-file").setInputFiles({ name: "angular-cert.pdf", mimeType: "application/pdf", buffer: pdf });
  await panel.getByTestId("certificate-name").fill("Angular Developer");
  await panel.getByTestId("certificate-issuer").fill("Google");
  await panel.getByTestId("certificate-date").fill("2026-05-10");
  await panel.getByTestId("certificate-upload").click();
  await expect(page.getByTestId("certificate-summary")).toContainText("angular-cert.pdf");
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("Profile saved")).toBeVisible();
  // After a reload the link is kept, and the same file can be picked again from the profile's certificates.
  await page.reload();
  if (!(await source.isVisible().catch(() => false))) await page.getByRole("button", { name: "Edit", exact: true }).first().click();
  await expect(page.getByTestId("certificate-summary")).toContainText("angular-cert.pdf");
  await page.getByTestId("certificate-choose").click();
  await expect(page.getByTestId("certificate-use")).toHaveCount(1);
  await expect(page.getByTestId("certificate-use")).toHaveText("Selected");
});

test("studio: lesson on the left, tutor on the right, and a thin Code strip on a theory-only topic", async ({ page }) => {
  await page.setViewportSize({ width: 1600, height: 900 });
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  await page.goto("/studio/aws.core");
  const learn = page.locator('section[aria-label="Learn & practise"]');
  const tutor = page.locator('section[aria-label="E.D.I.T.H."]');
  await expect(learn).toBeVisible();
  await expect(tutor).toBeVisible();
  const [l, t] = [await learn.boundingBox(), await tutor.boundingBox()];
  expect(l!.x).toBeLessThan(t!.x);
  // The Code panel is a strip that can still be opened.
  await expect(page.locator('section[aria-label="Code"]')).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Show Code" })).toBeVisible();
  // Theory only: no worked example code.
  await expect(learn.getByText("Worked example")).toHaveCount(0);
  await page.getByRole("button", { name: "Show Code" }).click();
  await expect(page.locator('section[aria-label="Code"]')).toContainText("No code editor for AWS");
  // ...and hidden again with its own button
  await page.getByRole("button", { name: "Hide Code" }).click();
  await expect(page.getByRole("button", { name: "Show Code" })).toBeVisible();
});

test("studio: the Code strip opens on a theory topic even when Code was hidden on an earlier topic", async ({ page }) => {
  await page.setViewportSize({ width: 1600, height: 900 });
  await page.goto("/login");
  await page.getByTestId("demo-student").click();
  await expect(page.getByText("Welcome,")).toBeVisible();
  // the Studio remembers panel layout in this browser: Code hidden earlier, e.g. on a Python topic
  await page.evaluate(() => localStorage.setItem("talentpath.studio.layout",
    JSON.stringify({ widths: { tutor: 0.28, code: 0.42, learn: 0.3 }, collapsed: ["code"] })));
  await page.goto("/studio/aws.core");
  await page.getByRole("button", { name: "Show Code" }).click();
  await expect(page.locator('section[aria-label="Code"]')).toContainText("No code editor for AWS");
});
