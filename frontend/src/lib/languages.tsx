/** Names and input/output hints for the languages TalentPath can run. */
export const LANGUAGE_NAMES: Record<string, string> = { python: "Python", javascript: "JavaScript", java: "Java" };

export function languageName(language?: string | null): string {
  return LANGUAGE_NAMES[language ?? ""] ?? language ?? "Python";
}

const code = "rounded bg-slate-100 px-1 font-mono text-[13px]";

/** How a program reads its input and prints its answer, per language. */
export function IoHint({ language }: { language?: string | null }) {
  if (language === "javascript")
    return <>The starter code already reads the input; print each output line with <code className={code}>console.log</code>.</>;
  if (language === "java")
    return <>Keep the class named <code className={code}>Main</code>. Read the input with the <code className={code}>Scanner</code> in the starter code and print with <code className={code}>System.out.println</code>.</>;
  return <>Read it with <code className={code}>input()</code> or <code className={code}>sys.stdin</code> and print with <code className={code}>print</code>.</>;
}

/** Editor options for small screens: wrap long lines and use a slightly smaller font so code fits a phone. */
export function phoneEditorOptions(): { wordWrap?: "on"; fontSize?: number } {
  return typeof window !== "undefined" && window.innerWidth < 640 ? { wordWrap: "on", fontSize: 13 } : {};
}
