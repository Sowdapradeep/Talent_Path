import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ShieldCheck } from "lucide-react";
import { PageHeader } from "@/components/Layout";
import { Proctor } from "@/components/Proctor";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, ErrorNote, Skeleton } from "@/components/ui/primitives";
import { api, levelName } from "@/lib/api";
import { useApi } from "@/lib/auth";
import { formatDateTime } from "@/lib/dates";
import { enterFullscreen, exitFullscreen } from "@/lib/fullscreen";
import type { Catalog, CatalogTechnology } from "@/types/catalog";
import type { AssessmentSession, FinishedAssessment, Verification } from "@/types/assessment";
import { AssessmentInstructions } from "./AssessmentInstructions";
import { EndedResult, PracticeResult } from "./AssessmentResults";
import { AssessmentWorkspace } from "./AssessmentWorkspace";

/** Assessment & viva: start an independent assessment, take it in the proctored workspace, and see the outcome. */
export default function AssessmentPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const open = useApi<AssessmentSession | null>("/api/assessments/open");
  const catalog = useApi<Catalog>("/api/catalog");
  const history = useApi<Verification[]>("/api/verifications");
  // an assessment opens only after its technology's roadmap topics and checkpoints are done (server-enforced)
  const avail = useApi<{ technologies: { technology_id: string; ready: boolean; left: number }[] }>("/api/assessments/available");
  const [error, setError] = useState<unknown>(null);
  const [session, setSession] = useState<AssessmentSession | null>(null);
  const [submitted, setSubmitted] = useState<Record<string, boolean>>({});
  const [busy, setBusy] = useState<string | null>(null);
  // an assessment already in progress on the server is resumed (adjusted during render, not in an effect)
  const [resumed, setResumed] = useState<AssessmentSession | null>(null);
  if (open.data && open.data !== resumed) {
    setResumed(open.data);
    setSession(open.data);
  }

  // Choosing a technology first shows the instructions and system check; the test starts from there.
  const [preparing, setPreparing] = useState<string | null>(null);
  const start = (tech: string) => {
    setError(null);
    setSession(null);
    setPreparing(tech);
  };
  const begin = async (tech: string) => {
    void enterFullscreen(); // must run inside the click, before any await
    setBusy(tech);
    setError(null);
    try {
      setSession(await api("/api/assessments", { method: "POST", json: { technology_id: tech } }));
      setPreparing(null);
    } catch (e) {
      exitFullscreen(); // stay on the instructions, out of full screen, with the error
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

  // The proctor ended the attempt (left the test too often): fetch it again to show why.
  const ended = async () => {
    if (!session) return;
    exitFullscreen();
    const out = await api<AssessmentSession>(`/api/assessments/${session.id}`).catch(() => null);
    setSession(out ?? { ...session, status: "completed", result: { score: 0, per_problem: {}, viva_submission_id: null, counted: false, ended: "left_limit" } });
    void history.reload();
  };

  if (preparing && !(session && session.status === "open")) {
    const name = catalog.data?.technologies.find((t) => t.id === preparing)?.name ?? preparing;
    return <AssessmentInstructions technology={name} busy={busy === preparing} error={error}
      onBegin={() => void begin(preparing)} onCancel={() => { setPreparing(null); setError(null); }} />;
  }
  if (session && session.status === "completed" && session.result?.ended === "left_limit") {
    return <EndedResult session={session} busy={busy === session.technology_id} onRetake={() => start(session.technology_id)} onClose={() => setSession(null)} error={error} />;
  }
  if (session && session.status === "completed" && session.result?.counted === false) {
    return <PracticeResult session={session} busy={busy === session.technology_id} onRetake={() => start(session.technology_id)} onClose={() => setSession(null)} error={error} />;
  }

  if (session && session.status === "open") {
    const total = session.problems.length;
    const done = session.problems.filter((p) => submitted[p.id] || session.submissions[p.id]).length;
    const used = (session.doubts ?? []).length > 0;
    const endControl = confirming ? (
      <div className="flex flex-wrap items-center gap-2 text-sm">
        {/* The server refuses to end an attempt with no submission: say so here instead of a button that seems dead. */}
        <span>{done === 0 ? "Submit at least one problem before ending the assessment."
          : `${done < total ? `${total - done} problem${total - done === 1 ? "" : "s"} not submitted (scores zero).` : "All problems submitted."} End the assessment?`}</span>
        <Button size="sm" variant="outline" onClick={() => setConfirming(false)}>Keep working</Button>
        <Button size="sm" onClick={finish} loading={busy === "finish"} disabled={done === 0} data-testid="confirm-finish">{used ? "End (practice: re-teach, no viva)" : "End & go to viva"}</Button>
      </div>
    ) : <Button size="sm" variant="outline" onClick={() => setConfirming(true)} data-testid="finish-assessment">End assessment</Button>;
    return (
      <Proctor assessmentId={session.id} phase="assessment" integrity={session.integrity}
               leaveLimit={session.integrity.leave_limit ?? 2} onEnded={() => void ended()}>
        {error != null && <div className="px-3 pt-2"><ErrorNote error={error} /></div>}
        <AssessmentWorkspace session={session} endControl={endControl} submittedNow={submitted}
          onSubmitted={(id) => setSubmitted((s) => ({ ...s, [id]: true }))}
          onAsked={(d) => setSession({ ...session, doubts: [...(session.doubts ?? []), d] })} />
      </Proctor>
    );
  }

  const want = params.get("tech");
  const state = new Map((avail.data?.technologies ?? []).map((a) => [a.technology_id, a]));
  const practical = (catalog.data?.technologies ?? []).filter((t: CatalogTechnology) =>
    t.practical_verification && state.has(t.id));
  const loadingList = (catalog.loading || open.loading || avail.loading) && (!catalog.data || !avail.data);
  return (
    <div>
      <PageHeader title="Assessment & viva" back="/" subtitle="Verify competency with an independent coding assessment followed by a code-specific voice viva." />
      <div className="grid gap-6 p-4 sm:p-8 lg:grid-cols-2 [&>*]:min-w-0">
        <Card>
          <CardHeader title="Start an independent assessment" />
          <CardBody className="space-y-2">
            <ErrorNote error={error ?? catalog.error ?? avail.error} />
            {loadingList && [0, 1].map((i) => <Skeleton key={i} className="h-12" />)}
            {!loadingList && practical.length === 0 && (
              <div className="flex flex-col items-center gap-1 py-6 text-center text-sm text-slate-500" data-testid="assessments-locked">
                <ShieldCheck size={22} className="text-slate-500" />
                An assessment opens from your roadmap once you finish a technology's topics and checkpoints.
                <Link to="/roadmap" className="font-medium text-brand-700 hover:underline">Go to your roadmap</Link>
              </div>
            )}
            {!loadingList && practical.map((t) => {
              const s = state.get(t.id);
              const ready = s?.ready;
              return (
                <div key={t.id} className={`flex items-center justify-between gap-2 rounded-md border px-3 py-2 ${want === t.id ? "border-brand-400 bg-brand-50/50" : "border-slate-200"}`}>
                  <span className="flex flex-wrap items-center gap-2">{t.name} {want === t.id && <Badge tone="blue">from your roadmap</Badge>}</span>
                  {ready
                    ? <Button size="sm" loading={busy === t.id} disabled={!!busy} onClick={() => start(t.id)} data-testid={`start-${t.id}`}>Start</Button>
                    : <span className="text-xs text-slate-500" data-testid={`locked-${t.id}`}>{s?.left} left on your roadmap</span>}
                </div>
              );
            })}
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
