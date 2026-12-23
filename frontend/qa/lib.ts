// Records test cases in the format QA reviews expect: ID, scenario, data, expected, actual, pass/fail, evidence.
import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test, type Locator, type Page } from "@playwright/test";

export const OUT = join(dirname(fileURLToPath(import.meta.url)), "..", "qa-results");
mkdirSync(join(OUT, "evidence"), { recursive: true });

export type Case = {
  id: string; category: string; screen: string; scenario: string; preconditions?: string; steps?: string;
  data: string; expected: string; severity?: "Critical" | "High" | "Medium" | "Low";
};
export type Result = Case & { actual: string; status: "Pass" | "Fail" | "N/A"; evidence: string };

const results: Result[] = [];

/** Runs one test case. The check returns whether it passed and what actually happened. */
export async function tc(page: Page | null, c: Case, check: () => Promise<{ pass: boolean; actual: string }>) {
  let pass = false;
  let actual: string;
  try {
    ({ pass, actual } = await check());
  } catch (e) {
    actual = `Test could not complete: ${(e as Error).message.split("\n")[0].slice(0, 200)}`;
  }
  let evidence = "";
  if (!pass && page) {
    evidence = `evidence/${c.id}.png`;
    await page.screenshot({ path: join(OUT, evidence), fullPage: false }).catch(() => { evidence = ""; });
  }
  results.push({ ...c, actual, status: pass ? "Pass" : "Fail", evidence, severity: pass ? undefined : c.severity ?? "Medium" });
}

export function na(c: Case, reason: string) {
  results.push({ ...c, actual: reason, status: "N/A", evidence: "" });
}

export function save(group: string) {
  mkdirSync(join(OUT, "cases"), { recursive: true });
  const rows = results.splice(0);
  writeFileSync(join(OUT, "cases", `${group}.json`), JSON.stringify(rows, null, 2));
  // Send only the current run's IDs and verdicts, never form data or past reports.
  test.info().annotations.push({
    type: "qa-results",
    description: JSON.stringify(rows.map(({ id, status }) => ({ id, status }))),
  });
}

export async function alerts(page: Page): Promise<string> {
  await page.waitForTimeout(150);
  const texts = await page.getByRole("alert").allInnerTexts();
  return texts.map((t) => t.trim()).filter(Boolean).join(" | ");
}

export const invalid = (l: Locator) => l.evaluate((e) => !(e as HTMLInputElement).checkValidity());

export async function signIn(page: Page, role: "Student" | "Mentor" | "Associate" | "Manager" | "Tester") {
  await page.goto("/login");
  await page.getByTestId(`demo-${role.toLowerCase()}`).click();
  await expect(page).not.toHaveURL(/\/login/);
}

export async function signOut(page: Page) {
  await page.getByRole("button", { name: "Sign out" }).first().click();
  await expect(page).toHaveURL(/\/login/);
}

/** A one-time invite link for a new student, created by the demo mentor. */
export async function studentInvite(page: Page, email: string): Promise<string> {
  await signIn(page, "Mentor");
  await page.goto("/people");
  await page.getByTestId("invite-email").fill(email);
  await page.getByTestId("send-invite").click();
  const link = await page.getByTestId("one-time-link").inputValue();
  await signOut(page);
  return new URL(link).pathname;
}

/** Creates an administrator the way a real deployment does, and signs in as them. */
export async function signInAdmin(page: Page) {
  const backend = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "backend");
  const py = process.platform === "win32" ? join(backend, ".venv", "Scripts", "python.exe") : join(backend, ".venv", "bin", "python");
  const link = execFileSync(py, ["-m", "app.admin_cli", "invite-admin", `qa.admin.${Date.now()}@e2e.example`], {
    cwd: backend, env: { ...process.env, TALENTPATH_DATABASE_URL: "sqlite:///./e2e.db" }, encoding: "utf8",
  }).trim().split("\n").pop()!;
  await page.goto(new URL(link).pathname);
  await page.getByLabel("Full name").fill("QA Administrator");
  await page.getByLabel("Password", { exact: true }).fill("admin-pass-1");
  await page.getByLabel("Confirm password").fill("admin-pass-1");
  await page.getByTestId("consent").check();
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/people/);
}

export async function overflow(page: Page): Promise<number> {
  return page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
}

/** Waits past the 2-second opening screen until the page itself is showing. */
export async function ready(page: Page) {
  await page.locator("main h1, main [role=alert], form, [data-testid=unreachable]").first().waitFor({ timeout: 15_000 });
  await page.waitForTimeout(400);
}
