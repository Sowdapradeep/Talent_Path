/** Studio: the code editor panel with its tests and terminal output. */
import Editor from "@monaco-editor/react";
import { CircleCheck, CircleX, Code2, Play, RotateCcw, SquareTerminal } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge, ErrorNote, Skeleton } from "@/components/ui/primitives";
import type { RunOut } from "@/components/RunPanel";
import { cn } from "@/lib/utils";
import { languageName, phoneEditorOptions } from "@/lib/languages";
import type { PracticeProblem, ScratchRun, StudioContext } from "@/types/studio";
import { PanelCard } from "./PanelCard";
import { TUTOR } from "@/lib/brand";

/** Where a stack without a Studio editor is actually practised. */
const TOOLING_HINT: Record<string, string> = {
  git: "the git command line", linux: "a terminal", docker: "the Docker CLI", cicd: "pipelines such as GitHub Actions",
  aws: "the AWS console and CLI", azure: "the Azure portal and CLI", gcp: "the Google Cloud console and CLI",
  "html-css": "a browser and its developer tools", react: "a React project with a bundler", angular: "the Angular CLI",
  vue: "a Vue project", nextjs: "a Next.js project", java: "a Java compiler and JVM", "spring-boot": "a Spring Boot project",
  pandas: "a Python notebook with pandas installed",
};

export function CodePanel(props: {
  ctx: StudioContext; problem: PracticeProblem | null; language: string | null; locked: boolean; dark: boolean; code: string; setCode: (c: string) => void;
  busy: "tests" | "run" | null; run: RunOut | null; scratch: ScratchRun | null; stdin: string; setStdin: (s: string) => void;
  outputTab: "tests" | "terminal"; setOutputTab: (t: "tests" | "terminal") => void; error: unknown; savedAt: number | null;
  onRunTests: () => void; onRun: () => void; onReset: () => void; onPractiseFree: () => void;
}) {
  const { ctx, problem, language, locked, dark, code, setCode, busy, run, scratch, stdin, setStdin, outputTab, setOutputTab, error, savedAt } = props;
  if (!language) {
    return (
      <PanelCard title="Code" subtitle={ctx.concept.technology_name}>
        <div className="flex flex-1 flex-col items-center justify-center gap-2 p-8 text-center text-sm text-slate-500">
          <Code2 size={28} className="text-slate-300" />
          <div className="font-medium text-slate-600">No code editor for {ctx.concept.technology_name}</div>
          <div className="max-w-sm text-xs">
            The Studio runs Python and JavaScript, and practises many other stacks in them (REST, auth, SQL, FastAPI, Node, TypeScript and more).
            {" "}{ctx.concept.technology_name} is used through its own tools ({TOOLING_HINT[ctx.concept.technology_id] ?? "outside the browser"}), so learn it here with the Learn tab, the quiz and {TUTOR}.
          </div>
        </div>
      </PanelCard>
    );
  }
  return (
    <PanelCard
      title={<span className="flex items-center gap-2"><Code2 size={16} /> Code</span>}
      subtitle={<>{problem ? problem.title : "Scratchpad (not graded)"} · {language}{savedAt ? " · draft saved in this browser" : ""}</>}
      action={
        <div className="flex shrink-0 flex-wrap items-center gap-1.5">
          <Button size="sm" variant="ghost" onClick={props.onReset} title="Reset to the starter code" aria-label="Reset code"><RotateCcw size={14} /></Button>
          <Button size="sm" variant="outline" onClick={props.onRun} loading={busy === "run"} disabled={!!busy || locked} title="Run code: try your program with your own input (not graded)">
            {busy !== "run" && <SquareTerminal size={14} />} Run code
          </Button>
          {problem && (
            <Button size="sm" onClick={props.onRunTests} loading={busy === "tests"} disabled={!!busy || locked} data-testid="run-code" title="Submit: run the exercise's tests (graded)">
              {busy !== "tests" && <Play size={14} />} Submit
            </Button>
          )}
        </div>
      }
    >
      {ctx.concept.practice_language && (
        <div className="border-b border-amber-100 bg-amber-50 px-4 py-1.5 text-xs text-amber-900" data-testid="practice-language-note">
          {ctx.concept.technology_name} is practised in {languageName(language)} here: the starter shows the idea with runnable code. Press Run code to see it work, then change it.
        </div>
      )}
      {!problem && props.ctx.practice.length > 0 && (
        <div className="border-b border-slate-100 bg-slate-50 px-4 py-1.5 text-xs text-slate-500">Scratchpad mode. Pick an exercise under Practice to run graded tests.</div>
      )}
      <div className="min-h-[14rem] flex-1 border-b border-slate-100">
        <Editor height="100%" language={language} value={code} onChange={(v) => setCode(v ?? "")} theme={dark ? "vs-dark" : "light"}
                loading={<Skeleton className="h-full w-full rounded-none" />}
                options={{ minimap: { enabled: false }, fontSize: 14, scrollBeyondLastLine: false, automaticLayout: true, readOnly: locked, tabSize: 4, ...phoneEditorOptions() }} />
      </div>
      <div className="flex max-h-[45%] min-h-[9rem] flex-col">
        <div className="flex items-center gap-1 border-b border-slate-100 px-3 py-1.5" role="tablist" aria-label="Output">
          {(["tests", "terminal"] as const).map((t) => (
            <button key={t} role="tab" aria-selected={outputTab === t} onClick={() => setOutputTab(t)}
                    className={cn("rounded px-2.5 py-1 text-xs font-medium", outputTab === t ? "bg-slate-100 text-slate-900" : "text-slate-500 hover:text-slate-900")}>
              {t === "tests" ? `Test results${run ? ` (${run.passed}/${run.total})` : ""}` : "Terminal"}
            </button>
          ))}
        </div>
        <div className="min-h-0 flex-1 overflow-auto p-3 text-sm">
          <ErrorNote error={error} />
          {outputTab === "tests" && (run ? <RunResult run={run} /> : <div className="text-slate-500">{problem ? "Press Submit to see which tests pass, with your output beside the expected output." : "Pick a practice exercise to run graded tests."}</div>)}
          {outputTab === "terminal" && (
            <div className="space-y-2">
              <label className="block text-xs text-slate-500" htmlFor="studio-stdin">Program input (stdin)</label>
              <textarea id="studio-stdin" rows={2} value={stdin} onChange={(e) => setStdin(e.target.value)} spellCheck={false}
                        className="w-full rounded-md border border-slate-300 bg-surface px-2 py-1 font-mono text-xs focus-visible:border-brand-500 focus-visible:outline-none" />
              {scratch ? (
                <div className="space-y-1">
                  <div className="flex flex-wrap gap-1.5 text-xs">
                    <Badge tone={scratch.exit_code === 0 && !scratch.timed_out ? "green" : "red"}>{scratch.timed_out ? "timed out" : `exit code ${scratch.exit_code}`}</Badge>
                    {scratch.error_type && <Badge tone="red">{scratch.error_type}</Badge>}
                  </div>
                  <pre className="max-h-48 overflow-auto whitespace-pre-wrap rounded-md bg-[#0f172a] p-3 font-mono text-xs text-[#e2e8f0]">
                    {scratch.stdout || (scratch.stderr ? "" : "(no output)")}
                    {scratch.stderr && <span className="text-[#fca5a5]">{scratch.stderr}</span>}
                  </pre>
                </div>
              ) : <div className="text-xs text-slate-500">Run prints your program's output and errors here. Free runs are not graded.</div>}
            </div>
          )}
        </div>
      </div>
    </PanelCard>
  );
}

function RunResult({ run }: { run: RunOut }) {
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={run.passed === run.total ? "green" : "red"}>{run.passed}/{run.total} tests passed</Badge>
        <Badge>{run.status.replace("_", " ")}</Badge>
        {run.error_type && <Badge tone="red">{run.error_type}</Badge>}
      </div>
      {run.error && <pre className="whitespace-pre-wrap rounded bg-red-50 p-2 text-xs text-red-800">{run.error}</pre>}
      {run.tests.map((t) => (
        <div key={t.index} className={cn("rounded border p-2 text-xs", t.passed ? "border-emerald-200" : "border-red-200")}>
          <div className="flex items-center gap-1.5 font-medium">
            {t.passed ? <CircleCheck size={13} className="text-emerald-600" /> : <CircleX size={13} className="text-red-600" />}
            Test {t.index + 1} {t.hidden ? "(hidden)" : ""}: {t.passed ? "passed" : "failed"}
          </div>
          {!t.hidden && (
            <div className="mt-1 grid gap-2 sm:grid-cols-3">
              <div><div className="text-slate-500">input</div><pre className="overflow-x-auto">{t.input}</pre></div>
              <div><div className="text-slate-500">expected</div><pre className="overflow-x-auto">{t.expected}</pre></div>
              <div><div className="text-slate-500">actual</div><pre className="overflow-x-auto">{t.actual}</pre></div>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
