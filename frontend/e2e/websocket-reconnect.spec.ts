import { test, expect } from "@playwright/test";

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
    await page.getByTestId("demo-student").click();
    await expect.poll(() => frames.length).toBeGreaterThan(0);
    const beforeFrames = frames.length;
    await page.evaluate(() => { const sockets = (window as unknown as { testSockets: WebSocket[] }).testSockets; const open = sockets.slice().reverse().find((s) => s.readyState === WebSocket.OPEN); if (!open) throw new Error("No active socket"); open.dispatchEvent(new MessageEvent("message", { data: JSON.stringify({ id: "replay-test", topic: "test.replay", source: "test", payload: {} }) })); });
    await expect(page.getByRole("button", { name: /Agent notifications, 1 unread/ }).first()).toBeVisible();
    await page.getByRole("button", { name: /Agent notifications, 1 unread/ }).first().click();
    const before = await page.evaluate(() => { const sockets = (window as unknown as { testSockets: WebSocket[] }).testSockets; const open = sockets.slice().reverse().find((socket) => socket.readyState === WebSocket.OPEN); if (!open) throw new Error("No active socket"); open.close(1000, "test reconnect"); return sockets.length; });
    await expect.poll(() => page.evaluate(() => (window as unknown as { testSockets: WebSocket[] }).testSockets.length), { timeout: 15000 }).toBeGreaterThan(before);
    await expect.poll(() => frames.length, { timeout: 15000 }).toBeGreaterThan(beforeFrames);
    expect(new URL(frames[frames.length - 1].url).search).toBe("");
    expect(frames[frames.length - 1].payload).toBe(frames[0].payload);
    await page.evaluate(() => { const sockets = (window as unknown as { testSockets: WebSocket[] }).testSockets; const open = sockets.slice().reverse().find((s) => s.readyState === WebSocket.OPEN); if (!open) throw new Error("No active socket"); open.dispatchEvent(new MessageEvent("message", { data: JSON.stringify({ id: "replay-test", topic: "test.replay", source: "test", payload: {} }) })); });
    await page.evaluate(() => { const sockets = (window as unknown as { testSockets: WebSocket[] }).testSockets; const open = sockets.slice().reverse().find((s) => s.readyState === WebSocket.OPEN); if (!open) throw new Error("No active socket"); open.dispatchEvent(new MessageEvent("message", { data: JSON.stringify({ id: "sentinel", topic: "test.new", source: "test", payload: {} }) })); });
    await expect(page.getByRole("button", { name: /Agent notifications, 1 unread/ }).first()).toBeVisible();

});