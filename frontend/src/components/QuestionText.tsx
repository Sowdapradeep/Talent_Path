import { cn } from "@/lib/utils";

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

/**
 * Question wording as readable text, with code in its own block, so a question reads as a question.
 * Inline `code` in a sentence is shown in code style.
 */
export function QuestionText({ text, className }: { text: string; className?: string }) {
  return (
    <div className={cn("space-y-3", className)}>
      {splitBlocks(text).map(({ text: b, code }, i) =>
        code ? (
          <pre key={i} tabIndex={0} className="overflow-x-auto rounded-md bg-code px-4 py-3 text-[13px] leading-relaxed text-code-ink">{b}</pre>
        ) : (
          <p key={i} className="whitespace-pre-line text-[15px] font-medium leading-relaxed text-slate-900">
            {b.split(/(`[^`]+`)/).map((part, j) =>
              part.startsWith("`") && part.endsWith("`")
                ? <code key={j} className="rounded bg-slate-100 px-1 py-0.5 text-[13px]">{part.slice(1, -1)}</code>
                : part)}
          </p>
        ),
      )}
    </div>
  );
}
