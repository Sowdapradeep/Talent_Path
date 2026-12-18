// Profile of one person, opened from People (administrators), Mentors (managers) or My students (mentors).
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Pencil } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, ErrorNote, Field, Input, LoadState, Progress, Select } from "@/components/ui/primitives";
import { useToast } from "@/components/toast";
import { api } from "@/lib/api";
import { useApi, useAuth } from "@/lib/auth";
import { utcDate } from "@/lib/utils";
import * as v from "@/lib/validate";
import { LEAVE_MESSAGE, useUnsavedWarning } from "@/lib/unsaved";

const ABOUT_LABELS: Record<string, string> = {
  department: "Department", year_of_study: "Year of study", employee_id: "Employee ID", experience_years: "Experience (years)",
  skill_cluster: "Skill cluster", current_project: "Current project", current_location: "Current location",
  permanent_location: "Permanent location", career_goal: "Career goal", interests: "Interests", certifications: "Certifications",
};

function when(iso: string | null | undefined) {
  if (!iso) return "—";
  return utcDate(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[minmax(8rem,40%)_1fr] gap-3 py-1.5 text-sm">
      <dt className="text-slate-500">{label}</dt>
      <dd className="min-w-0 break-words text-slate-900">{children}</dd>
    </div>
  );
}

function initials(name: string) {
  return name.split(/\s+/).filter((w) => /^\p{L}/u.test(w)).slice(0, 2).map((w) => w[0].toUpperCase()).join("") || "?";
}

const list = (v: unknown) => (Array.isArray(v) ? v.join(", ") : "");
const split = (v: string) => v.split(",").map((x) => x.trim()).filter(Boolean);

/** Your own details: what every role can change, plus the fields that belong to your role. */
function EditProfile({ person, about, onSaved, onCancel }: { person: any; about: Record<string, any>; onSaved: () => void; onCancel: () => void }) {
  const toast = useToast();
  const { refresh } = useAuth();
  const role: string = person.role;
  const [initial] = useState(() => ({
    name: person.name ?? "", department: about.department ?? "", year_of_study: about.year_of_study ? String(about.year_of_study) : "",
    career_goal: about.career_goal ?? "", interests: list(about.interests), certifications: list(about.certifications),
    current_location: about.current_location ?? "", permanent_location: about.permanent_location ?? "",
    experience_years: about.experience_years != null ? String(about.experience_years) : "", skill_cluster: about.skill_cluster ?? "",
    current_project: about.current_project ?? "",
  }));
  const [f, setF] = useState(initial);
  const dirty = JSON.stringify(f) !== JSON.stringify(initial);
  useUnsavedWarning(dirty);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((x) => ({ ...x, [k]: e.target.value }));
  const listError = (text: string, max: number) => {
    const items = split(text);
    if (items.length > max) return `At most ${max} entries`;
    return items.some((x) => x.length > 80) ? "Each entry can be at most 80 characters" : null;
  };
  const errs: Record<string, string | null> = {
    name: f.name !== (person.name ?? "") ? v.personName(f.name) : null, department: v.place(f.department), skill_cluster: v.place(f.skill_cluster),
    current_project: v.place(f.current_project), current_location: v.place(f.current_location),
    permanent_location: v.place(f.permanent_location), career_goal: v.place(f.career_goal),
    interests: listError(f.interests, 20), certifications: listError(f.certifications, 30),
  };
  const invalid = Object.values(errs).some(Boolean);
  const save = async () => {
    if (invalid) return;
    setBusy(true); setError(null);
    const body: Record<string, unknown> = {
      ...(f.name !== (person.name ?? "") ? { name: f.name } : {}), career_goal: f.career_goal, interests: split(f.interests), certifications: split(f.certifications),
      current_location: f.current_location, permanent_location: f.permanent_location,
    };
    if (role === "student" || role === "mentor") body.department = f.department;
    if (role === "student" && f.year_of_study) body.year_of_study = Number(f.year_of_study);
    if (role === "associate") {
      if (f.experience_years !== "") body.experience_years = Number(f.experience_years);
      body.skill_cluster = f.skill_cluster; body.current_project = f.current_project;
    }
    try {
      await api("/api/me/profile", { method: "PUT", json: body });
      await refresh(); // the name in the sidebar updates too
      toast.success("Profile saved");
      onSaved();
    } catch (e) { setError(e); } finally { setBusy(false); }
  };
  return (
    <Card>
      <CardHeader title="Edit profile" subtitle="Your email, role and college are set by your administrator; ask them to change those." />
      <CardBody>
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); void save(); }} data-testid="edit-profile-form">
          <Field label="Full name" hint={v.NAME_HINT} error={errs.name}>{(id) => <Input id={id} required minLength={2} maxLength={200} value={f.name} onChange={(e) => setF((x) => ({ ...x, name: v.nameChars(e.target.value) }))} />}</Field>
          {(role === "student" || role === "mentor") && (
            <Field label="Department" error={errs.department}>{(id) => <Input id={id} maxLength={100} value={f.department} onChange={set("department")} placeholder="e.g. CSE" />}</Field>
          )}
          {role === "student" && (
            <Field label="Year of study">{(id) => (
              <Select id={id} value={f.year_of_study} onChange={set("year_of_study")}>
                <option value="">—</option>{[1, 2, 3, 4, 5, 6].map((y) => <option key={y} value={y}>Year {y}</option>)}
              </Select>
            )}</Field>
          )}
          {role === "associate" && (
            <>
              <Field label="Experience (years)">{(id) => <Input id={id} type="number" min={0} max={60} step={0.5} value={f.experience_years} onChange={set("experience_years")} />}</Field>
              <Field label="Skill cluster" error={errs.skill_cluster}>{(id) => <Input id={id} maxLength={200} value={f.skill_cluster} onChange={set("skill_cluster")} placeholder="e.g. Java full stack" />}</Field>
              <Field label="Current project" error={errs.current_project}>{(id) => <Input id={id} maxLength={200} value={f.current_project} onChange={set("current_project")} />}</Field>
            </>
          )}
          <Field label="Current location" error={errs.current_location}>{(id) => <Input id={id} maxLength={200} value={f.current_location} onChange={set("current_location")} />}</Field>
          <Field label="Permanent location" error={errs.permanent_location}>{(id) => <Input id={id} maxLength={200} value={f.permanent_location} onChange={set("permanent_location")} />}</Field>
          <div className="sm:col-span-2">
            <Field label="Career goal" error={errs.career_goal}>{(id) => <Input id={id} maxLength={300} value={f.career_goal} onChange={set("career_goal")} placeholder="e.g. Become a backend developer" />}</Field>
          </div>
          <Field label="Interests" hint="Separate with commas" error={errs.interests}>{(id) => <Input id={id} value={f.interests} onChange={set("interests")} placeholder="e.g. web apps, data" />}</Field>
          <Field label="Certifications" hint="Separate with commas" error={errs.certifications}>{(id) => <Input id={id} value={f.certifications} onChange={set("certifications")} placeholder="e.g. AWS Cloud Practitioner" />}</Field>
          <div className="sm:col-span-2 space-y-3">
            <ErrorNote error={error} />
            <div className="flex gap-2">
              <Button loading={busy} disabled={invalid} data-testid="save-profile">Save changes</Button>
              <Button type="button" variant="ghost" onClick={() => { if (!dirty || window.confirm(LEAVE_MESSAGE)) onCancel(); }}>Cancel</Button>
            </div>
          </div>
        </form>
      </CardBody>
    </Card>
  );
}

export default function PersonPage() {
  const params = useParams();
  const { user } = useAuth();
  const own = !params.id;  // /profile opens your own profile
  const id = params.id ?? user?.id;
  const data = useApi<any>(`/api/people/${id}`, [id]);
  const p = data.data?.person;
  const [editing, setEditing] = useState(false);
  // the edit form belongs to the profile it was opened on: another person's profile opens read-only
  const [editingFor, setEditingFor] = useState(id);
  if (editingFor !== id) { setEditingFor(id); setEditing(false); }
  // the full learning details screen is for mentors and managers (college monitoring)
  const monitors = user?.role === "mentor" || user?.role === "manager";
  const mine = own || (p && user && p.id === user.id);
  return (
    <div>
      <PageHeader title={p?.name ?? "Profile"} subtitle={p ? `${p.role_title}${p.college ? " · " + p.college : ""}` : undefined} back={own ? undefined : "/people/directory"}
        action={mine && p && !editing ? <Button variant="outline" onClick={() => setEditing(true)} data-testid="edit-profile"><Pencil size={14} aria-hidden /> Edit profile</Button> : undefined} />
      <div className={pageBody}>
        <LoadState state={data}>{(d) => {
          const L = d.learning;
          if (editing) return <EditProfile person={d.person} about={d.about} onCancel={() => setEditing(false)} onSaved={() => { setEditing(false); data.reload(); }} />;
          return (
            <div className="grid gap-4 lg:grid-cols-3">
              <Card className="lg:col-span-1">
                <CardBody className="space-y-4">
                  <div className="flex items-center gap-3">
                    <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-brand-100 text-lg font-semibold text-brand-700" aria-hidden>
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
                  <dl className="divide-y divide-slate-100">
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
                      <dl className="divide-y divide-slate-100">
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
                          <Link key={k} to="/people/directory" className="rounded-lg border border-slate-100 p-3 hover:border-brand-300">
                            <div className="text-2xl font-semibold">{d.admin.people[k]}</div><div className="text-slate-500">{label}</div>
                          </Link>
                        ))}
                      </div>
                      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                        <Link to="/people" className="rounded-lg border border-slate-100 p-3 hover:border-brand-300"><div className="text-2xl font-semibold">{d.admin.colleges}</div><div className="text-slate-500">colleges</div></Link>
                        <Link to="/people/invites" className="rounded-lg border border-slate-100 p-3 hover:border-brand-300"><div className="text-2xl font-semibold">{d.admin.open_invites}</div><div className="text-slate-500">invites not yet accepted</div></Link>
                        <div className="rounded-lg border border-slate-100 p-3"><div className="text-2xl font-semibold">{d.admin.invites_sent}</div><div className="text-slate-500">invites you sent</div></div>
                        <Link to="/queries" className="rounded-lg border border-slate-100 p-3 hover:border-brand-300"><div className="text-2xl font-semibold">{d.admin.open_queries}</div><div className="text-slate-500">open queries</div></Link>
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
                      action={d.person.role === "student" && monitors && d.person.id !== user?.id ? <Link className="text-sm font-medium text-brand-700 hover:underline" to={`/college/students/${d.person.id}`}>Full learning details</Link> : undefined} />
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
