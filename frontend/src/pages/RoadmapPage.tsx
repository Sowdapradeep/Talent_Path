import { Fragment, useState } from "react";
import { enterFullscreen, exitFullscreen } from "@/lib/fullscreen";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowRight, CalendarDays, CheckCircle2, Circle, ClipboardCheck, Clock, Lightbulb, Lock, Plus, RefreshCw, Square, X } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { useToast } from "@/components/toast";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, Empty, ErrorNote, Progress, Skeleton, Tabs } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useApi } from "@/lib/auth";
import { cn, pct } from "@/lib/utils";
import type { GapAnalysis, Roadmap, RoadmapItem } from "@/types/learning";

const KIND_TONE: Record<string, "blue" | "amber" | "violet" | "green" | "slate"> = {
  learn: "blue", remediation: "amber", assessment: "violet", viva: "violet", checkpoint: "green",
};
const ENTRY: Record<string, string> = { role: "Career role", technology: "Technology stack", recommendation: "AI recommendation" };
const ENTRY_SHORT: Record<string, string> = { role: "role", technology: "stack", recommendation: "AI pick" };

/** Tab label for a goal: its name plus what kind of goal it is, so "Python" reads as "Python · stack". */
function goalTab(g: Goal) {
  return (
    <span title={`${ENTRY[g.entry_option] ?? g.entry_option} roadmap: ${g.label}`}>
      {g.label} <span className="text-xs font-normal text-slate-500">· {ENTRY_SHORT[g.entry_option] ?? g.entry_option}</span>
    </span>
  );
}

type Item = RoadmapItem;
type Road = Roadmap;
type Goal = { id: number; label: string; entry_option: string; diagnostic: { session_id: number; status: string } | null };
type Roadmaps = { roadmaps: Road[]; daily_hours: number; overall: { done: number; total: number; ratio: number } };

/** Every goal in progress has its own roadmap; "Overall" shows them together. */
export default function RoadmapPage() {
  const [params, setParams] = useSearchParams();
  const rms = useApi<Roadmaps>("/api/roadmaps");
  const goals = useApi<Goal[]>("/api/goals");
  const tab = params.get("goal") ?? "all";
  const setTab = (t: string) => setParams(t === "all" ? {} : { goal: t }, { replace: true });

  if (rms.error || goals.error) {
    return <div><PageHeader title="My roadmaps" /><div className={pageBody}><ErrorNote error={rms.error ?? goals.error} onRetry={() => { void rms.reload(); void goals.reload(); }} /></div></div>;
  }
  if (!rms.data || !goals.data) {
    return <div><PageHeader title="My roadmaps" /><div className={pageBody}><Skeleton className="h-10 w-80" /><Skeleton className="h-64 rounded-xl" /><Skeleton className="h-48 rounded-xl" /></div></div>;
  }
  if (goals.data.length === 0) {
    return (
      <div>
        <PageHeader title="My roadmaps" />
        <div className={pageBody}>
          <Empty icon={<CalendarDays size={24} />} action={<Link to="/start"><Button>Choose a goal</Button></Link>}>
            No goal in progress. Pick a career role or a technology stack and finish its diagnostic: each goal gets its own roadmap.
          </Empty>
        </div>
      </div>
    );
  }

  const byGoal = new Map(rms.data.roadmaps.map((r) => [r.goal_id, r]));
  const reload = async () => { await Promise.all([rms.reload(), goals.reload()]); };
  const current = tab === "all" ? null : goals.data.find((g) => String(g.id) === tab) ?? null;

  return (
    <div>
      <PageHeader title="My roadmaps"
        subtitle={goals.data.length > 1 ? `${goals.data.length} goals in progress share your ${rms.data.daily_hours} h/day` : `One goal in progress · ${rms.data.daily_hours} h/day`}
        action={<Link to="/start"><Button variant="outline"><Plus size={14} /> Add a goal</Button></Link>} />
      <div className={pageBody}>
        <Tabs value={current ? String(current.id) : "all"} onChange={setTab}
          tabs={[{ id: "all", label: "Overall" }, ...goals.data.map((g) => ({ id: String(g.id), label: goalTab(g) }))]} />
        {current
          ? <GoalRoadmap key={current.id} goal={current} road={byGoal.get(current.id) ?? null} onChange={reload} onStopped={() => { setTab("all"); void reload(); }} />
          : <Overall goals={goals.data} byGoal={byGoal} overall={rms.data.overall} open={(id) => setTab(String(id))} />}
      </div>
    </div>
  );
}

function Overall({ goals, byGoal, overall, open }: { goals: Goal[]; byGoal: Map<number, Road>; overall: Roadmaps["overall"]; open: (id: number) => void }) {
  // the next few items from each roadmap, in date order
  const upNext = goals.flatMap((g) => {
    const r = byGoal.get(g.id);
    return r ? r.items.filter((i) => i.status !== "done").slice(0, 3).map((i) => ({ ...i, goal: g.label })) : [];
  }).sort((a, b) => a.date.localeCompare(b.date)).slice(0, 8);

  return (
    <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
      <div className="space-y-4">
      {overall.total > 0 && <Card className="px-5 py-4">
        <div className="mb-2 flex items-baseline justify-between text-sm">
          <span className="font-medium">Overall progress across all goals</span>
          <span className="text-slate-500">{overall.done} of {overall.total} items · <b className="text-slate-900">{pct(overall.ratio)}</b></span>
        </div>
        <Progress value={overall.ratio} label="Overall progress" />
      </Card>}

      <div className={`grid grid-cols-1 gap-4 ${goals.length > 1 ? "sm:grid-cols-2 lg:grid-cols-1 2xl:grid-cols-2" : ""}`}>
        {goals.map((g) => {
          const r = byGoal.get(g.id);
          const next = r?.items.find((i) => i.status !== "done");
          return (
            <Card key={g.id} className="flex flex-col">
              <CardBody className="flex flex-1 flex-col gap-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="truncate font-semibold">{g.label}</div>
                    <div className="text-xs text-slate-500">{ENTRY[g.entry_option] ?? g.entry_option}{r ? ` · ${r.daily_hours} h/day` : ""}</div>
                  </div>
                  {r ? <Badge tone={r.slip_days > 0 ? "amber" : "blue"}>{r.slip_days > 0 ? `${r.slip_days} d behind` : "On track"}</Badge> : <Badge>Diagnostic</Badge>}
                </div>
                {r ? (
                  <>
                    <div className="space-y-1">
                      <div className="flex justify-between text-xs text-slate-500"><span>{r.progress.done} of {r.progress.total} items</span><span>{pct(r.progress.ratio)}</span></div>
                      <Progress value={r.progress.ratio} label={`${g.label} progress`} />
                    </div>
                    {next && <div className="text-sm"><span className="text-xs text-slate-500">Next · {next.date}</span><div className="truncate font-medium">{next.title}</div></div>}
                  </>
                ) : <p className="text-sm text-slate-500">No roadmap yet: it is built from this goal's diagnostic.</p>}
                <div className="mt-auto flex gap-2 pt-1">
                  {r ? <Button size="sm" variant="outline" onClick={() => open(g.id)}>Open roadmap <ArrowRight size={14} /></Button>
                    : g.diagnostic?.status === "open" && <Link to={`/diagnostic/${g.diagnostic.session_id}`}><Button size="sm">Continue the diagnostic</Button></Link>}
                </div>
              </CardBody>
            </Card>
          );
        })}
      </div>
      </div>

      {upNext.length > 0 && (
        <Card>
          <CardHeader title="Up next across your goals" subtitle="The next items from every roadmap, by date." />
          <CardBody className="p-0">
            <ol className="divide-y divide-slate-100">
              {upNext.map((i) => (
                <li key={i.id} className="flex flex-wrap items-center justify-between gap-2 px-5 py-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2 text-sm font-medium">{i.title} <Badge tone={KIND_TONE[i.kind]}>{i.kind}</Badge>
                      {i.locked && <span className="inline-flex items-center gap-1 text-xs font-normal text-slate-500" data-testid="upnext-locked"><Lock size={11} aria-hidden /> read ahead · checks locked</span>}</div>
                    <div className="text-xs text-slate-500">{i.goal} · {i.date} · {i.est_hours} h</div>
                  </div>
                  {i.concept_id ? <Link to={`/studio/${i.concept_id}`}><Button size="sm" variant="outline">Learn</Button></Link>
                    : (i.kind === "assessment" || i.kind === "viva") && <Link to={`/assessment?tech=${i.technology_id}`}><Button size="sm" variant="outline">Open</Button></Link>}
                </li>
              ))}
            </ol>
          </CardBody>
        </Card>
      )}
    </div>
  );
}

function GoalRoadmap({ goal, road, onChange, onStopped }: { goal: Goal; road: Road | null; onChange: () => Promise<void>; onStopped: () => void }) {
  const toast = useToast();
  const navigate = useNavigate();
  const gaps = useApi<GapAnalysis>(`/api/goals/${goal.id}/gaps`, [goal.id]);
  const [busyItem, setBusyItem] = useState<number | null>(null);
  const [replanning, setReplanning] = useState(false);
  const [confirmStop, setConfirmStop] = useState(false);
  // Plan notes (bench-day fit, shared hours, added practice) pop up once per roadmap version and then stay hidden.
  const [tipsSeenFor, setTipsSeenFor] = useState<string | null>(null);
  const [tipsOpen, setTipsOpen] = useState(false);
  const currentTips = road && road.notes.length ? tipsKey(road) : null;
  if (currentTips !== tipsSeenFor) {
    setTipsSeenFor(currentTips);
    setTipsOpen(!!currentTips && !tipsDismissed(currentTips));
  }
  // closing is remembered, so the same tips do not pop up on every visit; the Plan tips button shows them again
  const showTips = (open: boolean) => { if (!open && currentTips) dismissTips(currentTips); setTipsOpen(open); };
  const [stopping, setStopping] = useState(false);

  // a topic is done only when its check is passed, without the AI tutor
  const takeCheck = async (id: number) => {
    void enterFullscreen(); // checks are proctored: full screen must start from this click
    setBusyItem(id);
    const out = await toast.run(() => api<{ id: number }>("/api/checks", { method: "POST", json: { item_id: id } }));
    setBusyItem(null);
    if (out) navigate(`/check/${out.id}`);
    else exitFullscreen();
  };
  const replan = async () => {
    setReplanning(true);
    const out = await toast.run(() => api(`/api/roadmap/regenerate?goal_id=${goal.id}`, { method: "POST" }), `${goal.label} roadmap re-planned from your latest evidence`);
    if (out !== undefined) await onChange();
    setReplanning(false);
  };
  const stop = async () => {
    setStopping(true);
    const out = await toast.run(() => api(`/api/goals/${goal.id}/stop`, { method: "POST" }), `Stopped ${goal.label}. You can resume it from the Learning Studio.`);
    setStopping(false);
    if (out) onStopped();
  };

  const nextId = road?.items.find((i) => i.status !== "done" && !i.locked && ["learn", "remediation", "checkpoint"].includes(i.kind))?.id;
  const sectionDone = (n: number) => road?.items.filter((x) => x.section === n && x.status === "done").length ?? 0;
  const sectionSize = (n: number) => road?.items.filter((x) => x.section === n).length ?? 0;
  const phases: Record<string, Item[]> = {};
  road?.items.forEach((i) => (phases[i.phase] ??= []).push(i));

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
      <div className="space-y-4 lg:col-span-2">
        <Card className="px-5 py-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="min-w-0">
              <div className="font-semibold">{goal.label}</div>
              <div className="text-xs text-slate-500">
                {ENTRY[goal.entry_option] ?? goal.entry_option}
                {road && ` · version ${road.version} · ${road.daily_hours} h/day · starts ${road.start_date}${road.deadline ? ` · bench deadline ${road.deadline}` : ""}`}
              </div>
            </div>
            {confirmStop ? (
              <div className="flex flex-wrap items-center gap-2 text-sm">
                <span>Stop this goal? Mastery and verified skills are kept.</span>
                <Button size="sm" variant="outline" onClick={() => setConfirmStop(false)}>Keep it</Button>
                <Button size="sm" variant="destructive" loading={stopping} onClick={stop}>Stop goal</Button>
              </div>
            ) : (
              <div className="flex gap-2">
                {road && road.notes.length > 0 && (
                  <Button size="sm" variant="ghost" onClick={() => showTips(!tipsOpen)} aria-expanded={tipsOpen} data-testid="plan-tips">
                    <Lightbulb size={14} aria-hidden /> Plan tips ({road.notes.length})
                  </Button>
                )}
                {road && <Button size="sm" variant="outline" loading={replanning} onClick={replan}>{!replanning && <RefreshCw size={14} />} Re-plan</Button>}
                <Button size="sm" variant="ghost" onClick={() => setConfirmStop(true)}><Square size={13} /> Stop</Button>
              </div>
            )}
          </div>
          {road && (
            <div className="mt-3">
              <div className="mb-1 flex justify-between text-xs text-slate-500"><span>{road.progress.done} of {road.progress.total} items</span><b className="text-slate-900">{pct(road.progress.ratio)}</b></div>
              <Progress value={road.progress.ratio} label={`${goal.label} progress`} />
            </div>
          )}
        </Card>

        {!road && (
          <Empty icon={<CalendarDays size={24} />} action={goal.diagnostic?.status === "open" ? <Link to={`/diagnostic/${goal.diagnostic.session_id}`}><Button>Continue the diagnostic</Button></Link> : undefined}>
            This goal has no roadmap yet. It is built from the diagnostic, so you only study what you do not know.
          </Empty>
        )}
        {road && road.notes.length > 0 && <PlanTips notes={road.notes} open={tipsOpen} onOpenChange={showTips} />}
        {Object.entries(phases).map(([phase, items]) => {
          const done = items.filter((i) => i.status === "done").length;
          return (
            <Card key={phase}>
              <CardHeader title={phase} subtitle={`${done} of ${items.length} done`} />
              <CardBody className="p-0">
                <ol className="divide-y divide-slate-100">
                  {items.map((i, idx) => {
                    const isDone = i.status === "done";
                    const newSection = i.section != null && i.section !== items[idx - 1]?.section;
                    return (
                      <Fragment key={i.id}>
                      {newSection && (
                        <li className="flex items-center gap-2 bg-slate-50 px-5 py-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500" data-testid="roadmap-section">
                          {i.locked && <Lock size={12} aria-hidden />} Section {i.section}
                          <span className="font-normal normal-case tracking-normal">· {sectionDone(i.section!)} of {sectionSize(i.section!)} done{i.locked ? " · checks unlock after the checkpoint before it; you can read ahead" : ""}</span>
                        </li>
                      )}
                      <li className={cn("flex flex-col gap-2 px-5 py-3 sm:flex-row sm:items-center sm:gap-3", isDone && "bg-slate-50/60", i.locked && "opacity-60")}>
                        <div className="flex min-w-0 flex-1 items-start gap-3">
                          {isDone ? <CheckCircle2 className="mt-0.5 shrink-0 text-emerald-500" size={18} aria-label="Done" /> : <Circle className="mt-0.5 shrink-0 text-slate-300" size={18} aria-label="To do" />}
                          <div className="min-w-0">
                            <div className={cn("flex flex-wrap items-center gap-2 text-sm font-medium", isDone && "text-slate-500 line-through decoration-slate-300")}>
                              {i.title} <Badge tone={KIND_TONE[i.kind]}>{i.kind}</Badge>
                            </div>
                            <div className="mt-0.5 flex flex-wrap items-center gap-x-3 text-xs text-slate-500">
                              <span>Week {i.week} · {i.date}</span>
                              <span className="flex items-center gap-1"><Clock size={11} aria-hidden /> {i.est_hours} h</span>
                              <span>{i.reason}</span>
                            </div>
                          </div>
                        </div>
                        {!isDone && (
                          <div className="flex shrink-0 gap-2 pl-7 sm:pl-0">
                            {i.concept_id && <Link to={`/studio/${i.concept_id}`}><Button size="sm" variant="outline">Learn</Button></Link>}
                            {(i.kind === "assessment" || i.kind === "viva") && <Link to={`/assessment?tech=${i.technology_id}`}><Button size="sm" variant="outline">Open</Button></Link>}
                            {(i.kind === "learn" || i.kind === "remediation" || i.kind === "checkpoint") && (
                              <Button size="sm" variant={i.id === nextId ? "default" : "outline"} data-testid="take-check" title="Answer a short check on your own to mark this done"
                                loading={busyItem === i.id} disabled={busyItem != null || i.locked}
                                onClick={() => takeCheck(i.id)}>{i.locked ? <Lock size={14} /> : <ClipboardCheck size={14} />} {i.kind === "checkpoint" ? "Take checkpoint" : "Take check"}</Button>
                            )}
                          </div>
                        )}
                      </li>
                      </Fragment>
                    );
                  })}
                </ol>
              </CardBody>
            </Card>
          );
        })}
      </div>
      <div className="space-y-4">
        <Card>
          <CardHeader title="Gap analysis" subtitle={`What ${goal.label} needs, by technology`} />
          <CardBody className="space-y-3">
            <ErrorNote error={gaps.error} onRetry={gaps.reload} />
            {gaps.loading && !gaps.data && [0, 1].map((k) => <Skeleton key={k} className="h-8" />)}
            {gaps.data?.technologies.map((t) => (
              <div key={t.technology_id}>
                <div className="mb-1 flex justify-between text-sm">
                  <span>{t.name} <span className="text-slate-500">· needs L{t.required_level}</span></span>
                  <span className="tabular-nums text-slate-600">{t.mastered_concepts}/{t.required_concepts}</span>
                </div>
                <Progress value={t.coverage} label={`${t.name} coverage`} />
              </div>
            ))}
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Concept gaps" subtitle="What you will be taught, and why" />
          <CardBody className="max-h-96 space-y-3 overflow-auto text-sm">
            {gaps.data?.concept_gaps.length === 0 && <div className="text-slate-500">No concept gaps left.</div>}
            {gaps.data?.concept_gaps.map((c) => (
              <div key={c.concept_id}>
                <div className="font-medium">{c.name}</div>
                <div className="text-xs text-slate-500">{c.reason}{c.is_prerequisite_outside_goal ? " · missing prerequisite" : ""}</div>
              </div>
            ))}
          </CardBody>
        </Card>
      </div>
    </div>
  );
}

const TIPS_STORE = "talentpath.roadmap.tips";
/** One key per roadmap and its notes: a re-plan or a new note shows the pop-up again. */
function tipsKey(road: Road) {
  return `${road.id}:${road.version}:${road.notes.join("|").length}`;
}
function tipsDismissed(key: string) {
  try { return (JSON.parse(localStorage.getItem(TIPS_STORE) ?? "[]") as string[]).includes(key); } catch { return false; }
}
function dismissTips(key: string) {
  try {
    const seen = (JSON.parse(localStorage.getItem(TIPS_STORE) ?? "[]") as string[]).filter((k) => k !== key);
    localStorage.setItem(TIPS_STORE, JSON.stringify([...seen, key].slice(-50)));
  } catch { /* storage unavailable: it simply shows again next time */ }
}

/** The plan's notes as a small pop-up in the corner instead of boxes above the roadmap. */
function PlanTips({ notes, open, onOpenChange }: { notes: string[]; open: boolean; onOpenChange: (open: boolean) => void }) {
  if (!open) return null;
  return (
    <div role="status" data-testid="plan-tips-popup"
         className="fixed bottom-4 right-4 z-40 w-[min(24rem,calc(100vw-2rem))] rounded-xl border border-slate-200 bg-surface p-4 shadow-lg">
      <div className="flex items-start gap-3">
        <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-amber-100 text-amber-700"><Lightbulb size={15} aria-hidden /></span>
        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="text-sm font-semibold text-slate-900">Plan tips</div>
          {notes.map((n, i) => <p key={i} className="text-sm text-slate-600">{n}</p>)}
        </div>
        <Button variant="ghost" size="icon" className="-mr-2 -mt-2 shrink-0" aria-label="Hide plan tips"
                onClick={() => onOpenChange(false)}>
          <X size={16} />
        </Button>
      </div>
    </div>
  );
}
