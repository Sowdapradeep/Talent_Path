/**
 * A stack project's files travel as one text: each file starts with a marker line `===== FILE: name =====`
 * (backend core/projects split_files / join_files). Text before the first marker belongs to the first file.
 */
const MARKER = /^[ \t]*(?:\/\/|#|--|<!--|\/\*)?[ \t]*=====[ \t]*FILE:[ \t]*([\w./-]+)[ \t]*=====[ \t]*(?:-->|\*\/)?[ \t]*$/m;

export function splitFiles(code: string, names: string[]): Record<string, string> {
  const out: Record<string, string> = Object.fromEntries(names.map((n) => [n, ""]));
  const parts = (code ?? "").split(MARKER);
  if (parts[0].trim() && names.length) out[names[0]] = parts[0];
  for (let i = 1; i + 1 < parts.length; i += 2) {
    if (parts[i] in out) out[parts[i]] = parts[i + 1].replace(/^\n+|\n+$/g, "") + "\n";
  }
  return out;
}

export function joinFiles(files: Record<string, string>, names: string[]): string {
  return names.map((n) => `===== FILE: ${n} =====\n${(files[n] ?? "").replace(/\s+$/, "")}\n`).join("\n");
}
