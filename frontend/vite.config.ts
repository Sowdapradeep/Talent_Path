import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

const backend = process.env.TALENTPATH_API ?? "http://127.0.0.1:8000";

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
});
