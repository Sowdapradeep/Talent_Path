import { test, expect } from "@playwright/test";

// Other tests in a full run can give the shared demo student real notices, so the unread count is checked
// as a change, and this test's own notices are checked by name.
const unread = async (page: import("@playwright/test").Page) => {
    const label = await page.getByRole("button", { name: /^Notifications/ }).first().getAttribute("aria-label");
    return Number(/(\d+) unread/.exec(label ?? "")?.[1] ?? 0);
};

test("reconnects after a socket closes", async ({ page }) => {
    await page.addInitScript(() => {
        const NativeSocket = window.WebSocket;
        const sockets: WebSocket[] = [];
        (window as unknown as { testSockets: WebSocket[] }).testSockets = sockets;
        window.WebSocket = class extends NativeSocket { constructor(url: string | URL, protocols?: string | string[]) { super(url, protocols); if (new URL(String(url), location.href).pathname === "/ws") sockets.push(this); } };

    });
    await page.goto("/login");
    const frames: { url: string; payload: string }[] = [];
    page.on("websocket", (ws) => { if (new URL(ws.url()).pathname === "/ws") ws.on("framesent", ({ payload }) => frames.push({ url: ws.url(), payload: String(payload) })); });
    // The bell loads stored notices after sign-in; read the starting count only once they have arrived, or a slow
    // load lands after it and the count jumps by more than this test's one notice.
    const noticesLoaded = page.waitForResponse((r) => new URL(r.url()).pathname === "/api/notifications" && r.ok());
    await page.getByTestId("demo-student").click();
    await noticesLoaded;
    await expect.poll(() => frames.length).toBeGreaterThan(0);
    const beforeFrames = frames.length;
    await page.waitForLoadState("networkidle");
    const start = await unread(page);
    await page.evaluate(() => { const sockets = (window as unknown as { testSockets: WebSocket[] }).testSockets; const open = sockets.slice().reverse().find((s) => s.readyState === WebSocket.OPEN); if (!open) throw new Error("No active socket"); open.dispatchEvent(new MessageEvent("message", { data: JSON.stringify({ id: "replay-test", topic: "test.replay", source: "test", payload: {} }) })); });
    // The notice raises the count; on CI other tests send the shared student real notices at the same time,
    // so the count can rise by more than one: the notice itself is then checked by name in the list.
    await expect.poll(() => unread(page)).toBeGreaterThan(start);
    await page.getByRole("button", { name: /^Notifications/ }).first().click();
    await expect(page.locator("[data-testid=notification-list]:visible").getByText("Test replay", { exact: true })).toHaveCount(1);
    const before = await page.evaluate(() => { const sockets = (window as unknown as { testSockets: WebSocket[] }).testSockets; const open = sockets.slice().reverse().find((socket) => socket.readyState === WebSocket.OPEN); if (!open) throw new Error("No active socket"); open.close(1000, "test reconnect"); return sockets.length; });
    await expect.poll(() => page.evaluate(() => (window as unknown as { testSockets: WebSocket[] }).testSockets.length), { timeout: 15000 }).toBeGreaterThan(before);
    await expect.poll(() => frames.length, { timeout: 15000 }).toBeGreaterThan(beforeFrames);
    expect(new URL(frames[frames.length - 1].url).search).toBe("");
    expect(frames[frames.length - 1].payload).toBe(frames[0].payload);
    await page.evaluate(() => { const sockets = (window as unknown as { testSockets: WebSocket[] }).testSockets; const open = sockets.slice().reverse().find((s) => s.readyState === WebSocket.OPEN); if (!open) throw new Error("No active socket"); open.dispatchEvent(new MessageEvent("message", { data: JSON.stringify({ id: "replay-test", topic: "test.replay", source: "test", payload: {} }) })); });
    await page.evaluate(() => { const sockets = (window as unknown as { testSockets: WebSocket[] }).testSockets; const open = sockets.slice().reverse().find((s) => s.readyState === WebSocket.OPEN); if (!open) throw new Error("No active socket"); open.dispatchEvent(new MessageEvent("message", { data: JSON.stringify({ id: "sentinel", topic: "test.new", source: "test", payload: {} }) })); });
    // The replayed duplicate is ignored: the list holds this test's replayed notice once and its new notice once.
    // (Counted by name, because other tests in a full run can send the shared demo student real notices.)
    // The list opened above stays open; toasts repeat the text, so only the list is counted.
    const list = page.locator("[data-testid=notification-list]:visible"); // the bell exists in both mobile and desktop layouts
    await expect(list).toBeVisible();
    await expect(list.getByText("Test new", { exact: true })).toHaveCount(1);
    await expect(list.getByText("Test replay", { exact: true })).toHaveCount(1);
});