import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Clock, Mic, MicOff, Send, Square, Volume2 } from "lucide-react";
import { ReteachList } from "@/pages/CheckPage";
import { PageHeader } from "@/components/Layout";
import { Proctor } from "@/components/Proctor";
import { exitFullscreen } from "@/lib/fullscreen";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, ErrorNote, LoadState, Skeleton } from "@/components/ui/primitives";
import { api, levelName } from "@/lib/api";
import { useApi } from "@/lib/auth";
import { cn } from "@/lib/utils";
import { speechRecognizer, transcriptOf, type SpeechRecognizer } from "@/lib/speech";
import type { Verification, Viva, VivaStep, VivaSummary } from "@/types/assessment";

/** Browser speech recognition (development STT). Production can post audio to /api/viva/transcribe (Whisper). */
function useSpeechInput(onText: (t: string) => void) {
  const recRef = useRef<SpeechRecognizer | null>(null);
  const [listening, setListening] = useState(false);
  const [denied, setDenied] = useState(false);
  const SR = speechRecognizer();
  const start = () => {
    if (!SR) return;
    const rec = new SR();
    rec.lang = "en-IN";
    rec.interimResults = false;
    rec.continuous = true;
    rec.onresult = (e) => onText(transcriptOf(e));
    rec.onend = () => setListening(false);
    rec.onerror = (e: { error?: string }) => {
      setListening(false);
      if (e?.error === "not-allowed" || e?.error === "service-not-allowed") setDenied(true);
    };
    setDenied(false);
    rec.start();
    recRef.current = rec;
    setListening(true);
  };
  const stop = () => recRef.current?.stop();
  useEffect(() => () => recRef.current?.stop(), []);
  return { supported: !!SR, listening, denied, start, stop };
}

const blockedCount = (i: { counts: Record<string, number> }) =>
  Object.entries(i.counts).reduce((n, [k, c]) => (k.endsWith("_blocked") ? n + c : n), 0);

const pct = (x: number) => `${Math.round(x * 100)}%`;

/** Time on the current question, shown next to the progress line. */
function useTimer(key: unknown) {
  const [secs, setSecs] = useState(0);
  // a new key restarts the count from zero (during render, not in an effect)
  const [timing, setTiming] = useState(key);
  if (timing !== key) {
    setTiming(key);
    setSecs(0);
  }
  useEffect(() => {
    const t = window.setInterval(() => setSecs((s) => s + 1), 1000);
    return () => window.clearInterval(t);
  }, [key]);
  return `${Math.floor(secs / 60)}:${String(secs % 60).padStart(2, "0")}`;
}

/** Round scores against the pass rule: 85% overall and no round below 60%. */
function RoundSummary({ s }: { s: VivaSummary | null }) {
  if (!s) return null;
  return (
    <div className="space-y-2" data-testid="viva-rounds">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={s.passed ? "green" : "amber"}>{s.passed ? "Viva passed" : "Viva not passed yet"}</Badge>
        <span className="text-xs text-slate-500">Score {pct(s.score)} · pass needs {pct(s.pass_mark)} overall and every round at least {pct(s.round_min)}</span>
      </div>
      {s.rounds.length > 0 && (
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500"><th className="py-1 font-normal">Round</th><th className="font-normal">Weight</th><th className="font-normal">Score</th><th /></tr></thead>
          <tbody>
            {s.rounds.map((r) => (
              <tr key={r.round} className="border-t border-slate-100">
                <td className="py-1">{r.name}{r.about && <div className="text-[11px] text-slate-500">{r.about}</div>}</td><td>{pct(r.weight)}</td><td className="font-medium">{pct(r.score)}</td>
                <td className="text-right"><Badge tone={r.passed ? "green" : "amber"}>{r.passed ? "strong" : "weak"}</Badge></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

function speak(text: string) {
  if (!("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.rate = 0.95;
  window.speechSynthesis.speak(u);
}

export default function VivaPage() {
  const { id } = useParams();
  const viva = useApi<Viva>(`/api/viva/${id}`, [id]);
  const [answer, setAnswer] = useState("");
  const [report, setReport] = useState<Verification | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [sending, setSending] = useState(false);
  const [autoSpeak, setAutoSpeak] = useState(true);
  const [confirmEnd, setConfirmEnd] = useState(false);
  const [ending, setEnding] = useState(false);
  const open = viva.data?.status === "open";
  useEffect(() => { if (viva.data && !open) exitFullscreen(); }, [viva.data, open]);
  // The viva is voice-only: the answer is what the microphone heard, never typed.
  const speech = useSpeechInput((t) => setAnswer(t));
  const q = viva.data?.current_question;
  const end = useRef<HTMLDivElement>(null);
  const timer = useTimer(q);
  const navigate = useNavigate();
  const [retaking, setRetaking] = useState(false);

  const retake = async () => {
    setRetaking(true);
    setError(null);
    try {
      const out = await api<{ viva_id: number }>(`/api/viva/${id}/retake`, { method: "POST" });
      setReport(null);
      navigate(`/viva/${out.viva_id}`);
    } catch (e) {
      setError(e);
    } finally {
      setRetaking(false);
    }
  };

  useEffect(() => { if (q && autoSpeak) speak(q); }, [q, autoSpeak]);
  useEffect(() => () => { if ("speechSynthesis" in window) window.speechSynthesis.cancel(); }, []);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth", block: "nearest" }); }, [viva.data?.transcript.length]);

  const submit = async () => {
    if (!answer.trim()) return;
    speech.stop();
    setSending(true);
    setError(null);
    try {
      const out = await api<VivaStep>(`/api/viva/${id}/answer`, { method: "POST", json: { text: answer, input_mode: "voice" } });
      setAnswer("");
      if (out.verification) setReport(out.verification);
      await viva.reload();
    } catch (e) {
      setError(e);
    } finally {
      setSending(false);
    }
  };

  const endViva = async () => {
    speech.stop();
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    setEnding(true);
    setError(null);
    try {
      const out = await api<VivaStep>(`/api/viva/${id}/end`, { method: "POST" });
      if (out.verification) setReport(out.verification);
      setConfirmEnd(false);
      await viva.reload();
    } catch (e) {
      setError(e);
    } finally {
      setEnding(false);
    }
  };

  const body = (v: Viva) => (
        <div>
          <PageHeader title="AI technical viva" back={v.status === "open" ? undefined : "/assessment"} subtitle={`15 questions in 6 rounds, generated from your own submission (${v.problem_id}), plus up to 5 follow-ups. Pass: 85% overall and every round at least 60%.`}
            action={v.status === "open" ? (confirmEnd ? (
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <span>Unanswered questions score zero. End the viva?</span>
                <Button variant="outline" onClick={() => setConfirmEnd(false)}>Keep going</Button>
                <Button variant="destructive" onClick={endViva} loading={ending} data-testid="confirm-end-viva">End viva</Button>
              </div>
            ) : <Button variant="outline" onClick={() => setConfirmEnd(true)} data-testid="end-viva"><Square size={14} /> End viva</Button>) : undefined} />
          <div className="grid gap-6 p-4 sm:p-8 lg:grid-cols-2 [&>*]:min-w-0">
            <Card className="lg:sticky lg:top-4 lg:self-start">
              <CardHeader title="Your submitted code" subtitle={v.language} />
              <CardBody><pre className="max-h-[60vh] overflow-auto rounded-md bg-[#0f172a] p-4 text-xs leading-relaxed text-[#e2e8f0]">{v.code}</pre></CardBody>
            </Card>
            <div className="space-y-4">
              <Card>
                <CardHeader title="Interview" subtitle={v.fairness_note} action={
                  <label className="flex items-center gap-1.5 text-xs text-slate-600"><input type="checkbox" className="accent-brand-600" checked={autoSpeak} onChange={(e) => setAutoSpeak(e.target.checked)} /> Read questions aloud</label>
                } />
                <CardBody className="max-h-[45vh] space-y-2 overflow-auto text-sm" aria-live="polite">
                  {v.transcript.map((t, i) => (
                    t.role === "system" ? <div key={i} className="py-1 text-center text-xs text-slate-500">{t.text}</div> : (
                    <div key={i} className={cn("rounded-lg px-3 py-2", t.role === "examiner" ? "mr-8 bg-slate-100" : "ml-8 bg-brand-50")}>
                      <div className="text-xs text-slate-500">{t.role === "examiner" ? `Examiner${t.kind && t.kind !== "question" ? ` · ${t.kind === "deeper" ? "follow-up" : "simpler follow-up"}` : ""}` : "You"}</div>
                      {t.text}
                      {t.evaluation && <div className="mt-1 text-xs text-slate-500">score {t.evaluation.score} · covered: {t.evaluation.matched.join(", ") || "nothing yet"}</div>}
                    </div>
                  )))}
                  <div ref={end} />
                </CardBody>
              </Card>
              {v.status === "open" && q && (
                <Card>
                  <CardBody className="space-y-3">
                    {v.progress && (
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500" data-testid="viva-progress">
                        <span>Question {v.progress.question} of {v.progress.planned} · Round {v.progress.round_number} of {v.progress.rounds}: {v.progress.round_name}
                          {v.progress.followups_used > 0 && ` · follow-ups ${v.progress.followups_used}/${v.progress.followups_max}`}
                          {v.progress.round_about && <span className="block text-slate-500" data-testid="viva-round-about">{v.progress.round_about}</span>}</span>
                        <span className="flex items-center gap-1" aria-label="Time on this question"><Clock size={12} /> {timer}</span>
                      </div>
                    )}
                    <div className="flex items-start justify-between gap-2">
                      <div className="font-medium">{q}</div>
                      <Button variant="ghost" size="icon" onClick={() => speak(q)} aria-label="Read question aloud"><Volume2 size={16} /></Button>
                    </div>
                    <div aria-label="Your answer (what you said)" aria-live="polite" data-testid="viva-answer"
                         className="min-h-24 whitespace-pre-wrap rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-sm text-slate-800">
                      {answer || <span className="text-slate-400">{speech.listening ? "Listening… speak your answer." : "Press “Start speaking” and answer aloud. What you say appears here."}</span>}
                    </div>
                    {speech.listening && <div className="flex items-center gap-2 text-xs text-red-600"><span className="h-2 w-2 animate-pulse rounded-full bg-red-600" /> Listening…</div>}
                    {speech.denied && <p role="alert" className="text-xs text-amber-700">Allow microphone access for this site, then press “Start speaking” again.</p>}
                    <ErrorNote error={error} />
                    {speech.supported ? (
                      <div className="flex flex-col gap-2 sm:flex-row">
                        <Button variant="outline" onClick={speech.listening ? speech.stop : () => { setAnswer(""); speech.start(); }} data-testid="viva-mic">
                          {speech.listening ? <><MicOff size={14} /> Stop</> : <><Mic size={14} /> {answer ? "Record again" : "Start speaking"}</>}
                        </Button>
                        <Button className="flex-1" onClick={submit} loading={sending} disabled={!answer.trim() || speech.listening} data-testid="viva-send">{!sending && <Send size={14} />} Send answer</Button>
                      </div>
                    ) : (
                      <p role="alert" className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800" data-testid="viva-voice-unsupported">
                        The viva is answered by voice only. Open TalentPath in Chrome or Edge on a device with a microphone.
                      </p>
                    )}
                  </CardBody>
                </Card>
              )}
              {(report || v.status === "completed") && (
                <Card>
                  <CardHeader title="Competency verification" subtitle={`Viva score ${pct(v.score ?? 0)}`} />
                  <CardBody className="space-y-3 text-sm">
                    <RoundSummary s={v.summary} />
                    {report ? (
                      <>
                        <Badge tone={report.met ? "green" : "amber"}>{report.met ? `Verified · L${report.level} ${levelName[report.level]}` : "Not yet verified: targeted retraining added to your roadmap"}</Badge>
                        <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
                          {Object.entries(report.components.values).map(([k, val]) => (
                            <div key={k} className="flex justify-between gap-2 border-b border-slate-100 py-0.5"><dt className="capitalize text-slate-500">{k.replaceAll("_", " ")}</dt><dd className="font-medium">{val == null ? "n/a" : String(val)}</dd></div>
                          ))}
                        </dl>
                        {report.remaining_weaknesses.length > 0 && <div>Remaining weaknesses: {report.remaining_weaknesses.join(", ")}</div>}
                        {report.integrity && (
                          <div className="text-xs text-slate-600">
                            Integrity: {report.integrity.left_assessment === 0 ? "never left the assessment" : `left the assessment ${report.integrity.left_assessment} time${report.integrity.left_assessment === 1 ? "" : "s"}`}
                            {blockedCount(report.integrity) > 0 ? `, ${blockedCount(report.integrity)} blocked copy/paste attempt${blockedCount(report.integrity) === 1 ? "" : "s"}` : ""}
                            {report.integrity.flagged && <Badge tone="amber" className="ml-2">flagged for review</Badge>}
                          </div>
                        )}
                      </>
                    ) : <div>Verification complete.</div>}
                    <Link to="/skills" className="inline-block text-brand-600 hover:underline">View verified profile</Link>
                  </CardBody>
                </Card>
              )}
              {v.status === "completed" && v.summary && !v.summary.passed && v.latest && (
                v.retakes_left > 0 ? (
                  <ReteachList items={v.reteach} onRetake={retake} retaking={retaking} retakeLabel="Retake the viva"
                    doneText={`You have gone through every weak round. Retake the viva: new questions on the same code (${v.retakes_left} retake${v.retakes_left === 1 ? "" : "s"} left).`} />
                ) : (
                  <Card><CardBody className="text-sm" data-testid="viva-mentor">You have used all 3 retakes. A mentor will go through your viva with you.</CardBody></Card>
                )
              )}
              {v.status === "completed" && v.summary && !v.summary.passed && v.latest && v.retakes_left > 0 && !v.reteach?.length && (
                <Button onClick={retake} loading={retaking} data-testid="viva-retake">Retake the viva</Button>
              )}
            </div>
          </div>
        </div>
  );

  return (
    <LoadState state={viva} skeleton={<div className="grid gap-6 p-4 sm:p-8 lg:grid-cols-2 [&>*]:min-w-0"><Skeleton className="h-96 rounded-xl" /><Skeleton className="h-96 rounded-xl" /></div>}>
      {(v) => (v.status === "open"
        ? <Proctor assessmentId={v.assessment_id} phase="viva" integrity={v.integrity}>{body(v)}</Proctor>
        : body(v))}
    </LoadState>
  );
}
