import { test, expect } from "@playwright/test";

test("people waits for initial data and retries failures", async ({ page }) => {
    await page.goto("/login");
    await page.getByTestId("demo-mentor").click();
    await expect(page.getByText("Welcome,")).toBeVisible();
    let release: () => void = () => { };
    const pending = new Promise<void>((resolve) => { release = resolve; });
    let fail = true;
    await page.route("**/api/colleges", async route => { if (fail) { await pending; await route.fulfill({ status: 500, json: { detail: "Test failure" } }); } else await route.continue(); });
    await page.goto("/people");
    await expect(page.getByRole("heading", { name: "Invite students" })).toBeVisible();
    await expect(page.getByLabel("Loading")).toBeVisible();
    await expect(page.getByTestId("invite-email")).toHaveCount(0);
    await expect(page.getByText("No colleges yet")).toHaveCount(0);
    release();
    await expect(page.getByRole("alert")).toBeVisible();
    await expect(page.getByTestId("invite-email")).toHaveCount(0);
    fail = false;
    await page.getByRole("button", { name: "Retry" }).click();
    await expect(page.getByTestId("invite-email")).toBeVisible();
    await page.getByTestId("invite-many").click();
    await page.getByTestId("invite-emails").fill("email\none@example.test\nONE@example.test\nbad!oops@example.test");
    await expect(page.getByTestId("invite-count")).toHaveText("1 email found");
    await expect(page.getByTestId("invite-invalid")).toContainText("bad!oops@example.test");
    await expect(page.getByTestId("invite-duplicates")).toHaveText("1 duplicate(s) ignored");
    await page.getByTestId("invite-emails").fill("bad!oops@example.test");
    await expect(page.getByTestId("invite-count")).toHaveText("0 emails found");
    await expect(page.getByTestId("invite-duplicates")).toHaveCount(0);

})

test("websocket authenticates without URL credentials and delivers notices", async ({ page }) => {
    await page.goto("/login");
    // Listen on every socket: the page may reconnect right after sign-in, so the notice
    // can arrive on a later connection than the first one opened.
    const urls: string[] = [];
    const authenticated = new Promise<string>((resolve) => page.on("websocket", (ws) => {
        urls.push(ws.url());
        ws.on("framesent", (frame) => resolve(String(frame.payload)));
    }));
    const delivered = new Promise<string>((resolve) => page.on("websocket", (ws) => ws.on("framereceived", (frame) => {
        try {
            const topic = JSON.parse(String(frame.payload)).topic;
            if (topic === "chat.message") resolve(topic);
        } catch { /* not a notice */ }
    })));
    await page.getByTestId("demo-student").click();
    const token = await authenticated;
    expect(token).not.toBe("");
    for (const url of urls) expect(new URL(url).search).toBe("");
    // Agents' own steps are internal and never reach the bell, so a person sends the notice: the mentor writes to
    // the student, and the student's socket receives it.
    const me = await (await page.request.get("/api/me", { headers: { Authorization: `Bearer ${token}` } })).json();
    const mentor = await (await page.request.post("/api/auth/login", { data: { email: "mentor@demo.talentpath.dev", password: "talentpath123" } })).json();
    const sent = await page.request.post(`/api/chat/${me.id}`, { headers: { Authorization: `Bearer ${mentor.token}` }, data: { body: "Hello from your mentor" } });
    expect(sent.ok()).toBeTruthy();
    expect(await delivered).toBe("chat.message");
    for (const url of urls) expect(new URL(url).search).toBe("");
})
