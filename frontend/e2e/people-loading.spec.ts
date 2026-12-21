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
    const authenticated = new Promise<{ ws: import("@playwright/test").WebSocket; frame: { payload: string } }>((resolve) => page.on("websocket", (ws) => ws.on("framesent", (frame) => resolve({ ws, frame: { payload: String(frame.payload) } }))));
    await page.getByTestId("demo-student").click();
    const { ws, frame } = await authenticated;
    const received = ws.waitForEvent("framereceived");
    expect(new URL(ws.url()).search).toBe("");
    expect(frame.payload).not.toBe("");
    const response = await page.request.post("/api/goals", { headers: { Authorization: `Bearer ${frame.payload}` }, data: { entry_option: "technology", technology_ids: ["python"] } });
    expect(response.ok()).toBeTruthy();
    expect(JSON.parse(String((await received).payload)).topic).toBe("diagnostic.ready");
})