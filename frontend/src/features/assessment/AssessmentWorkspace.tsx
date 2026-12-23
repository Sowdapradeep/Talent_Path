import { useState, type ReactNode } from "react";
import Editor from "@monaco-editor/react";
import { CheckCircle2, Code2, FileCode2, FileText, FlaskConical, LifeBuoy, ListChecks, Lock, Play, Plus, RotateCcw, Send, ShieldCheck, Terminal, X } from "lucide-react";
import { ProblemSpec } from "@/components/ProblemSpec";
import { RunPanel, type RunOut } from "@/components/RunPanel";
import { useToast } from "@/components/toast";
import { Button } from "@/components/ui/button";
import { Badge, ErrorNote, Skeleton } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { languageName, phoneEditorOptions } from "@/lib/languages";
import { IoHint } from "@/components/IoHint";
import { joinFiles, splitFiles } from "@/lib/projectFiles";
import { cn } from "@/lib/utils";
import type { AssessmentSession, Doubt, SubmitOut } from "@/types/assessment";
import { AssessmentChat } from "./AssessmentChat";

type Problem = AssessmentSession["problems"][number];
/** what the page shows for a problem submitted before it was opened */
type ShownEarlier = { score: number; run: { passed: number; total: number }; quality?: undefined };
type Graded = SubmitOut | ShownEarlier;

export type WorkspaceUrls = { run: string; submit: string; help: string };
const assessmentUrls = (id: number): WorkspaceUrls =>
  ({ run: `/api/assessments/${id}/run`, submit: `/api/assessments/${id}/submit`, help: `/api/assessments/${id}/help` });

/** at most this many test cases per Run (the server allows the same) */
const MAX_CASES = 5;
const MAX_CASE_CHARS = 10_000;

const EDITOR_OPTIONS = {
  minimap: { enabled: false }, contextmenu: false, dragAndDrop: false, fontSize: 14, quickSuggestions: false,
  suggestOnTriggerCharacters: false, inlineSuggest: { enabled: false }, scrollBeyondLastLine: false, automaticLayout: true,
} as const;

/** A panel of the workspace: a tab strip on top and a body that scrolls on its own. */
function Panel({ tabs, active, onTab, right, children, className }: {
  tabs: { id: string; label: string; icon: ReactNode }[]; active: string; onTab?: (id: string) => void;
  right?: ReactNode; children: ReactNode; className?: string;
}) {
  return (
    <section className={cn("flex min-h-0 flex-col overflow-hidden rounded-xl border border-slate-200 bg-surface shadow-sm", className)}>
      <div className="flex h-10 shrink-0 items-center justify-between gap-2 border-b border-slate-200 bg-slate-50/70 px-2">
        <div className="flex min-w-0 items-center gap-1" role="tablist">
          {tabs.map((t) => (
            <button key={t.id} type="button" role="tab" aria-selected={active === t.id} onClick={() => onTab?.(t.id)}
              className={cn("flex items-center gap-1.5 rounded-md px-2.5 py-1 text-sm transition-colors",
                active === t.id ? "bg-surface font-medium text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-800")}>
              {t.icon} {t.label}
            </button>
          ))}
        </div>
        {right}
      </div>
      <div className="min-h-0 flex-1 overflow-auto">{children}</div>
    </section>
  );
}

/**
 * The independent assessment as a coding workspace: problem tabs, Run and Submit in the top bar; the description
 * (or the chatbot) on the left; the code editor top right and the test cases and results below it.
 * Each problem keeps its own code, run output and graded result while the learner moves between problems.
 */
export function AssessmentWorkspace({ session, endControl, onAsked, onSubmitted, submittedNow, urls, heading, chatNote }: {
  session: AssessmentSession;
  /** End assessment button, or its confirmation */
  endControl: ReactNode;
  onAsked: (d: Doubt) => void;
  onSubmitted: (problemId: string) => void;
  submittedNow: Record<string, boolean>;
  /** Run, Submit and chatbot endpoints: the independent assessment's unless given (a checkpoint has its own) */
  urls?: WorkspaceUrls;
  /** the top bar's title instead of "Assessment · <language>" */
  heading?: string;
  /** the chatbot's note before it is used */
  chatNote?: string;
}) {
  const toast = useToast();
  const to = urls ?? assessmentUrls(session.id);
  const [current, setCurrent] = useState(session.problems[0]?.id ?? "");
  const [left, setLeft] = useState<"description" | "chatbot">("description");
  const [bottom, setBottom] = useState<"testcase" | "result">("testcase");
  const [caseIndex, setCaseIndex] = useState(0);
  const [codes, setCodes] = useState<Record<string, string>>(() =>
    Object.fromEntries(session.problems.map((p) => [p.id, p.starter ?? ""])));
  const [runs, setRuns] = useState<Record<string, RunOut>>({});
  const [graded, setGraded] = useState<Record<string, Graded>>(() => Object.fromEntries(
    Object.entries(session.submissions).map(([id, s]) => [id, { score: s.score, run: { passed: s.passed, total: s.total } }])));
  // each problem's test cases: the sample inputs at first, then whatever the learner edits or adds
  const [cases, setCases] = useState<Record<string, string[]>>({});
  const [shown, setShown] = useState<Record<string, "run" | "submit">>({});
  const [busy, setBusy] = useState<"" | "run" | "submit">("");
  // a stack project's open file, per problem
  const [openFile, setOpenFile] = useState<Record<string, string>>({});

  const problem: Problem | undefined = session.problems.find((p) => p.id === current) ?? session.problems[0];
  if (!problem) return <ErrorNote error={new Error("This assessment has no problems.")} />;
  const index = session.problems.indexOf(problem) + 1;
  const isDone = (p: Problem) => !!submittedNow[p.id] || !!session.submissions[p.id];
  const done = session.problems.filter(isDone).length;
  const used = (session.doubts ?? []).length > 0;
  const code = codes[problem.id] ?? "";
  const result = graded[problem.id];
  const runOut = runs[problem.id];
  const showing = shown[problem.id];
  const samples = problem.tests.map((t) => t.input ?? "");
  const myCases = cases[problem.id] ?? samples;
  const setMyCases = (next: string[]) => setCases((m) => ({ ...m, [problem.id]: next }));
  // a stack project: several files in one text (lib/projectFiles), tests that run the whole app
  const files = problem.source === "project" ? problem.files ?? [] : [];
  const editable = files.filter((f) => !f.readonly).map((f) => f.name);
  const file = files.find((f) => f.name === openFile[problem.id]) ?? files.find((f) => !f.readonly) ?? files[0];
  const fileText = !file ? "" : file.readonly ? file.starter : splitFiles(code, editable)[file.name] ?? "";
  const editFile = (text: string) => {
    if (!file || file.readonly) return;
    const id = problem.id;
    setCodes((m) => ({ ...m, [id]: joinFiles({ ...splitFiles(m[id] ?? "", editable), [file.name]: text }, editable) }));
  };

  const choose = (id: string) => { setCurrent(id); setCaseIndex(0); };
  const run = async () => {
    setBusy("run");
    const id = problem.id;
    const inputs = files.length ? undefined : myCases; // a project runs its visible tests
    const out = await toast.run(() => api<RunOut>(to.run, { method: "POST", json: { problem_id: id, code, inputs } }));
    if (out) { setRuns((m) => ({ ...m, [id]: out })); setShown((m) => ({ ...m, [id]: "run" })); setBottom("result"); }
    setBusy("");
  };
  const submit = async () => {
    setBusy("submit");
    const id = problem.id;
    const out = await toast.run(() => api<SubmitOut>(to.submit, { method: "POST", json: { problem_id: id, code } }));
    if (out) { setGraded((m) => ({ ...m, [id]: out })); setShown((m) => ({ ...m, [id]: "submit" })); setBottom("result"); onSubmitted(id); }
    setBusy("");
  };

  const at = Math.min(caseIndex, Math.max(myCases.length - 1, 0));
  const caseInput = myCases[at];
  // an input that equals a sample is checked against that sample's output; the learner's own input just runs
  const caseExpected = caseInput == null ? undefined : problem.tests.find((t) => (t.input ?? "").trim() === caseInput.trim())?.output;
  const edited = myCases.length !== samples.length || myCases.some((c, i) => c !== samples[i]);
  return (
    <div className="flex min-h-[calc(100dvh-2.25rem)] flex-col bg-slate-100 lg:h-[calc(100dvh-2.25rem)]">
      {/* Top bar: the assessment, its problems, Run / Submit for the open problem, and End */}
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-slate-200 bg-surface px-3 py-2">
        <div className="flex min-w-0 items-center gap-2 text-sm font-semibold">
          <ShieldCheck size={17} className="shrink-0 text-brand-600" aria-hidden />
          <span className="truncate">{heading ?? `Assessment · ${languageName(session.technology_id)}`}</span>
        </div>
        <nav className="flex flex-wrap items-center gap-1" aria-label="Problems">
          {session.problems.map((p, i) => (
            <button key={p.id} type="button" onClick={() => choose(p.id)} aria-current={p.id === problem.id ? "true" : undefined}
              title={p.title} data-testid={`problem-tab-${i + 1}`}
              className={cn("flex items-center gap-1 rounded-md border px-2.5 py-1 text-xs font-medium transition-colors",
                p.id === problem.id ? "border-brand-500 bg-brand-50 text-brand-700" : "border-slate-200 bg-surface text-slate-600 hover:border-slate-300")}>
              {isDone(p) && <CheckCircle2 size={13} className="text-emerald-600" aria-label="submitted" />}
              Problem {i + 1}{p.spec.difficulty ? ` · ${p.spec.difficulty}` : ""}
            </button>
          ))}
        </nav>
        <div className="flex items-center gap-2 lg:mx-auto">
          <Button size="sm" variant="outline" onClick={run} loading={busy === "run"} disabled={!!busy} data-testid="assessment-run">
            <Play size={14} aria-hidden /> Run
          </Button>
          <Button size="sm" onClick={submit} loading={busy === "submit"} disabled={!!busy} data-testid="assessment-submit"
            className="bg-emerald-600 hover:bg-emerald-700">
            <Send size={14} aria-hidden /> {result ? "Resubmit" : "Submit"}
          </Button>
        </div>
        <div className="ml-auto flex flex-wrap items-center gap-3 text-sm">
          <span className="text-slate-600"><b className="text-slate-900">{done}</b> of {session.problems.length} submitted</span>
          {endControl}
        </div>
      </div>
      {used && (
        <div className="border-b border-amber-200 bg-amber-50 px-4 py-1.5 text-xs text-amber-800">
          You used the chatbot: this attempt is practice. Finish it for a re-teach, then retake it on your own.
        </div>
      )}

      <div className="grid min-h-0 flex-1 gap-2 p-2 lg:grid-cols-2">
        {/* Left: the problem, or the chatbot */}
        <Panel className="min-h-[24rem]" active={left} onTab={(id) => setLeft(id as typeof left)}
          tabs={[{ id: "description", label: "Description", icon: <FileText size={14} aria-hidden /> },
            { id: "chatbot", label: used ? "Chatbot · used" : "Chatbot", icon: <LifeBuoy size={14} aria-hidden /> }]}>
          {left === "description" ? (
            <div className="space-y-4 p-5">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <h2 className="text-xl font-semibold text-slate-900">{index}. {problem.title}</h2>
                {isDone(problem) && <span className="flex items-center gap-1 text-sm text-emerald-700"><CheckCircle2 size={15} aria-hidden /> Submitted</span>}
              </div>
              <div className="flex flex-wrap gap-1.5">
                <Badge>{languageName(problem.language)}</Badge>
                <Badge>{problem.tests.length} sample + {problem.hidden_test_count} hidden tests</Badge>
              </div>
              <ProblemSpec spec={problem.spec} hiddenTests={problem.hidden_test_count} showTitle={false} markdown={problem.source === "exercism" || problem.source === "project"} />
              {problem.source === "project" ? (
                <p className="text-xs text-slate-500" data-testid="problem-source">
                  Build the application in the files on the right. Run checks it against the visible tests; Submit runs the hidden tests too.
                  {" "}{problem.license}.
                </p>
              ) : problem.source === "exercism" ? (
                <p className="text-xs text-slate-500" data-testid="problem-source">
                  Complete the function in the editor and return the answer; each test calls it with the arguments shown.
                  {" "}{problem.license ?? "Problem from Exercism, MIT License"}.
                </p>
              ) : (
                <p className="text-xs text-slate-500">
                  Your program reads the input from standard input and prints the answer to standard output, exactly as in the example.
                  {" "}<IoHint language={problem.language} />
                </p>
              )}
            </div>
          ) : (
            <div className="p-3">
              <AssessmentChat session={session} codes={codes} onAsked={onAsked} helpUrl={to.help} note={chatNote} />
            </div>
          )}
        </Panel>

        {/* Right: the editor above, test cases and results below */}
        <div className="grid min-h-0 gap-2 lg:grid-rows-[minmax(0,3fr)_minmax(0,2fr)]">
          {file ? (
            <Panel className="min-h-[20rem]" active={file.name} onTab={(name) => setOpenFile((m) => ({ ...m, [problem.id]: name }))}
              tabs={files.map((f) => ({ id: f.name, label: f.name, icon: f.readonly ? <Lock size={13} aria-label="read only" /> : <FileCode2 size={14} aria-hidden /> }))}
              right={<span className="pr-2 text-xs text-slate-500">{file.readonly ? "Given, read only" : languageName(file.language)}</span>}>
              <div className="h-full min-h-[18rem]" data-testid="project-editor">
                <Editor key={`${problem.id}:${file.name}`} height="100%" language={file.language} value={fileText}
                  onChange={(v) => editFile(v ?? "")}
                  loading={<Skeleton className="h-full w-full rounded-none" />}
                  options={{ ...EDITOR_OPTIONS, ...phoneEditorOptions(), readOnly: !!file.readonly }} />
              </div>
            </Panel>
          ) : (
            <Panel className="min-h-[20rem]" active="code" tabs={[{ id: "code", label: "Code", icon: <Code2 size={14} aria-hidden /> }]}
              right={<span className="pr-2 text-xs text-slate-500">{languageName(problem.language)}</span>}>
              <div className="h-full min-h-[18rem]">
                <Editor key={problem.id} height="100%" language={problem.language} value={code}
                  onChange={(v) => setCodes((m) => ({ ...m, [problem.id]: v ?? "" }))}
                  loading={<Skeleton className="h-full w-full rounded-none" />}
                  options={{ ...EDITOR_OPTIONS, ...phoneEditorOptions() }} />
              </div>
            </Panel>
          )}

          <Panel className="min-h-[14rem]" active={bottom} onTab={(id) => setBottom(id as typeof bottom)}
            tabs={[{ id: "testcase", label: "Testcase", icon: <ListChecks size={14} aria-hidden /> },
              { id: "result", label: "Test result", icon: <Terminal size={14} aria-hidden /> }]}>
            {bottom === "testcase" && files.length ? (
              <div className="space-y-2 p-4" data-testid="project-tests">
                {problem.tests.map((t, i) => {
                  const [name, ...steps] = (t.input ?? "").split("\n");
                  return (
                    <details key={i} className="rounded-lg border border-slate-200 bg-slate-50/60 text-xs" open={i === 0}>
                      <summary className="cursor-pointer px-3 py-2 font-medium text-slate-800">Test {i + 1}: {name}</summary>
                      <div className="grid gap-2 px-3 pb-3 sm:grid-cols-2">
                        <div><div className="mb-1 text-slate-500">Steps</div><pre className="whitespace-pre-wrap rounded bg-surface p-2 font-mono text-slate-800">{steps.join("\n")}</pre></div>
                        <div><div className="mb-1 text-slate-500">Expected</div><pre className="whitespace-pre-wrap rounded bg-surface p-2 font-mono text-slate-800">{t.output}</pre></div>
                      </div>
                    </details>
                  );
                })}
                <p className="text-xs text-slate-500">These {problem.tests.length} tests are visible; {problem.hidden_test_count} hidden tests check the remaining rules when you submit.</p>
              </div>
            ) : bottom === "testcase" ? (
              <div className="space-y-3 p-4">
                <div className="flex flex-wrap items-center gap-1.5" role="tablist" aria-label="Test cases">
                  {myCases.map((_, i) => (
                    <span key={i} className={cn("flex items-center rounded-md text-xs font-medium", i === at ? "bg-slate-200 text-slate-900" : "text-slate-500 hover:bg-slate-100")}>
                      <button type="button" role="tab" aria-selected={i === at} onClick={() => setCaseIndex(i)} className="py-1 pl-3 pr-2" data-testid={`case-tab-${i + 1}`}>
                        Case {i + 1}
                      </button>
                      {myCases.length > 1 && (
                        <button type="button" aria-label={`Remove case ${i + 1}`} className="mr-1 rounded p-0.5 hover:bg-slate-300"
                          onClick={() => { setMyCases(myCases.filter((_, j) => j !== i)); setCaseIndex(Math.max(0, i <= at ? at - 1 : at)); }}>
                          <X size={12} aria-hidden />
                        </button>
                      )}
                    </span>
                  ))}
                  {myCases.length < MAX_CASES && (
                    <button type="button" aria-label="Add a test case" title="Add your own test case" data-testid="add-case"
                      onClick={() => { setMyCases([...myCases, caseInput ?? ""]); setCaseIndex(myCases.length); }}
                      className="rounded-md p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-800"><Plus size={14} aria-hidden /></button>
                  )}
                  {edited && (
                    <button type="button" onClick={() => { setMyCases(samples); setCaseIndex(0); }} data-testid="reset-cases"
                      className="ml-auto flex items-center gap-1 rounded-md px-2 py-1 text-xs text-slate-500 hover:bg-slate-100 hover:text-slate-800">
                      <RotateCcw size={12} aria-hidden /> Reset to samples
                    </button>
                  )}
                </div>
                {caseInput != null ? (
                  <div className="space-y-2 text-xs">
                    <label htmlFor="case-input" className="block text-slate-500">Input</label>
                    <textarea id="case-input" value={caseInput} spellCheck={false} maxLength={MAX_CASE_CHARS} data-testid="case-input"
                      rows={Math.min(Math.max(caseInput.split("\n").length, 2), 8)}
                      onChange={(e) => setMyCases(myCases.map((c, i) => (i === at ? e.target.value : c)))}
                      className="w-full resize-y rounded-lg border border-transparent bg-slate-100 px-3 py-2 font-mono text-sm text-slate-800 focus:border-brand-400 focus:bg-surface focus:outline-none" />
                    <div className="text-slate-500">Expected output</div>
                    {caseExpected != null
                      ? <pre className="whitespace-pre-wrap rounded-lg bg-slate-100 px-3 py-2 font-mono text-sm text-slate-800">{caseExpected}</pre>
                      : <p className="text-slate-500">Your own input: Run shows what your program prints, without checking it.</p>}
                  </div>
                ) : (
                  <div className="flex items-center gap-2 text-sm text-slate-500">
                    No test case. <Button size="sm" variant="outline" onClick={() => { setMyCases([""]); setCaseIndex(0); }}><Plus size={14} aria-hidden /> Add one</Button>
                  </div>
                )}
                <p className="text-xs text-slate-500">Run executes your code on these cases and shows everything it prints; it isn't graded. Submit runs the hidden tests too and is graded.</p>
              </div>
            ) : (
              <div className="space-y-3 p-4">
                {!showing && !result && (
                  <p className="flex items-center gap-2 text-sm text-slate-500"><FlaskConical size={15} aria-hidden /> Run or submit your code to see the result here.</p>
                )}
                {showing === "run" && runOut && <RunPanel out={runOut} testId="assessment-run-output" />}
                {showing === "submit" && result && "tests" in result.run && <RunPanel out={result.run} label="test" testId="assessment-submit-output" />}
                {result && (
                  <div className="flex flex-wrap gap-2 text-sm" role="status">
                    <Badge tone={result.run.passed === result.run.total ? "green" : "amber"}>{result.run.passed}/{result.run.total} tests (incl. hidden)</Badge>
                    <Badge>score {result.score}</Badge>
                    {result.quality && <Badge tone="violet">quality {result.quality.score}</Badge>}
                  </div>
                )}
              </div>
            )}
          </Panel>
        </div>
      </div>
    </div>
  );
}
