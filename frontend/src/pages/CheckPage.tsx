import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { CheckCircle2, CircleAlert, GraduationCap, HelpCircle, LifeBuoy, RotateCcw, Sparkles, ThumbsUp, Target } from "lucide-react";
import { Markdown } from "@/features/studio/Markdown";
import { QuestionText } from "@/components/QuestionText";
import { PageHeader } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, ErrorNote, Progress, Skeleton, Textarea } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useApi } from "@/lib/auth";
import { cn } from "@/lib/utils";

type Question = { id: string; concept: string; type: string; prompt: string; options: string[]; title?: string; language?: string; starter?: string; examples?: { input: string; output: string }[] };
type ReviewRow = {
  id: string; concept_name: string; type: string; prompt: string; answered: boolean; score: number; helped: boolean;
  options?: string[]; your_choice?: number | null; correct_choice?: number; explanation?: string; passed?: number; total?: number;
};
type Doubt = { item_id: string; concept_id: string; message: string; reply: string };
export type Reteach = { concept_id: string | null; name: string; doubts: string[]; lesson: string; label?: TopicLabel };
type TopicLabel = "strong" | "needs_practice" | "weak";
type Topic = { concept_id: string; name: string; score: number; label: TopicLabel; reasons: string[] };
type Result = {
  title: string; score: number; passed: boolean; counted: boolean; pass_mark: number; help_used: number; unaided_correct: number;
  strengths: string[]; weaknesses: string[]; analysis: string; by_concept: { concept_id: string; name: string; score: number }[];
  review: ReviewRow[]; doubts: { concept: string; message: string }[]; reteach: Reteach[];
  topics?: Topic[]; needs_practice?: string[];
};
type Check = {
  id: number; status: string; title: string; item_id: number; pass_mark: number;
  questions?: Question[]; answered?: string[]; doubts?: Doubt[]; result?: Result;
};

const pct = (v: number) => `${Math.round(v * 100)}%`;

/** A topic check: answered on your own, the AI tutor is paused; the help button is there but recorded. */
export default function CheckPage() {
  const { id } = useParams();
  const check = useApi<Check>(`/api/checks/${id}`, [id]);
  const data = check.data;
  return (
    <div>
      <PageHeader back="/roadmap" title={data ? `Topic check: ${data.title}` : "Topic check"}
        subtitle={data?.status === "open"
          ? `Pass mark ${pct(data.pass_mark)}. The chatbot is here if you need it, but only an attempt without it completes the topic.`
          : "Your result and what to work on next."} />
      <div className="space-y-4 p-4 sm:p-8">
        <ErrorNote error={check.error} onRetry={check.error && !data ? check.reload : undefined} />
        {check.loading && !data && <Skeleton className="h-72 rounded-xl" />}
        {data?.status === "open" && <Taking check={data} onDone={(c) => check.setData(c)} onChange={(c) => check.setData(c)} />}
        {data?.result && <Results check={data} />}
      </div>
    </div>
  );
}

function Taking({ check, onDone, onChange }: { check: Check; onDone: (c: Check) => void; onChange: (c: Check) => void }) {
  const qs = check.questions ?? [];
  const answered = new Set(check.answered ?? []);
  const firstOpen = qs.findIndex((q) => !answered.has(q.id));
  const [index, setIndex] = useState(firstOpen < 0 ? 0 : firstOpen);
  const [choice, setChoice] = useState<number | null>(null);
  const [code, setCode] = useState<string | null>(null);
  const [busy, setBusy] = useState<"answer" | "help" | "finish" | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [ask, setAsk] = useState("");
  const [confirm, setConfirm] = useState(false);

  const q = qs[index];
  const done = q ? answered.has(q.id) : false;
  const coding = q?.type === "coding";
  const source = code ?? q?.starter ?? "";
  const doubts = check.doubts ?? [];
  const used = doubts.length > 0;
  const helped = q ? doubts.some((d) => d.item_id === q.id) : false;
  const remaining = qs.filter((x) => !answered.has(x.id)).length;

  const go = (i: number) => { setIndex(i); setChoice(null); setCode(null); setAsk(""); setError(null); };

  const run = async (kind: "answer" | "help" | "finish", fn: () => Promise<void>) => {
    setBusy(kind); setError(null);
    try { await fn(); } catch (e) { setError(e); } finally { setBusy(null); }
  };

  const submit = () => run("answer", async () => {
    if (!q) return;
    await api(`/api/checks/${check.id}/answer`, { method: "POST", json: coding ? { item_id: q.id, code: source } : { item_id: q.id, choice } });
    const next = { ...check, answered: [...(check.answered ?? []), q.id] };
    onChange(next);
    const after = qs.findIndex((x, i) => i > index && !next.answered.includes(x.id));
    const any = qs.findIndex((x) => !next.answered.includes(x.id));
    go(after >= 0 ? after : any >= 0 ? any : index);
  });

  const askHelp = () => run("help", async () => {
    if (!q) return;
    const message = ask.trim() || "I am stuck on this question.";
    const out = await api<{ reply: string }>(`/api/checks/${check.id}/help`, { method: "POST", json: { item_id: q.id, message } });
    onChange({ ...check, doubts: [...doubts, { item_id: q.id, concept_id: q.concept, message, reply: out.reply }] });
    setAsk("");
  });

  const finish = () => run("finish", async () => {
    onDone(await api<Check>(`/api/checks/${check.id}/finish`, { method: "POST" }));
  });

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
      <div className="space-y-4">
        <div className="space-y-1">
          <div className="flex justify-between text-xs text-slate-500"><span>{answered.size} of {qs.length} answered</span><span>pass mark {pct(check.pass_mark)}</span></div>
          <Progress value={answered.size / Math.max(1, qs.length)} label="Check progress" />
        </div>
        <ErrorNote error={error} />
        {q && (
          <Card>
            <CardHeader title={`Question ${index + 1} of ${qs.length}`} subtitle={q.concept} action={
              <div className="flex flex-wrap gap-1"><Badge tone="violet">{q.type}</Badge>{helped && <Badge tone="amber">chatbot used</Badge>}</div>
            } />
            <CardBody className="space-y-3">
              {coding && q.title && <div className="font-medium">{q.title}</div>}
              <QuestionText text={q.prompt} />
              {coding && (
                <div className="space-y-2">
                  {(q.examples ?? []).map((ex, i) => (
                    <div key={i} className="grid gap-2 text-xs sm:grid-cols-2">
                      <div><div className="mb-1 text-slate-500">Input</div><pre className="overflow-x-auto rounded bg-slate-50 p-2 font-mono">{ex.input}</pre></div>
                      <div><div className="mb-1 text-slate-500">Expected output</div><pre className="overflow-x-auto rounded bg-slate-50 p-2 font-mono">{ex.output}</pre></div>
                    </div>
                  ))}
                  <Textarea aria-label="Your code" rows={10} spellCheck={false} className="font-mono text-[13px]" disabled={done}
                    value={source} onChange={(e) => setCode(e.target.value)}
                    onPaste={(e) => e.preventDefault()}
                    onKeyDown={(e) => {
                      if (e.key !== "Tab" || e.shiftKey) return;
                      e.preventDefault();
                      const t = e.currentTarget;
                      const { selectionStart: a, selectionEnd: b } = t;
                      setCode(source.slice(0, a) + "    " + source.slice(b));
                      requestAnimationFrame(() => t.setSelectionRange(a + 4, a + 4));
                    }} />
                  <p className="text-xs text-slate-500">Runs against the examples and hidden tests ({q.language}). Pasting is off: write it yourself.</p>
                </div>
              )}
              {!coding && (
                <div className="space-y-2" role="radiogroup" aria-label="Answer options">
                  {q.options.map((o, i) => (
                    <button key={i} role="radio" aria-checked={choice === i} disabled={done} onClick={() => setChoice(i)}
                      className={cn("block w-full rounded-md border px-3 py-2.5 text-left text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 disabled:opacity-60",
                        choice === i ? "border-brand-500 bg-brand-50" : "border-slate-200 hover:bg-slate-50")}>
                      <span className="mr-2 font-medium text-slate-400">{String.fromCharCode(65 + i)}.</span>{o}
                    </button>
                  ))}
                </div>
              )}
              {done ? <p className="text-sm text-slate-500">Answered. You will see the result when you finish.</p>
                : <Button data-testid="check-submit" disabled={!coding && choice == null} loading={busy === "answer"} onClick={submit}>Submit answer</Button>}
            </CardBody>
          </Card>
        )}
      </div>

      <div className="space-y-4">
        <Card>
          <CardHeader title="Questions" subtitle={remaining ? `${remaining} left` : "All answered"} />
          <CardBody className="space-y-4">
            <div className="flex flex-wrap gap-2">
              {qs.map((x, i) => (
                <button key={x.id} onClick={() => go(i)} aria-label={`Question ${i + 1}`} aria-current={i === index}
                  className={cn("grid size-9 place-items-center rounded-md border text-sm font-medium",
                    i === index ? "border-brand-500 ring-2 ring-brand-200" : "border-slate-200",
                    answered.has(x.id) ? "bg-slate-900 text-white" : "bg-white text-slate-700 hover:bg-slate-50")}>
                  {i + 1}
                </button>
              ))}
            </div>
            {confirm ? (
              <div className="space-y-2 rounded-md bg-amber-50 p-3 text-sm text-amber-900">
                {remaining > 0 && <p>{remaining} question{remaining > 1 ? "s" : ""} unanswered: they count as 0.</p>}
                <p>Finish and see your result?</p>
                <div className="flex gap-2">
                  <Button size="sm" data-testid="check-confirm-finish" loading={busy === "finish"} onClick={finish}>Finish</Button>
                  <Button size="sm" variant="ghost" onClick={() => setConfirm(false)}>Keep going</Button>
                </div>
              </div>
            ) : <Button className="w-full" variant={remaining ? "outline" : "default"} data-testid="check-finish" onClick={() => setConfirm(true)}>Finish check</Button>}
          </CardBody>
        </Card>

        <Card>
          <CardHeader title={<span className="flex items-center gap-2"><LifeBuoy size={16} /> Chatbot</span>}
            subtitle={used ? "Used: this attempt is now practice. You will get a re-teach of what you asked, then retake it on your own."
              : "Ask if you are stuck. It explains without giving the answer, but then this attempt will not complete the topic."} />
          <CardBody className="space-y-3">
            {doubts.length > 0 && (
              <ol className="max-h-80 space-y-3 overflow-y-auto" aria-label="Your questions">
                {doubts.map((d, i) => (
                  <li key={i} className="space-y-1 text-sm">
                    <div className="ml-6 rounded-md bg-brand-50 px-3 py-2 text-slate-800">{d.message}</div>
                    <div className="mr-6 whitespace-pre-wrap rounded-md bg-slate-50 px-3 py-2 text-slate-700" role="status">{d.reply}</div>
                  </li>
                ))}
              </ol>
            )}
            {q && (
              <>
                <Textarea rows={2} placeholder={`Ask about question ${index + 1}…`} aria-label="Ask the chatbot" value={ask} onChange={(e) => setAsk(e.target.value)} />
                <Button size="sm" variant="outline" data-testid="check-help" loading={busy === "help"} onClick={askHelp}>
                  <HelpCircle size={14} /> Ask the chatbot
                </Button>
              </>
            )}
          </CardBody>
        </Card>
      </div>
    </div>
  );
}

function Results({ check }: { check: Check }) {
  const r = check.result!;
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const retake = async () => {
    setBusy(true); setError(null);
    try {
      const c = await api<Check>("/api/checks", { method: "POST", json: { item_id: check.item_id } });
      navigate(`/check/${c.id}`);
    } catch (e) { setError(e); } finally { setBusy(false); }
  };

  return (
    <div className="space-y-6">
      <ErrorNote error={error} />
      <div className="grid items-start gap-6 lg:grid-cols-3">
        <Card>
          <CardBody className="space-y-3">
            <div className={cn("flex items-center gap-2 text-sm font-medium", r.passed ? "text-emerald-700" : "text-amber-700")}>
              {r.passed ? <CheckCircle2 size={18} /> : <CircleAlert size={18} />}
              {r.passed ? "Cleared: the topic is marked done" : r.counted ? "Not cleared yet" : "Practice attempt: the chatbot was used"}
            </div>
            <div data-testid="check-score" className="text-4xl font-semibold tabular-nums">{pct(r.score)}</div>
            <Progress value={r.score} label="Check score" />
            <div className="text-xs text-slate-500">Pass mark {pct(r.pass_mark)} · {r.unaided_correct} correct on your own · {r.help_used} question{r.help_used === 1 ? "" : "s"} to the chatbot</div>
            {!r.counted && <p className="rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-900">Only an attempt without the chatbot completes the topic. Study the re-teach below, then retake it on your own.</p>}
            <div className="flex flex-wrap gap-2 pt-1">
              {r.passed ? <Link to="/roadmap"><Button size="sm">Back to my roadmap</Button></Link>
                : <Button size="sm" loading={busy} onClick={retake}><RotateCcw size={14} /> Retake the check</Button>}
              {!r.passed && <Link to="/roadmap"><Button size="sm" variant="outline">Roadmap</Button></Link>}
            </div>
          </CardBody>
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader title={<span className="flex items-center gap-2"><Sparkles size={16} /> AI analysis</span>} subtitle="From your answers and the questions you asked the chatbot." />
          <CardBody><p data-testid="check-analysis" className="text-sm leading-relaxed text-slate-700">{r.analysis}</p></CardBody>
        </Card>
      </div>

      {r.topics ? <TopicSummary topics={r.topics} /> : (
      <div className="grid items-start gap-6 md:grid-cols-2">
        <Card>
          <CardHeader title={<span className="flex items-center gap-2"><ThumbsUp size={16} className="text-emerald-600" /> Strengths</span>} subtitle="Correct, without help." />
          <CardBody>
            {r.strengths.length ? <ul className="list-disc space-y-1 pl-5 text-sm">{r.strengths.map((s) => <li key={s}>{s}</li>)}</ul>
              : <p className="text-sm text-slate-500">None yet: every question needed help or was missed.</p>}
          </CardBody>
        </Card>
        <Card>
          <CardHeader title={<span className="flex items-center gap-2"><Target size={16} className="text-amber-600" /> To work on</span>} subtitle="Missed, or asked the chatbot about." />
          <CardBody>
            {r.weaknesses.length ? <ul className="list-disc space-y-1 pl-5 text-sm">{r.weaknesses.map((s) => <li key={s}>{s}</li>)}</ul>
              : <p className="text-sm text-slate-500">Nothing: well done.</p>}
            {r.by_concept.some((c) => c.score < r.pass_mark) && (
              <div className="mt-3 flex flex-wrap gap-2">
                {r.by_concept.filter((c) => c.score < r.pass_mark).map((c) => (
                  <Link key={c.concept_id} to={`/studio/${c.concept_id}`}><Button size="sm" variant="outline">Revise {c.name}</Button></Link>
                ))}
              </div>
            )}
          </CardBody>
        </Card>
      </div>
      )}

      <ReteachList items={r.reteach} onRetake={r.passed ? undefined : retake} retaking={busy} />

      <Card>
        <CardHeader title="Review" subtitle="Each question with the right answer." />
        <CardBody className="p-0">
          <ol className="divide-y divide-slate-100">
            {r.review.map((row, i) => (
              <li key={row.id} className="space-y-2 px-5 py-4 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-medium">Question {i + 1}</span>
                  <Badge>{row.concept_name}</Badge>
                  {!row.answered ? <Badge tone="slate">not answered</Badge>
                    : row.score >= 1 ? <Badge tone="green">correct</Badge> : <Badge tone="red">{row.type === "coding" ? `${row.passed}/${row.total} tests` : "wrong"}</Badge>}
                  {row.helped && <Badge tone="amber">asked the chatbot</Badge>}
                </div>
                <QuestionText text={row.prompt} />
                {row.options && row.options.length > 0 && (
                  <ul className="space-y-1">
                    {row.options.map((o, k) => (
                      <li key={k} className={cn("rounded px-2 py-1", k === row.correct_choice ? "bg-emerald-50 text-emerald-800" : k === row.your_choice ? "bg-red-50 text-red-800" : "text-slate-600")}>
                        <span className="mr-2 font-medium">{String.fromCharCode(65 + k)}.</span>{o}
                        {k === row.correct_choice && " ✓"}{k === row.your_choice && k !== row.correct_choice && " (your answer)"}
                      </li>
                    ))}
                  </ul>
                )}
                {row.explanation && <p className="text-xs text-slate-500">{row.explanation}</p>}
              </li>
            ))}
          </ol>
        </CardBody>
      </Card>
    </div>
  );
}

const LABEL: Record<TopicLabel, { text: string; tone: "green" | "amber" | "red" }> = {
  strong: { text: "Strong", tone: "green" }, needs_practice: { text: "Needs practice", tone: "amber" }, weak: { text: "Weak", tone: "red" },
};

/** Each topic of the check: strong, needs practice or weak, from the answers AND the doubts asked. */
function TopicSummary({ topics }: { topics: Topic[] }) {
  return (
    <Card>
      <CardHeader title={<span className="flex items-center gap-2"><Target size={16} /> Summary: strong and weak areas</span>}
        subtitle="From your answers and the questions you asked the chatbot. Weakest first." />
      <CardBody className="p-0">
        <ul className="divide-y divide-slate-100" data-testid="topic-summary">
          {topics.map((t) => (
            <li key={t.concept_id} className="flex flex-wrap items-center gap-3 px-5 py-3 text-sm">
              <Badge tone={LABEL[t.label].tone}>{LABEL[t.label].text}</Badge>
              <span className="font-medium">{t.name}</span>
              <span className="tabular-nums text-slate-500">{pct(t.score)}</span>
              <span className="w-full text-xs text-slate-600 sm:w-auto sm:flex-1">{t.reasons.join(" · ")}</span>
            </li>
          ))}
        </ul>
      </CardBody>
    </Card>
  );
}

/** Weak topics taught again one at a time, starting from the doubts asked. Shared with the independent assessment. */
export function ReteachList({ items, onRetake, retaking, doneText, retakeLabel }: {
  items: Reteach[]; onRetake?: () => void; retaking?: boolean; doneText?: string; retakeLabel?: string;
}) {
  const [i, setI] = useState(0);
  if (!items?.length) return null;
  const done = i >= items.length;
  const t = items[Math.min(i, items.length - 1)]!;
  return (
    <Card>
      <CardHeader title={<span className="flex items-center gap-2"><GraduationCap size={16} /> Re-teach</span>}
        subtitle={done ? "All re-taught." : `Topic ${i + 1} of ${items.length}: work through it and do the practice, then go on.`} />
      <CardBody className="space-y-4">
        {done ? (
          <div className="space-y-3" data-testid="reteach-done">
            <p className="text-sm">{doneText ?? "You have gone through every topic that needed work. Retake the check on your own (new questions, no chatbot) to complete it."}</p>
            <div className="flex flex-wrap gap-2">
              {onRetake && <Button size="sm" loading={retaking} onClick={onRetake} data-testid="reteach-retake"><RotateCcw size={14} /> {retakeLabel ?? "Retake on my own"}</Button>}
              <Button size="sm" variant="outline" onClick={() => setI(0)}>Go through it again</Button>
            </div>
          </div>
        ) : (
          <section key={`${i}-${t.concept_id}`} data-testid="reteach" className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="flex items-center gap-2 font-medium">{t.name}{t.label && <Badge tone={LABEL[t.label].tone}>{LABEL[t.label].text}</Badge>}</h3>
              {t.concept_id && <Link to={`/studio/${t.concept_id}`}><Button size="sm" variant="outline">Practise in the Studio</Button></Link>}
            </div>
            <Markdown text={t.lesson} />
            <div className="flex flex-wrap gap-2 pt-2">
              {i > 0 && <Button size="sm" variant="outline" onClick={() => setI(i - 1)}>Previous topic</Button>}
              <Button size="sm" onClick={() => setI(i + 1)} data-testid="reteach-next">
                {i + 1 < items.length ? "I've practised this: next topic" : "I've practised this: finish"}
              </Button>
            </div>
          </section>
        )}
      </CardBody>
    </Card>
  );
}
