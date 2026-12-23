import { useState } from "react";
import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { CheckCircle2, Search } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { ChartFrame } from "@/components/charts";
import { barProps, gridProps, pctAxis, pctTooltip, useSeries, xAxisProps } from "@/components/chartOptions";
import { useToast } from "@/components/toast";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, Empty, ErrorNote, Input, Select, Skeleton, Stat } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useApi, useAuth } from "@/lib/auth";
import { pct } from "@/lib/utils";
import { formatDateTime } from "@/lib/dates";
import type { CollegeAnalytics, Escalation, ManagedCollege, StudentSummary } from "@/types/monitoring";

/** one bar per row, labelled by dataKey (department or technology) */
function MasteryChart<R extends { avg_mastery: number | null }>({ data, dataKey, label }: { data: R[]; dataKey: keyof R & string; label: string }) {
  const series = useSeries();
  return (
    <ChartFrame label={`${label}: ${data.map((r) => `${String(r[dataKey])} ${pct(r.avg_mastery)}`).join(", ")}`} empty={data.length === 0} height="h-60">
      <ResponsiveContainer>
        <BarChart data={data} margin={{ top: 20, right: 8, left: -8, bottom: 0 }}>
          <CartesianGrid {...gridProps} />
          <XAxis dataKey={dataKey} {...xAxisProps} />
          <YAxis {...pctAxis} />
          <Tooltip {...pctTooltip} />
          <Bar dataKey="avg_mastery" name="average mastery" fill={series[0]} {...barProps}>
            <LabelList dataKey="avg_mastery" position="top" formatter={(v: number) => pct(v)} style={{ fontSize: 11 }} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

export default function CollegePage() {
  const { user } = useAuth();
  const isManager = user?.role === "manager";
  const managerColleges = useApi<ManagedCollege[]>(isManager ? "/api/manager/colleges" : null);
  const [picked, setPicked] = useState<number | null>(null);
  const [query, setQuery] = useState("");
  const [onlyGuidance, setOnlyGuidance] = useState(false);
  const collegeId = user?.role === "mentor" ? user.college_id : picked ?? managerColleges.data?.[0]?.id ?? null;
  const analytics = useApi<CollegeAnalytics>(collegeId ? `/api/college/analytics/${collegeId}` : null, [collegeId]);
  const students = useApi<StudentSummary[]>("/api/college/students");
  const escalations = useApi<Escalation[]>("/api/college/escalations");
  const a = analytics.data;

  const q = query.trim().toLowerCase();
  const rows = (students.data ?? [])
    .filter((s) => !collegeId || s.college_id === collegeId)
    .filter((s) => !onlyGuidance || s.needs_guidance)
    .filter((s) => !q || [s.name, s.department, s.career_goal].some((v) => String(v ?? "").toLowerCase().includes(q)));
  const openEscalations = (escalations.data ?? []).filter((e) => e.status === "open").length;

  return (
    <div>
      <PageHeader title={isManager ? "College monitoring (authorized colleges)" : "College monitoring"}
        subtitle={isManager ? "You can only see colleges you are authorized for." : "You can only see students of your own college."}
        action={isManager && (
          <Select aria-label="College" value={collegeId ?? ""} onChange={(e) => setPicked(Number(e.target.value))}>
            {managerColleges.data?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </Select>
        )} />
      <div className={pageBody}>
        <ErrorNote error={analytics.error ?? managerColleges.error} onRetry={managerColleges.error ? managerColleges.reload : analytics.reload} />
        {/* without a college there is nothing to load: say so instead of showing skeletons forever */}
        {!collegeId && !managerColleges.loading && !managerColleges.error && (
          <Empty>{isManager ? "No college is assigned to you yet. Ask your administrator to give you access to a college." : "Your account is not linked to a college yet. Ask your administrator."}</Empty>
        )}
        <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4">
          <Stat label="Students" loading={!a} value={a?.students} hint={a?.college.name} />
          <Stat label="Average mastery" loading={!a} value={pct(a?.avg_mastery)} />
          <Stat label="Campus-to-corporate ready" loading={!a} value={a?.campus_to_corporate_ready} hint="At least one verified technology" />
          <Stat label="Need guidance" loading={!a} value={a?.needs_guidance.length} />
        </div>
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader title="Average mastery by department" />
            <CardBody>{a ? <MasteryChart data={a.departments} dataKey="department" label="Average mastery by department" /> : <Skeleton className="h-60" />}</CardBody>
          </Card>
          <Card>
            <CardHeader title="Average mastery by technology" />
            <CardBody>{a ? <MasteryChart data={a.technology_mastery} dataKey="technology_id" label="Average mastery by technology" /> : <Skeleton className="h-60" />}</CardBody>
          </Card>
        </div>
        <Card>
          <CardHeader title={<span className="flex items-center gap-2">Escalations from the Coach Agent {openEscalations > 0 && <Badge tone="red">{openEscalations} open</Badge>}</span>}
            subtitle="Students who still struggle after three different teaching strategies" />
          <CardBody className="space-y-3">
            <ErrorNote error={escalations.error} onRetry={escalations.reload} />
            {escalations.data?.length === 0 && <Empty icon={<CheckCircle2 size={22} />}>No escalations. Every student is progressing with the agents' help.</Empty>}
            {escalations.data?.map((e) => <EscalationRow key={e.id} e={e} onDone={escalations.reload} />)}
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Students" subtitle={students.data ? `${rows.length} shown` : undefined} action={
            <div className="flex w-full flex-wrap items-center gap-3 sm:w-auto">
              <label className="flex items-center gap-1.5 text-sm text-slate-600">
                <input type="checkbox" className="accent-brand-600" checked={onlyGuidance} onChange={(e) => setOnlyGuidance(e.target.checked)} /> Needs guidance only
              </label>
              <div className="relative w-full sm:w-56">
                <Search size={14} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500" aria-hidden />
                <Input className="pl-8" placeholder="Search name, department, goal" aria-label="Search students" value={query} onChange={(e) => setQuery(e.target.value)} />
              </div>
            </div>
          } />
          <CardBody className="p-0">
            <ErrorNote error={students.error} onRetry={students.reload} />
            <div className="overflow-x-auto">
              <table className="w-full min-w-[880px] text-sm">
                <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-5 py-2.5 font-medium">Name</th><th className="px-3 font-medium">Last sign-in</th><th className="px-3 font-medium">Dept</th><th className="px-3 font-medium">Goal</th>
                    <th className="px-3 text-right font-medium">Mastery</th><th className="px-3 text-right font-medium">Roadmap</th><th className="px-3 font-medium">Verified</th><th className="px-5" />
                  </tr>
                </thead>
                <tbody>
                  {students.loading && !students.data && [0, 1, 2].map((i) => <tr key={i}><td colSpan={8} className="px-5 py-2"><Skeleton className="h-6" /></td></tr>)}
                  {students.data && rows.length === 0 && <tr><td colSpan={8} className="px-5 py-6 text-center text-slate-500">No students match.</td></tr>}
                  {rows.map((s) => (
                    <tr key={s.user_id} className="border-t border-slate-100 hover:bg-slate-50/70">
                      <td className="px-5 py-2.5"><span className="font-medium">{s.name}</span> {s.needs_guidance && <Badge tone="amber">needs guidance</Badge>}</td>
                      <td className="whitespace-nowrap px-3 text-slate-600" data-testid="student-last-login">{s.last_login ? formatDateTime(s.last_login) : "Not signed in yet"}</td>
                      <td className="px-3">{s.department}</td>
                      <td className="px-3 text-slate-600">{s.career_goal}</td>
                      <td className="px-3 text-right tabular-nums">{pct(s.avg_mastery)}</td>
                      <td className="px-3 text-right tabular-nums">{pct(s.roadmap_progress)}</td>
                      <td className="px-3"><div className="flex flex-wrap gap-1">{s.verified.map((v) => <Badge key={v.technology_id} tone="green">{v.technology_id} L{v.level}</Badge>)}</div></td>
                      <td className="px-5 text-right"><Link className="font-medium text-brand-600 hover:underline" to={`/college/students/${s.user_id}`}>Open</Link></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}

function EscalationRow({ e, onDone }: { e: Escalation; onDone: () => void }) {
  const toast = useToast();
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const send = async () => {
    setSending(true);
    const ok = await toast.run(() => api(`/api/college/escalations/${e.id}/feedback`, { method: "POST", json: { feedback: text } }), `Feedback sent to ${e.student}`);
    setSending(false);
    if (ok !== undefined) onDone();
  };
  return (
    <div className="rounded-lg border border-slate-200 p-3 text-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><b>{e.student}</b> · {e.concept} <Badge tone={e.status === "open" ? "red" : "green"}>{e.status}</Badge></div>
        <span className="text-xs text-slate-500">{formatDateTime(e.created_at)} · {e.evidence_count} evidence items</span>
      </div>
      <div className="mt-1 text-slate-600">{e.reason}</div>
      {e.feedback && <div className="mt-1 text-xs">Your feedback: {e.feedback}</div>}
      {e.status === "open" && (
        <form className="mt-2 flex flex-col gap-2 sm:flex-row" onSubmit={(ev) => { ev.preventDefault(); if (text.trim()) void send(); }}>
          <Input aria-label={`Feedback for ${e.student}`} maxLength={4000} placeholder="Technical feedback / guidance for the student" value={text} onChange={(ev) => setText(ev.target.value)} />
          <Button size="sm" className="h-9" disabled={!text.trim()} loading={sending}>Send & resolve</Button>
        </form>
      )}
    </div>
  );
}
