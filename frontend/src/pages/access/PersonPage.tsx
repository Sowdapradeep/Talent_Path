// Profile of one person, opened from People (administrators), Mentors (managers) or My students (mentors).
import { Passport } from "./Passport";
import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { FileCheck2, ImagePlus, Pencil, Trash2, Upload, X } from "lucide-react";
import { Avatar } from "@/components/Avatar";
import { AvatarCropper } from "@/components/AvatarCropper";
import { type AvatarCrop, CROP_START, cropAvatar, loadAvatar } from "@/lib/avatar";
import { PageHeader, pageBody } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, ErrorNote, Field, Input, LoadState, Progress, Select } from "@/components/ui/primitives";
import { useToast } from "@/components/toast";
import { api, tokenStore } from "@/lib/api";
import { useApi, useAuth } from "@/lib/auth";
import * as v from "@/lib/validate";
import { LEAVE_MESSAGE, useUnsavedWarning } from "@/lib/unsaved";
import { formatDateTime, formatDayMonth } from "@/lib/dates";
import type { About, LearnerProgress, PersonProfile } from "@/types/people";
import { certificateFileError } from "@/lib/certificateFile";

type ProfilePerson = PersonProfile["person"];

const ABOUT_LABELS: Record<string, string> = {
  daily_learning_hours: "Daily learning hours", department: "Department", year_of_study: "Year of study", employee_id: "Employee ID", experience_years: "Experience (years)",
  skill_cluster: "Skill cluster", current_project: "Current project", current_location: "Current location",
  permanent_location: "Permanent location", career_goal: "Career goal", interests: "Interests", certifications: "Certifications",
};

/** Opens a certificate a learner attached to a self-rated skill (owner and their managers only). */
async function downloadCertificate(uid: number, cert: { id: number; name: string }) {
  const res = await fetch(`/api/passport/person/${uid}/certificates/${cert.id}`, {
    headers: { Authorization: `Bearer ${tokenStore.get() ?? ""}` } });
  if (!res.ok) { window.alert("This certificate is no longer available."); return; }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(await res.blob());
  a.download = cert.name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function when(iso: string | null | undefined) {
  if (!iso) return "—";
  return formatDateTime(iso);
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-[minmax(8rem,40%)_1fr] gap-3 py-1.5 text-sm">
      <dt className="text-slate-500">{label}</dt>
      <dd className="min-w-0 break-words text-slate-900">{children}</dd>
    </div>
  );
}

/** Profile picture: choose an image, see it, then save or remove it. Saved on its own, apart from the form below. */
function AvatarEditor({ person, onChanged }: { person: ProfilePerson; onChanged: () => void }) {
  const toast = useToast();
  const { refresh } = useAuth();
  const input = useRef<HTMLInputElement>(null);
  // the chosen picture and where it sits in the round frame; the preview is exactly what will be saved
  const [picked, setPicked] = useState<{ img: HTMLImageElement; crop: AvatarCrop; preview: string } | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const preview = picked?.preview ?? null;
  const shown = preview ?? person.avatar;
  // the picture is read through an object URL: release it when the picture is dropped, replaced or the page closes
  const url = useRef<string | null>(null);
  const release = () => { if (url.current) URL.revokeObjectURL(url.current); url.current = null; };
  useEffect(() => release, []);
  const drop = () => { release(); setPicked(null); };
  const choose = async (file: File | undefined) => {
    setError(null);
    if (!file) return;
    try {
      const img = await loadAvatar(file);
      release();
      url.current = img.src;
      setPicked({ img, crop: CROP_START, preview: cropAvatar(img, CROP_START) });
    } catch (e) { drop(); setError(e); }
    if (input.current) input.current.value = "";
  };
  const move = (crop: AvatarCrop) => {
    if (!picked) return;
    try { setPicked({ ...picked, crop, preview: cropAvatar(picked.img, crop) }); } catch (e) { setError(e); }
  };
  const send = async (image: string | null) => {
    setBusy(true); setError(null);
    try {
      if (image) await api("/api/me/avatar", { method: "PUT", json: { image } });
      else await api("/api/me/avatar", { method: "DELETE" });
      drop();
      await refresh(); // the sidebar picture updates too
      toast.success(image ? "Profile picture saved" : "Profile picture removed");
      onChanged();
    } catch (e) { setError(e); } finally { setBusy(false); }
  };
  return (
    <section className="flex flex-col gap-3 sm:flex-row sm:items-center" aria-label="Profile picture" data-testid="avatar-editor">
      <Avatar name={person.name} src={shown} className="h-20 w-20 text-2xl" />
      <div className="space-y-2">
        <div className="text-sm font-medium text-slate-700">Profile picture</div>
        <p className="text-xs text-slate-500">PNG, JPEG or WebP. After choosing, drag and zoom to fit it in the circle.</p>
        <input ref={input} type="file" accept="image/png,image/jpeg,image/webp" className="sr-only" id="avatar-file"
          data-testid="avatar-file" onChange={(e) => void choose(e.target.files?.[0])} />
        <div className="flex flex-wrap gap-2">
          <Button type="button" size="sm" variant="outline" onClick={() => input.current?.click()} disabled={busy}>
            <ImagePlus size={14} aria-hidden /> {person.avatar || preview ? "Choose another picture" : "Choose a picture"}
          </Button>
          {preview && <Button type="button" size="sm" loading={busy} onClick={() => void send(preview)} data-testid="avatar-save">Save picture</Button>}
          {preview && <Button type="button" size="sm" variant="ghost" onClick={() => { drop(); setError(null); }}>Cancel</Button>}
          {!preview && person.avatar && (
            <Button type="button" size="sm" variant="ghost" loading={busy} onClick={() => void send(null)} data-testid="avatar-remove">
              <Trash2 size={14} aria-hidden /> Remove picture
            </Button>
          )}
        </div>
        {picked && <AvatarCropper img={picked.img} crop={picked.crop} onChange={move} />}
        {preview && <p className="text-xs text-amber-700" role="status">Preview only: select Save picture to keep it.</p>}
        <ErrorNote error={error} />
      </div>
    </section>
  );
}

const pct = (x: number | null | undefined) => (x == null ? "—" : `${Math.round(x * 100)}%`);
const shortDate = (iso: string) => formatDayMonth(iso);

/** For a mentor following up: sign-ins, practice and what the learner is working on now. */
function ActivityCard({ a }: { a: LearnerProgress["activity"] }) {
  const none = !a.last_login && !a.last_seen && !a.last_practice && !a.current_module;
  return (
    <Card data-testid="activity-card">
      <CardHeader title="Activity" subtitle="Sign-ins, practice and what they are working on" />
      <CardBody className="text-sm">
        {none ? (
          <p className="text-slate-500" data-testid="activity-empty">No activity recorded yet. Sign-ins and visits are recorded from the first time they sign in; practice appears once they run code or answer a quiz.</p>
        ) : (
          <dl className="divide-y divide-slate-100">
            <Row label="Last sign-in">{a.last_login ? when(a.last_login) : "Not recorded yet"}</Row>
            <Row label="Last visit">{a.last_seen ? when(a.last_seen) : "Not recorded yet"}</Row>
            <Row label="Last practice">{a.last_practice ? when(a.last_practice) : "No practice yet"}</Row>
            <Row label="Last practised">{a.last_practised ? `${a.last_practised.name}${a.last_practised.technology ? ` (${a.last_practised.technology})` : ""}` : "—"}</Row>
            <Row label="Current module">{a.current_module ? `${a.current_module.title} · ${a.current_module.phase}` : "No roadmap in progress"}</Row>
          </dl>
        )}
      </CardBody>
    </Card>
  );
}

const STAGE_TONE: Record<string, "slate" | "blue" | "amber" | "violet" | "green"> = {
  "Not started": "slate", Diagnostic: "blue", Learning: "blue", "Re-learning a weak topic": "amber",
  "Independent assessment": "violet", Viva: "violet", "Roadmap complete": "green", Verified: "green",
};

/** Stage, the topics with the most mistakes, and weekly accuracy: all from recorded answers and code runs. */
function ProgressCard({ p }: { p: LearnerProgress }) {
  const st = p.stage;
  const imp = p.improvement;
  return (
    <Card data-testid="progress-card">
      <CardHeader title="Progress" subtitle="Learning stage, major mistakes and improvement over time" />
      <CardBody className="space-y-5 text-sm">
        <section>
          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Learning stage</h3>
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={STAGE_TONE[st.stage] ?? "slate"}>{st.stage}</Badge>
            <span className="text-slate-700" data-testid="stage-detail">{st.detail}</span>
          </div>
          {st.total && st.done != null ? (
            <div className="mt-2 space-y-1">
              <Progress value={st.done / st.total} label="Roadmap steps done" />
              <div className="text-xs text-slate-600">{st.done} of {st.total} roadmap steps done{st.goal ? ` · ${st.goal}` : ""}</div>
            </div>
          ) : null}
        </section>

        <section>
          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Major mistakes</h3>
          {p.mistakes.length === 0 ? (
            <p className="text-slate-500" data-testid="mistakes-empty">No mistakes recorded yet. Topics appear here when answers or code runs score below 50%.</p>
          ) : (
            <ul className="divide-y divide-slate-100" data-testid="mistakes">
              {p.mistakes.map((m) => (
                <li key={m.concept_id} className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 py-2">
                  <div className="min-w-0">
                    <div className="font-medium text-slate-900">{m.topic}{m.technology ? <span className="font-normal text-slate-500"> · {m.technology}</span> : null}</div>
                    <div className="text-xs text-slate-600">{m.mistakes} of {m.attempts} attempts wrong · mostly {m.kind} · last {when(m.last)}</div>
                  </div>
                  {m.now_mastered ? <Badge tone="green">Now mastered</Badge> : <Badge tone="red">Still weak</Badge>}
                </li>
              ))}
            </ul>
          )}
        </section>

        <section>
          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Improvement over time</h3>
          {!imp.enough ? (
            <p className="text-slate-500" data-testid="improvement-empty">Not enough data yet. Improvement shows once there is scored practice in at least two different weeks of the last eight.</p>
          ) : (
            <div data-testid="improvement">
              <p className="mb-2 text-slate-700">
                Accuracy went from <b>{pct(imp.first.accuracy)}</b> (week of {shortDate(imp.first.week_start)}) to <b>{pct(imp.latest.accuracy)}</b> (week of {shortDate(imp.latest.week_start)}):{" "}
                <b className={imp.change >= 0 ? "text-emerald-700" : "text-red-700"}>{imp.change >= 0 ? "+" : "−"}{Math.abs(Math.round(imp.change * 100))} points</b>.
              </p>
              <table className="w-full text-xs">
                <caption className="sr-only">Weekly accuracy of scored answers and code runs</caption>
                <thead className="sr-only"><tr><th>Week of</th><th>Accuracy</th><th>Answers</th></tr></thead>
                <tbody>
                  {imp.weeks.map((w) => (
                    <tr key={w.week_start}>
                      <th scope="row" className="w-16 py-0.5 pr-2 text-left font-normal text-slate-600">{shortDate(w.week_start)}</th>
                      <td className="py-0.5">
                        {w.accuracy == null ? <span className="text-slate-500">no practice</span> : (
                          <div className="flex items-center gap-2">
                            <div className="h-2 flex-1 rounded-full bg-slate-100">
                              <div className="h-2 rounded-full bg-brand-500" style={{ width: `${Math.max(2, w.accuracy * 100)}%` }} />
                            </div>
                            <span className="w-10 text-right tabular-nums text-slate-700">{pct(w.accuracy)}</span>
                          </div>
                        )}
                      </td>
                      <td className="w-20 py-0.5 pl-2 text-right text-slate-500">{w.answers ? `${w.answers} answer${w.answers === 1 ? "" : "s"}` : ""}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      </CardBody>
    </Card>
  );
}

const list = (v: unknown) => (Array.isArray(v) ? v.join(", ") : "");
const split = (v: string) => v.split(",").map((x) => x.trim()).filter(Boolean);

/** Certifications on your profile: each one is uploaded with its provider and name; remove ones you no longer want. */
function CertificationsEditor({ items, onAdded, onRemove }: { items: string[]; onAdded: (entry: string) => void; onRemove: (entry: string) => void }) {
  const toast = useToast();
  const [fileKey, setFileKey] = useState(0); // a new key clears the chosen file
  const [provider, setProvider] = useState("");
  const [name, setName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [tried, setTried] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const errs = { provider: v.certificateText(provider, "The provider"), name: v.certificateText(name, "The certificate name"), file: certificateFileError(file) };
  const show = (e: string | null, value: string) => (tried || value ? e : null);
  const upload = async () => {
    setTried(true);
    if (errs.provider || errs.name || errs.file || !file) return;
    setBusy(true); setError(null);
    try {
      const body = new FormData();
      body.append("file", file);
      body.append("certificate", v.tidy(name));
      body.append("issuer", v.tidy(provider));
      const saved = await api<{ certification: string }>("/api/passport/certificates", { method: "POST", body });
      onAdded(saved.certification);
      setProvider(""); setName(""); setFile(null); setTried(false);
      setFileKey((k) => k + 1);
      toast.success("Certificate uploaded");
    } catch (e) { setError(e); } finally { setBusy(false); }
  };
  return (
    <section className="space-y-3 sm:col-span-2" aria-label="Certifications" data-testid="certifications-editor">
      <div>
        <div className="text-sm font-medium text-slate-700">Certifications</div>
        <p className="text-xs text-slate-500">Upload each certificate with its provider and name. Letters, numbers and spaces only.</p>
      </div>
      {items.length > 0 && (
        <ul className="flex flex-wrap gap-2" data-testid="certifications-list">
          {items.map((c) => (
            <li key={c} className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 py-1 pl-2.5 pr-1 text-xs text-slate-700">
              <FileCheck2 size={14} className="text-emerald-600" />{c}
              <button type="button" className="rounded-full p-0.5 text-slate-400 hover:bg-slate-200 hover:text-slate-700"
                      aria-label={`Remove ${c}`} onClick={() => onRemove(c)}><X size={12} /></button>
            </li>
          ))}
        </ul>
      )}
      <div className="grid gap-3 sm:grid-cols-3">
        <Field label="Provider" error={show(errs.provider, provider)}>{(id) => <Input id={id} maxLength={80} value={provider} onChange={(e) => setProvider(e.target.value)} placeholder="e.g. Amazon Web Services" data-testid="cert-provider" />}</Field>
        <Field label="Certificate name" error={show(errs.name, name)}>{(id) => <Input id={id} maxLength={80} value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Cloud Practitioner" data-testid="cert-name" />}</Field>
        <Field label="Certificate file (PDF, JPG or PNG, up to 5 MB)" error={tried ? errs.file : null}>{(id) => <Input key={fileKey} id={id} type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" onChange={(e) => setFile(e.target.files?.[0] ?? null)} data-testid="cert-file" />}</Field>
      </div>
      <ErrorNote error={error} />
      <Button type="button" variant="outline" size="sm" loading={busy} onClick={() => void upload()} data-testid="cert-upload"><Upload size={14} />Upload certificate</Button>
    </section>
  );
}

/** Your own details: what every role can change, plus the fields that belong to your role. */
function EditProfile({ person, about, onSaved, onCancel, onPictureChanged }: { person: ProfilePerson; about: About; onSaved: () => void; onCancel: () => void; onPictureChanged: () => void }) {
  const toast = useToast();
  const { refresh } = useAuth();
  const role: string = person.role;
  const learner = role !== "admin";
  const [initial] = useState(() => ({
    ...(() => { const n = v.splitName(person.name ?? ""); return { first: n.first, middle: n.middle, last: n.last }; })(), department: about.department ?? "", year_of_study: about.year_of_study ? String(about.year_of_study) : "",
    career_goal: about.career_goal ?? "", interests: list(about.interests), certifications: [...(about.certifications ?? [])] as string[],
    current_location: about.current_location ?? "", permanent_location: about.permanent_location ?? "",
    experience_years: about.experience_years != null ? String(about.experience_years) : "", skill_cluster: about.skill_cluster ?? "",
    hours: String(about.daily_learning_hours ?? 2),
  }));
  const [f, setF] = useState(initial);
  const [saved, setSaved] = useState(initial.certifications); // uploads are saved at once; removals wait for Save
  const dirty = JSON.stringify({ ...f, certifications: null }) !== JSON.stringify({ ...initial, certifications: null }) || JSON.stringify(f.certifications) !== JSON.stringify(saved);
  useUnsavedWarning(dirty);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((x) => ({ ...x, [k]: e.target.value }));
  const listError = (text: string, max: number) => {
    const items = split(text);
    if (items.length > max) return `At most ${max} entries`;
    if (items.some((x) => x.length > 80)) return "Each entry can be at most 80 characters";
    return items.map(v.interest).find(Boolean) ?? null;
  };
  const fullName = [f.first, f.middle, f.last].map(v.tidy).filter(Boolean).join(" ");
  const nameChanged = fullName !== v.tidy(person.name ?? "");
  const errs: Record<string, string | null> = {
    first: nameChanged ? v.namePart(f.first, true) : null, middle: nameChanged ? v.namePart(f.middle) : null, last: nameChanged ? v.namePart(f.last) : null, department: v.place(f.department, 100), skill_cluster: v.place(f.skill_cluster, 100),
    current_location: v.location(f.current_location, 100),
    permanent_location: v.location(f.permanent_location, 100), career_goal: learner ? v.place(f.career_goal, 200) : null,
    interests: learner ? listError(f.interests, 20) : null,
  };
  const invalid = Object.values(errs).some(Boolean);
  const save = async () => {
    if (invalid) return;
    setBusy(true); setError(null);
    const body: Record<string, unknown> = {
      ...(nameChanged ? { first_name: v.tidy(f.first), middle_name: v.tidy(f.middle), last_name: v.tidy(f.last) } : {}),
      current_location: f.current_location, permanent_location: f.permanent_location,
      // administrators do not learn, so they have no learning hours, goal, interests or certifications
      ...(learner ? { career_goal: f.career_goal, interests: split(f.interests), certifications: f.certifications, daily_learning_hours: Number(f.hours) } : {}),
    };
    if (role === "student" || role === "mentor") body.department = f.department;
    if (role === "student" && f.year_of_study) body.year_of_study = Number(f.year_of_study);
    if (role === "associate" || role === "manager") {
      if (f.experience_years !== "") body.experience_years = Number(f.experience_years);
      body.skill_cluster = f.skill_cluster;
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
      <CardBody className="space-y-6">
        <AvatarEditor person={person} onChanged={onPictureChanged} />
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); void save(); }} data-testid="edit-profile-form">
          <div className="grid gap-4 sm:col-span-2 sm:grid-cols-3">
            <Field label="First name" hint={v.NAME_HINT} error={errs.first}>{(id) => <Input id={id} required maxLength={60} value={f.first} onChange={(e) => setF((x) => ({ ...x, first: v.nameChars(e.target.value) }))} data-testid="first-name" />}</Field>
            <Field label="Middle name" hint="Optional" error={errs.middle}>{(id) => <Input id={id} maxLength={60} value={f.middle} onChange={(e) => setF((x) => ({ ...x, middle: v.nameChars(e.target.value) }))} data-testid="middle-name" />}</Field>
            <Field label="Last name" hint="Optional" error={errs.last}>{(id) => <Input id={id} maxLength={60} value={f.last} onChange={(e) => setF((x) => ({ ...x, last: v.nameChars(e.target.value) }))} data-testid="last-name" />}</Field>
          </div>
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
          {(role === "associate" || role === "manager") && (
            <>
              <Field label="Experience (years)">{(id) => <Input id={id} type="number" min={0} max={60} step={0.5} value={f.experience_years} onChange={set("experience_years")} />}</Field>
              <Field label="Skill cluster" error={errs.skill_cluster}>{(id) => <Input id={id} maxLength={100} value={f.skill_cluster} onChange={set("skill_cluster")} placeholder="e.g. Java full stack" />}</Field>

            </>
          )}
          {learner && <Field label="Daily learning hours">{id=><Input id={id} type="number" required min={1} max={24} step={0.5} value={f.hours} onChange={set("hours")}/>}</Field>}
          <Field label="Current location" error={errs.current_location}>{(id) => <Input id={id} maxLength={100} value={f.current_location} onChange={set("current_location")} />}</Field>
          <Field label="Permanent location" error={errs.permanent_location}>{(id) => <Input id={id} maxLength={100} value={f.permanent_location} onChange={set("permanent_location")} />}</Field>
          {learner && <><div className="sm:col-span-2">
            <Field label="Career goal" error={errs.career_goal}>{(id) => <Input id={id} maxLength={200} value={f.career_goal} onChange={set("career_goal")} placeholder="e.g. Become a backend developer" />}</Field>
          </div>
          <div className="sm:col-span-2">
            <Field label="Interests" hint="Words only, separated with commas" error={errs.interests}>{(id) => <Input id={id} value={f.interests} onChange={set("interests")} placeholder="e.g. web apps, data science" data-testid="interests" />}</Field>
          </div>
          <CertificationsEditor items={f.certifications}
            onAdded={(c) => { setF((x) => ({ ...x, certifications: [...x.certifications, c] })); setSaved((s) => [...s, c]); }}
            onRemove={(c) => setF((x) => ({ ...x, certifications: x.certifications.filter((y) => y !== c) }))} /></>}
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
  const data = useApi<PersonProfile>(`/api/people/${id}`, [id]);
  const p = data.data?.person;
  const [editing, setEditing] = useState(false);
  // the edit form belongs to the profile it was opened on: another person's profile opens read-only
  const [editingFor, setEditingFor] = useState(id);
  if (editingFor !== id) { setEditingFor(id); setEditing(false); }
  // the full learning details screen is for mentors and managers (college monitoring)
  const monitors = user?.role === "mentor" || user?.role === "manager";
  const mine = own || (!!p && !!user && p.id === user.id);
  return (
    <div>
      <PageHeader title={p?.name ?? "Profile"} subtitle={p ? `${p.role_title}${p.college ? " · " + p.college : ""}` : undefined} back={own ? undefined : "/people/directory"}
        action={mine && p && !editing ? <Button variant="outline" onClick={() => setEditing(true)} data-testid="edit-profile"><Pencil size={14} aria-hidden /> Edit profile</Button> : undefined} />
      <div className={pageBody}>
        <LoadState state={data}>{(d) => {
          const L = d.learning;
          if (editing) return <EditProfile person={d.person} about={d.about} onCancel={() => setEditing(false)} onSaved={() => { setEditing(false); data.reload(); }} onPictureChanged={() => data.reload()} />;
          return (
            <Passport key={d.person.id} d={d} mine={mine} edit={()=>setEditing(true)}>
            <div className="grid gap-4 lg:grid-cols-3">
              <Card className="self-start lg:col-span-1">
                <CardHeader title="Account" action={<Badge tone={d.person.disabled?"red":"green"}>{d.person.disabled?"Access removed":"Active"}</Badge>}/>
                <CardBody>
                  <dl className="divide-y divide-slate-100">
                    <Row label="Role">{d.person.role_title}</Row>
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
                            <div className="text-2xl font-semibold">{d.admin?.people[k]}</div><div className="text-slate-500">{label}</div>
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

                {d.progress && <ActivityCard a={d.progress.activity} />}
                {d.progress && <ProgressCard p={d.progress} />}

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
                          <ul className="space-y-1">{L.goals.map((g, i) => (
                            <li key={i} className="flex items-center justify-between gap-2"><span>{g.label}</span><Badge tone={g.status === "active" ? "green" : "slate"}>{g.status}</Badge></li>
                          ))}</ul>
                        )}
                      </section>
                      <section>
                        <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Verified skills</h3>
                        {L.verified.length === 0 ? <p className="text-slate-500">No skill verified yet.</p> : (
                          <div className="flex flex-wrap gap-1">{L.verified.map((v) => (
                            <Badge key={v.technology} tone={v.met ? "green" : "amber"}>{v.technology} · {v.met ? `level ${v.level}` : "not yet met"}</Badge>
                          ))}</div>
                        )}
                      </section>
                      {L.claimed.length > 0 && (
                        <section>
                          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Self-rated skills (not verified)</h3>
                          <div className="flex flex-wrap gap-1">{L.claimed.map(({ technology_id, level, certificate }) => (
                            <Badge key={technology_id}>{technology_id} · level {level}{certificate && (
                              <> · <button type="button" className="underline" data-testid="claim-certificate"
                                  onClick={() => void downloadCertificate(d.person.id, certificate)}>certificate</button></>
                            )}</Badge>))}</div>
                        </section>
                      )}
                      {L.weak_topics.length > 0 && (
                        <section>
                          <h3 className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Topics that need help</h3>
                          <div className="flex flex-wrap gap-1">{L.weak_topics.map((w) => <Badge key={w.concept_id} tone="red">{w.name}</Badge>)}</div>
                        </section>
                      )}
                    </CardBody>
                  </Card>
                )}
              </div>
            </div>
            </Passport>
          );
        }}</LoadState>
      </div>
    </div>
  );
}
