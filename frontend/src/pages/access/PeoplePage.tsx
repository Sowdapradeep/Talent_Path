import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ChevronRight, Copy, Download, Eye, KeyRound, Mail, Search, Upload, UserCog, UserX, UserCheck, Users, X } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, Empty, ErrorNote, Field, Input, Select, Spinner, Textarea } from "@/components/ui/primitives";
import { useToast } from "@/components/toast";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import * as v from "@/lib/validate";
import { NoAccess } from "@/components/NoAccess";
import { formatDateTime } from "@/lib/dates";

type College = { id: number; name: string; city: string; is_synthetic: boolean };
type Invite = {
  id: number; email: string; role: string; college_id: number | null; manager_college_ids: number[];
  state: "open" | "accepted" | "revoked" | "expired"; created_at: string; expires_at: string; link?: string; emailed?: boolean; reinvite?: boolean
};
type Person = {
  id: number; name: string; email: string; role: string; college_id: number | null;
  manager_college_ids: number[]; disabled: boolean; is_synthetic: boolean; last_login?: string | null
};

const STATE_TONE = { open: "blue", accepted: "green", revoked: "slate", expired: "amber" } as const;

/** Shows a one-time link with a copy button: invites and password reset links when email is off. */
function LinkBox({ title, link, note, onClose }: { title: string; link: string; note: string; onClose: () => void }) {
  const toast = useToast();
  return (
    <div className="rounded-lg border border-brand-200 bg-brand-50 p-3 text-sm" role="status">
      <div className="flex items-start justify-between gap-2">
        <div className="font-medium text-brand-800">{title}</div>
        <button onClick={onClose} aria-label="Close" className="rounded p-0.5 text-slate-500 hover:bg-surface"><X size={14} /></button>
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

type BulkResult = {
  results: { email: string; status: "invited" | "skipped"; link?: string; reason?: string }[];
  invalid: string[]; invited: number; skipped: number; emailing: boolean;
};

const EMAIL_RE = /^[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$/;
const previewEmails = (text: string) => {
  const pieces = text.split(/[\s,;]+/).map((p) => p.trim().replace(/^["'<>]+|["'<>]+$/g, "").trim()).filter((p) => p && !["email", "e-mail", "emails", "mail"].includes(p.toLowerCase()));
  const valid = pieces.filter((p) => EMAIL_RE.test(p)).map((p) => p.toLowerCase());
  return { count: new Set(valid).size, invalid: pieces.filter((p) => !EMAIL_RE.test(p)), duplicates: valid.length - new Set(valid).size };
};
function BulkResultBox({ result, onClose }: { result: BulkResult; onClose: () => void }) {
  const toast = useToast();
  const invited = result.results.filter((r) => r.status === "invited");
  const downloadCsv = () => {
    const rows = [["email", "status", "invite link or reason"],
    ...result.results.map((r) => [r.email, r.status, r.link ?? r.reason ?? ""])];
    const csv = rows.map((r) => r.map((c) => `"${c.replace(/"/g, '""')}"`).join(",")).join("\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    const a = document.createElement("a");
    a.href = url; a.download = "talentpath-invites.csv"; a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <div className="rounded-lg border border-brand-200 bg-brand-50 p-3 text-sm" role="status" data-testid="bulk-result">
      <div className="flex items-start justify-between gap-2">
        <div className="font-medium text-brand-800">
          {result.invited} invited{result.skipped ? `, ${result.skipped} skipped` : ""}{result.invalid.length ? `, ${result.invalid.length} not an email` : ""}
        </div>
        <button onClick={onClose} aria-label="Close" className="rounded p-0.5 text-slate-500 hover:bg-surface"><X size={14} /></button>
      </div>
      <p className="mt-1 text-xs text-slate-600">
        {result.emailing
          ? "Each person is being emailed their own link now. You can also download the links."
          : "Email is not set up, so send each person their own link yourself (download them below)."} Each link works once and expires in 7 days.
      </p>
      <div className="mt-2 max-h-64 overflow-auto rounded border border-brand-100 bg-surface">
        <table className="w-full text-left text-xs">
          <tbody className="divide-y divide-slate-100">
            {result.results.map((r) => (
              <tr key={r.email}>
                <td className="px-2 py-1.5">{r.email}</td>
                <td className="px-2"><Badge tone={r.status === "invited" ? "green" : "amber"}>{r.status}</Badge></td>
                <td className="px-2 text-slate-500">{r.status === "invited"
                  ? <button className="text-brand-700 hover:underline" onClick={() => { void navigator.clipboard?.writeText(r.link!); toast.success("Link copied"); }}>Copy link</button>
                  : r.reason}</td>
              </tr>
            ))}
            {result.invalid.map((x) => (
              <tr key={"bad-" + x}><td className="px-2 py-1.5">{x}</td><td className="px-2"><Badge tone="red">not an email</Badge></td><td /></tr>
            ))}
          </tbody>
        </table>
      </div>
      {invited.length > 0 && <Button size="sm" variant="outline" className="mt-2" onClick={downloadCsv}><Download size={14} aria-hidden /> Download links (CSV)</Button>}
    </div>
  );
}

/** Pick colleges with a drop-down (like Role); each chosen college shows as a chip that can be removed. */
function CollegePicker({ id, value, colleges, onChange }: { id?: string; value: number[]; colleges: College[]; onChange: (ids: number[]) => void }) {
  const left = colleges.filter((c) => !value.includes(c.id));
  return (
    <div className="space-y-2">
      <Select id={id} value="" data-testid="college-picker"
        onChange={(e) => { const v = Number(e.target.value); if (v) onChange([...value, v]); }}>
        <option value="">{left.length ? (value.length ? "Add another college…" : "Choose a college…") : "All colleges added"}</option>
        {left.map((c) => <option key={c.id} value={c.id}>{c.name}{c.city ? `, ${c.city}` : ""}</option>)}
      </Select>
      {value.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {value.map((cid) => {
            const c = colleges.find((x) => x.id === cid);
            return (
              <span key={cid} className="inline-flex items-center gap-1 rounded-full bg-brand-50 py-0.5 pl-2.5 pr-1 text-sm text-brand-800">
                {c?.name ?? `College ${cid}`}
                <button type="button" aria-label={`Remove ${c?.name ?? "college"}`} className="rounded-full p-0.5 hover:bg-surface/70"
                  onClick={() => onChange(value.filter((x) => x !== cid))}><X size={12} aria-hidden /></button>
              </span>
            );
          })}
        </div>
      )}
    </div>
  );
}

/** A manager's colleges as chips; Edit opens the same drop-down picker with Save and Cancel. */
function ManagerColleges({ ids, colleges, onSave }: { ids: number[]; colleges: College[]; onSave: (ids: number[]) => Promise<void> }) {
  const [editing, setEditing] = useState(false);
  const [picked, setPicked] = useState<number[]>(ids);
  const [busy, setBusy] = useState(false);
  const names = colleges.filter((c) => ids.includes(c.id));
  if (!editing) {
    return (
      <div className="flex flex-wrap items-center gap-1" data-no-row>
        {names.length ? names.map((c) => <Badge key={c.id} tone="blue">{c.name}</Badge>) : <span className="text-xs text-slate-500">No college yet</span>}
        <button type="button" className="ml-1 text-xs font-medium text-brand-700 hover:underline" data-testid="edit-manager-colleges"
          onClick={() => { setPicked(ids); setEditing(true); }}>Edit</button>
      </div>
    );
  }
  return (
    <div className="space-y-2 rounded-md border border-brand-200 bg-surface p-2" data-no-row>
      <div className="text-xs font-medium text-slate-600">Colleges this manager is responsible for</div>
      <CollegePicker value={picked} colleges={colleges} onChange={setPicked} />
      <div className="flex gap-2">
        <Button size="sm" loading={busy} onClick={async () => { setBusy(true); try { await onSave(picked); setEditing(false); } finally { setBusy(false); } }}>Save</Button>
        <Button size="sm" variant="ghost" onClick={() => setEditing(false)}>Cancel</Button>
      </div>
    </div>
  );
}

/** Administrators: give someone a different role, with the college (student, mentor) or colleges (manager) it needs. */
function RoleEditor({ person, colleges, onSave, onCancel }: {
  person: Person; colleges: College[];
  onSave: (body: { role: string; college_id: number | null; manager_college_ids: number[] }) => Promise<void>; onCancel: () => void
}) {
  const [role, setRole] = useState(person.role);
  const [collegeId, setCollegeId] = useState(person.college_id ? String(person.college_id) : "");
  const [grants, setGrants] = useState<number[]>(person.manager_college_ids);
  const [tried, setTried] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const real = colleges.filter((c) => !c.is_synthetic);
  const needsCollege = role === "student" || role === "mentor";
  const missing = needsCollege && !collegeId ? `Choose the college for this ${role}`
    : role === "manager" && grants.length === 0 ? "Choose at least one college this manager can see" : "";
  const changed = role !== person.role
    || (needsCollege && Number(collegeId) !== person.college_id)
    || (role === "manager" && [...grants].sort().join() !== [...person.manager_college_ids].sort().join());
  const save = async () => {
    setTried(true);
    if (missing) return;
    setBusy(true); setError(null);
    try {
      await onSave({ role, college_id: needsCollege ? Number(collegeId) : null, manager_college_ids: role === "manager" ? grants : [] });
    } catch (e) { setError(e); } finally { setBusy(false); }
  };
  return (
    <Card className="border-brand-200" data-testid="role-editor">
      <CardHeader title={`Change role: ${person.name}`}
        subtitle={`${person.email} is now ${ROLE_LABEL[person.role] ?? person.role}. Their learning history is kept; the new role applies the next time their screen loads.`} />
      <CardBody className="space-y-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="New role">{(id) => (
            <Select id={id} value={role} onChange={(e) => setRole(e.target.value)} data-testid="role-editor-role">
              {Object.entries(ROLE_LABEL).map(([k, label]) => <option key={k} value={k}>{label}</option>)}
            </Select>
          )}</Field>
          {needsCollege && (
            <Field label="College" error={tried && missing ? missing : undefined}>{(id) => (
              <Select id={id} value={collegeId} onChange={(e) => setCollegeId(e.target.value)} data-testid="role-editor-college">
                <option value="">Choose a college…</option>
                {real.map((c) => <option key={c.id} value={c.id}>{c.name}{c.city ? `, ${c.city}` : ""}</option>)}
              </Select>
            )}</Field>
          )}
          {role === "manager" && (
            <Field label="Colleges this manager is responsible for" error={tried && missing ? missing : undefined}>{(id) => (
              <CollegePicker id={id} value={grants} colleges={real} onChange={setGrants} />
            )}</Field>
          )}
        </div>
        {error ? <ErrorNote error={error} /> : null}
        <div className="flex gap-2">
          <Button loading={busy} disabled={!changed}
            onClick={() => void save()} data-testid="role-editor-save">Save role</Button>
          <Button variant="ghost" onClick={onCancel}>Cancel</Button>
        </div>
      </CardBody>
    </Card>
  );
}

export type PeopleView = "invite" | "invites" | "people";

type Who = "admin" | "manager" | "mentor";
const TITLES: Record<PeopleView, Record<Who, [string, string]>> = {
  invite: {
    admin: ["Invite & colleges", "Add colleges and invite managers, associates, mentors, students and administrators."],
    manager: ["Invite people", "Invite associates, and mentors for the colleges you are responsible for."],
    mentor: ["Invite students", "Invite the students of your college."]
  },
  invites: {
    admin: ["Invites", "Every invite sent, and whether it was accepted. An invite link works once and expires after 7 days."],
    manager: ["Invites", "The invites you sent, and whether they were accepted."],
    mentor: ["Invites", "The invites you sent, and whether they were accepted."]
  },
  people: {
    admin: ["People", "Everyone with an account: create a password reset link, or remove and give back access."],
    manager: ["Associates & mentors", "Associates, and mentors of your colleges: create a password reset link, or remove and give back access."],
    mentor: ["My students", "Create a password reset link for a student, or remove and give back access."]
  },
};
const ROLE_LABEL: Record<string, string> = { mentor: "Mentor", associate: "Associate", manager: "Manager", admin: "Administrator", student: "Student", tester: "Tester" };

/** Inviting and managing people is for administrators, managers and mentors; anyone else gets a plain "no access". */
export default function PeoplePage({ view = "invite" }: { view?: PeopleView }) {
  const { user } = useAuth();
  if (!user || !["admin", "manager", "mentor"].includes(user.role)) return <NoAccess title="People" />;
  return <PeopleManager view={view} />;
}

function PeopleManager({ view }: { view: PeopleView }) {
  const { user } = useAuth();
  const toast = useToast();
  const isAdmin = user?.role === "admin";
  const navigate = useNavigate();
  const who: Who = user?.role === "admin" ? "admin" : user?.role === "manager" ? "manager" : "mentor";
  const [scope, setScope] = useState<{ roles: string[]; colleges: { id: number; name: string; city: string }[] } | null>(null);
  const [colleges, setColleges] = useState<College[]>([]);
  const [invites, setInvites] = useState<Invite[] | null>(null);
  const [people, setPeople] = useState<Person[] | null>(null);
  const [loadError, setLoadError] = useState<unknown>(null);

  // state changes only when the answers arrive
  const load = useCallback(() =>
    Promise.all([api<College[]>("/api/colleges"), api<Invite[]>("/api/invites"),
    api<Person[]>("/api/people"), api<{ roles: string[]; colleges: { id: number; name: string; city: string }[] }>("/api/invites/scope")])
      .then(([c, i, p, sc]) => { setColleges(c); setInvites(i); setPeople(p); setScope(sc); setLoadError(null); }, setLoadError), []);
  useEffect(() => { void load(); }, [load]);

  const collegeName = useMemo(() => new Map(colleges.map((c) => [c.id, c.name])), [colleges]);

  // ---- search the people list: name, email, role or college; admins and managers can also pick a role ----
  const [query, setQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const peopleRoles = useMemo(() => [...new Set((people ?? []).map((p) => p.role))].sort(), [people]);
  const matching = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (people ?? []).filter((p) => (!roleFilter || p.role === roleFilter) && (!q || [p.name, p.email, ROLE_LABEL[p.role] ?? p.role,
    p.college_id ? collegeName.get(p.college_id) : "", ...p.manager_college_ids.map((id) => collegeName.get(id))]
      .some((v) => String(v ?? "").toLowerCase().includes(q))));
  }, [people, query, roleFilter, collegeName]);

  // ---- invite form ----
  const [email, setEmail] = useState("");
  const [role, setRole] = useState(user?.role === "mentor" ? "student" : user?.role === "manager" ? "associate" : "manager");
  // only roles this person may invite can be picked (adjusted during render, not in an effect)
  if (scope && scope.roles.length > 0 && !scope.roles.includes(role)) setRole(scope.roles[0]);
  const needsCollege = role === "mentor" || role === "student";
  const [collegeId, setCollegeId] = useState("");
  const [newCollege, setNewCollege] = useState("");
  const [newCity, setNewCity] = useState("");
  const [grants, setGrants] = useState<number[]>([]);
  const [grantsTried, setGrantsTried] = useState(false);
  const [inviteBusy, setInviteBusy] = useState(false);
  const [inviteError, setInviteError] = useState<unknown>(null);
  const [shown, setShown] = useState<{ title: string; link: string; note: string } | null>(null);
  const [many, setMany] = useState(false);
  const [bulkText, setBulkText] = useState("");
  const [bulkResult, setBulkResult] = useState<BulkResult | null>(null);
  const bulkPreview = useMemo(() => previewEmails(bulkText), [bulkText]);
  const bulkCount = bulkPreview.count;

  const readFile = async (file: File | undefined) => {
    if (!file) return;
    const text = await file.text();
    setBulkText((t) => (t.trim() ? t.trim() + "\n" : "") + text);
  };

  const newCollegeErr = collegeId === "new" ? v.shown(newCollege, v.collegeName(newCollege)) : null;
  const newCityErr = collegeId === "new" ? v.place(newCity) : null;

  const grantsMissing = isAdmin && role === "manager" && grants.length === 0;
  const sendInvite = async () => {
    if (newCollegeErr || newCityErr) return;
    if (grantsMissing) { setGrantsTried(true); return; }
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
      if (many) {
        const r = await api<BulkResult>("/api/invites/bulk", {
          method: "POST", json: {
            emails: bulkText, role, college_id: needsCollege && who !== "mentor" ? cid : null,
            manager_college_ids: role === "manager" ? grants : []
          }
        });
        setBulkResult(r); setShown(null);
        if (r.invited) setBulkText("");
        void load();
        return;
      }
      const inv = await api<Invite>("/api/invites", {
        method: "POST", json: {
          email, role, college_id: needsCollege && who !== "mentor" ? cid : null,
          manager_college_ids: role === "manager" ? grants : []
        }
      });
      const again = inv.reinvite ? " This email's account was removed: when they accept, the same account comes back with the new role and access is given back." : "";
      setShown({
        title: inv.emailed ? `Invite emailed to ${inv.email}` : `Invite link for ${inv.email}`, link: inv.link!, note: (inv.emailed
          ? "We emailed this link. You can also copy it. It works once and expires in 7 days."
          : "The email could not be sent (or email is not set up): send this link to the person yourself. It works once and expires in 7 days.") + again
      });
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
  const [collegeBusy, setCollegeBusy] = useState(false);
  const collegeErr = v.shown(collegeNameInput, v.collegeName(collegeNameInput));
  const cityErr = v.place(city);

  const addCollege = async () => {
    if (collegeErr || cityErr) return;
    if (collegeBusy) return; // a second click while saving would add the college twice
    setCollegeBusy(true);
    try {
      await api("/api/admin/colleges", { method: "POST", json: { name: collegeNameInput, city } });
      setCollegeNameInput(""); setCity("");
      toast.success("College added");
      void load();
    } catch (e) {
      toast.error(e);
    } finally {
      setCollegeBusy(false);
    }
  };

  const revoke = async (id: number) => {
    try { await api(`/api/invites/${id}`, { method: "DELETE" }); void load(); } catch (e) { toast.error(e); }
  };
  const resetLink = async (p: Person) => {
    try {
      const r = await api<{ link: string; minutes: number }>(`/api/people/${p.id}/reset-link`, { method: "POST" });
      setShown({
        title: `Password reset link for ${p.name}`, link: r.link,
        note: `Send this link to ${p.email}. It works once, for ${r.minutes} minutes.`
      });
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) { toast.error(e); }
  };
  const setAccess = async (p: Person, disabled: boolean) => {
    if (disabled && !window.confirm(`Remove ${p.name}'s access? They will be signed out and cannot sign in until access is given back.`)) return;
    try { await api(`/api/people/${p.id}/access`, { method: "PUT", json: { disabled } }); void load(); } catch (e) { toast.error(e); }
  };
  const [roleFor, setRoleFor] = useState<Person | null>(null);
  const changeRole = async (p: Person, body: { role: string; college_id: number | null; manager_college_ids: number[] }) => {
    await api(`/api/people/${p.id}/role`, { method: "PUT", json: body });
    toast.success(`${p.name} is now ${ROLE_LABEL[body.role] ?? body.role}`);
    setRoleFor(null);
    void load();
  };
  const openRole = (p: Person) => { setRoleFor(p); window.scrollTo({ top: 0, behavior: "smooth" }); };
  const setManagerColleges = async (p: Person, ids: number[]) => {
    try { await api(`/api/people/${p.id}/colleges`, { method: "PUT", json: { college_ids: ids } }); void load(); } catch (e) { toast.error(e); }
  };

  if (!user) return null;
  if (!scope) return <><PageHeader title={TITLES[view][who][0]} subtitle={TITLES[view][who][1]} /><div className={pageBody}>{loadError ? <ErrorNote error={loadError} onRetry={() => void load()} /> : <Spinner />}</div></>;

  return (
    <>
      <PageHeader title={TITLES[view][who][0]} subtitle={TITLES[view][who][1]} />
      <div className={pageBody}>
        {loadError ? <ErrorNote error={loadError} onRetry={() => void load()} /> : null}
        {shown && <LinkBox {...shown} onClose={() => setShown(null)} />}
        {bulkResult && <BulkResultBox result={bulkResult} onClose={() => setBulkResult(null)} />}
        {roleFor && <RoleEditor key={roleFor.id} person={roleFor} colleges={colleges} onSave={(b) => changeRole(roleFor, b)} onCancel={() => setRoleFor(null)} />}

        {view === "invite" && <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader title="Invite someone" subtitle={who === "admin" ? "Choose the role. Mentors and students join the college you choose; managers can also invite associates and mentors, and mentors their own students."
              : who === "manager" ? "Choose the role. A mentor joins the college you choose; an associate needs no college." : "The student joins your college."} />
            <CardBody>
              <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); void sendInvite(); }}>
                <div className="inline-flex rounded-md border border-slate-200 p-0.5 text-sm" role="group" aria-label="How many people">
                  <button type="button" aria-pressed={!many} onClick={() => setMany(false)}
                    className={`rounded px-3 py-1.5 ${!many ? "bg-brand-600 text-white" : "text-slate-600 hover:bg-slate-50"}`}>
                    <Mail size={13} className="mr-1 inline" aria-hidden />One person</button>
                  <button type="button" aria-pressed={many} onClick={() => setMany(true)} data-testid="invite-many"
                    className={`rounded px-3 py-1.5 ${many ? "bg-brand-600 text-white" : "text-slate-600 hover:bg-slate-50"}`}>
                    <Users size={13} className="mr-1 inline" aria-hidden />Many people</button>
                </div>
                {!many ? (
                  <Field label="Email">{(id) => <Input id={id} type="email" required value={email} onChange={(e) => setEmail(e.target.value)} data-testid="invite-email" />}</Field>
                ) : (
                  <div className="space-y-2">
                    <Field label="Emails" hint="Paste the emails, one per line or separated by commas, or upload a CSV file. Up to 100 at a time. Everyone gets the same role and college, and their own invite email.">{(id) => (
                      <Textarea id={id} rows={6} required value={bulkText} onChange={(e) => setBulkText(e.target.value)}
                        placeholder={"student1@college.edu\nstudent2@college.edu\n…"} data-testid="invite-emails" />
                    )}</Field>
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                      <label className="inline-flex cursor-pointer items-center gap-1 rounded-md border border-slate-200 px-2 py-1 hover:bg-slate-50">
                        <Upload size={13} aria-hidden /> Upload CSV
                        <input type="file" accept=".csv,.txt,text/csv,text/plain" className="sr-only" data-testid="invite-csv"
                          onChange={(e) => { void readFile(e.target.files?.[0]); e.target.value = ""; }} />
                      </label>
                      <span data-testid="invite-count">{bulkCount} email{bulkCount === 1 ? "" : "s"} found{bulkCount > 100 ? " (more than 100: split them)" : ""}</span>
                    </div>
                    {bulkPreview.invalid.length > 0 && <p className="break-all text-xs text-amber-700" data-testid="invite-invalid">Invalid entries (not invited): {bulkPreview.invalid.join(", ")}</p>}
                    {bulkPreview.duplicates > 0 && <p className="text-xs text-slate-500" data-testid="invite-duplicates">{bulkPreview.duplicates} duplicate(s) ignored</p>}
                  </div>
                )}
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
                    <Field label="New college name" error={newCollegeErr}>{(id) => <Input id={id} required minLength={2} maxLength={200} value={newCollege} onChange={(e) => setNewCollege(e.target.value)} data-testid="new-college-name" />}</Field>
                    <Field label="City" error={newCityErr}>{(id) => <Input id={id} maxLength={100} value={newCity} onChange={(e) => setNewCity(e.target.value)} data-testid="new-college-city" />}</Field>
                    <p className="text-xs text-slate-500 sm:col-span-2">The college is saved when you send the invite{who === "manager" ? ", and it is added to the colleges you are responsible for" : ""}.</p>
                  </div>
                )}
                {isAdmin && role === "manager" && (
                  <Field label="Colleges this manager can see" hint={colleges.length === 0 ? "Add a college first." : "Choose one or more colleges."}
                    error={grantsTried && grantsMissing ? "Choose at least one college this manager can see" : undefined}>{(id) => (
                      <CollegePicker id={id} value={grants} colleges={colleges} onChange={setGrants} />
                    )}</Field>
                )}
                <ErrorNote error={inviteError} />
                <Button loading={inviteBusy} disabled={Boolean(newCollegeErr || newCityErr)} data-testid="send-invite"><Mail size={14} aria-hidden /> {many ? `Send ${bulkCount || ""} invites`.replace("  ", " ") : "Send invite"}</Button>
              </form>
            </CardBody>
          </Card>

          {isAdmin && (
            <Card>
              <CardHeader title="Colleges" subtitle="Students and mentors belong to a college." />
              <CardBody className="space-y-4">
                <form className="grid gap-2 sm:grid-cols-[1fr_10rem_auto] sm:items-end" onSubmit={(e) => { e.preventDefault(); void addCollege(); }}>
                  <Field label="College name" error={collegeErr}>{(id) => <Input id={id} required minLength={2} maxLength={200} value={collegeNameInput} onChange={(e) => setCollegeNameInput(e.target.value)} data-testid="college-name" />}</Field>
                  <Field label="City" error={cityErr}>{(id) => <Input id={id} maxLength={100} value={city} onChange={(e) => setCity(e.target.value)} />}</Field>
                  <Button variant="outline" loading={collegeBusy} disabled={Boolean(collegeErr || cityErr)} data-testid="add-college">Add</Button>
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
          <CardHeader title={who === "admin" ? "People" : who === "manager" ? "Associates & mentors" : "My students"} subtitle="Select a person (or View profile) to open their profile. Create a password reset link, or remove and give back access." />
          <CardBody>
            {people !== null && people.length > 0 && (
              <div className="mb-3 flex flex-col gap-2 sm:flex-row sm:items-center">
                <div className="relative flex-1 sm:max-w-sm">
                  <Search size={14} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500" aria-hidden />
                  <Input type="search" className="pl-8" value={query} onChange={(e) => setQuery(e.target.value)} data-testid="people-search"
                    placeholder={who === "mentor" ? "Search name or email" : "Search name, email or college"}
                    aria-label={who === "mentor" ? "Search your students" : "Search people"} />
                </div>
                {peopleRoles.length > 1 && (
                  <Select aria-label="Filter by role" className="sm:w-44" value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)}>
                    <option value="">All roles</option>
                    {peopleRoles.map((r) => <option key={r} value={r}>{ROLE_LABEL[r] ?? r}</option>)}
                  </Select>
                )}
                <span className="text-xs text-slate-500" aria-live="polite">{matching.length} of {people.length} shown</span>
              </div>
            )}
            {people === null ? <Spinner /> : people.length === 0 ? <Empty>No one has joined yet.</Empty> : matching.length === 0 ? (
              <Empty action={<Button variant="outline" size="sm" onClick={() => { setQuery(""); setRoleFilter(""); }}>Clear search</Button>}>
                No one matches “{query.trim() || ROLE_LABEL[roleFilter] || roleFilter}”.</Empty>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-xs uppercase text-slate-500"><tr><th className="py-2 pr-3">Name</th><th className="hidden pr-3 sm:table-cell">Role</th><th className="hidden pr-3 sm:table-cell">College</th><th className="hidden pr-3 sm:table-cell">Access</th><th className="hidden sm:table-cell" /></tr></thead>
                  <tbody className="divide-y divide-slate-100">
                    {matching.map((p) => (
                      <tr key={p.id} data-testid="person-row"
                        className={`cursor-pointer hover:bg-brand-50/60 ${p.disabled ? "text-slate-500" : ""}`}
                        onClick={(e) => {
                          // a click anywhere on the row opens the profile, except on its buttons, links and pickers
                          if ((e.target as HTMLElement).closest("button, a, input, label, [data-no-row]")) return;
                          navigate(p.id === user.id ? "/profile" : `/people/${p.id}`);
                        }}>
                        <td className="py-2 pr-3">
                          <Link to={p.id === user.id ? "/profile" : `/people/${p.id}`} className="inline-flex items-center gap-1 font-medium text-brand-600 underline decoration-brand-300 underline-offset-2 hover:decoration-brand-600" title="Open profile">
                            {p.name}{p.id === user.id ? " (you)" : ""}<ChevronRight size={14} aria-hidden />
                          </Link>
                          <div className="break-all text-xs text-slate-500">{p.email}</div>
                          <div className="text-xs text-slate-500" data-testid="person-last-login">Last sign-in: {p.last_login ? formatDateTime(p.last_login) : "not signed in yet"}</div>
                          {/* phones: role, college, access and actions under the name instead of in cut-off columns */}
                          <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-slate-600 sm:hidden">
                            <span className="capitalize">{p.role}</span>
                            {p.college_id ? <span>· {collegeName.get(p.college_id)}</span> : null}
                            {p.disabled ? <Badge tone="red">removed</Badge> : <Badge tone="green">active</Badge>}
                          </div>
                          {p.role === "manager" && isAdmin && (
                            <div className="mt-1 sm:hidden" data-no-row>
                              <ManagerColleges ids={p.manager_college_ids} colleges={colleges} onSave={(ids) => setManagerColleges(p, ids)} />
                            </div>
                          )}
                          {p.id !== user.id && (
                            <div className="mt-1 flex flex-wrap gap-1 sm:hidden">
                              <Button size="sm" variant="outline" onClick={() => void resetLink(p)}><KeyRound size={14} aria-hidden /> Reset link</Button>
                              {isAdmin && <Button size="sm" variant="outline" onClick={() => openRole(p)}><UserCog size={14} aria-hidden /> Change role</Button>}
                              {p.disabled
                                ? <Button size="sm" variant="outline" onClick={() => void setAccess(p, false)}><UserCheck size={14} aria-hidden /> Give back</Button>
                                : <Button size="sm" variant="outline" onClick={() => void setAccess(p, true)}><UserX size={14} aria-hidden /> Remove</Button>}
                            </div>
                          )}
                        </td>
                        <td className="hidden pr-3 capitalize sm:table-cell">{p.role}</td>
                        <td className="hidden pr-3 sm:table-cell">
                          {p.role === "manager" && isAdmin ? (
                            <ManagerColleges ids={p.manager_college_ids} colleges={colleges}
                              onSave={(ids) => setManagerColleges(p, ids)} />
                          ) : p.college_id ? collegeName.get(p.college_id) : "—"}
                        </td>
                        <td className="hidden pr-3 sm:table-cell">{p.disabled ? <Badge tone="red">removed</Badge> : <Badge tone="green">active</Badge>}</td>
                        <td className="hidden whitespace-nowrap text-right sm:table-cell">
                          <Link to={p.id === user.id ? "/profile" : `/people/${p.id}`} data-testid="view-profile"
                            className="mr-1 inline-flex items-center gap-1 rounded-md px-2 py-1 text-sm font-medium text-brand-700 hover:bg-brand-50">
                            <Eye size={14} aria-hidden /> View profile
                          </Link>
                          {p.id !== user.id && (
                            <>
                              <Button size="sm" variant="ghost" onClick={() => void resetLink(p)} title="Create a password reset link"><KeyRound size={14} aria-hidden /> Reset link</Button>
                              {isAdmin && <Button size="sm" variant="ghost" onClick={() => openRole(p)} data-testid="change-role"><UserCog size={14} aria-hidden /> Change role</Button>}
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
    </>
  );
}
