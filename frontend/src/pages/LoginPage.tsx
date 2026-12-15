import { useEffect, useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { Bot, Map, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, ErrorNote, Field, Input, SyntheticBanner } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const DEMO = [
  { email: "student@demo.talentpath.dev", label: "Student", hint: "College student" },
  { email: "mentor@demo.talentpath.dev", label: "Mentor", hint: "Own-college monitoring" },
  { email: "associate@demo.talentpath.dev", label: "Associate", hint: "20 bench days" },
  { email: "manager@demo.talentpath.dev", label: "Manager", hint: "Academic + workforce + projects" },
];

const POINTS = [
  { icon: Map, title: "A roadmap built from evidence", text: "A short adaptive diagnostic decides what you actually need to learn." },
  { icon: Bot, title: "An AI tutor beside your code", text: "The tutor sees your exercise, your code and your failing tests." },
  { icon: ShieldCheck, title: "Verified, not claimed", text: "An independent assessment and a code-specific viva verify each level." },
];

export default function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from ?? "/";
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [demo, setDemo] = useState(false);
  useEffect(() => { document.title = "Sign in · TalentPath"; }, []);
  useEffect(() => {
    api<{ demo_accounts: boolean }>("/api/public-config").then((c) => setDemo(c.demo_accounts), () => setDemo(false));
  }, []);
  if (user) return <Navigate to={from} replace />;

  const submit = async (e: string, p: string, who: string) => {
    setBusy(who);
    setError(null);
    try {
      await login(e, p);
      navigate(from, { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="grid min-h-full lg:grid-cols-2">
      <div className="hidden flex-col justify-center gap-8 bg-gradient-to-br from-[#263c9c] to-[#3b5bdb] p-12 text-white lg:flex">
        <div>
          <div className="flex items-center gap-3">
            <span className="grid size-20 place-items-center rounded-2xl bg-white/95 p-1.5 shadow-sm"><img src="/logo-mark.png" alt="" aria-hidden className="h-full w-full object-contain" /></span>
            <span className="font-logo text-4xl font-bold">TalentPath</span>
          </div>
          <p className="mt-2 max-w-md text-brand-100">One learning engine for students, mentors, associates and managers, run by seven cooperating AI agents.</p>
        </div>
        <ul className="space-y-5">
          {POINTS.map((p) => (
            <li key={p.title} className="flex max-w-md gap-3">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-white/15"><p.icon size={18} aria-hidden /></span>
              <div>
                <div className="font-medium">{p.title}</div>
                <div className="text-sm text-brand-100">{p.text}</div>
              </div>
            </li>
          ))}
        </ul>
      </div>
      <div className="flex items-center justify-center bg-gradient-to-br from-brand-50 to-white p-4 sm:p-6">
        <Card className="w-full max-w-md p-6 sm:p-8">
          <h1 className="font-heading text-2xl font-bold text-brand-700">Sign in</h1>
          <p className="mt-1 text-sm text-slate-500">One learning engine · four roles · seven agents · verified competency</p>
          <form className="mt-6 space-y-4" onSubmit={(e) => { e.preventDefault(); void submit(email, password, "form"); }}>
            <Field label="Email">{(id) => <Input id={id} type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />}</Field>
            <Field label="Password">{(id) => <Input id={id} type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />}</Field>
            <ErrorNote error={error} />
            <Button className="w-full" loading={busy === "form"} disabled={!!busy}>Sign in</Button>
          </form>
          <div className="mt-4 flex flex-wrap justify-between gap-2 text-sm">
            <Link to="/forgot" className="font-medium text-brand-700 hover:underline">Forgot password?</Link>
            <Link to="/privacy" className="text-slate-500 hover:underline">Privacy notice</Link>
          </div>
          {!demo && (
            <p className="mt-4 text-xs text-slate-500">TalentPath is invite-only. Students get an invite from their mentor;
              managers, mentors and associates from their Virtusa administrator.</p>
          )}
          {demo && <div className="mt-6">
            <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">Or try a demo account</div>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {DEMO.map((d) => (
                <Button key={d.email} variant="outline" className="h-auto flex-col items-start whitespace-normal py-2 text-left" disabled={!!busy}
                        onClick={() => void submit(d.email, "talentpath123", d.label)} data-testid={`demo-${d.label.toLowerCase()}`}>
                  <span>{busy === d.label ? "Signing in…" : d.label}</span>
                  <span className="text-xs font-normal text-slate-500">{d.hint}</span>
                </Button>
              ))}
            </div>
            <div className="mt-3"><SyntheticBanner /></div>
          </div>}
        </Card>
      </div>
    </div>
  );
}
