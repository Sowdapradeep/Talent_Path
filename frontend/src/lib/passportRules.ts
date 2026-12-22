// What each Skill passport field may contain: the same rules as the server (backend/app/core/passport.py, RULES).
// Each check returns an error message, or null when the value is fine. The server checks again on save.

const LETTER = /[\p{L}\p{M}]/u;
const WORDS = " .'-\u2019";
const ORG = WORDS + ",&()";
const GENERAL = ORG + "/+#:0123456789";
const PROSE = GENERAL + ";!?%\n\r\t";

const RULES: Record<string, [string, string]> = {
  Country: [" ", "a country in words: letters and spaces only"],
  "Preferred language": [" ,", "languages in words: letters, spaces and commas only"],
  "About me": [" .,'-\u20190123456789\n\r", "words and numbers (with . , ' -) only"],
  Certificate: [" 0123456789", "letters, numbers and spaces only"],
  Issuer: [" 0123456789", "letters, numbers and spaces only"],
};
for (const k of ["Assigned mentor", "Reporting manager", "Designation", "Department", "Business unit", "Degree",
  "Specialization", "Target role", "Preferred role", "Preferred career path", "Category", "Role"]) RULES[k] = [WORDS, "letters, spaces and . ' - only"];
for (const k of ["University", "Organization", "Team"]) RULES[k] = [ORG, "letters, spaces and . , ' - & ( ) only"];
for (const k of ["Work location", "Preferred location"]) RULES[k] = [ORG + "/#0123456789", "letters, numbers, spaces and . , ' - & ( ) / # only"];

const NUMBERS_OK = new Set(["Band", "Batch", "Credential ID", "Assigned batches"]);
const NO_FUTURE = new Set(["Joining date", "Bench since", "Issue date", "Last used"]);
const DOMAINS: Record<string, string> = { LinkedIn: "linkedin.com", GitHub: "github.com", LeetCode: "leetcode.com", HackerRank: "hackerrank.com" };

/** A country or region from GET /api/passport/countries. */
export type Country = { code: string; name: string; dial: string; lengths: number[]; main: boolean };

/** The country a stored mobile number belongs to (longest matching code; the main country when several share it). */
export function phoneCountry(value: string, countries: Country[], preferName?: string): Country | undefined {
  const fits = countries.filter((c) => value.startsWith(c.dial));
  const longest = Math.max(0, ...fits.map((c) => c.dial.length));
  const best = fits.filter((c) => c.dial.length === longest);
  return best.find((c) => c.name === preferName) ?? best.find((c) => c.main) ?? best[0];
}

const today = () => new Date().toISOString().slice(0, 10);

/** The error for one passport field, or null. `kind` is the part of the schema after the colon. */
export function passportFieldError(label: string, kind: string, value: string, countries: Country[] = [], countryName?: string): string | null {
  const v = value.trim();
  if (!v) return null;
  if (kind === "country")
    return !countries.length || countries.some((c) => c.name.toLowerCase() === v.toLowerCase()) ? null : "Choose a country from the suggestions";
  if (kind === "tel") {
    if (!/^\+[0-9]{6,15}$/.test(v)) return "Choose the country code, then enter digits only";
    const c = phoneCountry(v, countries, countryName);
    if (!countries.length) return null;
    if (!c) return "Choose the country code from the list";
    const digits = v.length - c.dial.length;
    return c.lengths.includes(digits) ? null
      : `A mobile number in ${c.name} has ${c.lengths.join(" or ")} digits after ${c.dial} (you entered ${digits})`;
  }
  if (kind === "url") {
    let u: URL;
    try { u = new URL(v); } catch { return `Enter a full link starting with https://`; }
    const host = u.hostname.replace(/^www\./, "");
    if (u.protocol !== "https:" || !host.includes(".") || /\s/.test(v)) return "Enter a full link starting with https://";
    if (DOMAINS[label] && (host !== DOMAINS[label] || !u.pathname.replace(/\//g, ""))) return `Enter your ${label} profile link (https://${DOMAINS[label]}/…)`;
    return null;
  }
  if (kind === "date") return NO_FUTURE.has(label) && v > today() ? `${label} can't be in the future` : null;
  if (/^\d+-\d+$/.test(kind)) {
    const [lo, hi] = kind.split("-").map(Number); const n = Number(v);
    if (!Number.isFinite(n) || n < lo || n > hi) return `Enter a number from ${lo} to ${hi}`;
    if (["Admission year", "Graduation year", "Semester", "Active backlogs"].includes(label) && !Number.isInteger(n)) return "Enter a whole number";
    return null;
  }
  if (!/^\d+$/.test(kind)) return null; // choices have their own inputs
  const [allowed, words] = RULES[label] ?? [kind === "1000" ? PROSE : GENERAL, ""];
  const bad = [...new Set([...v].filter((c) => !(LETTER.test(c) || allowed.includes(c))))];
  if (bad.length) {
    const what = words || (kind === "1000" ? "words, numbers and sentence punctuation only" : "letters, numbers, spaces and . , ' - & ( ) / + # : only");
    return `Use ${what} (not ${bad.slice(0, 6).join(" ")})`;
  }
  if (![...v].some((c) => /\p{L}/u.test(c)) && !NUMBERS_OK.has(label)) return `Enter words for ${label}`;
  return null;
}

/** A mobile number box keeps only + (first) and digits, whatever is typed or pasted. */
export const telChars = (value: string) => {
  const digits = value.replace(/[^0-9]/g, "");
  const plus = value.indexOf("+");
  const firstDigit = value.search(/[0-9]/);
  return (plus >= 0 && (firstDigit < 0 || plus < firstDigit) ? "+" : "") + digits;
};

/** Time zones the browser knows (IANA names, the same list the server accepts). */
export function timeZones(): string[] {
  const intl = Intl as unknown as { supportedValuesOf?: (key: string) => string[] };
  try { return intl.supportedValuesOf?.("timeZone") ?? ["Asia/Kolkata", "UTC"]; } catch { return ["Asia/Kolkata", "UTC"]; }
}

/** Checks across fields of one entry, the same pairs the server checks. */
export function passportRowError(row: Record<string, string>): string | null {
  for (const [start, end] of [["Start date", "End date"], ["Issue date", "Expiry date"], ["Admission year", "Graduation year"]]) {
    if (!row[end]) continue;
    if (!row[start]) return `Add the ${start.toLowerCase()} before the ${end.toLowerCase()}`;
    const a = start.includes("year") ? Number(row[start]) : row[start], b = start.includes("year") ? Number(row[end]) : row[end];
    if (a > b || (start !== "Start date" && a === b)) return `${end} must come after ${start.toLowerCase()}`;
  }
  if (row["Currently working"] === "Yes" && row["End date"]) return "Remove the end date for an ongoing position";
  return null;
}
