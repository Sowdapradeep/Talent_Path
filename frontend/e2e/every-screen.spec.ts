// Every screen, as every role, on a desktop and a phone screen: each must open without the error page, without a
// script error, without a server error (5xx) and without spilling sideways on a phone. The screens come from the
// role's own sidebar, so a new menu item is tested automatically.
import { execFileSync } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test, type Page } from "@playwright/test";

const ROLES = ["Student", "Mentor", "Associate", "Manager", "Tester"] as const;
const PHONE = { width: 390, height: 844 };
const DESKTOP = { width: 1366, height: 800 };

type Problem = string;

// every screen without an id in its address, for opening as roles whose menu doesn't show it
const ALL_SCREENS = ["/", "/start?tab=role", "/roadmap", "/studio", "/assessment", "/skills", "/messages", "/messages/send",
  "/messages/sent", "/queries", "/follow-up", "/people", "/people/invites", "/people/directory", "/activity", "/catalog-review",
  "/testing", "/college", "/manager/academic", "/manager/associates", "/manager/projects", "/profile"];

function watch(page: Page, problems: Problem[]) {
  page.on("pageerror", (e) => problems.push(`script error: ${e.message}`));
  page.on("response", (r) => {
    if (r.status() >= 500 && r.url().includes("/api/")) problems.push(`server error ${r.status()} on ${new URL(r.url()).pathname}`);
  });
}

async function check(page: Page, path: string, problems: Problem[], label: string) {
  const before = problems.length;
  // 30 s allows for the test server compiling the site on the first visit; a screen that never shows is a problem
  try {
    await page.goto(path, { timeout: 30_000, waitUntil: "domcontentloaded" });
    await page.locator("main, form, h1").first().waitFor({ timeout: 30_000 });
  } catch {
    problems.push("did not finish loading within 30 s");
  }
  await page.waitForLoadState("networkidle", { timeout: 4000 }).catch(() => undefined);
  // a screen must settle: a loading spinner still turning after 8 s is a screen that never finishes
  const spinner = page.getByRole("img", { name: "Loading" });
  const settled = await spinner.first().waitFor({ state: "hidden", timeout: 8_000 }).then(() => true, () => false);
  if (!settled && await spinner.count()) problems.push("still loading after 8 s");
  if (await page.getByText("Something went wrong on this screen").count()) problems.push("error page shown");
  if (await page.getByRole("heading", { name: "Page not found" }).count()) problems.push("page not found");
  const vp = page.viewportSize();
  if (vp && vp.width <= PHONE.width) {
    const extra = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    if (extra > 2) problems.push(`spills ${extra}px sideways on a phone`);
  }
  for (let i = before; i < problems.length; i++) problems[i] = `${label} ${path}: ${problems[i]}`;
}

async function signIn(page: Page, role: string) {
  await page.goto("/login");
  await page.getByTestId(`demo-${role.toLowerCase()}`).click();
  await expect(page).not.toHaveURL(/\/login/);
  await page.waitForLoadState("networkidle", { timeout: 4000 }).catch(() => undefined);
}

async function sidebarLinks(page: Page): Promise<string[]> {
  await expect(page.locator("aside nav a[href]").first()).toBeVisible(); // the sidebar has drawn
  await page.waitForLoadState("networkidle", { timeout: 4000 }).catch(() => undefined);
  const hrefs = await page.locator("aside nav a[href]").evaluateAll((as) => as.map((a) => a.getAttribute("href") ?? ""));
  return [...new Set(["/", "/profile", ...hrefs.filter((h) => h.startsWith("/"))])];
}

/** Screens reached from a list: the first person's profile and the first student's detail page. */
async function detailLinks(page: Page): Promise<string[]> {
  const out: string[] = [];
  for (const list of ["/people/directory", "/college"]) {
    await page.goto(list, { waitUntil: "domcontentloaded" });
    await page.waitForLoadState("networkidle", { timeout: 4000 }).catch(() => undefined);
    const links = page.locator('main a[href^="/people/"]:not([href$="/invites"]):not([href$="/directory"]), main a[href^="/college/students/"]');
    await links.first().waitFor({ timeout: 5_000 }).catch(() => undefined);
    const href = (await links.count()) ? await links.first().getAttribute("href") : null;
    if (href) out.push(href);
  }
  return out;
}

for (const role of ROLES) {
  test(`every ${role.toLowerCase()} screen opens cleanly on desktop and phone`, async ({ page }) => {
    test.setTimeout(600_000);
    const problems: Problem[] = [];
    watch(page, problems);
    await page.setViewportSize(DESKTOP);
    await signIn(page, role);
    const screens = [...await sidebarLinks(page), ...await detailLinks(page)];
    expect(screens.length).toBeGreaterThan(3);
    for (const s of screens) await check(page, s, problems, `${role}, desktop:`);
    await page.setViewportSize(PHONE);
    for (const s of screens) await check(page, s, problems, `${role}, phone:`);
    await page.setViewportSize(DESKTOP);
    for (const s of ALL_SCREENS.filter((x) => !screens.includes(x))) await check(page, s, problems, `${role}, opened by address:`);
    expect(problems, problems.join("\n")).toEqual([]);
  });
}

test("every administrator screen opens cleanly on desktop and phone", async ({ page }) => {
  test.setTimeout(600_000);
  // the first administrator is created the way a real deployment does it: the server command prints an invite link
  const backend = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "backend");
  const py = process.platform === "win32" ? join(backend, ".venv", "Scripts", "python.exe") : join(backend, ".venv", "bin", "python");
  const link = execFileSync(py, ["-m", "app.admin_cli", "invite-admin", `admin.${Date.now()}@e2e.example`], {
    cwd: backend, env: { ...process.env, TALENTPATH_DATABASE_URL: "sqlite:///./e2e.db" }, encoding: "utf8",
  }).trim().split("\n").pop()!;
  const problems: Problem[] = [];
  watch(page, problems);
  await page.setViewportSize(DESKTOP);
  await page.goto(new URL(link).pathname);
  await page.getByLabel("Full name").fill("Test Administrator");
  await page.getByLabel("Password", { exact: true }).fill("admin-pass-1");
  await page.getByLabel("Confirm password").fill("admin-pass-1");
  await page.getByTestId("consent").check();
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/people/);
  const screens = [...await sidebarLinks(page), ...await detailLinks(page)];
  for (const s of screens) await check(page, s, problems, "Admin, desktop:");
  await page.setViewportSize(PHONE);
  for (const s of screens) await check(page, s, problems, "Admin, phone:");
  expect(problems, problems.join("\n")).toEqual([]);
});

test("the signed-out screens open cleanly on desktop and phone", async ({ page }) => {
  test.setTimeout(240_000);
  const problems: Problem[] = [];
  watch(page, problems);
  const screens = ["/login", "/forgot", "/privacy", "/reset/not-a-real-token-0000000000", "/invite/not-a-real-token-0000000000"];
  for (const size of [DESKTOP, PHONE]) {
    await page.setViewportSize(size);
    for (const s of screens) await check(page, s, problems, size === PHONE ? "Signed out, phone:" : "Signed out, desktop:");
  }
  expect(problems, problems.join("\n")).toEqual([]);
});
