const CODE_START = /^(def|class|for|while|if|elif|else|try|except|return|import|from|print|const|let|var|function|console|SELECT|INSERT|UPDATE|DELETE|CREATE|docker|git|kubectl|npm|pip)\b/;

/** A block is code when it is indented, or reads like a statement rather than a sentence. */
export function isCode(block: string): boolean {
  const lines = block.split("\n");
  if (lines.some((l) => /^\s{2,}\S/.test(l))) return true;
  if (lines.length > 1 && lines.every((l) => !/[.?!:]$/.test(l.trim()))) return true;
  const t = block.trim();
  if (/[?.!:]$/.test(t)) return false; // a sentence or a lead-in ("...prints 0 to 4:")
  return CODE_START.test(t) || /^[\w.[\]]+\s*=\s*\S/.test(t) || /[;{}]/.test(t);
}

/** Split on blank lines; a ``` fenced block is always code (and may contain blank lines). */
export function splitBlocks(text: string): { text: string; code: boolean }[] {
  const out: { text: string; code: boolean }[] = [];
  text.split("```").forEach((part, i) => {
    if (i % 2 === 1) {
      const code = part.replace(/^\w*\n/, "").replace(/\s+$/, "");
      if (code) out.push({ text: code, code: true });
      return;
    }
    for (const b of part.split(/\n\s*\n/)) {
      const t = b.replace(/^\s*\n/, "").replace(/\s+$/, "");
      if (t.trim()) out.push({ text: t, code: isCode(t) });
    }
  });
  return out;
}
