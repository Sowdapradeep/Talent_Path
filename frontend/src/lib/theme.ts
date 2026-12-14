import { useEffect, useState } from "react";

/** Light / dark / follow-the-system theme, stored per browser. index.html applies it before first paint. */
export type ThemeChoice = "light" | "dark" | "system";
const KEY = "talentpath.theme";
const EVENT = "talentpath:theme";
const media = () => window.matchMedia("(prefers-color-scheme: dark)");

export function readChoice(): ThemeChoice {
  const v = localStorage.getItem(KEY);
  return v === "light" || v === "dark" ? v : "system";
}

function resolve(choice: ThemeChoice): "light" | "dark" {
  return choice === "system" ? (media().matches ? "dark" : "light") : choice;
}

function apply(choice: ThemeChoice) {
  document.documentElement.classList.toggle("dark", resolve(choice) === "dark");
}

export function setTheme(choice: ThemeChoice) {
  if (choice === "system") localStorage.removeItem(KEY);
  else localStorage.setItem(KEY, choice);
  apply(choice);
  window.dispatchEvent(new Event(EVENT));
}

/** Current choice and the resolved theme; re-renders when either changes. */
export function useTheme() {
  const [choice, setChoice] = useState<ThemeChoice>(readChoice);
  const [dark, setDark] = useState(() => document.documentElement.classList.contains("dark"));
  useEffect(() => {
    const sync = () => {
      const c = readChoice();
      apply(c);
      setChoice(c);
      setDark(document.documentElement.classList.contains("dark"));
    };
    const m = media();
    window.addEventListener(EVENT, sync);
    m.addEventListener("change", sync);
    return () => { window.removeEventListener(EVENT, sync); m.removeEventListener("change", sync); };
  }, []);
  return { choice, dark, setTheme };
}
