import { describe, expect, it } from "vitest";
import { wrapLabel } from "@/components/chartOptions";

describe("wrapLabel", () => {
  it("keeps a short name on one line", () => {
    expect(wrapLabel("Chennai")).toEqual(["Chennai"]);
    expect(wrapLabel("Sample University")).toEqual(["Sample", "University"]);
  });

  it("wraps a long college name onto two lines so neighbouring names never overlap", () => {
    expect(wrapLabel("Demo College of Engineering")).toEqual(["Demo College of", "Engineering"]);
    expect(wrapLabel("Synthetic Institute of Technology")).toHaveLength(2);
  });

  it("cuts anything past two lines with an ellipsis", () => {
    const lines = wrapLabel("National Institute of Advanced Engineering Studies");
    expect(lines).toHaveLength(2);
    expect(lines[1].endsWith("…")).toBe(true);
    expect(lines.every((l) => l.length <= 16)).toBe(true);
  });
});
