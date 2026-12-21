import { CheckCircle2, EyeOff, XCircle } from "lucide-react";
import { cn } from "@/lib/utils";

export type RunTest = { index: number; passed: boolean; hidden: boolean; input: string | null; expected: string | null; actual: string | null; error: string | null };
export type RunOut = { status: string; passed: number; total: number; tests: RunTest[]; stdout: string; error: string | null;
  /** e.g. KeyError, SyntaxError (code_runner.RunResult) */
  error_type?: string | null };

/** The result of running code: compile errors, then each example's input, expected output and the program's
 * output. Hidden tests (after a Submit) show only passed or failed. */
export function RunPanel({ out, label = "example", testId = "run-output" }: { out: RunOut; label?: string; testId?: string }) {
  const ok = out.total > 0 && out.passed === out.total;
  const visible = out.tests.filter((t) => !t.hidden);
  const hidden = out.tests.filter((t) => t.hidden);
  return (
    <div className="max-h-72 space-y-2 overflow-y-auto rounded-md border border-slate-200 bg-slate-50 px-4 py-3 text-xs" data-testid={testId} role="status">
      <div className={cn("flex items-center gap-1.5 font-semibold", ok ? "text-emerald-700" : "text-red-700")}>
        {ok ? <CheckCircle2 size={14} aria-hidden /> : <XCircle size={14} aria-hidden />}
        {out.status === "compile_error" ? "Your code did not compile" : out.status === "timeout" ? "Time limit exceeded"
          : `${out.passed} of ${out.total} ${label}${out.total === 1 ? "" : "s"} passed`}
      </div>
      {out.error && <pre className="whitespace-pre-wrap rounded bg-code p-2 font-mono text-code-ink">{out.error}</pre>}
      {visible.map((t) => (
        <div key={t.index} className="grid gap-2 sm:grid-cols-3">
          <div><div className="mb-0.5 text-slate-500">Input</div><pre className="whitespace-pre-wrap rounded bg-code p-1.5 font-mono text-code-ink">{t.input}</pre></div>
          <div><div className="mb-0.5 text-slate-500">Expected</div><pre className="whitespace-pre-wrap rounded bg-code p-1.5 font-mono text-code-ink">{t.expected}</pre></div>
          <div><div className={cn("mb-0.5", t.passed ? "text-emerald-700" : "text-red-700")}>Your output {t.passed ? "✓" : "✗"}</div>
            <pre className="whitespace-pre-wrap rounded bg-code p-1.5 font-mono text-code-ink">{t.actual || t.error || "(nothing printed)"}</pre></div>
        </div>
      ))}
      {hidden.length > 0 && (
        <div className="flex flex-wrap items-center gap-2 pt-1">
          <span className="flex items-center gap-1 text-slate-500"><EyeOff size={12} aria-hidden /> Hidden tests:</span>
          {hidden.map((t, i) => (
            <span key={t.index} className={cn("rounded px-1.5 py-0.5 font-medium", t.passed ? "bg-emerald-100 text-emerald-800" : "bg-red-100 text-red-800")}>
              {i + 1} {t.passed ? "passed" : "failed"}</span>
          ))}
        </div>
      )}
    </div>
  );
}
