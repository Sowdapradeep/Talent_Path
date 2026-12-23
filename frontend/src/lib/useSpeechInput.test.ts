// @vitest-environment jsdom
import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { FINISH_MS, useSpeechInput } from "@/lib/useSpeechInput";

/** A recogniser like Chrome's in continuous mode: stop() does not report the end (onend) by itself. */
class FakeRecognizer {
  static last: FakeRecognizer;
  lang = ""; continuous = false; interimResults = false;
  onresult: ((e: { results: { transcript: string }[][] }) => void) | null = null;
  onend: (() => void) | null = null;
  onerror: ((e: { error?: string }) => void) | null = null;
  start = vi.fn(); stop = vi.fn(); abort = vi.fn();
  constructor() { FakeRecognizer.last = this; }
  say(t: string) { this.onresult?.({ results: [[{ transcript: t }]] }); }
}

beforeEach(() => { vi.useFakeTimers(); (window as unknown as { SpeechRecognition: unknown }).SpeechRecognition = FakeRecognizer; });
afterEach(() => { vi.useRealTimers(); delete (window as unknown as { SpeechRecognition?: unknown }).SpeechRecognition; });

it("Stop leaves listening at once, even when the browser never reports the end", () => {
  const text = vi.fn();
  const { result } = renderHook(() => useSpeechInput(text, { continuous: true }));
  act(() => result.current.start());
  const rec = FakeRecognizer.last;
  expect(rec.continuous).toBe(true);
  expect(result.current.listening).toBe(true);

  act(() => result.current.stop());
  expect(rec.stop).toHaveBeenCalled();
  expect(result.current.listening).toBe(false); // the button changes back immediately
  expect(result.current.finishing).toBe(true);  // Send waits for the last words

  act(() => rec.say("my last words")); // the final result still arrives after Stop
  expect(text).toHaveBeenLastCalledWith("my last words");

  act(() => { vi.advanceTimersByTime(FINISH_MS); }); // no end reported: give up on it
  expect(rec.abort).toHaveBeenCalled();
  expect(result.current.finishing).toBe(false);
});

it("an end reported by the browser finishes at once, and a new recording ignores the old recogniser", () => {
  const text = vi.fn();
  const { result } = renderHook(() => useSpeechInput(text));
  act(() => result.current.start());
  const first = FakeRecognizer.last;
  act(() => result.current.stop());
  act(() => first.onend?.());
  expect(result.current.finishing).toBe(false);

  act(() => result.current.start());
  act(() => first.say("stale")); // a late result from the old recogniser is not shown
  expect(text).not.toHaveBeenCalledWith("stale");
  expect(result.current.listening).toBe(true);
});

it("a refused microphone is reported and stops listening", () => {
  const { result } = renderHook(() => useSpeechInput(vi.fn()));
  act(() => result.current.start());
  act(() => FakeRecognizer.last.onerror?.({ error: "not-allowed" }));
  expect(result.current.denied).toBe(true);
  expect(result.current.listening).toBe(false);
});
