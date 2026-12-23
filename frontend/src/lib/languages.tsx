/** Names and input/output hints for the languages TalentPath can run. */
export const LANGUAGE_NAMES: Record<string, string> = { python: "Python", javascript: "JavaScript", java: "Java" };

export function languageName(language?: string | null): string {
  return LANGUAGE_NAMES[language ?? ""] ?? language ?? "Python";
}

/** Editor options for small screens: wrap long lines and use a slightly smaller font so code fits a phone. */
export function phoneEditorOptions(): { wordWrap?: "on"; fontSize?: number } {
  return typeof window !== "undefined" && window.innerWidth < 640 ? { wordWrap: "on", fontSize: 13 } : {};
}
