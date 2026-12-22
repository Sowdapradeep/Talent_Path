import { CheckCircle2, EyeOff, XCircle } from "lucide-react";
import { cn } from "@/lib/utils";

export type RunTest = { index: number; passed: boolean; hidden: boolean; input: string | null; expected: string | null; actual: string | null; error: string | null;
  /** what the code printed during this test (function-call problems; there "actual" is the returned value) */
  printed?: string | null };
export type RunOut = { status: string; passed: number; total: number; tests: RunTest[]; stdout: string; error: string | null;
  /** e.g. KeyError, SyntaxError (code_runner.RunResult) */
  error_type?: string | null };

/** The result of running code: compile errors, then each example's input, expected output and the program's
 * output. Hidden tests (after a Submit) show only passed or failed. */
export function RunPanel({ out, label = "example", testId = "run-output" }: { out: RunOut; label?: string; testId?: string }) {
  // only cases with an expected output count as passed or failed; the learner's own inputs just run
  const checkedTests = out.tests.filter((t) => t.hidden || t.expected != null);
  const checkedCount = out.tests.length ? checkedTests.length : out.total;
  const checkedPassed = out.tests.length ? checkedTests.filter((t) => t.passed).length : out.passed;
  const ok = out.status === "ok" ? out.total > 0 && out.passed === out.total : false;
  const visible = out.tests.filter((t) => !t.hidden);
  const hidden = out.tests.filter((t) => t.hidden);
  return (
    <div className="max-h-72 space-y-2 overflow-y-auto rounded-md border border-slate-200 bg-slate-50 px-4 py-3 text-xs" data-testid={testId} role="status">
      <div className={cn("flex items-center gap-1.5 font-semibold", ok ? "text-emerald-700" : "text-red-700")}>
        {ok ? <CheckCircle2 size={14} aria-hidden /> : <XCircle size={14} aria-hidden />}
        {out.status === "compile_error" ? "Your code did not compile" : out.status === "timeout" ? "Time limit exceeded"
          : checkedCount === 0 ? `Ran on ${out.total} input${out.total === 1 ? "" : "s"}`
          : `${checkedPassed} of ${checkedCount} ${label}${checkedCount === 1 ? "" : "s"} passed`}
      </div>
      {out.error && <pre className="whitespace-pre-wrap rounded bg-code p-2 font-mono text-code-ink">{out.error}</pre>}
      {visible.map((t) => {
        const checked = t.expected != null; // the learner's own input has no expected output: it only has to run
        return (
          <div key={t.index} className={cn("grid gap-2", checked ? "sm:grid-cols-3" : "sm:grid-cols-2")} data-testid="run-case">
            <div><div className="mb-0.5 text-slate-500">Input{checked ? "" : " (your own)"}</div><pre className="whitespace-pre-wrap rounded bg-code p-1.5 font-mono text-code-ink">{t.input || "(empty)"}</pre></div>
            {checked && <div><div className="mb-0.5 text-slate-500">Expected</div><pre className="whitespace-pre-wrap rounded bg-code p-1.5 font-mono text-code-ink">{t.expected}</pre></div>}
            <div><div className={cn("mb-0.5", !checked ? "text-slate-500" : t.passed ? "text-emerald-700" : "text-red-700")}>
                {checked ? `Your output ${t.passed ? "✓" : "✗"}` : "Your output"}</div>
              {/* everything the program printed, and whatever it reported as an error, both shown */}
              <pre className="whitespace-pre-wrap rounded bg-code p-1.5 font-mono text-code-ink">{t.actual || (t.error ? "" : "(nothing printed)")}</pre>
              {t.error && <pre className="mt-1 whitespace-pre-wrap rounded bg-red-50 p-1.5 font-mono text-red-800">{t.error}</pre>}
              {t.printed && <><div className="mb-0.5 mt-1 text-slate-500">Printed</div><pre className="whitespace-pre-wrap rounded bg-code p-1.5 font-mono text-code-ink" data-testid="run-printed">{t.printed}</pre></>}</div>
          </div>
        );
      })}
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
