import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { CheckCircle2, CircleAlert } from "lucide-react";
import { QuestionText } from "@/components/QuestionText";
import { PageHeader } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, ErrorNote, Progress, Skeleton, Textarea } from "@/components/ui/primitives";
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

  const submit = async () => {
    if (!item || (!coding && choice == null)) return;
    setBusy(true);
    setError(null);
    try {
      const json = coding ? { item_id: item.id, code: source } : { item_id: item.id, choice };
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
      <PageHeader back="/studio" title="Diagnostic assessment" subtitle="Adaptive: a correct answer moves to harder concepts, a wrong one checks prerequisites." />
      <div className="mx-auto max-w-3xl space-y-4 p-4 sm:p-8">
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
            <div><b>{feedback.correct ? "Correct." : "Not quite."}</b> {feedback.explanation}</div>
          </div>
        )}
        {item && (
          <Card>
            <CardHeader title={<span>Question {progress.answered + 1}</span>} subtitle={item.concept} action={
              <div className="flex flex-wrap gap-1"><Badge tone="violet">{item.type}</Badge><Badge>difficulty {item.difficulty}</Badge>{item.generated && <Badge tone="amber">generated</Badge>}</div>
            } />
            <CardBody className="space-y-3">
              <QuestionText text={item.prompt} />
              {coding && (
                <div className="space-y-2">
                  {item.examples.map((ex: any, i: number) => (
                    <div key={i} className="grid gap-2 text-xs sm:grid-cols-2">
                      <div><div className="mb-1 text-slate-500">Input</div><pre className="overflow-x-auto rounded bg-slate-50 p-2 font-mono">{ex.input}</pre></div>
                      <div><div className="mb-1 text-slate-500">Expected output</div><pre className="overflow-x-auto rounded bg-slate-50 p-2 font-mono">{ex.output}</pre></div>
                    </div>
                  ))}
                  <Textarea aria-label="Your code" rows={10} spellCheck={false} className="font-mono text-[13px]"
                    value={source} onChange={(e) => setCode(e.target.value)}
                    onKeyDown={(e) => {
                      // Tab inserts indentation instead of leaving the editor (Esc then Tab still moves focus).
                      if (e.key !== "Tab" || e.shiftKey) return;
                      e.preventDefault();
                      const t = e.currentTarget;
                      const { selectionStart: a, selectionEnd: b } = t;
                      setCode(source.slice(0, a) + "    " + source.slice(b));
                      requestAnimationFrame(() => t.setSelectionRange(a + 4, a + 4));
                    }} />
                  <p className="text-xs text-slate-500">Your code runs against the examples and hidden tests ({item.language}). It reads input and prints the answer.</p>
                </div>
              )}
              <div className="space-y-2" role={coding ? undefined : "radiogroup"} aria-label={coding ? undefined : "Answer options"}>
                {item.options.map((o: string, i: number) => (
                  <button key={i} role="radio" aria-checked={choice === i} onClick={() => setChoice(i)}
                          className={cn("block w-full rounded-md border px-3 py-2.5 text-left text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500",
                            choice === i ? "border-brand-500 bg-brand-50" : "border-slate-200 hover:bg-slate-50")}>
                    <span className="mr-2 font-medium text-slate-400">{String.fromCharCode(65 + i)}.</span>{o}
                  </button>
                ))}
              </div>
              <Button disabled={!coding && choice == null} loading={busy} onClick={submit}>{busy ? "Checking…" : "Submit answer"}</Button>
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
