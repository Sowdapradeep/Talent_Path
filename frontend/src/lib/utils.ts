import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export const pct = (v: number | null | undefined) => (v == null ? "—" : `${Math.round(v * 100)}%`);

/** The API sends UTC times without a zone ("2026-12-16T09:30:00"); read them as UTC, not as local time.
 *  A plain day ("2026-12-21") becomes midnight UTC and a space separator becomes "T": Safari rejects
 *  "2026-12-21Z" and "2026-12-16 09:30:00Z", which Chrome and Firefox accept. */
export const utcDate = (iso: string) => {
  const s = iso.trim().replace(" ", "T");
  if (/^\d{4}-\d\d-\d\d$/.test(s)) return new Date(`${s}T00:00:00Z`);
  return new Date(/Z$|[+-]\d\d:?\d\d$/.test(s) ? s : `${s}Z`);
};
