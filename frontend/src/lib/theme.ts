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
  return { choice, dark: choice === "dark", setTheme };
}
