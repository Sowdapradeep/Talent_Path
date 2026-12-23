import { splitBlocks } from "@/lib/questionText";
import { cn } from "@/lib/utils";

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
