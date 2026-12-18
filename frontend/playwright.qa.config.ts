import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

// The UI validation checklist (qa/*.qa.ts). It records every test case, pass or fail, in qa-results/ instead of
// stopping at the first failure, so it runs on demand (npm run test:qa), not on every push.
export default defineConfig({
  ...base,
  testDir: "./qa",
  testMatch: /.*\.qa\.ts/,
  timeout: 600_000,
  retries: 0,
  workers: 1,
  reporter: "list",
  use: { ...base.use, trace: "off" },
});
