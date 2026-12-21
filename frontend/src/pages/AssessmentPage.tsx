import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import Editor from "@monaco-editor/react";
import { CircleAlert, HelpCircle, LifeBuoy, Lock, Play, RotateCcw, Send, ShieldCheck, Sparkles, Target, ThumbsUp } from "lucide-react";
import { ReteachList } from "@/pages/CheckPage";
import { ProblemSpec } from "@/components/ProblemSpec";
import { PageHeader, pageBody } from "@/components/Layout";
import { Proctor, enterFullscreen } from "@/components/Proctor";
import { useToast } from "@/components/toast";
import { RunPanel, type RunOut } from "@/components/RunPanel";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, ErrorNote, Skeleton, Textarea } from "@/components/ui/primitives";
import { api, levelName } from "@/lib/api";
import { useApi } from "@/lib/auth";
import { IoHint, languageName, phoneEditorOptions } from "@/lib/languages";
import { formatDateTime } from "@/lib/dates";
import type { Catalog, CatalogTechnology } from "@/types/catalog";
import type { AssessmentSession, Doubt, EarlierSubmission, FinishedAssessment, PracticeOutcome, SubmitOut, Verification } from "@/types/assessment";

type AssessmentProblemItem = AssessmentSession["problems"][number];

export default function AssessmentPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const open = useApi<AssessmentSession | null>("/api/assessments/open");
  const catalog = useApi<Catalog>("/api/catalog");
  const history = useApi<Verification[]>("/api/verifications");
  const [error, setError] = useState<unknown>(null);
  const [session, setSession] = useState<AssessmentSession | null>(null);
  const [submitted, setSubmitted] = useState<Record<string, boolean>>({});
  const [codes, setCodes] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<string | null>(null);
  // an assessment already in progress on the server is resumed (adjusted during render, not in an effect)
  const [resumed, setResumed] = useState<AssessmentSession | null>(null);
  if (open.data && open.data !== resumed) {
    setResumed(open.data);
    setSession(open.data);
  }

  const start = async (tech: string) => {
    void enterFullscreen(); // must run inside the click, before any await
    setBusy(tech);
    setError(null);
    try {
      setSession(await api("/api/assessments", { method: "POST", json: { technology_id: tech } }));
    } catch (e) {
      setError(e);
    } finally {
      setBusy(null);
    }
  };
  const [confirming, setConfirming] = useState(false);
  const finish = async () => {
    if (!session) return;
    setConfirming(false);
    setBusy("finish");
    setError(null);
    try {
      const out = await api<FinishedAssessment>(`/api/assessments/${session.id}/finish`, { method: "POST" });
      if (out.viva_id) navigate(`/viva/${out.viva_id}`);
      else setSession(out); // the chatbot was used: show the practice result and re-teach
      void history.reload();
    } catch (e) {
      setError(e);
    } finally {
      setBusy(null);
    }
  };

  if (session && session.status === "completed" && session.result?.counted === false) {
    return <PracticeResult session={session} busy={busy === session.technology_id} onRetake={() => start(session.technology_id)} onClose={() => setSession(null)} error={error} />;
  }

  if (session && session.status === "open") {
    const total = session.problems.length;
    const done = session.problems.filter((p) => submitted[p.id] || session.submissions[p.id]).length;
    const used = (session.doubts ?? []).length > 0;
    return (
      <Proctor assessmentId={session.id} phase="assessment" integrity={session.integrity}>
        <PageHeader title={`Independent assessment · ${languageName(session.technology_id)}`} subtitle="Hidden tests are graded. The chatbot is there if you need it, but only an attempt without it goes on to the viva."
          action={confirming ? (
            <div className="flex flex-wrap items-center gap-2 text-sm">
              {/* The server refuses to end an attempt with no submission: say so here instead of a button that seems dead. */}
              <span>{done === 0 ? "Submit at least one problem before ending the assessment."
                : `${done < total ? `${total - done} problem${total - done === 1 ? "" : "s"} not submitted (scores zero).` : "All problems submitted."} End the assessment?`}</span>
              <Button variant="outline" onClick={() => setConfirming(false)}>Keep working</Button>
              <Button onClick={finish} loading={busy === "finish"} disabled={done === 0} data-testid="confirm-finish">{used ? "End (practice: re-teach, no viva)" : "End & go to viva"}</Button>
            </div>
          ) : <Button onClick={() => setConfirming(true)} data-testid="finish-assessment">End assessment</Button>} />
        <div className={pageBody}>
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
            <span className="flex items-center gap-2"><Lock size={14} /> {used ? "You used the chatbot: this attempt is practice. Finish it for a re-teach, then retake it on your own." : "Assessment Mode is active. Your answers must be your own: a code-specific viva follows."}</span>
            <span className="font-medium">{done} of {total} submitted</span>
          </div>
          {done < total && <p className="text-xs text-slate-500">Problems you do not submit score zero. Submit each one before finishing.</p>}
          <ErrorNote error={error} />
          <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
            <div className="space-y-6">
              {session.problems.map((p, i) => (
                <AssessmentProblem key={p.id} index={i + 1} sessionId={session.id} problem={p} submitted={session.submissions[p.id]}
                                   onCode={(c) => setCodes((m) => ({ ...m, [p.id]: c }))}
                                   onSubmitted={() => setSubmitted((s) => ({ ...s, [p.id]: true }))} />
              ))}
            </div>
            <div className="lg:sticky lg:top-4">
              <AssessmentChat session={session} codes={codes} onAsked={(d) => setSession({ ...session, doubts: [...(session.doubts ?? []), d] })} />
            </div>
          </div>
        </div>
      </Proctor>
    );
  }

  const want = params.get("tech");
  const practical = (catalog.data?.technologies ?? []).filter((t: CatalogTechnology) => t.practical_verification);
  return (
    <div>
      <PageHeader title="Assessment & viva" back="/" subtitle="Verify competency with an independent coding assessment followed by a code-specific voice viva." />
      <div className="grid gap-6 p-4 sm:p-8 lg:grid-cols-2 [&>*]:min-w-0">
        <Card>
          <CardHeader title="Start an independent assessment" />
          <CardBody className="space-y-2">
            <ErrorNote error={error ?? catalog.error} />
            {(catalog.loading || open.loading) && !catalog.data && [0, 1].map((i) => <Skeleton key={i} className="h-12" />)}
            {practical.map((t) => (
              <div key={t.id} className={`flex items-center justify-between gap-2 rounded-md border px-3 py-2 ${want === t.id ? "border-brand-400 bg-brand-50/50" : "border-slate-200"}`}>
                <span className="flex flex-wrap items-center gap-2">{t.name} {want === t.id && <Badge tone="blue">from your roadmap</Badge>}</span>
                <Button size="sm" loading={busy === t.id} disabled={!!busy} onClick={() => start(t.id)} data-testid={`start-${t.id}`}>Start</Button>
              </div>
            ))}
            <p className="pt-2 text-xs text-slate-500">Practical coding verification currently covers Python, JavaScript and Java. Other technologies are assessed by diagnostic and concept mastery until their practical tracks are added.</p>
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Verification history" />
          <CardBody className="space-y-2 text-sm">
            {history.loading && !history.data && <Skeleton className="h-16" />}
            {history.data?.length === 0 && (
              <div className="flex flex-col items-center gap-1 py-6 text-center text-slate-500"><ShieldCheck size={22} className="text-slate-500" />No verifications yet.</div>
            )}
            {history.data?.map((v, i) => (
              <div key={i} className="rounded-md border border-slate-200 p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <b>{v.technology}</b>
                  <Badge tone={v.met ? "green" : "amber"}>{v.met ? `Verified L${v.level} · ${levelName[v.level]}` : "Not yet verified"}</Badge>
                </div>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-slate-500">score {v.score} · {formatDateTime(v.verified_at)}
                  {v.integrity?.flagged && <Badge tone="amber">integrity flagged · left {v.integrity.left_assessment}×</Badge>}</div>
                {v.remaining_weaknesses.length > 0 && <div className="mt-1 text-xs">Remaining weaknesses: {v.remaining_weaknesses.join(", ")}</div>}
              </div>
            ))}
            <Link to="/skills" className="inline-block pt-1 text-brand-600 hover:underline">Full verified profile →</Link>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}

/** what the page shows for a problem submitted before it was opened */
type ShownEarlier = { score: number; run: { passed: number; total: number }; quality?: undefined };

function AssessmentProblem({ index, sessionId, problem, submitted, onSubmitted, onCode }: { index: number; sessionId: number; problem: AssessmentProblemItem; submitted?: EarlierSubmission; onSubmitted: () => void; onCode: (code: string) => void }) {
  const toast = useToast();
  const [code, setCode] = useState(problem.starter ?? "");
  const [result, setResult] = useState<SubmitOut | ShownEarlier | null>(submitted ? { score: submitted.score, run: { passed: submitted.passed, total: submitted.total } } : null);
  const [busy, setBusy] = useState<"" | "run" | "submit">("");
  const [runOut, setRunOut] = useState<RunOut | null>(null);
  const [shown, setShown] = useState<"run" | "submit" | null>(null);
  const run = async () => {
    setBusy("run");
    const out = await toast.run(() => api<RunOut>(`/api/assessments/${sessionId}/run`, { method: "POST", json: { problem_id: problem.id, code } }));
    if (out) { setRunOut(out); setShown("run"); }
    setBusy("");
  };
  const submit = async () => {
    setBusy("submit");
    const out = await toast.run(() => api<SubmitOut>(`/api/assessments/${sessionId}/submit`, { method: "POST", json: { problem_id: problem.id, code } }));
    if (out) { setResult(out); setShown("submit"); onSubmitted(); }
    setBusy("");
  };
  return (
    <Card>
      <CardHeader title={`${index}. ${problem.title}`} subtitle={`${languageName(problem.language)} · ${problem.tests.length} sample + ${problem.hidden_test_count} hidden tests`}
        action={result ? <Badge tone="green">Submitted</Badge> : undefined} />
      <CardBody className="space-y-4">
        <ProblemSpec spec={problem.spec} hiddenTests={problem.hidden_test_count} showTitle={false} />
        <p className="text-xs text-slate-500">
          Your program reads the input from standard input and prints the answer to standard output, exactly as in the example.
          {" "}<IoHint language={problem.language} />
        </p>
        <div className="h-64 overflow-hidden rounded border border-slate-200 sm:h-72">
          <Editor height="100%" language={problem.language} value={code} onChange={(v) => { setCode(v ?? ""); onCode(v ?? ""); }}
                  loading={<Skeleton className="h-full w-full rounded-none" />}
                  options={{ minimap: { enabled: false }, contextmenu: false, dragAndDrop: false, fontSize: 14, quickSuggestions: false, suggestOnTriggerCharacters: false, inlineSuggest: { enabled: false }, scrollBeyondLastLine: false, automaticLayout: true, ...phoneEditorOptions() }} />
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" onClick={run} loading={busy === "run"} disabled={!!busy} data-testid="assessment-run">
            <Play size={14} aria-hidden /> Run code</Button>
          <Button onClick={submit} loading={busy === "submit"} disabled={!!busy} data-testid="assessment-submit">
            <Send size={14} aria-hidden /> {result ? "Resubmit" : "Submit"}</Button>
          <span className="text-xs text-slate-500">Run checks your code on the example{problem.tests.length > 1 ? "s" : ""} only and isn't graded. Submit runs the hidden tests too and is graded.</span>
        </div>
        {shown === "run" && runOut && <RunPanel out={runOut} testId="assessment-run-output" />}
        {shown === "submit" && result && "tests" in result.run && <RunPanel out={result.run} label="test" testId="assessment-submit-output" />}
        {result && (
          <div className="flex flex-wrap gap-2 text-sm" role="status">
            <Badge tone={result.run.passed === result.run.total ? "green" : "amber"}>{result.run.passed}/{result.run.total} tests (incl. hidden)</Badge>
            <Badge>score {result.score}</Badge>
            {result.quality && <Badge tone="violet">quality {result.quality.score}</Badge>}
          </div>
        )}
      </CardBody>
    </Card>
  );
}


/** The assessment's own chatbot. It explains without solving; any use makes the attempt practice. */
function AssessmentChat({ session, codes, onAsked }: { session: AssessmentSession; codes: Record<string, string>; onAsked: (d: Doubt) => void }) {
  const [problem, setProblem] = useState<string>(session.problems[0]?.id ?? "");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const doubts: Doubt[] = session.doubts ?? [];
  const ask = async () => {
    if (!message.trim()) return;
    setBusy(true); setError(null);
    try {
      const out = await api<{ reply: string }>(`/api/assessments/${session.id}/help`,
        { method: "POST", json: { problem_id: problem, message: message.trim(), code: codes[problem] || undefined } });
      onAsked({ item_id: problem, concept_id: "", message: message.trim(), reply: out.reply });
      setMessage("");
    } catch (e) { setError(e); } finally { setBusy(false); }
  };
  return (
    <Card>
      <CardHeader title={<span className="flex items-center gap-2"><LifeBuoy size={16} /> Chatbot</span>}
        subtitle={doubts.length ? "Used: this attempt is practice. Your questions shape the re-teach you get at the end."
          : "Stuck? Ask. It explains the idea without writing your code, but then this attempt will not go on to the viva."} />
      <CardBody className="space-y-3">
        <ErrorNote error={error} />
        {doubts.length > 0 && (
          <ol className="max-h-96 space-y-3 overflow-y-auto" aria-label="Your questions">
            {doubts.map((d, i) => (
              <li key={i} className="space-y-1 text-sm">
                <div className="ml-6 rounded-md bg-brand-50 px-3 py-2 text-slate-800">{d.message}</div>
                <div className="mr-6 whitespace-pre-wrap rounded-md bg-slate-50 px-3 py-2 text-slate-700" role="status">{d.reply}</div>
              </li>
            ))}
          </ol>
        )}
        {session.problems.length > 1 && (
          <select aria-label="Problem you are asking about" value={problem} onChange={(e) => setProblem(e.target.value)}
            className="w-full rounded-md border border-slate-200 bg-surface px-2 py-1.5 text-sm">
            {session.problems.map((p, i) => <option key={p.id} value={p.id}>{i + 1}. {p.title}</option>)}
          </select>
        )}
        <Textarea rows={3} placeholder="What are you stuck on?" aria-label="Ask the chatbot" value={message} onChange={(e) => setMessage(e.target.value)} />
        <Button size="sm" variant="outline" data-testid="assessment-help" disabled={!message.trim()} loading={busy} onClick={ask}>
          <HelpCircle size={14} /> Ask the chatbot
        </Button>
      </CardBody>
    </Card>
  );
}

function PracticeResult({ session, busy, error, onRetake, onClose }: { session: AssessmentSession; busy: boolean; error: unknown; onRetake: () => void; onClose: () => void }) {
  // shown only for an attempt that used the chatbot, whose result carries the review (counted: false)
  const r = session.result as PracticeOutcome;
  return (
    <div>
      <PageHeader title={`Practice result · ${languageName(session.technology_id)}`} subtitle="You used the chatbot, so this attempt does not go on to the viva. Study the re-teach, then retake it on your own." />
      <div className={pageBody}>
        <ErrorNote error={error} />
        <div className="grid items-start gap-6 lg:grid-cols-3">
          <Card>
            <CardBody className="space-y-3">
              <div className="flex items-center gap-2 text-sm font-medium text-amber-700"><CircleAlert size={18} /> Practice attempt</div>
              <div data-testid="practice-score" className="text-4xl font-semibold tabular-nums">{Math.round(r.score * 100)}%</div>
              <div className="text-xs text-slate-500">{r.help_used} question{r.help_used === 1 ? "" : "s"} to the chatbot · no viva, no verification</div>
              <div className="flex flex-wrap gap-2 pt-1">
                <Button size="sm" loading={busy} onClick={onRetake} data-testid="retake-assessment"><RotateCcw size={14} /> Retake on my own</Button>
                <Button size="sm" variant="outline" onClick={onClose}>Back</Button>
              </div>
            </CardBody>
          </Card>
          <Card className="lg:col-span-2">
            <CardHeader title={<span className="flex items-center gap-2"><Sparkles size={16} /> AI analysis</span>} subtitle="From your code, test results and the questions you asked." />
            <CardBody><p className="text-sm leading-relaxed text-slate-700">{r.analysis}</p></CardBody>
          </Card>
        </div>
        <div className="grid items-start gap-6 md:grid-cols-2">
          <Card>
            <CardHeader title={<span className="flex items-center gap-2"><ThumbsUp size={16} className="text-emerald-600" /> Strengths</span>} />
            <CardBody>{r.strengths.length ? <ul className="list-disc space-y-1 pl-5 text-sm">{r.strengths.map((s) => <li key={s}>{s}</li>)}</ul> : <p className="text-sm text-slate-500">None yet.</p>}</CardBody>
          </Card>
          <Card>
            <CardHeader title={<span className="flex items-center gap-2"><Target size={16} className="text-amber-600" /> To work on</span>} />
            <CardBody>{r.weaknesses.length ? <ul className="list-disc space-y-1 pl-5 text-sm">{r.weaknesses.map((s) => <li key={s}>{s}</li>)}</ul> : <p className="text-sm text-slate-500">Nothing.</p>}</CardBody>
          </Card>
        </div>
        <ReteachList items={r.reteach} />
      </div>
    </div>
  );
}
