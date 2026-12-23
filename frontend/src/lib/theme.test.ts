// @vitest-environment jsdom
import { cleanup, renderHook, act } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { readChoice, switchTheme, useTheme } from "./theme";

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  localStorage.clear();
  document.documentElement.className = "";
  document.documentElement.removeAttribute("style");
  Reflect.deleteProperty(document, "startViewTransition");
});

it("keeps stored and rendered themes in sync across tabs", () => {
  const { result } = renderHook(useTheme);
  expect(result.current.dark).toBe(false);
  localStorage.setItem("talentpath.theme", "dark");
  act(() => { window.dispatchEvent(new Event("storage")); });
  expect(result.current.dark).toBe(true);
  expect(document.documentElement.classList.contains("dark")).toBe(true);
});

it("applies reduced-motion changes immediately without a transition", () => {
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  const start = vi.fn();
  Object.defineProperty(document, "startViewTransition", { configurable: true, value: start });
  switchTheme("dark");
  expect(start).not.toHaveBeenCalled();
  expect(readChoice()).toBe("dark");
  switchTheme("light");
  expect(readChoice()).toBe("light");
  expect(document.documentElement.classList.contains("dark")).toBe(false);
});

it("applies the choice inside the transition and removes the effect after completion", async () => {
  let update!: () => void;
  let finish!: () => void;
  const finished = new Promise<void>(resolve => { finish = resolve; });
  Object.defineProperty(document, "startViewTransition", {
    configurable: true, value: (fn: () => void) => { update = fn; return { finished }; },
  });
  switchTheme("dark");
  expect(readChoice()).toBe("light");
  update();
  expect(readChoice()).toBe("dark");
  expect(document.documentElement.classList.contains("theme-ink")).toBe(true);
  finish();
  await finished;
  expect(document.documentElement.classList.contains("theme-ink")).toBe(false);
});
