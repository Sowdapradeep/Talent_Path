import { useState } from "react";
import Editor from "@monaco-editor/react";
import { Link, useParams } from "react-router-dom";
import { CheckCircle2, CircleAlert } from "lucide-react";
import { QuestionText } from "@/components/QuestionText";
import { PageHeader } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, ErrorNote, Progress, Skeleton } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useApi } from "@/lib/auth";
import { cn } from "@/lib/utils";

const RESULT_GROUPS = [
  { key: "mastered", label: "Mastered", tone: "green" },
  { key: "partial", label: "Partly understood", tone: "amber" },
  { key: "not_understood", label: "Not yet understood", tone: "red" },
  { key: "not_assessed", label: "Not assessed", tone: "slate" },
] as const;

export default function DiagnosticPage() {
  const { id } = useParams();
  const state = useApi<any>(`/api/diagnostic/${id}`);
  const [feedback, setFeedback] = useState<any>(null);
  const [choice, setChoice] = useState<number | null>(null);
  const [code, setCode] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const item = state.data?.item;
  const coding = item?.type === "coding";
  const source = code ?? item?.starter ?? "";

  const submit = async (skip = false) => {
    if (!item || (!skip && !coding && choice == null)) return;
    setBusy(true);
    setError(null);
    try {
      const json = skip ? { item_id: item.id, skip: true } : coding ? { item_id: item.id, code: source } : { item_id: item.id, choice };
      const out = await api<any>(`/api/diagnostic/${id}/answer`, { method: "POST", json });
      setFeedback(out.feedback);
      setChoice(null);
      setCode(null);
      state.setData({ ...state.data, item: out.done ? null : out.next, progress: out.progress ?? state.data.progress, status: out.done ? "completed" : "open", result: out.result });
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };

  const result = state.data?.result;
  const progress = state.data?.progress;
  return (
    <div>
      <PageHeader back="/studio" title="Diagnostic assessment" subtitle="A short check of what you already know. Questions get harder when you answer correctly and easier when you don't, so your roadmap starts at the right level." />
      <div className="mx-auto w-full max-w-7xl space-y-4 p-4 sm:p-6 lg:p-8">
        <ErrorNote error={error ?? state.error} onRetry={state.error && !state.data ? state.reload : undefined} />
        {state.loading && !state.data && <><Skeleton className="h-2" /><Skeleton className="h-72 rounded-xl" /></>}
        {progress && (
          <div className="space-y-1">
            <div className="flex justify-between text-xs text-slate-500">
              <span>{progress.answered} answered</span><span>up to {progress.max_items} questions</span>
            </div>
            <Progress value={progress.answered / Math.max(1, progress.max_items)} label="Diagnostic progress" />
          </div>
        )}
        {feedback && (
          <div role="status" className={cn("flex items-start gap-2 rounded-md px-4 py-2.5 text-sm", feedback.correct ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-800")}>
            {feedback.correct ? <CheckCircle2 size={16} className="mt-0.5 shrink-0" /> : <CircleAlert size={16} className="mt-0.5 shrink-0" />}
            <div><b>{feedback.correct ? "Correct." : feedback.skipped ? "Noted." : "Not quite."}</b> {feedback.explanation}</div>
          </div>
        )}
        {item && (
          <Card>
            <CardHeader title={<span>Question {progress.answered + 1}</span>}
              subtitle={`${item.tech_name ?? ""} · ${item.concept_name ?? item.concept}`}
              action={
                <div className="flex flex-wrap gap-1">
                  <Badge tone="violet">{coding ? "Coding task" : "Multiple choice"}</Badge>
                  <Badge title={`You rated yourself: ${item.claimed ?? "not rated"}`}>Level: {item.level ?? `difficulty ${item.difficulty}`}</Badge>
                  {item.generated && <Badge tone="amber">generated</Badge>}
                </div>} />
            <CardBody className="space-y-4">
              {coding ? (
                <div className="grid gap-6 lg:grid-cols-2">
                  <div className="min-w-0 space-y-4">
                  <section aria-label="Task" className="space-y-1">
                    <h3 className="text-base font-semibold text-slate-900">{item.title}</h3>
                    <QuestionText text={item.prompt} />
                  </section>
                  <div className="grid gap-3 sm:grid-cols-2">
                    {item.input_format && (
                      <section aria-label="Input format" className="rounded-md border border-slate-200 p-3">
                        <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Input</h4>
                        <p className="text-sm text-slate-700">{item.input_format}</p>
                      </section>
                    )}
                    {item.output_format && (
                      <section aria-label="Output format" className="rounded-md border border-slate-200 p-3">
                        <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Output</h4>
                        <p className="text-sm text-slate-700">{item.output_format}</p>
                      </section>
                    )}
                  </div>
                  {item.constraints?.length > 0 && (
                    <section aria-label="Rules">
                      <h4 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Rules</h4>
                      <ul className="list-disc space-y-0.5 pl-5 text-sm text-slate-700">
                        {item.constraints.map((c: string) => <li key={c}>{c}</li>)}
                      </ul>
                    </section>
                  )}
                  <section aria-label="Examples" className="space-y-2">
                    <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">Example{item.examples.length > 1 ? "s" : ""}</h4>
                    {item.examples.map((ex: any, i: number) => (
                      <div key={i} className="grid gap-2 text-xs sm:grid-cols-2" data-testid="diagnostic-example">
                        <div><div className="mb-1 text-slate-500">Input</div><pre className="overflow-x-auto whitespace-pre rounded bg-slate-900 p-3 font-mono text-[13px] text-slate-100">{ex.input}</pre></div>
                        <div><div className="mb-1 text-slate-500">Expected output</div><pre className="overflow-x-auto whitespace-pre rounded bg-slate-900 p-3 font-mono text-[13px] text-slate-100">{ex.output}</pre></div>
                      </div>
                    ))}
                    {item.hidden_tests > 0 && (
                      <p className="text-xs text-slate-500">{item.hidden_tests} hidden test{item.hidden_tests === 1 ? "" : "s"} also check other inputs, so your code must work for any valid input, not just the example.</p>
                    )}
                  </section>
                  </div>
                  <section aria-label="Code editor" className="min-w-0 space-y-1 lg:sticky lg:top-4 lg:self-start">
                    <div className="flex items-center justify-between text-xs text-slate-500">
                      <span className="font-semibold uppercase tracking-wide">Your code · {item.language === "javascript" ? "JavaScript" : "Python"}</span>
                      <button type="button" className="text-brand-700 hover:underline" onClick={() => setCode(item.starter)}>Reset to starter code</button>
                    </div>
                    <div className="h-80 overflow-hidden rounded-md border-2 border-slate-300 focus-within:border-brand-500 lg:h-[30rem]" data-testid="diagnostic-editor">
                      <Editor height="100%" language={item.language} value={source} onChange={(v) => setCode(v ?? "")} theme="vs-dark"
                        loading={<Skeleton className="h-full w-full rounded-none" />}
                        options={{ ariaLabel: "Your code", minimap: { enabled: false }, fontSize: 14, lineNumbers: "on", tabSize: 4,
                                   scrollBeyondLastLine: false, automaticLayout: true, padding: { top: 10 } }} />
                    </div>
                    <p className="text-xs text-slate-500">
                      Your program reads the input and prints the answer, exactly like the example.{" "}
                      {item.language === "javascript"
                        ? <>The starter code already reads the input; print with <code className="rounded bg-slate-100 px-1 font-mono">console.log</code>.</>
                        : <>Read with <code className="rounded bg-slate-100 px-1 font-mono">input()</code> and print with <code className="rounded bg-slate-100 px-1 font-mono">print</code>.</>}
                    </p>
                  </section>
                </div>
              ) : (
                <>
                  <QuestionText text={item.prompt} />
                  <div className="grid gap-2 md:grid-cols-2" role="radiogroup" aria-label="Answer options">
                    {item.options.map((o: string, i: number) => (
                      <button key={i} role="radio" aria-checked={choice === i} onClick={() => setChoice(i)}
                              className={cn("block h-full w-full rounded-md border px-3 py-2.5 text-left text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500",
                                choice === i ? "border-brand-500 bg-brand-50" : "border-slate-200 hover:bg-slate-50")}>
                        <span className="mr-2 font-medium text-slate-400">{String.fromCharCode(65 + i)}.</span>{o}
                      </button>
                    ))}
                  </div>
                </>
              )}
              <div className="flex flex-wrap items-center gap-3">
                <Button disabled={!coding && choice == null} loading={busy} onClick={() => submit()}>{busy ? "Checking…" : coding ? "Run and submit" : "Submit answer"}</Button>
                <Button variant="outline" disabled={busy} onClick={() => submit(true)}>I haven't learned this yet</Button>
              </div>
              <p className="text-xs text-slate-500">Not sure? Choose "I haven't learned this yet" instead of guessing. The topic goes on your roadmap.</p>
            </CardBody>
          </Card>
        )}
        {result && (
          <Card>
            <CardHeader title="Diagnostic complete" subtitle={`${result.correct} of ${result.answered} correct. Agents are building your gap analysis and roadmap.`} />
            <CardBody className="space-y-4 text-sm">
              {RESULT_GROUPS.map((g) => (
                <div key={g.key}>
                  <div className="mb-1 font-medium">{g.label} ({result.concepts[g.key].length})</div>
                  <div className="flex flex-wrap gap-1">
                    {result.concepts[g.key].length === 0 && <span className="text-xs text-slate-400">None</span>}
                    {result.concepts[g.key].map((c: string) => <Badge key={c} tone={g.tone}>{c}</Badge>)}
                  </div>
                </div>
              ))}
              <Link to={state.data?.goal_id ? `/roadmap?goal=${state.data.goal_id}` : "/roadmap"}><Button className="mt-2">See my personalised roadmap</Button></Link>
            </CardBody>
          </Card>
        )}
      </div>
    </div>
  );
}
