import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { ErrorNote, Field, PasswordInput } from "@/components/ui/primitives";
import { FactorInput } from "./TwoFactor";
import { api, ApiError, type User } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import * as v from "@/lib/validate";
import { AuthShell } from "./AuthShell";

export default function ResetPage() {
  const { token = "" } = useParams();
  const navigate = useNavigate();
  const { signInWith } = useAuth();
  const [challenge,setChallenge]=useState(false);
  const [otp, setOtp] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { document.title = "Choose a new password · TalentPath"; }, []);

  const pwError = v.shown(password, v.newPassword(password));
  const confirmError = confirm && password !== confirm ? "The two passwords do not match" : null;

  const submit = async () => {
    if (pwError) return;
    if (password !== confirm) { setError(new Error("The two passwords do not match")); return; }
    setBusy(true);
    setError(null);
    try {
      const res = await api<{ token: string; user: User }>("/api/auth/reset", { method: "POST", json: { token, password, otp } });
      signInWith(res.token, res.user);
      navigate(res.user.role === "admin" ? "/people" : "/", { replace: true });
    } catch (e) {
      if(e instanceof ApiError && e.code==="otp_required"){setChallenge(true);return}
      setError(e);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell title="Choose a new password">
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); void submit(); }}>
        <Field label="New password" hint="At least 8 characters, with a letter and a number." error={pwError}>{(id) => <PasswordInput id={id} required minLength={8} maxLength={128} autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} />}</Field>
        <Field label="Confirm new password" error={confirmError}>{(id) => <PasswordInput id={id} required minLength={8} maxLength={128} autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} />}</Field>
        {challenge&&<FactorInput autoFocus value={otp} onChange={setOtp}/>}
          <ErrorNote error={error} />
        <Button className="w-full" loading={busy} disabled={Boolean(pwError || confirmError)}>Save password and sign in</Button>
      </form>
      <Link to="/login" className="mt-6 inline-block text-sm font-medium text-brand-700 hover:underline">Back to sign in</Link>
    </AuthShell>
  );
}
