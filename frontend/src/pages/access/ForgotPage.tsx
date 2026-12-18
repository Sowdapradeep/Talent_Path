import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { ErrorNote, Field, Input } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { AuthShell } from "./AuthShell";

export default function ForgotPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState<{ email_enabled: boolean } | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { document.title = "Forgot password · TalentPath"; }, []);

  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      setSent(await api<{ email_enabled: boolean }>("/api/auth/forgot", { method: "POST", json: { email } }));
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell title="Forgot password">
      {sent ? (
        <div className="space-y-3 text-sm text-slate-700" role="status">
          {sent.email_enabled
            ? <>
                <p><b>Request received.</b> If <b>{email}</b> is registered with TalentPath, a link to choose a new password will arrive within a few minutes. It works for one hour.</p>
                <p>If you don't receive it, this email may not be registered: check the spelling, and look in your spam folder.</p>
              </>
            : <p>Password reset by email is not switched on yet.</p>}
          <p>If no email arrives, ask your mentor (students) or your TalentPath administrator for a reset link.</p>
        </div>
      ) : (
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); void submit(); }}>
          <Field label="Email">{(id) => <Input id={id} type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />}</Field>
          <ErrorNote error={error} />
          <Button className="w-full" loading={busy}>Send reset link</Button>
        </form>
      )}
      <Link to="/login" className="mt-6 inline-block text-sm font-medium text-brand-700 hover:underline">Back to sign in</Link>
    </AuthShell>
  );
}
