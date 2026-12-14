// Writes dist/_redirects for Netlify after `vite build`.
// API calls on the site's own address are forwarded to the backend (TALENTPATH_API_URL, the Render URL),
// so the browser never calls another origin; every other path serves the single-page app.
import { writeFileSync } from "node:fs";

const api = (process.env.TALENTPATH_API_URL || "").replace(/\/$/, "");
if (!api) {
  console.error("Set TALENTPATH_API_URL to the backend URL, for example https://talentpath-api.onrender.com");
  process.exit(1);
}
const rules = [
  `/api/*  ${api}/api/:splat  200`,
  `/a2a/*  ${api}/a2a/:splat  200`,
  `/mcp  ${api}/mcp  200`,
  `/health  ${api}/health  200`,
  `/*  /index.html  200`,
];
writeFileSync("dist/_redirects", rules.join("\n") + "\n");
console.log(`dist/_redirects: API forwarded to ${api}`);
