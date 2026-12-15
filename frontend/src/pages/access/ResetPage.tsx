import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { ErrorNote, Field, Input } from "@/components/ui/primitives";
import { api, type User } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { AuthShell } from "./AuthShell";

export default function ResetPage() {
  const { token = "" } = useParams();
  const navigate = useNavigate();
  const { signInWith } = useAuth();
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { document.title = "Choose a new password · TalentPath"; }, []);

  const submit = async () => {
    if (password !== confirm) { setError(new Error("The two passwords do not match")); return; }
    setBusy(true);
    setError(null);
    try {
      const res = await api<{ token: string; user: User }>("/api/auth/reset", { method: "POST", json: { token, password } });
      signInWith(res.token, res.user);
      navigate(res.user.role === "admin" ? "/people" : "/", { replace: true });
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell title="Choose a new password">
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); void submit(); }}>
        <Field label="New password" hint="At least 8 characters.">{(id) => <Input id={id} type="password" required minLength={8} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />}</Field>
        <Field label="Confirm new password">{(id) => <Input id={id} type="password" required minLength={8} autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />}</Field>
        <ErrorNote error={error} />
        <Button className="w-full" loading={busy}>Save password and sign in</Button>
      </form>
      <Link to="/login" className="mt-6 inline-block text-sm font-medium text-brand-700 hover:underline">Back to sign in</Link>
    </AuthShell>
  );
}
