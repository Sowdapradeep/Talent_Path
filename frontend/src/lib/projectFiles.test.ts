import { describe, expect, it } from "vitest";
import { joinFiles, splitFiles } from "./projectFiles";

describe("project files", () => {
  it("round-trips files through the marker text", () => {
    const files = { "store.py": "def invalid(body):\n    return None\n", "app.py": "def create_app():\n    pass\n" };
    const names = ["store.py", "app.py"];
    expect(splitFiles(joinFiles(files, names), names)).toEqual(files);
  });

  it("gives text before any marker to the first file and ignores unknown files", () => {
    const out = splitFiles("loose code\n===== FILE: other.js =====\nx\n===== FILE: app.js =====\napp()\n", ["state.js", "app.js"]);
    expect(out["state.js"]).toBe("loose code\n");
    expect(out["app.js"]).toBe("app()\n");
  });
});
