import { defineConfig } from "@playwright/test";

// Isolated ports + fresh SQLite DB so journeys never touch the dev database.
const API = "http://127.0.0.1:8001";

export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  // On CI: retry a failed journey once (shared runners are sometimes slow) and report failures as annotations.
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["github"], ["list"]] : "list",
  // The assessment asks for the microphone (voice viva) before it starts: granted here, with a fake microphone.
  use: { baseURL: "http://localhost:5174", trace: "retain-on-failure", permissions: ["microphone"],
         launchOptions: { args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"] } },
  webServer: [
    {
      command: "node ../scripts/e2e-backend.mjs",
      url: `${API}/health`,
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      command: "npx vite --port 5174 --strictPort",
      url: "http://localhost:5174",
      env: { TALENTPATH_API: API },
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
});
