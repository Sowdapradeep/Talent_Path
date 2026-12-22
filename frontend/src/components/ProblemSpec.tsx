import { QuestionText } from "@/components/QuestionText";
import { Markdown } from "@/features/studio/Markdown";
import { Badge } from "@/components/ui/primitives";

/** A coding question in assessment mode, in LeetCode-style sections. The server only serves questions that have
 * every section, an Output Format and a clear explanation for each example. */
export type Spec = {
  title: string; difficulty: string; description: string; input_format: string; output_format: string;
  examples: { input: string; output: string; explanation: string }[];
  constraints: string[]; edge_cases: string[]; follow_up: string;
};

const TONE: Record<string, "green" | "amber" | "red"> = { Easy: "green", Medium: "amber", Hard: "red" };
const H = "mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500";
const PRE = "overflow-x-auto whitespace-pre rounded bg-code p-3 font-mono text-[13px] text-code-ink";

export function ProblemSpec({ spec, hiddenTests = 0, showTitle = true, markdown = false }: {
  spec: Spec; hiddenTests?: number; showTitle?: boolean;
  /** the description is Markdown (problems fetched from Exercism) */
  markdown?: boolean;
}) {
  return (
    <div className="space-y-4" data-testid="problem-spec">
      {showTitle && (
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-base font-semibold text-slate-900">{spec.title}</h3>
          {spec.difficulty && <Badge tone={TONE[spec.difficulty] ?? "slate"} data-testid="spec-difficulty">{spec.difficulty}</Badge>}
        </div>
      )}
      {!showTitle && spec.difficulty && <Badge tone={TONE[spec.difficulty] ?? "slate"} data-testid="spec-difficulty">{spec.difficulty}</Badge>}

      <section aria-label="Problem description">
        <h4 className={H}>Problem description</h4>
        {markdown ? <div className="text-[15px] leading-relaxed text-slate-900"><Markdown text={spec.description} /></div> : <QuestionText text={spec.description} />}
      </section>

      <div className="grid gap-3 sm:grid-cols-2">
        <section aria-label="Input format" className="rounded-md border border-slate-200 p-3">
          <h4 className={H}>Input format</h4>
          <QuestionText text={spec.input_format} className="[&_p]:text-sm [&_p]:font-normal [&_p]:text-slate-700" />
        </section>
        <section aria-label="Output format" className="rounded-md border border-slate-200 p-3">
          <h4 className={H}>Output format</h4>
          <QuestionText text={spec.output_format} className="[&_p]:text-sm [&_p]:font-normal [&_p]:text-slate-700" />
        </section>
      </div>

      <section aria-label="Examples" className="space-y-3">
        <h4 className={H}>Example{spec.examples.length > 1 ? "s" : ""}</h4>
        {spec.examples.map((ex, i) => (
          <div key={i} className="space-y-2 rounded-md border border-slate-200 p-3" data-testid="spec-example">
            {spec.examples.length > 1 && <div className="text-xs font-semibold text-slate-600">Example {i + 1}</div>}
            <div className="grid gap-2 text-xs sm:grid-cols-2">
              <div><div className="mb-1 text-slate-500">Input</div><pre tabIndex={0} className={PRE}>{ex.input}</pre></div>
              <div><div className="mb-1 text-slate-500">Output</div><pre tabIndex={0} className={PRE}>{ex.output}</pre></div>
            </div>
            {ex.explanation && <p className="text-sm text-slate-700"><span className="font-semibold">Explanation: </span>{ex.explanation}</p>}
          </div>
        ))}
        {hiddenTests > 0 && (
          <p className="text-xs text-slate-500">{hiddenTests} hidden test{hiddenTests === 1 ? "" : "s"} also check other inputs, including the edge cases below. Your code must handle any valid input, not just the example{spec.examples.length > 1 ? "s" : ""}.</p>
        )}
      </section>

      {/* every section is filled for assessment questions; a diagnostic question can leave some empty */}
      <div className="grid gap-3 sm:grid-cols-2">
        {spec.constraints.length > 0 && <section aria-label="Constraints">
          <h4 className={H}>Constraints</h4>
          <ul className="list-disc space-y-0.5 pl-5 text-sm text-slate-700">{spec.constraints.map((c) => <li key={c}>{c}</li>)}</ul>
        </section>}
        {spec.edge_cases.length > 0 && <section aria-label="Edge cases">
          <h4 className={H}>Edge cases</h4>
          <ul className="list-disc space-y-0.5 pl-5 text-sm text-slate-700">{spec.edge_cases.map((c) => <li key={c}>{c}</li>)}</ul>
        </section>}
      </div>

      {spec.follow_up && <section aria-label="Follow-up" className="rounded-md bg-slate-50 p-3">
        <h4 className={H}>Follow-up</h4>
        <p className="text-sm text-slate-700">{spec.follow_up}</p>
        <p className="mt-1 text-xs text-slate-500">Optional: think about it once your solution works. It isn't marked.</p>
      </section>}
    </div>
  );
}
