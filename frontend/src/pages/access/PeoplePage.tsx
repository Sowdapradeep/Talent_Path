import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Copy, KeyRound, Mail, UserX, UserCheck, X } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, Empty, ErrorNote, Field, Input, Select, Spinner } from "@/components/ui/primitives";
import { useToast } from "@/components/toast";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

type College = { id: number; name: string; city: string; is_synthetic: boolean };
type Invite = { id: number; email: string; role: string; college_id: number | null; manager_college_ids: number[];
  state: "open" | "accepted" | "revoked" | "expired"; created_at: string; expires_at: string; link?: string; emailed?: boolean };
type Person = { id: number; name: string; email: string; role: string; college_id: number | null;
  manager_college_ids: number[]; disabled: boolean; is_synthetic: boolean };

const STATE_TONE = { open: "blue", accepted: "green", revoked: "slate", expired: "amber" } as const;

/** Shows a one-time link with a copy button: invites and password reset links when email is off. */
function LinkBox({ title, link, note, onClose }: { title: string; link: string; note: string; onClose: () => void }) {
  const toast = useToast();
  return (
    <div className="rounded-lg border border-brand-200 bg-brand-50 p-3 text-sm" role="status">
      <div className="flex items-start justify-between gap-2">
        <div className="font-medium text-brand-800">{title}</div>
        <button onClick={onClose} aria-label="Close" className="rounded p-0.5 text-slate-500 hover:bg-white"><X size={14} /></button>
      </div>
      <div className="mt-2 flex gap-2">
        <Input readOnly value={link} aria-label={title} onFocus={(e) => e.currentTarget.select()} data-testid="one-time-link" />
        <Button size="sm" variant="outline" onClick={() => { void navigator.clipboard?.writeText(link); toast.success("Link copied"); }}>
          <Copy size={14} aria-hidden /> Copy
        </Button>
      </div>
      <p className="mt-2 text-xs text-slate-600">{note}</p>
    </div>
  );
}

export type PeopleView = "invite" | "invites" | "people";

type Who = "admin" | "manager" | "mentor";
const TITLES: Record<PeopleView, Record<Who, [string, string]>> = {
  invite: { admin: ["Invite & colleges", "Add colleges and invite managers, associates, mentors, students and administrators."],
            manager: ["Invite people", "Invite associates, and mentors for the colleges you are responsible for."],
            mentor: ["Invite students", "Invite the students of your college."] },
  invites: { admin: ["Invites", "Every invite sent, and whether it was accepted. An invite link works once and expires after 7 days."],
             manager: ["Invites", "The invites you sent, and whether they were accepted."],
             mentor: ["Invites", "The invites you sent, and whether they were accepted."] },
  people: { admin: ["People", "Everyone with an account: create a password reset link, or remove and give back access."],
            manager: ["Associates & mentors", "Associates, and mentors of your colleges: create a password reset link, or remove and give back access."],
            mentor: ["My students", "Create a password reset link for a student, or remove and give back access."] },
};
const ROLE_LABEL: Record<string, string> = { mentor: "Mentor", associate: "Associate", manager: "Manager", admin: "Administrator", student: "Student" };

export default function PeoplePage({ view = "invite" }: { view?: PeopleView }) {
  const { user } = useAuth();
  const toast = useToast();
  const isAdmin = user?.role === "admin";
  const who: Who = user?.role === "admin" ? "admin" : user?.role === "manager" ? "manager" : "mentor";
  const [scope, setScope] = useState<{ roles: string[]; colleges: { id: number; name: string; city: string }[] } | null>(null);
  const [colleges, setColleges] = useState<College[]>([]);
  const [invites, setInvites] = useState<Invite[] | null>(null);
  const [people, setPeople] = useState<Person[] | null>(null);
  const [loadError, setLoadError] = useState<unknown>(null);

  const load = useCallback(async () => {
    try {
      const [c, i, p, sc] = await Promise.all([api<College[]>("/api/colleges"), api<Invite[]>("/api/invites"),
        api<Person[]>("/api/people"), api<{ roles: string[]; colleges: { id: number; name: string; city: string }[] }>("/api/invites/scope")]);
      setColleges(c); setInvites(i); setPeople(p); setScope(sc); setLoadError(null);
    } catch (e) {
      setLoadError(e);
    }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const collegeName = useMemo(() => new Map(colleges.map((c) => [c.id, c.name])), [colleges]);

  // ---- invite form ----
  const [email, setEmail] = useState("");
  const [role, setRole] = useState(user?.role === "mentor" ? "student" : user?.role === "manager" ? "associate" : "manager");
  useEffect(() => { if (scope && !scope.roles.includes(role)) setRole(scope.roles[0]); }, [scope, role]);
  const needsCollege = role === "mentor" || role === "student";
  const [collegeId, setCollegeId] = useState("");
  const [newCollege, setNewCollege] = useState("");
  const [newCity, setNewCity] = useState("");
  const [grants, setGrants] = useState<number[]>([]);
  const [inviteBusy, setInviteBusy] = useState(false);
  const [inviteError, setInviteError] = useState<unknown>(null);
  const [shown, setShown] = useState<{ title: string; link: string; note: string } | null>(null);

  const sendInvite = async () => {
    setInviteBusy(true);
    setInviteError(null);
    try {
      let cid = Number(collegeId) || null;
      if (needsCollege && who !== "mentor" && collegeId === "new") {
        // a new college is saved first (for a manager it is assigned to them), then the invite uses it
        const c = await api<{ id: number; name: string }>("/api/colleges", { method: "POST", json: { name: newCollege, city: newCity } });
        cid = c.id;
        setCollegeId(String(c.id)); setNewCollege(""); setNewCity("");
        toast.success(`College "${c.name}" added`);
      }
      const inv = await api<Invite>("/api/invites", { method: "POST", json: {
        email, role, college_id: needsCollege && who !== "mentor" ? cid : null,
        manager_college_ids: role === "manager" ? grants : [] } });
      setShown({ title: inv.emailed ? `Invite emailed to ${inv.email}` : `Invite link for ${inv.email}`, link: inv.link!, note: inv.emailed
        ? "We emailed this link. You can also copy it. It works once and expires in 7 days."
        : "The email could not be sent (or email is not set up): send this link to the person yourself. It works once and expires in 7 days." });
      setEmail(""); setGrants([]);
      void load();
    } catch (e) {
      setInviteError(e);
    } finally {
      setInviteBusy(false);
    }
  };

  // ---- colleges (admin) ----
  const [collegeNameInput, setCollegeNameInput] = useState("");
  const [city, setCity] = useState("");
  const addCollege = async () => {
    try {
      await api("/api/admin/colleges", { method: "POST", json: { name: collegeNameInput, city } });
      setCollegeNameInput(""); setCity("");
      toast.success("College added");
      void load();
    } catch (e) {
      toast.error(e);
    }
  };

  const revoke = async (id: number) => {
    try { await api(`/api/invites/${id}`, { method: "DELETE" }); void load(); } catch (e) { toast.error(e); }
  };
  const resetLink = async (p: Person) => {
    try {
      const r = await api<{ link: string; minutes: number }>(`/api/people/${p.id}/reset-link`, { method: "POST" });
      setShown({ title: `Password reset link for ${p.name}`, link: r.link,
        note: `Send this link to ${p.email}. It works once, for ${r.minutes} minutes.` });
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) { toast.error(e); }
  };
  const setAccess = async (p: Person, disabled: boolean) => {
    if (disabled && !window.confirm(`Remove ${p.name}'s access? They will be signed out and cannot sign in until access is given back.`)) return;
    try { await api(`/api/people/${p.id}/access`, { method: "PUT", json: { disabled } }); void load(); } catch (e) { toast.error(e); }
  };
  const setManagerColleges = async (p: Person, ids: number[]) => {
    try { await api(`/api/people/${p.id}/colleges`, { method: "PUT", json: { college_ids: ids } }); void load(); } catch (e) { toast.error(e); }
  };

  if (!user) return null;

  return (
    <div className={pageBody}>
      <PageHeader title={TITLES[view][who][0]} subtitle={TITLES[view][who][1]} />
      {loadError ? <ErrorNote error={loadError} onRetry={() => void load()} /> : null}
      {shown && <LinkBox {...shown} onClose={() => setShown(null)} />}

      {view === "invite" && <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Invite someone" subtitle={who === "admin" ? "Choose the role. Mentors and students join the college you choose; managers can also invite associates and mentors, and mentors their own students."
            : who === "manager" ? "Choose the role. A mentor joins the college you choose; an associate needs no college." : "The student joins your college."} />
          <CardBody>
            <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); void sendInvite(); }}>
              <Field label="Email">{(id) => <Input id={id} type="email" required value={email} onChange={(e) => setEmail(e.target.value)} data-testid="invite-email" />}</Field>
              {(scope?.roles.length ?? 0) > 1 && (
                <Field label="Role">{(id) => (
                  <Select id={id} value={role} onChange={(e) => setRole(e.target.value)} data-testid="invite-role">
                    {(scope?.roles ?? []).map((r) => <option key={r} value={r}>{ROLE_LABEL[r] ?? r}</option>)}
                  </Select>
                )}</Field>
              )}
              {who !== "mentor" && needsCollege && (
                <Field label="College" hint={who === "manager" && scope?.colleges.length === 0 ? "No colleges are assigned to you yet. Add a new college, or ask your administrator." : undefined}>{(id) => (
                  <Select id={id} required value={collegeId} onChange={(e) => setCollegeId(e.target.value)} data-testid="invite-college">
                    <option value="">Choose a college…</option>
                    {(scope?.colleges ?? []).map((c) => <option key={c.id} value={c.id}>{c.name}{c.city ? `, ${c.city}` : ""}</option>)}
                    <option value="new">+ Add a new college…</option>
                  </Select>
                )}</Field>
              )}
              {who !== "mentor" && needsCollege && collegeId === "new" && (
                <div className="grid gap-2 rounded-md border border-dashed border-brand-300 p-3 sm:grid-cols-[1fr_10rem]">
                  <Field label="New college name">{(id) => <Input id={id} required minLength={2} value={newCollege} onChange={(e) => setNewCollege(e.target.value)} data-testid="new-college-name" />}</Field>
                  <Field label="City">{(id) => <Input id={id} value={newCity} onChange={(e) => setNewCity(e.target.value)} data-testid="new-college-city" />}</Field>
                  <p className="text-xs text-slate-500 sm:col-span-2">The college is saved when you send the invite{who === "manager" ? ", and it is added to the colleges you are responsible for" : ""}.</p>
                </div>
              )}
              {isAdmin && role === "manager" && (
                <fieldset className="space-y-1">
                  <legend className="text-sm font-medium text-slate-700">Colleges this manager can see</legend>
                  {colleges.length === 0 && <p className="text-xs text-slate-500">Add a college first.</p>}
                  {colleges.map((c) => (
                    <label key={c.id} className="flex items-center gap-2 text-sm">
                      <input type="checkbox" checked={grants.includes(c.id)}
                        onChange={(e) => setGrants((g) => e.target.checked ? [...g, c.id] : g.filter((x) => x !== c.id))} />
                      {c.name}
                    </label>
                  ))}
                </fieldset>
              )}
              <ErrorNote error={inviteError} />
              <Button loading={inviteBusy} data-testid="send-invite"><Mail size={14} aria-hidden /> Send invite</Button>
            </form>
          </CardBody>
        </Card>

        {isAdmin && (
          <Card>
            <CardHeader title="Colleges" subtitle="Students and mentors belong to a college." />
            <CardBody className="space-y-4">
              <form className="grid gap-2 sm:grid-cols-[1fr_10rem_auto] sm:items-end" onSubmit={(e) => { e.preventDefault(); void addCollege(); }}>
                <Field label="College name">{(id) => <Input id={id} required minLength={2} value={collegeNameInput} onChange={(e) => setCollegeNameInput(e.target.value)} data-testid="college-name" />}</Field>
                <Field label="City">{(id) => <Input id={id} value={city} onChange={(e) => setCity(e.target.value)} />}</Field>
                <Button variant="outline" data-testid="add-college">Add</Button>
              </form>
              {colleges.length === 0 ? <p className="text-sm text-slate-500">No colleges yet.</p> : (
                <ul className="divide-y divide-slate-100 text-sm">
                  {colleges.map((c) => (
                    <li key={c.id} className="flex items-center justify-between py-2">
                      <span>{c.name}{c.city ? <span className="text-slate-500">, {c.city}</span> : null}</span>
                      {c.is_synthetic && <Badge>demo</Badge>}
                    </li>
                  ))}
                </ul>
              )}
            </CardBody>
          </Card>
        )}
      </div>}

      {view === "invites" && <Card>
        <CardHeader title="Invites" subtitle="An invite link works once and expires after 7 days." />
        <CardBody>
          {invites === null ? <Spinner /> : invites.length === 0 ? <Empty>No invites yet.</Empty> : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="text-xs uppercase text-slate-500"><tr><th className="py-2 pr-3">Email</th><th className="pr-3">Role</th><th className="pr-3">College</th><th className="pr-3">State</th><th /></tr></thead>
                <tbody className="divide-y divide-slate-100">
                  {invites.map((i) => (
                    <tr key={i.id}>
                      <td className="py-2 pr-3">{i.email}</td>
                      <td className="pr-3 capitalize">{i.role}</td>
                      <td className="pr-3">{i.college_id ? collegeName.get(i.college_id) : "—"}</td>
                      <td className="pr-3"><Badge tone={STATE_TONE[i.state]}>{i.state}</Badge></td>
                      <td className="text-right">{i.state === "open" && <Button size="sm" variant="ghost" onClick={() => void revoke(i.id)}>Withdraw</Button>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardBody>
      </Card>}

      {view === "people" && <Card>
        <CardHeader title={who === "admin" ? "People" : who === "manager" ? "Associates & mentors" : "My students"} subtitle="Select a name to open their profile. Create a password reset link, or remove and give back access." />
        <CardBody>
          {people === null ? <Spinner /> : people.length === 0 ? <Empty>No one has joined yet.</Empty> : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="text-xs uppercase text-slate-500"><tr><th className="py-2 pr-3">Name</th><th className="pr-3">Role</th><th className="pr-3">College</th><th className="pr-3">Access</th><th /></tr></thead>
                <tbody className="divide-y divide-slate-100">
                  {people.map((p) => (
                    <tr key={p.id} className={p.disabled ? "text-slate-400" : undefined}>
                      <td className="py-2 pr-3"><Link to={`/people/${p.id}`} className="font-medium text-brand-700 hover:underline" title="Open profile">{p.name}</Link><div className="text-xs text-slate-500">{p.email}</div></td>
                      <td className="pr-3 capitalize">{p.role}</td>
                      <td className="pr-3">
                        {p.role === "manager" && isAdmin ? (
                          <details>
                            <summary className="cursor-pointer text-xs text-brand-700">{p.manager_college_ids.length} college(s)</summary>
                            <div className="mt-1 space-y-1">
                              {colleges.map((c) => (
                                <label key={c.id} className="flex items-center gap-2 text-xs">
                                  <input type="checkbox" checked={p.manager_college_ids.includes(c.id)}
                                    onChange={(e) => void setManagerColleges(p, e.target.checked ? [...p.manager_college_ids, c.id] : p.manager_college_ids.filter((x) => x !== c.id))} />
                                  {c.name}
                                </label>
                              ))}
                            </div>
                          </details>
                        ) : p.college_id ? collegeName.get(p.college_id) : "—"}
                      </td>
                      <td className="pr-3">{p.disabled ? <Badge tone="red">removed</Badge> : <Badge tone="green">active</Badge>}</td>
                      <td className="whitespace-nowrap text-right">
                        {p.id !== user.id && (
                          <>
                            <Button size="sm" variant="ghost" onClick={() => void resetLink(p)} title="Create a password reset link"><KeyRound size={14} aria-hidden /> Reset link</Button>
                            {p.disabled
                              ? <Button size="sm" variant="ghost" onClick={() => void setAccess(p, false)}><UserCheck size={14} aria-hidden /> Give back</Button>
                              : <Button size="sm" variant="ghost" onClick={() => void setAccess(p, true)}><UserX size={14} aria-hidden /> Remove</Button>}
                          </>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </CardBody>
      </Card>}
    </div>
  );
}
