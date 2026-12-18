import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { ErrorNote, Field, Input, PasswordInput, Spinner } from "@/components/ui/primitives";
import { api, type User } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import * as v from "@/lib/validate";
import { AuthShell } from "./AuthShell";

type InviteInfo = { email: string; role: User["role"]; college: string | null; expires_at: string };

const ROLE_TEXT: Record<string, string> = {
  admin: "administrator", manager: "manager", mentor: "mentor", associate: "associate", student: "student",
};

export default function InvitePage() {
  const { token = "" } = useParams();
  const navigate = useNavigate();
  const { signInWith } = useAuth();
  const [info, setInfo] = useState<InviteInfo | null>(null);
  const [loadError, setLoadError] = useState<unknown>(null);
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [department, setDepartment] = useState("");
  const [year, setYear] = useState("");
  const [employeeId, setEmployeeId] = useState("");
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    document.title = "Accept invite · TalentPath";
    api<InviteInfo>(`/api/invites/token/${encodeURIComponent(token)}`).then(setInfo, setLoadError);
  }, [token]);

  const errs = {
    name: v.shown(name, v.personName(name)),
    department: v.shown(department, v.place(department)),
    employeeId: v.shown(employeeId, v.employeeId(employeeId)),
    password: v.shown(password, v.newPassword(password, info?.email)),
    confirm: confirm && password !== confirm ? "The two passwords do not match" : null,
  };
  const invalid = Object.values(errs).some(Boolean);

  const submit = async () => {
    if (invalid) return;
    if (password !== confirm) { setError(new Error("The two passwords do not match")); return; }
    setBusy(true);
    setError(null);
    try {
      const res = await api<{ token: string; user: User }>(`/api/invites/token/${encodeURIComponent(token)}/accept`, {
        method: "POST",
        json: { name, password, consent, department: department || null, year_of_study: year ? Number(year) : null,
                employee_id: employeeId || null },
      });
      signInWith(res.token, res.user);
      navigate(res.user.role === "admin" ? "/people" : "/", { replace: true });
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };

  if (loadError) {
    return (
      <AuthShell title="Invite not valid">
        <ErrorNote error={loadError} />
        <p className="mt-4 text-sm text-slate-600">Ask the person who invited you to send a new invite.</p>
        <Link to="/login" className="mt-4 inline-block text-sm font-medium text-brand-700 hover:underline">Go to sign in</Link>
      </AuthShell>
    );
  }
  if (!info) return <AuthShell title="Accept invite"><Spinner /> Checking your invite…</AuthShell>;

  const role = ROLE_TEXT[info.role] ?? info.role;
  return (
    <AuthShell title="Set up your account"
      subtitle={<>You were invited as a <b>{role}</b>{info.college ? <> at <b>{info.college}</b></> : null}.</>}>
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); void submit(); }}>
        <Field label="Email">{(id) => <Input id={id} value={info.email} disabled />}</Field>
        <Field label="Full name" hint={v.NAME_HINT} error={errs.name}>{(id) => <Input id={id} required minLength={2} maxLength={200} autoComplete="name" value={name} onChange={(e) => setName(v.nameChars(e.target.value))} />}</Field>
        {(info.role === "student" || info.role === "mentor") && (
          <Field label="Department" error={errs.department}>{(id) => <Input id={id} maxLength={100} value={department} onChange={(e) => setDepartment(e.target.value)} placeholder="For example CSE" />}</Field>
        )}
        {info.role === "student" && (
          <Field label="Year of study">{(id) => <Input id={id} type="number" min={1} max={6} value={year} onChange={(e) => setYear(e.target.value)} />}</Field>
        )}
        {(info.role === "associate" || info.role === "manager") && (
          <Field label="Employee ID" error={errs.employeeId}>{(id) => <Input id={id} maxLength={20} value={employeeId} onChange={(e) => setEmployeeId(e.target.value)} />}</Field>
        )}
        <Field label="Password" hint="At least 8 characters, with a letter and a number." error={errs.password}>{(id) => <PasswordInput id={id} required minLength={8} maxLength={128} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />}</Field>
        <Field label="Confirm password" error={errs.confirm}>{(id) => <PasswordInput id={id} required minLength={8} maxLength={128} autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />}</Field>
        <label className="flex items-start gap-2 text-sm text-slate-700">
          <input type="checkbox" className="mt-1" checked={consent} onChange={(e) => setConsent(e.target.checked)} data-testid="consent" />
          <span>I have read the <Link to="/privacy" target="_blank" className="font-medium text-brand-700 hover:underline">privacy notice</Link> and agree to TalentPath using my data as it describes.</span>
        </label>
        <ErrorNote error={error} />
        <Button className="w-full" loading={busy} disabled={!consent || invalid}>Create account</Button>
      </form>
    </AuthShell>
  );
}
