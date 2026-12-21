// Input rules, the same as the server's (backend/app/core/validation.py). Each returns an error message, or null when
// the value is fine. The server checks again, so these only make mistakes visible while typing.

const LETTER = /\p{L}/u;
const LETTER_OR_MARK = /[\p{L}\p{M}]/u;
const NAME_PUNCT = new Set([" ", ".", "'", "-", "\u2019"]);
const COLLEGE_PUNCT = new Set([" ", ".", ",", "&", "'", "(", ")", "-", "\u2019", "/"]);

export const tidy = (v: string) => v.trim().split(/\s+/).filter(Boolean).join(" ");
const letters = (v: string) => [...v].filter((c) => LETTER.test(c)).length;

/** What a name box keeps while typing or pasting: letters in any language, spaces and . ' - only.
 * Numbers and symbols simply don't appear. */
export const nameChars = (value: string) => [...value].filter((c) => LETTER_OR_MARK.test(c) || NAME_PUNCT.has(c)).join("");
export const NAME_HINT = "Letters, spaces and . ' - only";

export function personName(value: string): string | null {
  const v = tidy(value);
  if (letters(v) < 2) return "Enter your name (at least 2 letters)";
  if ([...v].some((c) => !(LETTER_OR_MARK.test(c) || NAME_PUNCT.has(c))))
    return "Use letters only in a name. Numbers and symbols aren't allowed (. ' and - are fine).";
  return null;
}

export function collegeName(value: string): string | null {
  const v = tidy(value);
  if (letters(v) < 2) return "Enter the college name (at least 2 letters)";
  if ([...v].some((c) => !(LETTER_OR_MARK.test(c) || /\d/.test(c) || COLLEGE_PUNCT.has(c))))
    return "A college name may use letters, numbers, spaces and . , & ' ( ) - / only";
  return null;
}

/** Optional descriptive text such as a city, department or project: empty, or real words. */
/** Optional descriptive text: empty, or real words of at most `max` characters (the database column size). */
export function place(value: string, max = 200): string | null {
  const v = tidy(value);
  if (!v) return null;
  if (v.length > max) return `Keep this to ${max} characters`;
  if (letters(v) < 1) return "Use words here, not only numbers or symbols";
  if (/[<>]/.test(v)) return "The characters < and > aren't allowed here";
  return null;
}

export function employeeId(value: string): string | null {
  const v = value.trim();
  if (!v) return null;
  return /^[A-Za-z0-9-]{2,20}$/.test(v) ? null : "An employee ID uses 2–20 letters, numbers or hyphens";
}

/** Required text: spaces alone don't count, and the minimum length counts after trimming. */
export function required(value: string, min = 1, label = "This"): string | null {
  const v = value.trim();
  if (!v) return `${label} can't be empty`;
  if (v.length < min) return `${label} is too short (at least ${min} characters)`;
  return null;
}

export function wish(value: string): string | null {
  const v = tidy(value);
  if (letters(v) < 2) return "Describe it in words (at least 2 letters)";
  if (/[<>]/.test(v)) return "The characters < and > aren't allowed here";
  return null;
}

export function newPassword(value: string, email?: string): string | null {
  if (value.length < 8) return "Use at least 8 characters";
  if (new TextEncoder().encode(value).length > 72)
    return "The password is too long (at most 72 bytes, about 72 English letters or 24 Tamil letters)";
  if (!/\p{L}/u.test(value) || !/\d/.test(value)) return "Use at least one letter and one number in the password";
  if (email && value.trim().toLowerCase() === email.trim().toLowerCase()) return "Don't use your email address as your password";
  return null;
}

/** The project start date: not more than 30 days in the past. */
export function startDate(value: string): string | null {
  if (!value) return null;
  const limit = new Date();
  limit.setHours(0, 0, 0, 0);
  limit.setDate(limit.getDate() - 30);
  return new Date(`${value}T00:00:00`) < limit ? "The start date can't be more than 30 days in the past" : null;
}

/** Shows an error only once something is typed, so an empty form isn't covered in red. */
export const shown = (value: string, error: string | null) => (value === "" ? null : error);
