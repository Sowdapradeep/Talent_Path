import { Link } from "react-router-dom";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, LabelList, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Search } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { ChartFrame } from "@/components/charts";
import { barGap, barProps, gridProps, legendProps, useSeries, tooltipProps, xAxisProps, yAxisProps } from "@/components/chartOptions";
import { Badge, Card, CardBody, CardHeader, ErrorNote, Input, Skeleton, Stat } from "@/components/ui/primitives";
import { useApi } from "@/lib/auth";
import { pct } from "@/lib/utils";
import type { AssociateSummary } from "@/types/monitoring";
import type { Workforce } from "@/types/profile";

const label = { position: "top" as const, style: { fontSize: 11 } };

export default function AssociatesPage() {
  const series = useSeries();
  const people = useApi<AssociateSummary[]>("/api/manager/associates");
  const wf = useApi<Workforce>("/api/manager/workforce");
  const [query, setQuery] = useState("");
  const [benchOnly, setBenchOnly] = useState(false);
  const q = query.trim().toLowerCase();
  const rows = (people.data ?? [])
    .filter((a) => !benchOnly || a.resource_status==="Bench")
    .filter((a) => !q || [a.name, a.employee_id, a.skill_cluster, a.current_location].some((v) => String(v ?? "").toLowerCase().includes(q)));
  const w = wf.data;

  return (
    <div>
      <PageHeader title="Associate analysis" subtitle="Verified competencies, upskilling progress and workforce skill gaps." />
      <div className={pageBody}>
        <ErrorNote error={wf.error} onRetry={wf.reload} />
        <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-3">
          <Stat label="Associates" loading={!w} value={w?.associates} />
          <Stat label="On bench" loading={!w} value={w?.on_bench} />
          <Stat label="Skill gaps vs project demand" loading={!w} value={w?.skill_gaps.length} />
        </div>
        <Card>
          <CardHeader title="Demand vs verified supply" subtitle="Your projects requiring each technology, compared with associates holding a verified level" />
          <CardBody>
            {!w ? <Skeleton className="h-64" /> : (
              <ChartFrame label={`Demand vs supply: ${w.demand_vs_supply.map((r) => `${r.name} ${r.projects_requiring} projects, ${r.verified_associates} verified`).join("; ")}`}
                          empty={w.demand_vs_supply.length === 0}>
                <ResponsiveContainer>
                  <BarChart data={w.demand_vs_supply} margin={{ top: 20, right: 8, left: -12, bottom: 0 }} {...barGap}>
                    <CartesianGrid {...gridProps} />
                    <XAxis dataKey="name" {...xAxisProps} />
                    <YAxis {...yAxisProps} allowDecimals={false} />
                    <Tooltip {...tooltipProps} />
                    <Legend {...legendProps} />
                    <Bar dataKey="projects_requiring" name="projects requiring" fill={series[0]} {...barProps}><LabelList dataKey="projects_requiring" {...label} /></Bar>
                    <Bar dataKey="verified_associates" name="verified associates" fill={series[1]} {...barProps}><LabelList dataKey="verified_associates" {...label} /></Bar>
                  </BarChart>
                </ResponsiveContainer>
              </ChartFrame>
            )}
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Associates" subtitle={people.data ? `${rows.length} shown` : undefined} action={
            <div className="flex w-full flex-wrap items-center gap-3 sm:w-auto">
              <label className="flex items-center gap-1.5 text-sm text-slate-600">
                <input type="checkbox" className="accent-brand-600" checked={benchOnly} onChange={(e) => setBenchOnly(e.target.checked)} /> On bench only
              </label>
              <div className="relative w-full sm:w-56">
                <Search size={14} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500" aria-hidden />
                <Input className="pl-8" placeholder="Search name, ID, cluster, city" aria-label="Search associates" value={query} onChange={(e) => setQuery(e.target.value)} />
              </div>
            </div>
          } />
          <CardBody className="p-0">
            <ErrorNote error={people.error} onRetry={people.reload} />
            <div className="overflow-x-auto">
              <table className="w-full min-w-[760px] text-sm">
                <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
                  <tr><th className="px-5 py-2.5 font-medium">Associate</th><th className="px-3 font-medium">Cluster</th><th className="px-3 font-medium">Bench</th><th className="px-3 font-medium">Location</th><th className="px-3 font-medium">Verified</th><th className="px-5 text-right font-medium">Learning</th></tr>
                </thead>
                <tbody>
                  {people.loading && !people.data && [0, 1, 2].map((i) => <tr key={i}><td colSpan={6} className="px-5 py-2"><Skeleton className="h-6" /></td></tr>)}
                  {people.data && rows.length === 0 && <tr><td colSpan={6} className="px-5 py-6 text-center text-slate-500">No associates match.</td></tr>}
                  {rows.map((a) => (
                    <tr key={a.user_id} className="border-t border-slate-100 hover:bg-slate-50/70">
                      <td className="px-5 py-2.5"><Link className="font-medium text-brand-700 hover:underline" to={"/people/"+a.user_id}>{a.name}</Link><div className="text-xs text-slate-500">{a.employee_id}</div></td>
                      <td className="px-3">{a.skill_cluster}</td>
                      <td className="px-3">{a.current_project ? <span className="text-xs text-slate-600">{a.current_project}</span> : <Badge tone="blue">{a.resource_status==="Bench" ? (a.bench_days??0)+" days":a.resource_status}</Badge>}</td>
                      <td className="px-3">{a.current_location}</td>
                      <td className="px-3"><div className="flex flex-wrap gap-1">{a.verified.map((v) => <Badge key={v.technology_id} tone="green">{v.technology_id} L{v.level}</Badge>)}</div></td>
                      <td className="px-5 text-right tabular-nums">{pct(a.roadmap_progress)}</td>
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
