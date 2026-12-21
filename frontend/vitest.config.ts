// Unit tests for pure frontend code (src/**/*.test.ts). Browser journeys stay in Playwright (e2e/, qa/).
import { defineConfig, mergeConfig } from "vitest/config";
import viteConfig from "./vite.config";

export default mergeConfig(viteConfig, defineConfig({
  test: { include: ["src/**/*.test.{ts,tsx}"], environment: "node" },
}));
