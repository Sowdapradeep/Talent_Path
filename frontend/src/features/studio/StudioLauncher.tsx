import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Briefcase, CheckCircle2, Clock, Compass, Layers, RotateCcw, Sparkles } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { useToast } from "@/components/toast";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, Empty, LoadState, Progress, Skeleton, type Tone } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useApi } from "@/lib/auth";
import { timeAgo } from "@/lib/topics";

type Topic = { concept_id: string; name: string; technology?: string | null };
type Track = {
  technology_id: string; name: string; category: string | null; done: number; total: number; ratio: number;
  mastery: number | null; status: "done" | "in_progress" | "not_started"; next: Topic | null;
};
type Goal = { id: number; label: string; entry_option: string; role: { id: string; name: string } | null; technology_ids?: string[]; started_at: string };
type RoadmapBlock = { id: number; daily_hours: number; progress: { done: number; total: number; ratio: number }; next: Topic | null; tracks: Track[] };
type GoalInProgress = Goal & { diagnostic: { session_id: number; status: string } | null; roadmap: RoadmapBlock | null };
type Overview = {
  goals: GoalInProgress[];
  daily_hours: number;
  recent: { concept_id: string; name: string; technology: string | null; last_at: string; state: string; score: number | null }[];
  earlier: Goal[];
};

const ENTRY: Record<string, { label: string; icon: typeof Briefcase }> = {
  role: { label: "Career role", icon: Briefcase },
  technology: { label: "Technology stack", icon: Layers },
  recommendation: { label: "AI recommendation", icon: Sparkles },
};
const STATE_TONE: Record<string, Tone> = { mastered: "green", partial: "amber", not_understood: "red" };
const TRACK_STATUS: Record<Track["status"], { label: string; tone: Tone }> = {
  in_progress: { label: "In progress", tone: "blue" },
  not_started: { label: "Not started", tone: "slate" },
  done: { label: "Complete", tone: "green" },
};
const pct = (v: number) => `${Math.round(v * 100)}%`;
const studio = (id: string) => `/studio/${encodeURIComponent(id)}`;

/** "Learning Studio" in the sidebar: shows what is in progress, and the learner chooses what to continue. */
export default function StudioLauncher() {
  const data = useApi<Overview>("/api/studio/overview");
  return (
    <div>
      <PageHeader title="Learning Studio" subtitle="Pick up where you left off, or open any topic with Ctrl + K." />
      <div className={pageBody}>
        <LoadState state={data} skeleton={<div className="space-y-6"><Skeleton className="h-40 rounded-xl" /><div className="grid gap-4 md:grid-cols-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-40 rounded-xl" />)}</div></div>}>
          {(o) => <Home o={o} reload={data.reload} />}
        </LoadState>
      </div>
    </div>
  );
}

function Home({ o, reload }: { o: Overview; reload: () => unknown }) {
  const shared = o.goals.filter((g) => g.roadmap).length > 1;
  // a technology needed by two goals is one stack: show it once, under the first goal that needs it
  // a stack that is itself a goal is shown by its goal card, never again under a role
  const seen = new Set<string>(o.goals.filter((g) => g.entry_option === "technology").flatMap((g) => g.technology_ids ?? []));
  const tracksOf = (g: GoalInProgress) => (g.roadmap?.tracks ?? []).filter((t) =>
    !seen.has(t.technology_id) && seen.add(t.technology_id));
  const sides = [
    { key: "stacks", title: "Technology stacks", icon: Layers, goals: o.goals.filter((g) => g.entry_option === "technology"),
      empty: "No technology stack in progress.", add: "Add a stack", to: "/start?tab=technology" },
    { key: "roles", title: "Career roles", icon: Briefcase, goals: o.goals.filter((g) => g.entry_option !== "technology"),
      empty: "No career role in progress. A role combines several stacks into one roadmap.", add: "Add a role", to: "/start?tab=role" },
  ].map((side) => ({ ...side, rows: side.goals.map((g) => ({ g, tracks: tracksOf(g) })) }));

  const card = (g: GoalInProgress) => (
    <GoalCard key={g.id} goal={g} road={g.roadmap} diagnostic={g.diagnostic}
      kicker={g.roadmap ? "In progress" : "Diagnostic first"}
      note={shared && g.roadmap ? `${g.roadmap.daily_hours} h of your ${o.daily_hours} h/day goes to this goal.` : undefined} />
  );

  return (
    <div className="space-y-8">
      {o.goals.length === 0 ? (
        <Empty icon={<Compass size={24} />} action={<Link to="/start"><Button>Choose a goal</Button></Link>}>
          You have no goal in progress. Choose a career role, a technology stack or an AI recommendation to get a roadmap{o.earlier.length ? ", or resume a stopped goal below" : ""}.
        </Empty>
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-2">
          {sides.map((side) => (
            <section key={side.key} aria-labelledby={side.key} className="space-y-3">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h2 id={side.key} className="flex items-center gap-2 text-sm font-semibold uppercase tracking-wide text-slate-500">
                  <side.icon size={14} aria-hidden /> {side.title} · {side.goals.length}
                </h2>
                <Link to={side.to} className="text-sm text-brand-600 hover:underline">+ {side.add}</Link>
              </div>
              {side.rows.length === 0 && (
                <Card><CardBody className="text-sm text-slate-500">{side.empty}</CardBody></Card>
              )}
              {side.rows.map(({ g, tracks }) => (
                <div key={g.id} className="space-y-3">
                  {card(g)}
                  {tracks.length > 0 && (
                    <div className={`grid gap-3 ${tracks.length > 1 ? "sm:grid-cols-2" : ""}`}>
                      {tracks.map((t) => <TrackCard key={t.technology_id} t={t} />)}
                    </div>
                  )}
                </div>
              ))}
            </section>
          ))}
        </div>
      )}
      {(o.recent.length > 0 || o.earlier.length > 0) && (
        <div className="grid items-start gap-6 lg:grid-cols-2">
          {o.recent.length > 0 && (
            <section aria-labelledby="recent" className="space-y-3">
              <h2 id="recent" className="text-sm font-semibold uppercase tracking-wide text-slate-500">Recently studied</h2>
              <Card>
                <CardBody className="divide-y divide-slate-100 p-0">
                  {o.recent.map((r) => (
                    <div key={r.concept_id} className="flex items-center justify-between gap-3 px-4 py-3">
                      <div className="min-w-0">
                        <div className="truncate font-medium" title={r.name}>{r.name}</div>
                        <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-500">
                          {r.technology && <span>{r.technology}</span>}
                          <Badge tone={STATE_TONE[r.state] ?? "slate"}>{r.state === "unknown" ? "no evidence yet" : r.state.replace("_", " ")}</Badge>
                          <span className="flex items-center gap-1"><Clock size={12} />{timeAgo(r.last_at)}</span>
                        </div>
                      </div>
                      <Link to={studio(r.concept_id)} aria-label={`Open ${r.name}`}><Button size="sm" variant="outline">Open</Button></Link>
                    </div>
                  ))}
                </CardBody>
              </Card>
            </section>
          )}
          {o.earlier.length > 0 && <EarlierGoals goals={o.earlier} reload={reload} />}
        </div>
      )}
    </div>
  );
}

function GoalCard({ goal, kicker, road, diagnostic, note }: {
  goal: Goal; kicker: string; road: RoadmapBlock | null; diagnostic?: { session_id: number; status: string } | null; note?: string;
}) {
  const entry = ENTRY[goal.entry_option] ?? ENTRY.technology;
  const Icon = entry.icon;
  const diagOpen = diagnostic && diagnostic.status === "open";
  return (
    <Card className="flex h-full flex-col">
      <div className="flex flex-1 flex-col gap-4 p-5 sm:p-6">
        <div className="min-w-0 space-y-3">
          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
            <span className="font-semibold uppercase tracking-wide">{kicker}</span>
            <Badge tone="blue"><Icon size={12} /> {entry.label}</Badge>
            <span>started {timeAgo(goal.started_at)}</span>
          </div>
          <h2 className="font-heading text-xl font-bold sm:text-2xl">{goal.label}</h2>
          {road ? (
            <div className="max-w-md space-y-1">
              <div className="flex justify-between gap-4 text-xs text-slate-500"><span>Roadmap</span><span>{road.progress.done} of {road.progress.total} done · {pct(road.progress.ratio)}</span></div>
              <Progress value={road.progress.ratio} label={`${goal.label} roadmap progress`} />
            </div>
          ) : <p className="text-sm text-slate-500">No roadmap yet. {diagOpen ? "Finish the diagnostic" : "Take the diagnostic"} and your roadmap is built from what it finds.</p>}
          {note && <p className="text-sm text-slate-500">{note}</p>}
        </div>
        <div className="mt-auto flex flex-wrap items-end justify-between gap-3 border-t border-slate-100 pt-4">
          {road?.next ? (
            <>
              <div className="min-w-0">
                <div className="text-xs text-slate-500">Next topic</div>
                <div className="font-medium">{road.next.name}{road.next.technology ? <span className="text-slate-500"> · {road.next.technology}</span> : null}</div>
              </div>
              <Link to={studio(road.next.concept_id)} className="inline-block" data-testid="studio-continue" aria-label={`Continue ${goal.label}: ${road.next.name}`}>
                <Button>Continue <ArrowRight size={16} /></Button>
              </Link>
            </>
          ) : road ? (
            <>
              <div className="flex items-center gap-1 font-medium text-emerald-700"><CheckCircle2 size={16} /> Every topic is done</div>
              <Link to="/assessment" className="inline-block"><Button>Take the assessment</Button></Link>
            </>
          ) : (
            <Link to={diagOpen ? `/diagnostic/${diagnostic!.session_id}` : "/roadmap"} className="ml-auto inline-block">
              <Button>{diagOpen ? "Continue the diagnostic" : "Go to the roadmap"}</Button>
            </Link>
          )}
        </div>
      </div>
    </Card>
  );
}

function TrackCard({ t, goal }: { t: Track; goal?: string }) {
  const s = TRACK_STATUS[t.status];
  return (
    <Card className="flex flex-col">
      <CardBody className="flex flex-1 flex-col gap-3">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="truncate font-semibold">{t.name}</div>
            <div className="text-xs text-slate-500">{[t.category, goal && `for ${goal}`].filter(Boolean).join(" · ")}</div>
          </div>
          <Badge tone={s.tone}>{s.label}</Badge>
        </div>
        <div className="space-y-1">
          <div className="flex justify-between text-xs text-slate-500"><span>{t.done} of {t.total} topics</span><span>{pct(t.ratio)}</span></div>
          <Progress value={t.ratio} label={`${t.name} progress`} />
        </div>
        <div className="text-xs text-slate-500">Mastery {t.mastery == null ? "not measured yet" : pct(t.mastery)}</div>
        {t.next && (
          <div className="mt-auto flex items-center justify-between gap-2 border-t border-slate-100 pt-3">
            <div className="min-w-0 text-sm">
              <div className="text-xs text-slate-500">{t.status === "done" ? "Review" : "Next"}</div>
              <div className="truncate font-medium" title={t.next.name}>{t.next.name}</div>
            </div>
            <Link to={studio(t.next.concept_id)} aria-label={`Continue ${t.name}: ${t.next.name}`}>
              <Button size="sm" variant={t.status === "done" ? "outline" : "default"}>{t.status === "done" ? "Review" : t.status === "not_started" ? "Start" : "Continue"}</Button>
            </Link>
          </div>
        )}
      </CardBody>
    </Card>
  );
}

function EarlierGoals({ goals, reload }: { goals: Goal[]; reload: () => unknown }) {
  const toast = useToast();
  const navigate = useNavigate();
  const [busy, setBusy] = useState<number | null>(null);
  const resume = async (g: Goal) => {
    setBusy(g.id);
    const out = await toast.run(() => api<Overview>("/api/studio/resume", { method: "POST", json: { goal_id: g.id } }), `Resumed ${g.label}. Your roadmap was rebuilt from your current mastery.`);
    setBusy(null);
    if (!out) return;
    const next = out.goals.find((x) => x.id === g.id)?.roadmap?.next;
    if (next) navigate(studio(next.concept_id));
    else void reload();
  };
  return (
    <section aria-labelledby="earlier" className="space-y-3">
    <h2 id="earlier" className="text-sm font-semibold uppercase tracking-wide text-slate-500">Stopped goals</h2>
    <Card>
      <p className="border-b border-slate-100 px-4 py-2.5 text-xs text-slate-500">Resume one to learn it alongside your other goals; what you have mastered is kept.</p>
      <CardBody className="divide-y divide-slate-100 p-0">
        {goals.map((g) => {
          const entry = ENTRY[g.entry_option] ?? ENTRY.technology;
          const Icon = entry.icon;
          return (
            <div key={g.id} className="flex items-center justify-between gap-3 px-4 py-3">
              <div className="min-w-0">
                <div className="truncate font-medium">{g.label}</div>
                <div className="flex items-center gap-1 text-xs text-slate-500"><Icon size={12} /> {entry.label} · started {timeAgo(g.started_at)}</div>
              </div>
              <Button size="sm" variant="outline" loading={busy === g.id} disabled={busy !== null} onClick={() => resume(g)}>
                {busy !== g.id && <RotateCcw size={14} />} Resume
              </Button>
            </div>
          );
        })}
      </CardBody>
    </Card>
    </section>
  );
}
