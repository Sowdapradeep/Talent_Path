import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Activity, ArrowRight, BrainCircuit, CheckCircle2, Map as MapIcon, ShieldCheck, TriangleAlert } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { barProps, ChartFrame, gridProps, useSeries, STATUS, tooltipProps, xAxisProps, yAxisProps } from "@/components/charts";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, Empty, ErrorNote, Progress, Skeleton, Stat, SyntheticBanner } from "@/components/ui/primitives";
import { levelName } from "@/lib/api";
import { useApi, useAuth } from "@/lib/auth";
import { agentName, describeEvent, timeAgo } from "@/lib/topics";
import { pct } from "@/lib/utils";

const STATES = [
  { key: "mastered", label: "Mastered", color: STATUS.good },
  { key: "partial", label: "Partly understood", color: STATUS.warning },
  { key: "not_understood", label: "Not yet understood", color: STATUS.critical },
] as const;

export default function DashboardPage() {
  const { user } = useAuth();
  const goal = useApi<any>("/api/goals/active");
  const roadmap = useApi<any>(goal.data ? "/api/roadmap" : null, [goal.data?.id]);
  const analytics = useApi<any>("/api/analytics/me");
  const activity = useApi<any[]>("/api/me/agent-activity");
  const next = roadmap.data?.items.find((i: any) => i.status !== "done");
  const a = analytics.data;
  const firstLoad = analytics.loading && !a;
  const hasGoal = goal.data != null;

  return (
    <div>
      <PageHeader title={`Welcome, ${user?.name}`} subtitle="Your personal learning dashboard: the same engine for every role." />
      <div className={pageBody}>
        {user?.is_synthetic && <SyntheticBanner />}
        <ErrorNote error={analytics.error} onRetry={analytics.reload} />
        <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
          <Stat label="Roadmap progress" icon={<MapIcon size={16} />} loading={goal.loading && !goal.data} value={pct(roadmap.data?.progress.ratio)}
                hint={roadmap.data ? `${roadmap.data.progress.done} of ${roadmap.data.progress.total} items` : "No roadmap yet"} />
          <Stat label="Mastered concepts" icon={<CheckCircle2 size={16} />} loading={firstLoad} value={a?.concept_states?.mastered ?? 0} />
          <Stat label="Weak concepts" icon={<TriangleAlert size={16} />} loading={firstLoad} value={a?.weak_concepts?.length ?? 0} hint="Detected from evidence" />
          <Stat label="Verified technologies" icon={<ShieldCheck size={16} />} loading={firstLoad} value={a?.verified?.filter((v: any) => v.met).length ?? 0} />
        </div>

        <div className="grid gap-6 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader title="Continue learning"
              subtitle={hasGoal ? `Goal: ${goal.data.label ?? goal.data.role_id ?? goal.data.technology_ids.join(", ")} · ${({ role: "career role", technology: "technology stack", recommendation: "AI recommendation" } as Record<string, string>)[goal.data.entry_option] ?? goal.data.entry_option}` : undefined} />
            <CardBody>
              {goal.loading && !goal.data && <Skeleton className="h-24" />}
              {!goal.loading && !hasGoal && (
                <Empty icon={<BrainCircuit size={24} />} action={<Link to="/start"><Button>Choose a goal <ArrowRight size={14} /></Button></Link>}>
                  You have no learning goal yet. Choose a role, a technology, or get AI recommendations.
                </Empty>
              )}
              {goal.data?.diagnostic?.status === "open" && (
                <div className="flex flex-col gap-3 rounded-lg bg-brand-50 p-4 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <div className="font-medium">Your diagnostic assessment is ready</div>
                    <div className="text-sm text-slate-600">Your claims decide what we assess; your answers decide what we teach.</div>
                  </div>
                  <Link to={`/diagnostic/${goal.data.diagnostic.session_id}`}><Button>Start diagnostic</Button></Link>
                </div>
              )}
              {roadmap.data && (
                <div className="space-y-3">
                  <div className="flex items-center gap-3">
                    <Progress value={roadmap.data.progress.ratio} label="Roadmap progress" />
                    <span className="shrink-0 text-sm font-medium">{pct(roadmap.data.progress.ratio)}</span>
                  </div>
                  {roadmap.data.slip_days > 0 && <Badge tone="amber"><TriangleAlert size={12} /> {roadmap.data.slip_days} days behind plan</Badge>}
                  {next ? (
                    <div className="flex flex-col gap-3 rounded-lg border border-slate-200 p-4 sm:flex-row sm:items-center sm:justify-between">
                      <div className="min-w-0">
                        <div className="text-xs uppercase tracking-wide text-slate-400">Next · {next.phase} · {next.kind}</div>
                        <div className="font-medium">{next.title}</div>
                        <div className="text-sm text-slate-500">{next.reason}</div>
                      </div>
                      {next.concept_id ? (
                        <Link to={`/studio/${next.concept_id}`} className="shrink-0"><Button>Open Studio</Button></Link>
                      ) : (
                        <Link to={`/assessment?tech=${next.technology_id}`} className="shrink-0"><Button>Go</Button></Link>
                      )}
                    </div>
                  ) : (
                    <div className="rounded-lg bg-emerald-50 p-4 text-sm text-emerald-800">Every roadmap item is done. Verify your competency under Assessment & viva.</div>
                  )}
                </div>
              )}
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Concept mastery" subtitle="From assessed evidence" />
            <CardBody>{firstLoad ? <Skeleton className="h-24" /> : <MasteryBreakdown states={a?.concept_states ?? {}} />}</CardBody>
          </Card>
        </div>

        <div className="grid gap-6 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader title="Learning activity" subtitle="Evidence recorded per day: answers, code runs, quizzes" />
            <CardBody>
              {firstLoad ? <Skeleton className="h-56" /> : <ActivityChart rows={a?.activity_by_day ?? []} />}
            </CardBody>
          </Card>
          <Card>
            <CardHeader title={<span className="flex items-center gap-2"><Activity size={16} /> Agent activity</span>} subtitle="What the seven agents did for you" />
            <CardBody className="max-h-72 overflow-auto p-0">
              {activity.loading && !activity.data && <div className="space-y-2 p-5">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-8" />)}</div>}
              {activity.data?.length === 0 && <div className="p-5 text-sm text-slate-500">No agent events yet. They appear as you learn.</div>}
              <ol className="divide-y divide-slate-100">
                {(activity.data ?? []).slice(0, 25).map((e, i) => (
                  <li key={i} className="px-5 py-2.5 text-sm">
                    <div>{describeEvent(e.topic, e.payload)}</div>
                    <div className="mt-0.5 flex justify-between gap-2 text-xs text-slate-400">
                      <span>{agentName(e.source)}</span>
                      <time dateTime={e.at} title={e.at}>{timeAgo(e.at)}</time>
                    </div>
                  </li>
                ))}
              </ol>
            </CardBody>
          </Card>
        </div>

        {a?.verified?.length > 0 && (
          <Card>
            <CardHeader title="Verified competencies" action={<Link to="/profile" className="text-sm text-brand-600 hover:underline">Full profile</Link>} />
            <CardBody className="flex flex-wrap gap-2">
              {a.verified.map((v: any) => (
                <Badge key={v.technology_id} tone={v.met ? "green" : "amber"}>
                  {v.technology_id}: {v.met ? `L${v.level} ${levelName[v.level]}` : "not yet verified"}
                </Badge>
              ))}
            </CardBody>
          </Card>
        )}
      </div>
    </div>
  );
}

/** One stacked bar of concept states, with a labelled legend so colour never carries meaning alone. */
function MasteryBreakdown({ states }: { states: Record<string, number> }) {
  const total = STATES.reduce((s, x) => s + (states[x.key] ?? 0), 0);
  if (total === 0) return <div className="text-sm text-slate-500">No concepts assessed yet. Finish a diagnostic to see your mastery.</div>;
  return (
    <div className="space-y-4">
      <div className="text-3xl font-semibold">{pct((states.mastered ?? 0) / total)} <span className="text-sm font-normal text-slate-500">mastered</span></div>
      <div className="flex h-3 w-full gap-0.5 overflow-hidden rounded-full" role="img"
           aria-label={STATES.map((s) => `${s.label}: ${states[s.key] ?? 0}`).join(", ")}>
        {STATES.filter((s) => states[s.key]).map((s) => (
          <div key={s.key} style={{ width: `${((states[s.key] ?? 0) / total) * 100}%`, background: s.color }} />
        ))}
      </div>
      <ul className="space-y-1.5 text-sm">
        {STATES.map((s) => (
          <li key={s.key} className="flex items-center justify-between">
            <span className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full" style={{ background: s.color }} aria-hidden />{s.label}</span>
            <span className="tabular-nums text-slate-600">{states[s.key] ?? 0}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function ActivityChart({ rows }: { rows: { date: string; events: number }[] }) {
  const series = useSeries();
  // Last 14 days, with empty days shown as zero so gaps are honest.
  const byDay = new Map(rows.map((r) => [r.date, r.events]));
  const days = Array.from({ length: 14 }, (_, i) => {
    const d = new Date();
    d.setDate(d.getDate() - (13 - i));
    const key = d.toISOString().slice(0, 10);
    return { date: key, label: d.toLocaleDateString(undefined, { day: "numeric", month: "short" }), events: byDay.get(key) ?? 0 };
  });
  const total = days.reduce((s, d) => s + d.events, 0);
  return (
    <ChartFrame label={`Learning events per day over the last 14 days, ${total} in total`} empty={total === 0} height="h-56">
      <ResponsiveContainer>
        <BarChart data={days} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
          <CartesianGrid {...gridProps} />
          <XAxis dataKey="label" {...xAxisProps} interval="preserveStartEnd" minTickGap={12} />
          <YAxis {...yAxisProps} allowDecimals={false} />
          <Tooltip {...tooltipProps} formatter={(v: number) => [v, "events"]} />
          <Bar dataKey="events" fill={series[0]} {...barProps} />
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}
