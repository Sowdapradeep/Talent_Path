import { useEffect, useState } from "react";

/** Light (the default) or dark theme, stored per browser. index.html applies it before first paint. */
export type ThemeChoice = "light" | "dark";
const KEY = "talentpath.theme";
const EVENT = "talentpath:theme";

export function readChoice(): ThemeChoice {
  return localStorage.getItem(KEY) === "dark" ? "dark" : "light";
}

function apply(choice: ThemeChoice) {
  document.documentElement.classList.toggle("dark", choice === "dark");
}

export function setTheme(choice: ThemeChoice) {
  localStorage.setItem(KEY, choice);
  apply(choice);
  window.dispatchEvent(new Event(EVENT));
}

/**
 * Switch the theme with an ink-splash reveal: the new theme spreads over the page from `from` (the toggle) with a
 * ragged ink edge (View Transitions API, mask /ink-splash.svg, CSS in index.css). Browsers without view transitions,
 * and people who prefer reduced motion, get the switch at once.
 */
export function switchTheme(choice: ThemeChoice, from?: HTMLElement | null) {
  const doc = document as Document & { startViewTransition?: (update: () => void) => { finished: Promise<void> } };
  const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  if (!doc.startViewTransition || reduced) {
    setTheme(choice);
    return;
  }
  const root = document.documentElement;
  const box = from?.getBoundingClientRect();
  root.style.setProperty("--ink-x", `${box ? box.left + box.width / 2 : window.innerWidth / 2}px`);
  root.style.setProperty("--ink-y", `${box ? box.top + box.height / 2 : 0}px`);
  root.classList.add("theme-ink");
  const t = doc.startViewTransition(() => setTheme(choice));
  void t.finished.finally(() => root.classList.remove("theme-ink"));
}

/** Current theme; re-renders when it changes (also from another tab). */
export function useTheme() {
  const [choice, setChoice] = useState<ThemeChoice>(readChoice);
  useEffect(() => {
    const sync = () => {
      const c = readChoice();
      apply(c);
      setChoice(c);
    };
    window.addEventListener(EVENT, sync);
    window.addEventListener("storage", sync);
    return () => { window.removeEventListener(EVENT, sync); window.removeEventListener("storage", sync); };
  }, []);
  return { choice, dark: choice === "dark", setTheme, switchTheme };
}
