import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { CheckCircle2, CircleAlert, GraduationCap, HelpCircle, LifeBuoy, Play, RotateCcw, Sparkles, ThumbsUp, Target } from "lucide-react";
import Editor from "@monaco-editor/react";
import { Markdown } from "@/features/studio/Markdown";
import { Proctor } from "@/components/Proctor";
import { enterFullscreen, exitFullscreen } from "@/lib/fullscreen";
import { QuestionText } from "@/components/QuestionText";
import { PageHeader } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { RunPanel, type RunOut } from "@/components/RunPanel";
import { Badge, Card, CardBody, CardHeader, ErrorNote, Progress, Skeleton, Textarea } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useApi } from "@/lib/auth";
import { cn } from "@/lib/utils";
import { languageName, phoneEditorOptions } from "@/lib/languages";
import { ProblemSpec, type Spec } from "@/components/ProblemSpec";
import { AssessmentInstructions } from "@/features/assessment/AssessmentInstructions";
import { checkpointRules } from "@/features/assessment/checkpointRules";
import { AssessmentWorkspace } from "@/features/assessment/AssessmentWorkspace";
import type { AssessmentSession, IntegritySummary } from "@/types/assessment";

type Question = {
  id: string; concept: string; type: string; prompt: string; options: string[]; title?: string; language?: string; starter?: string; examples?: { input: string; output: string }[]; spec?: Spec;
  /** a coding question as the coding workspace shows it (id is the question's id) */
  problem?: AssessmentSession["problems"][number];
};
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
  /** a section checkpoint with a coding question: cleared only when the code passes every test */
  coding_required?: boolean; coding_cleared?: boolean;
  /** "left_limit": ended by the proctor after the learner left too often */
  ended?: "left_limit";
};
type Check = {
  id: number; status: string; title: string; item_id: number; pass_mark: number;
  questions?: Question[]; answered?: string[]; doubts?: Doubt[]; result?: Result;
  given?: Record<string, { choice?: number; code?: string; passed?: number; total?: number }>;
  integrity?: IntegritySummary;
  technology_id: string;
  /** a section checkpoint: instructions first, leaving `leave_limit` times ends it, the coding question is mandatory */
  checkpoint?: boolean; coding_required?: boolean; leave_limit?: number | null;
};


const pct = (v: number) => `${Math.round(v * 100)}%`;

/** A topic check: answered on your own, the AI tutor is paused; the help button is there but recorded. */
export default function CheckPage() {
  const { id } = useParams();
  const check = useApi<Check>(`/api/checks/${id}`, [id]);
  const data = check.data;
  const navigate = useNavigate();
  // a checkpoint starts from its instructions page, whose button enters full screen
  const [begun, setBegun] = useState(false);
  const instructions = data?.status === "open" && data.checkpoint && !begun;
  const limit = data?.leave_limit ?? 2;
  return (
    <div>
      <PageHeader back="/roadmap" title={data ? (data.checkpoint ? data.title : `Topic check: ${data.title}`) : "Topic check"}
        subtitle={data?.status === "open"
          ? `Pass mark ${pct(data.pass_mark)}. The chatbot is here if you need it, but only an attempt without it completes the topic.`
          : "Your result and what to work on next."} />
      <div className="space-y-4 p-4 sm:p-8">
        <ErrorNote error={check.error} onRetry={check.error && !data ? check.reload : undefined} />
        {check.loading && !data && <Skeleton className="h-72 rounded-xl" />}
        {instructions && (
          <AssessmentInstructions technology={languageName(data.technology_id)} what="checkpoint"
            micWhy={{ label: "Microphone allowed", hint: "Allow the microphone before you start: the voice viva after your assessment is answered by voice." }}
            title={`Before you start · ${data.title}`} leaveLimit={limit} rules={checkpointRules(limit, !!data.coding_required)}
            busy={false} error={null} onBegin={() => { void enterFullscreen(); setBegun(true); }} onCancel={() => navigate("/roadmap")} />
        )}
        {data?.status === "open" && !instructions && <Taking check={data} onDone={(c) => check.setData(c)} onChange={(c) => check.setData(c)} />}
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
  // your answers so far, per question: kept while you move between questions and changeable until you finish
  const [drafts, setDrafts] = useState<Record<string, { choice?: number; code?: string }>>(check.given ?? {});
  const [runOut, setRunOut] = useState<RunOut | null>(null);
  const [busy, setBusy] = useState<"answer" | "help" | "finish" | "run" | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [ask, setAsk] = useState("");
  const [confirm, setConfirm] = useState(false);

  const q = qs[index];
  const done = q ? answered.has(q.id) : false;
  const coding = q?.type === "coding";
  const draft = q ? drafts[q.id] ?? {} : {};
  const choice = draft.choice ?? null;
  const source = draft.code ?? q?.starter ?? "";
  const saved = q ? check.given?.[q.id] : undefined;
  const changed = done && (coding ? saved?.code !== source : saved?.choice !== choice);
  const setChoice = (i: number) => q && setDrafts((d) => ({ ...d, [q.id]: { ...d[q.id], choice: i } }));
  const setCode = (v: string) => q && setDrafts((d) => ({ ...d, [q.id]: { ...d[q.id], code: v } }));
  const doubts = check.doubts ?? [];
  const used = doubts.length > 0;
  const helped = q ? doubts.some((d) => d.item_id === q.id) : false;
  const remaining = qs.filter((x) => !answered.has(x.id)).length;
  // a checkpoint's coding question is answered in the coding workspace, like the independent assessment
  const codingQs = check.checkpoint ? qs.filter((x) => x.type === "coding" && x.problem) : [];
  const inWorkspace = !!q && codingQs.some((x) => x.id === q.id);
  const firstMcq = qs.findIndex((x) => !codingQs.includes(x));
  const [submittedNow, setSubmittedNow] = useState<Record<string, boolean>>({});

  const go = (i: number) => { setIndex(i); setRunOut(null); setAsk(""); setError(null); };

  const run = async (kind: "answer" | "help" | "finish" | "run", fn: () => Promise<void>) => {
    setBusy(kind); setError(null);
    try { await fn(); } catch (e) { setError(e); } finally { setBusy(null); }
  };

  const submit = () => run("answer", async () => {
    if (!q) return;
    await api(`/api/checks/${check.id}/answer`, { method: "POST", json: coding ? { item_id: q.id, code: source } : { item_id: q.id, choice } });
    const next = {
      ...check, answered: [...new Set([...(check.answered ?? []), q.id])],
      given: { ...check.given, [q.id]: coding ? { code: source } : { choice: choice ?? undefined } }
    };
    onChange(next);
    const after = qs.findIndex((x, i) => i > index && !next.answered.includes(x.id));
    const any = qs.findIndex((x) => !next.answered.includes(x.id));
    go(after >= 0 ? after : any >= 0 ? any : index);
  });

  // run the code on the visible examples only: shows the output, saves nothing, stays on this question
  const tryCode = () => run("run", async () => {
    if (!q) return;
    setRunOut(await api<RunOut>(`/api/checks/${check.id}/run`, { method: "POST", json: { item_id: q.id, code: source } }));
  });

  const askHelp = () => run("help", async () => {
    if (!q) return;
    const message = ask.trim() || "I am stuck on this question.";
    const out = await api<{ reply: string }>(`/api/checks/${check.id}/help`, { method: "POST", json: { item_id: q.id, message } });
    onChange({ ...check, doubts: [...doubts, { item_id: q.id, concept_id: q.concept, message, reply: out.reply }] });
    setAsk("");
  });

  const finish = () => run("finish", async () => {
    const out = await api<Check>(`/api/checks/${check.id}/finish`, { method: "POST" });
    exitFullscreen();
    onDone(out);
  });

  // the proctor ended the checkpoint (left too many times): show its result
  const ended = () => run("finish", async () => {
    exitFullscreen();
    onDone(await api<Check>(`/api/checks/${check.id}`));
  });

  const finishControl = confirm ? (
    <div className="flex flex-wrap items-center gap-2 rounded-md bg-amber-50 px-3 py-1.5 text-sm text-amber-900">
      <span>{remaining > 0 ? `${remaining} unanswered (count as 0). ` : ""}Finish and see your result?</span>
      <Button size="sm" data-testid="check-confirm-finish" loading={busy === "finish"} onClick={finish}>Finish</Button>
      <Button size="sm" variant="ghost" onClick={() => setConfirm(false)}>Keep going</Button>
    </div>
  ) : <Button size="sm" variant={remaining ? "outline" : "default"} data-testid="check-finish" onClick={() => setConfirm(true)}>Finish check</Button>;

  const workspaceSession = {
    id: check.id, technology_id: check.technology_id, status: check.status, mode: "assessment", ai_assistance: "",
    doubts: doubts, result: null, viva_id: null, integrity: check.integrity ?? { total: 0, counts: {}, left_assessment: 0, flagged: false },
    // your saved code comes back after a reload
    problems: codingQs.map((x) => ({ ...x.problem!, starter: check.given?.[x.id]?.code ?? x.problem!.starter })),
    submissions: Object.fromEntries(codingQs.flatMap((x) => {
      const g = check.given?.[x.id];
      return g?.total ? [[x.id, { id: 0, passed: g.passed ?? 0, total: g.total, score: (g.passed ?? 0) / g.total }]] : [];
    })),
  } satisfies AssessmentSession;


  return (
    <Proctor phase="checkpoint" reportUrl={`/api/checks/${check.id}/integrity`} integrity={check.integrity}
      leaveLimit={check.checkpoint ? check.leave_limit ?? 2 : undefined} onEnded={check.checkpoint ? ended : undefined}>
      {codingQs.length > 0 && (
        <div className={inWorkspace ? undefined : "hidden"} data-testid="check-workspace">
          <AssessmentWorkspace session={workspaceSession} heading={check.title}
            urls={{ run: `/api/checks/${check.id}/run`, submit: `/api/checks/${check.id}/submit`, help: `/api/checks/${check.id}/help` }}
            chatNote="Stuck? Ask. It explains the idea without writing your code, but then this attempt will not clear the checkpoint."
            submittedNow={submittedNow}
            onSubmitted={(qid) => {
              setSubmittedNow((m) => ({ ...m, [qid]: true }));
              onChange({ ...check, answered: [...new Set([...(check.answered ?? []), qid])] });
            }}
            onAsked={(d) => onChange({ ...check, doubts: [...doubts, { ...d, concept_id: codingQs.find((x) => x.id === d.item_id)?.concept ?? "" }] })}
            endControl={<>
              {firstMcq >= 0 && <Button size="sm" variant="outline" onClick={() => go(firstMcq)} data-testid="check-back-to-questions">Questions</Button>}
              {finishControl}
            </>} />
        </div>
      )}
      {!inWorkspace && <div className="flex min-h-[calc(100vh-2.25rem)] flex-col lg:h-[calc(100vh-2.25rem)]" data-testid="check-taking">
        {/* top bar: title, progress, question numbers, finish */}
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-b border-slate-200 bg-surface px-4 py-2.5">
          <div className="min-w-0">
            <div className="truncate font-heading text-base font-bold">{check.title}</div>
            <div className="text-xs text-slate-500">{answered.size} of {qs.length} answered · pass mark {pct(check.pass_mark)}{check.coding_required ? " · the coding question must pass every test" : ""}</div>
          </div>
          <div className="flex flex-1 flex-wrap justify-center gap-1.5" aria-label="Questions">
            {qs.map((x, i) => (
              <button key={x.id} onClick={() => go(i)} aria-label={`Question ${i + 1}${codingQs.includes(x) ? ", coding" : ""}`} aria-current={i === index}
                title={codingQs.includes(x) ? "Coding question: opens the coding workspace" : undefined}
                className={cn("grid size-8 place-items-center rounded-md border text-sm font-medium",
                  i === index ? "border-brand-500 ring-2 ring-brand-200" : "border-slate-200",
                  answered.has(x.id) ? "bg-slate-900 text-surface" : "bg-surface text-slate-700 hover:bg-slate-50")}>
                {i + 1}
              </button>
            ))}
          </div>
          {finishControl}
        </div>
        <div className="px-4 pt-2"><Progress value={answered.size / Math.max(1, qs.length)} label="Check progress" /></div>
        {error ? <div className="px-4 pt-2"><ErrorNote error={error} /></div> : null}

        {/* three panels: chatbot (left), answer or code editor (centre), task (right) */}
        <div className="grid min-h-0 flex-1 gap-3 p-3 lg:grid-cols-[20rem_minmax(0,1fr)_minmax(0,26rem)]">
          <section className="order-3 flex min-h-0 flex-col rounded-xl border border-slate-200 bg-surface lg:order-1" aria-label="Chatbot">
            <div className="border-b border-slate-100 px-4 py-3">
              <div className="flex items-center gap-2 font-semibold"><LifeBuoy size={16} /> Chatbot</div>
              <p className="mt-1 text-xs text-slate-500">{used ? "Used: this attempt is now practice. You will get a re-teach of what you asked, then retake it on your own."
                : "Ask if you are stuck. It explains without giving the answer, but then this attempt will not complete the topic."}</p>
            </div>
            <ol className="min-h-0 flex-1 space-y-3 overflow-y-auto p-3" aria-label="Your questions">
              {doubts.length === 0 && <li className="text-xs text-slate-500">No questions asked yet.</li>}
              {doubts.map((d, i) => (
                <li key={i} className="space-y-1 text-sm">
                  <div className="ml-6 rounded-md bg-brand-50 px-3 py-2 text-slate-800">{d.message}</div>
                  <div className="mr-6 whitespace-pre-wrap rounded-md bg-slate-50 px-3 py-2 text-slate-700" role="status">{d.reply}</div>
                </li>
              ))}
            </ol>
            {q && (
              <div className="space-y-2 border-t border-slate-100 p-3">
                <Textarea rows={2} placeholder={`Ask about question ${index + 1}…`} aria-label="Ask the chatbot" value={ask} onChange={(e) => setAsk(e.target.value)} />
                <Button size="sm" variant="outline" className="w-full" data-testid="check-help" loading={busy === "help"} onClick={askHelp}>
                  <HelpCircle size={14} /> Ask the chatbot
                </Button>
              </div>
            )}
          </section>

          <section className="order-2 flex min-h-[24rem] flex-col rounded-xl border border-slate-200 bg-surface lg:order-2 lg:min-h-0" aria-label={coding ? "Code editor" : "Your answer"}>
            <div className="flex items-center justify-between border-b border-slate-100 px-4 py-2.5">
              <div className="text-sm font-semibold">{coding ? `Your code · ${q?.language ?? ""}` : "Your answer"}</div>
              {helped && <Badge tone="amber">chatbot used</Badge>}
            </div>
            {q && coding && (
              <div className="min-h-[20rem] flex-1" data-testid="check-editor">
                <Editor height="100%" language={q.language ?? "python"} value={source}
                  onChange={(v) => setCode(v ?? "")} theme="vs-dark"
                  options={{ readOnly: false, minimap: { enabled: false }, fontSize: 14, scrollBeyondLastLine: false, automaticLayout: true, tabSize: 4, ariaLabel: "Your code", ...phoneEditorOptions() }} />
              </div>
            )}
            {q && !coding && (
              <div className="flex-1 space-y-2 overflow-y-auto p-4" role="radiogroup" aria-label="Answer options">
                {q.options.map((o, i) => (
                  <button key={i} role="radio" aria-checked={choice === i} onClick={() => setChoice(i)}
                    className={cn("block w-full rounded-md border px-3 py-2.5 text-left text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 disabled:opacity-60",
                      choice === i ? "border-brand-500 bg-brand-50" : "border-slate-200 hover:bg-slate-50")}>
                    <span className="mr-2 font-medium text-slate-500">{String.fromCharCode(65 + i)}.</span>
                    {o.includes("\n") ? <pre className="inline-block whitespace-pre-wrap align-top font-mono text-[13px]">{o}</pre> : o}
                  </button>
                ))}
              </div>
            )}
            {coding && runOut && <RunPanel testId="check-run-output" out={runOut} />}
            <div className="flex flex-wrap items-center gap-3 border-t border-slate-100 px-4 py-3">
              {coding && (
                <Button variant="outline" data-testid="check-run" disabled={!q} loading={busy === "run"} onClick={tryCode}>
                  <Play size={14} /> Run code
                </Button>
              )}
              <Button data-testid="check-submit" disabled={!q || (!coding && choice == null) || (done && !changed)} loading={busy === "answer"} onClick={submit}>
                {done ? (changed ? "Update answer and next" : "Answer saved") : "Submit and next"}
              </Button>
              <span className="text-xs text-slate-500">
                {coding ? "Run code checks the examples only. Submit is marked on hidden tests too. Copy and paste are off."
                  : done ? "You can change your answer until you finish." : "No marks are shown until you finish."}
              </span>
            </div>
          </section>

          <section className="order-1 flex min-h-0 flex-col rounded-xl border border-slate-200 bg-surface lg:order-3" aria-label="Task">
            <div className="flex items-center justify-between gap-2 border-b border-slate-100 px-4 py-2.5">
              <div className="text-sm font-semibold">{q ? `Question ${index + 1} of ${qs.length}` : "Task"}</div>
              {q && <Badge tone="violet">{coding ? "Coding task" : "Multiple choice"}</Badge>}
            </div>
            {q && (
              <div className="min-h-0 flex-1 space-y-4 overflow-y-auto p-4">
                <div className="text-xs text-slate-500">{q.concept}</div>
                {coding && q.spec ? <ProblemSpec spec={q.spec} /> : <QuestionText text={q.prompt} />}
              </div>
            )}
          </section>
        </div>
      </div>}
    </Proctor>
  );
}

function Results({ check }: { check: Check }) {
  const r = check.result!;
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const retake = async () => {
    void enterFullscreen(); // the retake is proctored too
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
              {r.ended === "left_limit" ? "Ended: you left the checkpoint too many times"
                : r.passed ? "Cleared: the topic is marked done" : r.counted ? "Not cleared yet" : "Practice attempt: the chatbot was used"}
            </div>
            <div data-testid="check-score" className="text-4xl font-semibold tabular-nums">{pct(r.score)}</div>
            <Progress value={r.score} label="Check score" />
            <div className="text-xs text-slate-500">Pass mark {pct(r.pass_mark)} · {r.unaided_correct} correct on your own · {r.help_used} question{r.help_used === 1 ? "" : "s"} to the chatbot</div>
            {check.integrity && check.integrity.total > 0 && (
              <div className="text-xs text-amber-700" data-testid="check-integrity">
                {check.integrity.total} proctoring event{check.integrity.total === 1 ? "" : "s"} recorded (leaving the tab or full screen, blocked copy or paste). They are kept with the result for your mentor.
              </div>
            )}
            {r.ended === "left_limit" ? <p className="rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-900" data-testid="check-ended">Leaving the checkpoint a second time ended it, so it does not count. Retake it and stay in full screen.</p>
              : !r.counted && <p className="rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-900">Only an attempt without the chatbot completes the topic. Study the re-teach below, then retake it on your own.</p>}
            {r.coding_required && !r.coding_cleared && r.ended !== "left_limit" && (
              <p className="rounded-md bg-amber-50 px-3 py-2 text-xs text-amber-900" data-testid="coding-required">
                The coding question is required: the checkpoint is cleared only when your code passes every test, the hidden ones too.
              </p>
            )}
            <div className="flex flex-wrap gap-2 pt-1">
              {r.passed ? <Link to="/roadmap"><Button size="sm">Back to my roadmap</Button></Link>
                : <Button size="sm" loading={busy} onClick={retake}><RotateCcw size={14} /> Retake the check</Button>}
              {!r.passed && <Link to="/roadmap"><Button size="sm" variant="outline">Roadmap</Button></Link>}
            </div>
          </CardBody>
        </Card>
        <Card className="lg:col-span-2">
          <CardHeader title={<span className="flex items-center gap-2"><Sparkles size={16} /> AI analysis</span>} subtitle="From your answers and the questions you asked the chatbot." />
          <CardBody><div data-testid="check-analysis" className="text-sm leading-relaxed text-slate-700"><Markdown text={r.analysis ?? ""} /></div></CardBody>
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
