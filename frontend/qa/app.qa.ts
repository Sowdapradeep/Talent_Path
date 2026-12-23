// Checklist sections 13–18: buttons, navigation, screen sizes, accessibility, loading states and UI security.
import { readdirSync, readFileSync, existsSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { alerts, na, overflow, ready, save, signIn, signOut, tc } from "./lib";

test.describe.configure({ mode: "serial" });

const SIDEBAR_LINKS = "aside nav a[href]";
/** Every sidebar address, once the sidebar has rendered. Empty when it never does: callers must treat that as a failure. */
async function sidebarHrefs(page: Page): Promise<string[]> {
  const links = page.locator(SIDEBAR_LINKS);
  await links.first().waitFor({ timeout: 15_000 }).catch(() => undefined);
  return links.evaluateAll((as) => as.map((a) => a.getAttribute("href") ?? ""));
}

// Loading placeholders. The code editor's own one is left out: the editor is downloaded separately from the page.
const EDITOR_LOADING = ".animate-pulse.rounded-none";
const LOADING = '[aria-busy="true"], .animate-pulse:not(.rounded-none), .animate-spin';

/** Waits until the page shows its own heading and nothing on it is still loading. */
async function loaded(page: Page, heading: string | RegExp) {
  await expect(page.locator("h1").first()).toHaveText(heading, { timeout: 15_000 });
  await expect(page.locator(LOADING)).toHaveCount(0, { timeout: 20_000 });
}

/** Waits for fades and colour transitions to end (endless ones, such as spinners, don't count). */
async function animationsDone(page: Page) {
  await page.waitForFunction(() => document.getAnimations().every((a) =>
    a.playState !== "running" || a.effect?.getComputedTiming().iterations === Infinity), undefined, { timeout: 10_000 });
}

type Theme = "light" | "dark";
/** Waits until a theme is applied, stored and offered to switch back, and the ink-splash transition is over. */
async function themeSettled(page: Page, theme: Theme) {
  await page.waitForFunction((t) => {
    const root = document.documentElement.classList;
    return root.contains("dark") === (t === "dark") && !root.contains("theme-ink") && localStorage.getItem("talentpath.theme") === t;
  }, theme, { timeout: 10_000 });
  await expect(page.getByRole("button", { name: `Switch to ${theme === "dark" ? "light" : "dark"} theme` })).toBeVisible({ timeout: 15_000 });
  await animationsDone(page);
}

/** What each student sidebar link must open: the page heading and, on Start learning, the selected tab. */
const STUDENT_PAGES: Record<string, { heading: string | RegExp; tab?: string }> = {
  "/": { heading: /^Welcome, / },
  "/start?tab=role": { heading: "Start learning", tab: "Career role" },
  "/start?tab=technology": { heading: "Start learning", tab: "Technology stack" },
  "/start?tab=recommendation": { heading: "Start learning", tab: "AI recommendation" },
  "/roadmap": { heading: "My roadmaps" },
  "/studio": { heading: "Learning Studio" },
  "/assessment": { heading: "Assessment & viva" },
  "/skills": { heading: "Verified skill profile" },
  "/messages": { heading: "Messages" },
  "/queries": { heading: "Help & queries" },
};

test("Navigation and routing", async ({ page }) => {
  const S = "Navigation";
  await tc(page, { id: "TC-NAV-01", category: "14 Navigation", screen: S, scenario: "Signed-out visit to a private page", data: "/roadmap", expected: "Sent to Sign in" }, async () => {
    await page.goto("/roadmap");
    await expect(page).toHaveURL(/\/login/);
    return { pass: true, actual: "Sent to Sign in" };
  });
  await tc(page, { id: "TC-NAV-02", category: "14 Navigation", screen: S, scenario: "After signing in, returns to the page asked for", data: "/roadmap → sign in", expected: "Lands on /roadmap" }, async () => {
    await page.getByLabel("Email").fill("student@demo.talentpath.dev");
    await page.getByLabel("Password", { exact: true }).fill("talentpath123");
    await page.getByRole("button", { name: "Sign in" }).click();
    await page.waitForURL((u) => !u.pathname.startsWith("/login"));
    return { pass: page.url().endsWith("/roadmap"), actual: `Landed on ${new URL(page.url()).pathname}` };
  });
  await tc(page, { id: "TC-NAV-03", category: "14 Navigation", screen: S, scenario: "Every sidebar link opens its page", data: "all student menu links: click each one, then reload it", expected: "All the student links are there; each opens its own page, fully loaded, with no error" }, async () => {
    const hrefs = await sidebarHrefs(page);
    const missing = Object.keys(STUDENT_PAGES).filter((h) => !hrefs.includes(h));
    const broken = missing.map((h) => `${h} (not in the sidebar)`);
    const opened = async (h: string, want: { heading: string | RegExp; tab?: string }) => {
      await expect(page).toHaveURL((u) => u.pathname + u.search === h);
      await loaded(page, want.heading);
      await expect(page.locator(`aside nav a[href="${h}"]`)).toHaveAttribute("aria-current", "page");
      if (want.tab) await expect(page.getByRole("tab", { selected: true })).toContainText(want.tab);
      if (await page.getByText(/Something went wrong|Page not found|has been updated/).count()) throw new Error("error page");
      if (await page.getByTestId("no-access").count()) throw new Error("no access");
      if (await page.locator("main").getByRole("button", { name: "Retry" }).count()) throw new Error(`data did not load: ${await alerts(page)}`);
    };
    for (const h of hrefs) {
      const want = STUDENT_PAGES[h];
      if (!want) { broken.push(`${h} (no expected page listed in STUDENT_PAGES)`); continue; }
      try {
        await page.locator(`aside nav a[href="${h}"]`).click();
        await opened(h, want);
        await page.reload(); // the address also works on its own
        await opened(h, want);
      } catch (e) {
        broken.push(`${h} (${(e as Error).message.split("\n")[0]!.slice(0, 120)})`);
        await page.goto("/").catch(() => undefined); // the next link starts from a working page
      }
    }
    return { pass: hrefs.length > 0 && !broken.length, actual: !hrefs.length ? "No links in the sidebar" : broken.length ? `Broken: ${broken.join(", ")}` : `${hrefs.length} links open their pages` };
  });
  await tc(page, { id: "TC-NAV-04", category: "14 Navigation", screen: S, scenario: "Browser back and forward", data: "Overview → Roadmap → Studio, back, forward", expected: "Back = Roadmap, Forward = Studio" }, async () => {
    await page.goto("/"); await page.goto("/roadmap"); await page.goto("/studio");
    await page.goBack(); const back = new URL(page.url()).pathname;
    await page.goForward(); const fwd = new URL(page.url()).pathname;
    return { pass: back === "/roadmap" && fwd === "/studio", actual: `Back: ${back}; Forward: ${fwd}` };
  });
  await tc(page, { id: "TC-NAV-05", category: "14 Navigation", screen: S, scenario: "Unknown address", data: "/no-such-page", expected: "\"Page not found\" with a way back" }, async () => {
    await page.goto("/no-such-page");
    const ok = await page.getByRole("heading", { name: "Page not found" }).isVisible({ timeout: 10_000 }).catch(() => false)
      || await page.getByRole("heading", { name: "Page not found" }).waitFor({ timeout: 10_000 }).then(() => true, () => false);
    return { pass: ok, actual: ok ? "Shows Page not found" : "No 404 page" };
  });
  await tc(page, { id: "TC-NAV-06", category: "14 Navigation / 18 Security", screen: S, scenario: "Another role's page by address", data: "student opens /manager/projects and /people/directory", expected: "No access message; no data" }, async () => {
    const out: string[] = [];
    for (const p of ["/manager/projects", "/people/directory"]) {
      await page.goto(p);
      await page.locator("main").first().waitFor();
      await page.waitForTimeout(800);
      const blocked = (await page.getByTestId("no-access").count()) && !(await page.getByRole("button", { name: /Create|Send invite/ }).count());
      out.push(`${p}: ${blocked ? "blocked" : "shown"}`);
    }
    return { pass: out.every((x) => x.endsWith("blocked")), actual: out.join("; ") };
  });
  await tc(page, { id: "TC-NAV-07", category: "18 Security", screen: S, scenario: "Changing the id in the address", data: "student opens another person's profile (/people/<own id + 1>)", expected: "Not shown" }, async () => {
    const token = await page.evaluate(() => localStorage.getItem("talentpath.token") ?? "");
    const me = await (await page.request.get("/api/me", { headers: { Authorization: `Bearer ${token}` } })).json();
    await page.goto(`/people/${me.id + 1}`);
    await ready(page); await page.waitForTimeout(1500);
    const err = await alerts(page);
    const email = await page.getByText(/@demo\.talentpath\.dev/).count();
    return { pass: !!err && !email, actual: err ? `Refused: ${err}` : `Shown (${email} emails visible)` };
  });
  await tc(page, { id: "TC-NAV-08", category: "14 Navigation / 18 Security", screen: S, scenario: "Sign out, then Back", data: "Sign out → browser Back", expected: "Private page not shown again" }, async () => {
    await page.goto("/roadmap");
    await signOut(page);
    await page.goBack();
    await page.waitForURL(/\/login/, { timeout: 8000 }).catch(() => undefined);
    return { pass: page.url().includes("/login"), actual: page.url().includes("/login") ? "Stays on Sign in" : `Showed ${new URL(page.url()).pathname}` };
  });
  await tc(page, { id: "TC-NAV-09", category: "14 Navigation / 17 State", screen: S, scenario: "Expired or tampered session", data: "token replaced with garbage, reload", expected: "Sent to Sign in; no error page" }, async () => {
    await signIn(page, "Student");
    await page.evaluate(() => localStorage.setItem("talentpath.token", "garbage.token.value"));
    await page.goto("/roadmap");
    await page.waitForURL(/\/login/, { timeout: 10_000 }).catch(() => undefined);
    const crash = await page.getByText("Something went wrong").count();
    return { pass: page.url().includes("/login") && !crash, actual: page.url().includes("/login") ? "Sent to Sign in" : `Stayed on ${new URL(page.url()).pathname}${crash ? " with an error page" : ""}` };
  });
  save("09-navigation");
});

test("Buttons and interaction", async ({ page }) => {
  await signIn(page, "Student");
  await tc(page, { id: "TC-BTN-01", category: "13 Buttons", screen: "Sidebar", scenario: "Collapse and expand the sidebar", data: "click Collapse twice", expected: "Sidebar narrows, then widens" }, async () => {
    const aside = page.locator("aside").first();
    const w1 = (await aside.boundingBox())!.width;
    await page.getByRole("button", { name: "Collapse sidebar" }).click();
    await page.waitForTimeout(400);
    const w2 = (await aside.boundingBox())!.width;
    await page.getByRole("button", { name: /Expand sidebar/ }).click();
    await page.waitForTimeout(400);
    const w3 = (await aside.boundingBox())!.width;
    return { pass: w2 < w1 && w3 > w2, actual: `${Math.round(w1)}px → ${Math.round(w2)}px → ${Math.round(w3)}px` };
  });
  await tc(page, { id: "TC-BTN-02", category: "13 Buttons / 15 Display", screen: "Sidebar", scenario: "Dark / light theme switch", data: "click the moon, reload, then the sun, reload", expected: "Theme changes and changes back; each choice is kept after a reload" }, async () => {
    const steps: string[] = [];
    for (const theme of ["dark", "light"] as const) {
      const settled = () => themeSettled(page, theme).then(() => true, () => false);
      await page.getByRole("button", { name: `Switch to ${theme} theme` }).click();
      const applied = await settled();
      await page.reload();
      await ready(page);
      const kept = await settled();
      steps.push(`${theme}: ${applied ? "applied" : "not applied"}, ${kept ? "kept" : "lost"} after the reload`);
      if (!applied || !kept) return { pass: false, actual: steps.join("; ") };
    }
    return { pass: true, actual: steps.join("; ") };
  });
  await tc(page, { id: "TC-BTN-03", category: "13 Buttons", screen: "Search", scenario: "Search opens with Ctrl+K and finds a page", data: "Ctrl+K, type \"roadmap\", Enter", expected: "Opens the roadmap" }, async () => {
    await page.goto("/");
    await page.locator("main").first().waitFor();
    await page.waitForTimeout(2500);
    await page.keyboard.press("Control+k");
    await page.getByRole("dialog").waitFor();
    await page.keyboard.type("roadmap");
    await page.keyboard.press("Enter");
    await page.waitForTimeout(800);
    return { pass: page.url().includes("/roadmap"), actual: `Went to ${new URL(page.url()).pathname}` };
  });
  await tc(page, { id: "TC-BTN-04", category: "13 Buttons / 16 Accessibility", screen: "Sign in", scenario: "Keyboard: Tab order and visible focus", data: "Tab from Email", expected: "Email → Password; focused button shows an outline" }, async () => {
    await signOut(page);
    await page.getByLabel("Email").focus();
    await page.keyboard.press("Tab");
    const next = await page.evaluate(() => (document.activeElement as HTMLInputElement | null)?.id && document.querySelector(`label[for="${document.activeElement!.id}"]`)?.textContent);
    await page.getByRole("button", { name: "Sign in" }).focus();
    await page.keyboard.press("Shift+Tab"); await page.keyboard.press("Tab");
    const ring = await page.evaluate(() => { const s = getComputedStyle(document.activeElement!); return s.outlineStyle !== "none" || s.boxShadow !== "none"; });
    return { pass: next === "Password" && ring, actual: `After Email comes: ${next}; focus outline ${ring ? "visible" : "missing"}` };
  });
  save("10-buttons");
});

test("Screen sizes and display", async ({ page }) => {
  const S = "All screens";
  await signIn(page, "Student");
  const hrefs = await sidebarHrefs(page);
  const sizes: [string, number, number][] = [["Phone", 390, 844], ["Tablet", 768, 1024], ["Laptop", 1366, 768], ["Large desktop", 1920, 1080]];
  for (const [label, w, h] of sizes) {
    await tc(page, { id: `TC-UI-${label.replace(/\s/g, "").toUpperCase()}`, category: "15 Display", screen: S, scenario: `${label} (${w}×${h}): no sideways scrolling`, data: `${hrefs.length} student screens`, expected: "No page wider than the screen" }, async () => {
      await page.setViewportSize({ width: w, height: h });
      const bad: string[] = [];
      for (const p of hrefs) {
        await page.goto(p);
        await page.locator("main").first().waitFor();
        await page.waitForTimeout(300);
        const extra = await overflow(page);
        if (extra > 2) bad.push(`${p} (+${extra}px)`);
      }
      return { pass: hrefs.length > 0 && !bad.length, actual: !hrefs.length ? "No screens checked: the sidebar has no links" : bad.length ? `Too wide: ${bad.join(", ")}` : "All fit" };
    });
  }
  await page.setViewportSize({ width: 1366, height: 768 });
  await tc(page, { id: "TC-UI-ZOOM", category: "15 Display", screen: "Overview", scenario: "Browser zoom 200%", data: "laptop screen at 200% (683 px wide)", expected: "Still readable, no sideways scrolling" }, async () => {
    await page.setViewportSize({ width: 683, height: 384 });
    await page.goto("/");
    await page.locator("main").first().waitFor();
    const extra = await overflow(page);
    await page.setViewportSize({ width: 1366, height: 768 });
    return { pass: extra <= 2, actual: extra > 2 ? `${extra}px too wide` : "Fits" };
  });
  na({ id: "TC-UI-BROWSERS", category: "15 Display", screen: S, scenario: "Full Firefox and Safari compatibility", data: "-", expected: "Supported pages work on both browsers" }, "This checklist runs on Chromium. Record separate Firefox and Safari checks independently. WebKit alone does not verify Safari.");
  save("11-display");
});

/** Scans a page once it is really there: its heading is shown, its data has loaded, the theme is right and nothing is fading. */
async function axe(page: Page, path: string, heading: string | RegExp, theme: Theme) {
  await page.goto(path);
  await loaded(page, heading);
  await expect(page.locator(EDITOR_LOADING)).toHaveCount(0, { timeout: 10_000 }).catch(() => undefined); // the editor may be unavailable offline
  await page.evaluate(() => document.fonts.ready.then(() => undefined));
  await page.waitForTimeout(800);
  await animationsDone(page);
  const dark = await page.evaluate(() => document.documentElement.classList.contains("dark"));
  if (dark !== (theme === "dark")) throw new Error(`Expected the ${theme} theme, but the page is ${dark ? "dark" : "light"}`);
  const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  const serious = r.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  const h1 = await page.locator("h1").count();
  return { serious, h1 };
}

test("Accessibility (axe, WCAG 2.1 AA)", async ({ page }) => {
  const check = async (id: string, screen: string, path: string, heading: string | RegExp, setup?: () => Promise<void>, theme: Theme = "light") =>
    tc(page, { id, category: "16 Accessibility", screen, scenario: "Automated WCAG 2.1 AA scan and one main heading", data: path, expected: "No serious or critical problems; exactly one page heading" }, async () => {
      if (setup) await setup();
      const { serious, h1 } = await axe(page, path, heading, theme);
      const list = serious.map((v) => `${v.id} (${v.nodes.length}): ${v.help}`);
      return { pass: !serious.length && h1 === 1, actual: `${list.length ? list.join("; ") : "No serious problems"}; ${h1} main heading${h1 === 1 ? "" : "s"}` };
    });
  await check("TC-A11Y-01", "Sign in", "/login", "Sign in");
  await check("TC-A11Y-02", "Forgot password", "/forgot", "Forgot password");
  await check("TC-A11Y-03", "Privacy notice", "/privacy", "Privacy notice");
  await check("TC-A11Y-04", "Overview (student)", "/", /^Welcome, /, () => signIn(page, "Student"));
  await check("TC-A11Y-05", "Roadmap", "/roadmap", "My roadmaps");
  await check("TC-A11Y-06", "Learning Studio", "/studio/python.lists", "Lists and tuples");
  await check("TC-A11Y-07", "Help & queries", "/queries", "Help & queries");
  await check("TC-A11Y-08", "Profile", "/profile", /^(?!Profile$).+/); // the heading is "Profile" only until the person has loaded
  await check("TC-A11Y-09", "Overview in dark mode", "/", /^Welcome, /, async () => {
    await page.goto("/");
    await page.getByRole("button", { name: "Switch to dark theme" }).click();
    await themeSettled(page, "dark"); // leaving mid-transition would lose the choice
  }, "dark");
  // if this fails, the light-theme scans below report the wrong theme
  await page.getByRole("button", { name: "Switch to light theme" }).click({ timeout: 10_000 }).then(() => themeSettled(page, "light")).catch(() => undefined);
  await check("TC-A11Y-10", "People (mentor)", "/people/directory", "My students", async () => { await signOut(page); await signIn(page, "Mentor"); });
  await check("TC-A11Y-11", "Projects (manager)", "/manager/projects", "Project talent selection", async () => { await signOut(page); await signIn(page, "Manager"); });
  na({ id: "TC-A11Y-12", category: "16 Accessibility", screen: "All", scenario: "Screen reader walk-through", data: "-", expected: "-" }, "Needs a person with NVDA or VoiceOver; automated scans cover labels, roles and contrast.");
  save("12-accessibility");
});

test("Loading, empty and failure states", async ({ page }) => {
  const S = "Overview";
  await signIn(page, "Student");
  await tc(page, { id: "TC-STATE-01", category: "17 Loading state", screen: S, scenario: "Slow network shows a loading indicator", data: "every API answer delayed 3 s", expected: "Spinner while waiting, then content" }, async () => {
    await page.route("**/api/roadmap**", async (r) => { await new Promise((ok) => setTimeout(ok, 3000)); await r.continue().catch(() => undefined); });
    await page.goto("/"); await ready(page);
    await page.getByRole("link", { name: /Learning roadmap/ }).first().click();
    await page.waitForTimeout(700);
    const spinner = (await page.locator('[aria-busy="true"], [role="status"], .animate-pulse').count()) > 0;
    await page.waitForTimeout(3500);
    await page.unrouteAll({ behavior: "ignoreErrors" });
    const crash = await page.getByText("Something went wrong").count();
    return { pass: spinner && !crash, actual: `Spinner ${spinner ? "shown" : "not shown"}; ${crash ? "error page" : "content loaded"}` };
  });
  await tc(page, { id: "TC-STATE-02", category: "17 Failure state", screen: "Roadmap", scenario: "Network drops while a page loads", data: "roadmap data unreachable", expected: "Friendly message with Retry; no error page" }, async () => {
    await page.route("**/api/roadmap**", (r) => r.abort("internetdisconnected"));
    await page.goto("/roadmap");
    await ready(page); await page.waitForTimeout(2000);
    const retry = await page.getByRole("button", { name: "Retry" }).count();
    const msg = await alerts(page);
    const crash = await page.getByText("Something went wrong").count();
    await page.unroute("**/api/**");
    return { pass: retry > 0 && !crash, actual: `${msg || "No message"}; Retry ${retry ? "shown" : "missing"}${crash ? "; error page" : ""}` };
  });
  await tc(page, { id: "TC-STATE-03", category: "17 Failure state / 12 Error message", screen: S, scenario: "Server error", data: "API answers 500", expected: "Plain message, nothing technical; Retry" }, async () => {
    await page.route("**/api/roadmap**", (r) => r.fulfill({ status: 500, contentType: "application/json", body: JSON.stringify({ error: "internal", message: "Something went wrong on our side. Please try again." }) }));
    await page.goto("/roadmap");
    await ready(page); await page.waitForTimeout(1500);
    const msg = await alerts(page);
    await page.unroute("**/api/**");
    const technical = /Traceback|Exception|stack|sqlalchemy|undefined|NaN|\[object/i.test(msg);
    return { pass: !!msg && !technical, actual: msg || "No message" };
  });
  await tc(page, { id: "TC-STATE-06", category: "17 Failure state", screen: "Opening the app", scenario: "No network when opening TalentPath while signed in", data: "every API call fails, reload", expected: "\"Can't reach TalentPath\" with Retry; stays signed in", severity: "Medium" }, async () => {
    await page.route("**/api/**", (r) => r.abort("internetdisconnected"));
    await page.goto("/roadmap");
    await page.waitForTimeout(3500);
    const onLogin = page.url().includes("/login");
    const retry = await page.getByRole("button", { name: "Retry" }).count();
    await page.unrouteAll({ behavior: "ignoreErrors" });
    return { pass: !onLogin && retry > 0, actual: onLogin ? "Shows the Sign in page, as if signed out" : retry ? "Message with Retry" : "No message" };
  });
  await page.goto("/");
  await tc(page, { id: "TC-STATE-04", category: "17 Empty state", screen: "Messages", scenario: "Nothing to show yet", data: "a new account's message list", expected: "A clear empty message, not a blank area" }, async () => {
    await page.goto("/messages");
    await page.locator("main").first().waitFor();
    await page.waitForTimeout(800);
    const text = (await page.locator("main").innerText()).trim();
    return { pass: text.length > 20, actual: text.slice(0, 120).replace(/\s+/g, " ") };
  });
  await tc(page, { id: "TC-STATE-05", category: "17 State after logout / 18 Security", screen: "Sign out", scenario: "Sign out clears the session", data: "sign out, inspect browser storage", expected: "No sign-in token left" }, async () => {
    await signOut(page);
    const left = await page.evaluate(() => Object.keys(localStorage).filter((k) => /token/i.test(k) && localStorage.getItem(k)));
    return { pass: !left.length, actual: left.length ? `Left behind: ${left.join(", ")}` : "No token left" };
  });
  save("13-states");
});

test("Security in the browser", async ({ page }) => {
  await tc(null, { id: "TC-SEC-01", category: "18 Security", screen: "Built website", scenario: "No secret keys in the website files", data: "frontend/dist/*.js", expected: "No API keys, passwords or secrets", severity: "Critical" }, async () => {
    const dist = join(dirname(fileURLToPath(import.meta.url)), "..", "dist", "assets");
    if (!existsSync(dist)) return { pass: false, actual: "Build the site first (npm run build)" };
    const hits: string[] = [];
    for (const f of readdirSync(dist).filter((x) => x.endsWith(".js"))) {
      const s = readFileSync(join(dist, f), "utf8");
      for (const re of [/gsk_[A-Za-z0-9]{20,}/, /sk-[A-Za-z0-9]{20,}/, /GROQ_API_KEY/, /SMTP_PASSWORD/, /JWT_SECRET/, /DATABASE_URL/, /postgres(ql)?:\/\/[^"'\s]+:[^"'\s]+@/])
        if (re.test(s)) hits.push(`${f}: ${re.source}`);
    }
    return { pass: !hits.length, actual: hits.length ? hits.join("; ") : "None found" };
  });
  await signIn(page, "Student");
  await tc(page, { id: "TC-SEC-02", category: "18 Security", screen: "All", scenario: "Sign-in token never shown on screen", data: "page text after sign-in", expected: "Not visible" }, async () => {
    const token = await page.evaluate(() => localStorage.getItem("talentpath.token") ?? "");
    const text = await page.locator("body").innerText();
    return { pass: !!token && !text.includes(token.slice(0, 25)), actual: text.includes(token.slice(0, 25)) ? "Token visible" : "Not visible" };
  });
  await tc(page, { id: "TC-SEC-03", category: "18 Security", screen: "API", scenario: "Error answers reveal nothing technical", data: "malformed request to /api/me/profile", expected: "Plain message; no stack trace or SQL" }, async () => {
    const token = await page.evaluate(() => localStorage.getItem("talentpath.token") ?? "");
    const r = await page.request.put("/api/me/profile", { headers: { Authorization: `Bearer ${token}`, "content-type": "application/json" }, data: "{not json" });
    const body = await r.text();
    const technical = /Traceback|File "|sqlalchemy|psycopg|Exception/.test(body);
    return { pass: r.status() < 500 && !technical, actual: `${r.status()}: ${body.slice(0, 140)}` };
  });
  na({ id: "TC-SEC-04", category: "18 Security", screen: "All", scenario: "OWASP ZAP scan", data: "-", expected: "-" }, "Not run: ZAP is a separate tool; recommended before a wider rollout.");
  save("14-security");
});
