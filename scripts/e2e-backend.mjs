// Starts the backend for Playwright on port 8001 with a fresh SQLite database.
import { spawn } from "node:child_process";
import { existsSync, rmSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const backend = join(dirname(fileURLToPath(import.meta.url)), "..", "backend");
const db = join(backend, "e2e.db");
if (existsSync(db)) rmSync(db);
const py = process.platform === "win32" ? join(backend, ".venv", "Scripts", "python.exe") : join(backend, ".venv", "bin", "python");
const child = spawn(py, ["-m", "uvicorn", "app.main:create_app", "--factory", "--host", "127.0.0.1", "--port", "8001"], {
  cwd: backend,
  stdio: "inherit",
  // assessment problems from the saved Exercism files, not the internet, so browser tests are repeatable
  env: { ...process.env, TALENTPATH_DATABASE_URL: "sqlite:///./e2e.db", TALENTPATH_EXERCISM_DIR: join(backend, "tests", "fixtures", "exercism"),
         // an assessment opens only after its roadmap topics: the demo associate has finished these for the journeys
         TALENTPATH_E2E_ASSESSMENT_READY: "associate@demo.talentpath.dev:python+sql+javascript" },
});
process.on("SIGTERM", () => child.kill());
process.on("SIGINT", () => child.kill());
child.on("exit", (code) => process.exit(code ?? 0));
