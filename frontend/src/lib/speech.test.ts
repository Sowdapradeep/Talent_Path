import { afterEach, describe, expect, it, vi } from "vitest";
import { speechRecognizer, transcriptOf } from "@/lib/speech";

afterEach(() => vi.unstubAllGlobals());

describe("speech input", () => {
  it("joins every recognised phrase with spaces", () => {
    const e = { results: [[{ transcript: "a list" }], [{ transcript: "keeps order" }]] };
    expect(transcriptOf(e)).toBe("a list keeps order");
  });
  it("is null where the browser has no speech recognition", () => {
    vi.stubGlobal("window", {});
    expect(speechRecognizer()).toBeNull();
  });
  it("uses the prefixed recogniser when only that exists", () => {
    class Webkit {}
    vi.stubGlobal("window", { webkitSpeechRecognition: Webkit });
    expect(speechRecognizer()).toBe(Webkit);
  });
});
