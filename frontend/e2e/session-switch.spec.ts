import { test, expect, type WebSocket as PWWebSocket } from "@playwright/test";

test("session switch reauthenticates live notifications", async ({ page }) => {
    await page.addInitScript(() => { const Native = window.WebSocket; const sockets: WebSocket[] = []; (window as unknown as { testSockets: WebSocket[] }).testSockets = sockets; window.WebSocket = class extends Native { constructor(url: string | URL, protocols?: string | string[]) { super(url, protocols); sockets.push(this); } }; });
    const frames: { socket: PWWebSocket; payload: string }[] = [];
    page.on("websocket", (ws) => {
        if (new URL(ws.url()).pathname === "/ws") {
            ws.on("framesent", ({ payload }) => frames.push({ socket: ws, payload: String(payload) }));
        }
    });
    await page.goto("/login");
    await page.getByTestId("demo-tester").click();
    await expect(page.getByRole("heading", { name: "Testing" })).toBeVisible();
    await expect.poll(() => frames.length).toBeGreaterThan(0);
    const first = frames[frames.length - 1];
    await page.evaluate(() => { const sockets = (window as unknown as { testSockets: WebSocket[] }).testSockets.filter((s) => s.readyState === WebSocket.OPEN); sockets[sockets.length - 1].dispatchEvent(new MessageEvent("message", { data: JSON.stringify({ id: "old-session", topic: "test.old", source: "test", payload: {} }) })); });
    await expect(page.getByRole("button", { name: /Agent notifications, 1 unread/ }).first()).toBeVisible();

    await page.getByTestId("view-student").click();
    await expect(page.getByText("Welcome,")).toBeVisible();
    await expect(page.getByRole("button", { name: /Agent notifications, 1 unread/ })).toHaveCount(0);
    await expect.poll(() => frames.filter((f) => f.payload !== first.payload).length).toBeGreaterThan(0);
    await expect.poll(() => first.socket.isClosed()).toBe(true);
    const second = frames.find((f) => f.payload !== first.payload)!;
    const beforeReturn = frames.length;
    await page.getByTestId("back-to-tester").click();
    await expect(page.getByRole("heading", { name: "Testing" })).toBeVisible();
    await expect.poll(() => second.socket.isClosed()).toBe(true);
    await expect.poll(() => frames.slice(beforeReturn).some((f) => f.payload === first.payload)).toBe(true);
});