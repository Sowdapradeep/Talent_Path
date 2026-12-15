// Profile of one person, opened from People (administrators), Mentors (managers) or My students (mentors).
import { Link, useParams } from "react-router-dom";
import { PageHeader, pageBody } from "@/components/Layout";
import { Badge, Card, CardBody, CardHeader, LoadState, Progress } from "@/components/ui/primitives";
import { useApi, useAuth } from "@/lib/auth";

const ABOUT_LABELS: Record<string, string> = {
  department: "Department", year_of_study: "Year of study", employee_id: "Employee ID", experience_years: "Experience (years)",
  skill_cluster: "Skill cluster", current_project: "Current project", current_location: "Current location",
  permanent_location: "Permanent location", career_goal: "Career goal", interests: "Interests", certifications: "Certifications",
};

function when(iso: string | null | undefined) {
  if (!iso) return "—";
  return new Date(iso.endsWith("Z") || iso.includes("+") ? iso : iso + "Z").toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[minmax(8rem,40%)_1fr] gap-3 py-1.5 text-sm">
      <dt className="text-slate-500">{label}</dt>
      <dd className="min-w-0 break-words text-slate-900 dark:text-slate-100">{children}</dd>
    </div>
  );
}

function initials(name: string) {
  return name.split(/\s+/).filter((w) => /^\p{L}/u.test(w)).slice(0, 2).map((w) => w[0].toUpperCase()).join("") || "?";
}

export default function PersonPage() {
  const params = useParams();
  const { user } = useAuth();
  const own = !params.id;  // /profile opens your own profile
  const id = params.id ?? user?.id;
  const data = useApi<any>(`/api/people/${id}`, [id]);
  const p = data.data?.person;
  return (
    <div>
      <PageHeader title={p?.name ?? "Profile"} subtitle={p ? `${p.role_title}${p.college ? " · " + p.college : ""}` : undefined} back={own ? undefined : "/people/directory"} />
      <div className={pageBody}>
        <LoadState state={data}>{(d) => {
          const L = d.learning;
          return (
            <div className="grid gap-4 lg:grid-cols-3">
              <Card className="lg:col-span-1">
                <CardBody className="space-y-4">
                  <div className="flex items-center gap-3">
                    <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-brand-100 text-lg font-semibold text-brand-700 dark:bg-brand-900/40 dark:text-brand-200" aria-hidden>
                      {initials(d.person.name)}
                    </div>
                    <div className="min-w-0">
                      <div className="truncate text-base font-semibold">{d.person.name}</div>
                      <a className="block truncate text-sm text-brand-700 hover:underline" href={`mailto:${d.person.email}`}>{d.person.email}</a>
                      <div className="mt-1 flex flex-wrap gap-1">
                        <Badge tone="violet">{d.person.role_title}</Badge>
                        {d.person.disabled ? <Badge tone="red">Access removed</Badge> : <Badge tone="green">Active</Badge>}
                      </div>
                    </div>
                  </div>
                  <dl className="divide-y divide-slate-100 dark:divide-slate-800">
                    <Row label="College">{d.person.college ?? "—"}</Row>
                    <Row label="Joined">{when(d.account.joined)}</Row>
                    <Row label="Invited as">{d.account.invited_as ?? "—"}{d.account.invited_by_role ? ` (by a ${d.account.invited_by_role.toLowerCase()})` : ""}</Row>
                    <Row label="Last active">{when(d.account.last_active)}</Row>
                    <Row label="Privacy notice">{d.account.privacy_accepted ? `Accepted ${when(d.account.privacy_accepted)}` : "—"}</Row>
                    <Row label="Open queries">{d.account.open_queries}</Row>
                  </dl>
                </CardBody>
              </Card>

              <div className="space-y-4 lg:col-span-2">
                {Object.keys(d.about).length > 0 && (
                  <Card>
                    <CardHeader title="About" />
                    <CardBody>
                      <dl className="divide-y divide-slate-100 dark:divide-slate-800">
                        {Object.entries(d.about).map(([k, v]) => (
                          <Row key={k} label={ABOUT_LABELS[k] ?? k}>{Array.isArray(v) ? v.join(", ") : String(v)}</Row>
                        ))}
                      </dl>
                    </CardBody>
                  </Card>
                )}

                {d.admin && (
                  <Card>
                    <CardHeader title="Administration" subtitle="Everyone on TalentPath, and what is waiting for an administrator" />
                    <CardBody className="space-y-4 text-sm">
                      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                        {([["manager", "managers"], ["associate", "associates"], ["mentor", "mentors"], ["student", "students"], ["admin", "administrators"]] as const).map(([k, label]) => (
                          <Link key={k} to="/people/directory" className="rounded-lg border border-slate-100 p-3 hover:border-brand-300 dark:border-slate-800">
                            <div className="text-2xl font-semibold">{d.admin.people[k]}</div><div className="text-slate-500">{label}</div>
                          </Link>
                        ))}
                      </div>
                      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                        <Link to="/people" className="rounded-lg border border-slate-100 p-3 hover:border-brand-300 dark:border-slate-800"><div className="text-2xl font-semibold">{d.admin.colleges}</div><div className="text-slate-500">colleges</div></Link>
                        <Link to="/people/invites" className="rounded-lg border border-slate-100 p-3 hover:border-brand-300 dark:border-slate-800"><div className="text-2xl font-semibold">{d.admin.open_invites}</div><div className="text-slate-500">invites not yet accepted</div></Link>
                        <div className="rounded-lg border border-slate-100 p-3 dark:border-slate-800"><div className="text-2xl font-semibold">{d.admin.invites_sent}</div><div className="text-slate-500">invites you sent</div></div>
                        <Link to="/queries" className="rounded-lg border border-slate-100 p-3 hover:border-brand-300 dark:border-slate-800"><div className="text-2xl font-semibold">{d.admin.open_queries}</div><div className="text-slate-500">open queries</div></Link>
                      </div>
                    </CardBody>
                  </Card>
                )}

                {d.manager && (
                  <Card>
                    <CardHeader title="Manager responsibilities" />
                    <CardBody className="space-y-2 text-sm">
                      <div>Mentors in their colleges: <b>{d.manager.mentors}</b></div>
                      <div className="flex flex-wrap gap-1">{d.manager.colleges.length ? d.manager.colleges.map((c: string) => <Badge key={c}>{c}</Badge>) : <span className="text-slate-500">No colleges assigned yet.</span>}</div>
                    </CardBody>
                  </Card>
                )}

                {d.mentor && (
                  <Card>
                    <CardHeader title="Mentoring" />
                    <CardBody className="grid grid-cols-2 gap-3 text-sm">
                      <div><div className="text-2xl font-semibold">{d.mentor.students}</div><div className="text-slate-500">students in the college</div></div>
                      <div><div className="text-2xl font-semibold">{d.mentor.open_escalations}</div><div className="text-slate-500">open alerts to follow up</div></div>
                    </CardBody>
                  </Card>
                )}

                {L && (
                  <Card>
                    <CardHeader title="Learning" subtitle="Progress, mastery and verified skills"
                      action={d.person.role === "student" ? <Link className="text-sm font-medium text-brand-700 hover:underline" to={`/college/students/${d.person.id}`}>Full learning details</Link> : undefined} />
                    <CardBody className="space-y-4 text-sm">
                      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                        <div><div className="text-2xl font-semibold">{L.roadmap_progress == null ? "—" : `${Math.round(L.roadmap_progress * 100)}%`}</div><div className="text-slate-500">roadmap done</div></div>
                        <div><div className="text-2xl font-semibold">{L.mastered_concepts}</div><div className="text-slate-500">topics mastered</div></div>
                        <div><div className="text-2xl font-semibold">{L.weak_concepts}</div><div className="text-slate-500">weak topics</div></div>
                        <div><div className="text-2xl font-semibold">{L.avg_mastery == null ? "—" : `${Math.round(L.avg_mastery * 100)}%`}</div><div className="text-slate-500">average mastery</div></div>
                      </div>
                      {L.roadmap_progress != null && <Progress value={L.roadmap_progress} label="Roadmap progress" />}
                      <section>
                        <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Goals</h3>
                        {L.goals.length === 0 ? <p className="text-slate-500">No learning goal chosen yet.</p> : (
                          <ul className="space-y-1">{L.goals.map((g: any, i: number) => (
                            <li key={i} className="flex items-center justify-between gap-2"><span>{g.label}</span><Badge tone={g.status === "active" ? "green" : "slate"}>{g.status}</Badge></li>
                          ))}</ul>
                        )}
                      </section>
                      <section>
                        <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Verified skills</h3>
                        {L.verified.length === 0 ? <p className="text-slate-500">No skill verified yet.</p> : (
                          <div className="flex flex-wrap gap-1">{L.verified.map((v: any) => (
                            <Badge key={v.technology} tone={v.met ? "green" : "amber"}>{v.technology} · {v.met ? `level ${v.level}` : "not yet met"}</Badge>
                          ))}</div>
                        )}
                      </section>
                      {L.claimed.length > 0 && (
                        <section>
                          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Self-rated skills (not verified)</h3>
                          <div className="flex flex-wrap gap-1">{L.claimed.map((c: any) => <Badge key={c.technology_id}>{c.technology_id} · level {c.level}</Badge>)}</div>
                        </section>
                      )}
                      {L.weak_topics.length > 0 && (
                        <section>
                          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Topics that need help</h3>
                          <div className="flex flex-wrap gap-1">{L.weak_topics.map((w: any) => <Badge key={w.concept_id} tone="red">{w.name}</Badge>)}</div>
                        </section>
                      )}
                    </CardBody>
                  </Card>
                )}
              </div>
            </div>
          );
        }}</LoadState>
      </div>
    </div>
  );
}
