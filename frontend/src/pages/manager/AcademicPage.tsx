import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, LabelList, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { PageHeader, pageBody } from "@/components/Layout";
import { ChartFrame, WrappedTick } from "@/components/charts";
import { barGap, barProps, gridProps, legendProps, useSeries, tooltipProps, xAxisProps, yAxisProps } from "@/components/chartOptions";
import { Card, CardBody, CardHeader, ErrorNote, Skeleton } from "@/components/ui/primitives";
import { useApi } from "@/lib/auth";
import { pct } from "@/lib/utils";
import type { CollegeComparison } from "@/types/monitoring";

const label = { position: "top" as const, style: { fontSize: 11 } };

export default function AcademicPage() {
  const series = useSeries();
  const rows = useApi<CollegeComparison[]>("/api/manager/colleges/compare");
  const data = rows.data ?? [];
  return (
    <div>
      <PageHeader title="Academic analysis" subtitle="Compare competency across the colleges you are authorized for." />
      <div className={pageBody}>
        <ErrorNote error={rows.error} onRetry={rows.reload} />
        <Card>
          <CardHeader title="Students by college" subtitle="Total, campus-to-corporate ready, and needing guidance" />
          <CardBody>
            {rows.loading && !rows.data ? <Skeleton className="h-72" /> : (
              <ChartFrame label="Student counts per college; the table below has every value" empty={data.length === 0} height="h-72">
                <ResponsiveContainer>
                  <BarChart data={data} margin={{ top: 20, right: 8, left: -12, bottom: 0 }} {...barGap}>
                    <CartesianGrid {...gridProps} />
                    <XAxis dataKey="name" {...xAxisProps} tick={<WrappedTick />} height={44} />
                    <YAxis {...yAxisProps} allowDecimals={false} />
                    <Tooltip {...tooltipProps} />
                    <Legend {...legendProps} />
                    <Bar dataKey="students" name="students" fill={series[0]} {...barProps}><LabelList dataKey="students" {...label} /></Bar>
                    <Bar dataKey="ready" name="campus-to-corporate ready" fill={series[1]} {...barProps}><LabelList dataKey="ready" {...label} /></Bar>
                    <Bar dataKey="needs_guidance" name="need guidance" fill={series[2]} {...barProps}><LabelList dataKey="needs_guidance" {...label} /></Bar>
                  </BarChart>
                </ResponsiveContainer>
              </ChartFrame>
            )}
          </CardBody>
        </Card>
        <Card className="overflow-hidden">
          <CardBody className="overflow-x-auto p-0">
            <table className="w-full min-w-[560px] text-sm">
              <thead className="bg-slate-50 text-left text-xs uppercase tracking-wide text-slate-500">
                <tr><th className="px-5 py-2.5 font-medium">College</th><th className="px-3 text-right font-medium">Students</th><th className="px-3 text-right font-medium">Avg mastery</th><th className="px-3 text-right font-medium">Ready</th><th className="px-5 text-right font-medium">Need guidance</th></tr>
              </thead>
              <tbody className="tabular-nums">
                {data.map((r) => (
                  <tr key={r.college_id} className="border-t border-slate-100">
                    <td className="px-5 py-2.5 font-medium">{r.name}</td><td className="px-3 text-right">{r.students}</td><td className="px-3 text-right">{pct(r.avg_mastery)}</td>
                    <td className="px-3 text-right">{r.ready}</td><td className="px-5 text-right">{r.needs_guidance}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardBody>
        </Card>
        <Link to="/college" className="inline-block text-sm text-brand-600 hover:underline">Drill into a college's students →</Link>
      </div>
    </div>
  );
}
