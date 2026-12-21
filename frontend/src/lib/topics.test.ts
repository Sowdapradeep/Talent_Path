import { describe, expect, it } from "vitest";
import { agentName, describeEvent } from "@/lib/topics";

describe("agent event text", () => {
  it("uses the plain-language text for known topics, with the payload", () => {
    expect(describeEvent("goal.selected")).toBe("You chose a learning goal");
    expect(describeEvent("competency.verified", { technology_id: "python", level: 2 })).toBe("Competency verified: python (level 2)");
    expect(describeEvent("schedule.slipped", { slip_days: 3 })).toBe("Coach Agent noticed you are behind plan (3 days)");
  });
  it("turns an unknown topic into words", () => {
    expect(describeEvent("test.new_thing")).toBe("Test new thing");
  });
  it("names the agent that sent it", () => {
    expect(agentName("learning_path_agent")).toBe("Learning path agent");
  });
});
