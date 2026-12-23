import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { readFileSync } from "node:fs";

const backend = process.env.TALENTPATH_API ?? "http://127.0.0.1:8000";
// `npm run preview` serves the production build with the same security headers as Vercel (vercel.json), so the
// Content-Security-Policy can be tried locally before it is deployed.
const vercel = JSON.parse(readFileSync(new URL("./vercel.json", import.meta.url), "utf8")) as { headers?: { headers: { key: string; value: string }[] }[] };
const productionHeaders = Object.fromEntries((vercel.headers ?? []).flatMap((h) => h.headers.map((x) => [x.key, x.value])));

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": "/src" } },
  server: {
    port: 5173,
    proxy: {
      "/api": backend,
      "/a2a": backend,
      "/mcp": backend,
      "/health": backend,
      "/ws": { target: backend.replace("http", "ws"), ws: true },
    },
  },
  preview: { headers: productionHeaders },
});
