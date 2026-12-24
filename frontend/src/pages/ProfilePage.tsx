import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ShieldCheck } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { ChartFrame } from "@/components/charts";
import { barProps, gridProps, pctAxis, pctTooltip, useSeries, xAxisProps } from "@/components/chartOptions";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, Empty, LoadState } from "@/components/ui/primitives";
import { levelName } from "@/lib/api";
import { useApi } from "@/lib/auth";
import { pct } from "@/lib/utils";
import { formatDate } from "@/lib/dates";
import { VerifiedBadges } from "@/components/VerifiedBadge";
import { badgeSkills } from "@/lib/verifiedBadge";
import type { PersonalAnalytics, SkillProfile } from "@/types/profile";

export function SkillProfileView({ profile, analytics, own = false }: { profile: SkillProfile; analytics: Pick<PersonalAnalytics, "mastery_by_technology"> | null; own?: boolean }) {
  const series = useSeries();
  return (
    <div className="grid gap-6 lg:grid-cols-3">
      {(badgeSkills(profile.verified).length > 0 || (profile.granted ?? []).length > 0) && (
        <Card className="lg:col-span-3">
          <CardHeader title="Badges" subtitle="Verified: earned by passing a proctored assessment and a voice viva. Granted: given by an administrator, with the reason." />
          <CardBody><VerifiedBadges verified={profile.verified} granted={profile.granted ?? []} /></CardBody>
        </Card>
      )}
      <Card className="lg:col-span-2">
        <CardHeader title="Verified competencies" subtitle="Only an independent assessment plus a viva produce a verified level" />
        <CardBody className="space-y-3">
          {profile.verified.length === 0 && (
            <Empty icon={<ShieldCheck size={24} />} action={own ? <Link to="/assessment"><Button size="sm">Take an assessment</Button></Link> : undefined}>
              No verified competencies yet.
            </Empty>
          )}
          {profile.verified.map((v) => (
            <div key={v.technology_id} className="rounded-lg border border-slate-200 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="font-semibold">{v.technology}</div>
                <Badge tone={v.met ? "green" : "amber"}>{v.met ? `L${v.level} · ${levelName[v.level]}` : "Not yet verified"}</Badge>
              </div>
              <div className="mt-1 text-xs text-slate-500">Last verified {formatDate(v.last_verified)} · score {v.score}</div>
              {v.components?.values && (
                <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-xs sm:grid-cols-3">
                  {Object.entries(v.components.values).map(([k, val]) => (
                    <div key={k} className="flex justify-between gap-2 border-b border-slate-100 py-0.5">
                      <dt className="capitalize text-slate-500">{k.replaceAll("_", " ")}</dt>
                      <dd className="font-medium tabular-nums">{val == null ? "n/a" : String(val)}</dd>
                    </div>
                  ))}
                </dl>
              )}
              {v.components?.note && <div className="mt-2 text-xs text-amber-700">{v.components.note}</div>}
              {v.verified_concepts.length > 0 && <div className="mt-3 flex flex-wrap gap-1">{v.verified_concepts.map((c: string) => <Badge key={c} tone="green">{c}</Badge>)}</div>}
              {v.remaining_weaknesses.length > 0 && <div className="mt-2 text-xs text-slate-600">Remaining weaknesses: {v.remaining_weaknesses.join(", ")}</div>}
            </div>
          ))}
        </CardBody>
      </Card>
      <div className="space-y-6">
        <Card>
          <CardHeader title="Claimed (self-reported)" subtitle="Decides what to assess, never verification" />
          <CardBody className="flex flex-wrap gap-1">
            {profile.claimed.length === 0 && <span className="text-sm text-slate-500">None</span>}
            {profile.claimed.map((c) => <Badge key={c.technology_id}>{c.technology_id} · L{c.level}</Badge>)}
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Concept mastery" subtitle="Mastered needs at least 3 separate answers or tasks, never one question" />
          <CardBody className="space-y-3 text-sm">
            {profile.assessed.length === 0 && <span className="text-slate-500">Nothing assessed yet.</span>}
            {profile.assessed.map((a) => (
              <div key={a.technology_id}>
                <div className="font-medium">{a.technology_id}</div>
                <div className="mt-1 flex flex-wrap gap-1">
                  <Badge tone="green">{a.mastered.length} mastered</Badge>
                  <Badge tone="amber">{a.partial.length} partial</Badge>
                  <Badge tone="red">{a.not_understood.length} not understood</Badge>
                </div>
              </div>
            ))}
          </CardBody>
        </Card>
      </div>
      {analytics && (
        <Card className="lg:col-span-3">
          <CardHeader title="Average concept mastery by technology" />
          <CardBody>
            <ChartFrame label={`Average mastery: ${analytics.mastery_by_technology.map((r) => `${r.technology_id} ${pct(r.avg_mastery)}`).join(", ")}`}
                        empty={analytics.mastery_by_technology.length === 0}>
              <ResponsiveContainer>
                <BarChart data={analytics.mastery_by_technology} margin={{ top: 20, right: 8, left: -8, bottom: 0 }}>
                  <CartesianGrid {...gridProps} />
                  <XAxis dataKey="technology_id" {...xAxisProps} />
                  <YAxis {...pctAxis} />
                  <Tooltip {...pctTooltip} />
                  <Bar dataKey="avg_mastery" name="average mastery" fill={series[0]} {...barProps}>
                    <LabelList dataKey="avg_mastery" position="top" formatter={(v: number) => pct(v)} style={{ fontSize: 11 }} />
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </ChartFrame>
          </CardBody>
        </Card>
      )}
    </div>
  );
}

export default function ProfilePage() {
  const profile = useApi<SkillProfile>("/api/me/skill-profile");
  const analytics = useApi<PersonalAnalytics>("/api/analytics/me");
  return (
    <div>
      <PageHeader title="Verified skill profile" subtitle="Claimed vs assessed vs verified: every value is backed by evidence." />
      <div className={pageBody}>
        <LoadState state={profile}>{(p) => <SkillProfileView profile={p} analytics={analytics.data} own />}</LoadState>
      </div>
    </div>
  );
}
