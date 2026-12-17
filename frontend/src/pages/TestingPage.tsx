import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Bug, Camera, FlaskConical, MessageCircleQuestion, MousePointerClick, PencilLine, Send } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { VIEWS } from "@/components/testing/TesterBar";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/primitives";
import { useToast } from "@/components/toast";
import { useAuth } from "@/lib/auth";

const HINTS: Record<string, string> = {
  student: "Diagnostic, roadmap, Learning Studio, checks, assessment and viva.",
  associate: "The same learning screens, with associate details and bench days.",
  mentor: "Your test college: sample students, college overview, invites, messages and follow-up.",
  manager: "College comparison, sample associates, projects and talent selection, invites.",
};

const STEPS = [
  { icon: MousePointerClick, text: "Click Report issue (bottom right) on the screen where the problem is." },
  { icon: Camera, text: "A screenshot of that screen is taken for you." },
  { icon: PencilLine, text: "Draw a box or an arrow on it to point at the problem." },
  { icon: Send, text: "Say what you did, what you expected and what happened, then send." },
];

/** A tester's home: pick a view to test, and how reporting works. */
export default function TestingPage() {
  const { user, viewAs } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const [busy, setBusy] = useState("");

  const open = async (role: string) => {
    setBusy(role);
    try {
      await viewAs(role);
      navigate("/");
    } catch (e) {
      toast.error(e);
    } finally {
      setBusy("");
    }
  };

  return (
    <>
      <PageHeader title="Testing" subtitle={`Test TalentPath as each kind of user${user?.role === "tester" ? "" : `. You're viewing as ${user?.role}`}.`} />
      <div className={pageBody}>
        <Card>
          <CardHeader title="Choose a view to test" subtitle="Each view is a test account in your own test college, with sample people and progress. Real people never see it, and it never sees them." />
          <CardBody className="grid gap-3 sm:grid-cols-2">
            {VIEWS.map((v) => (
              <div key={v.role} className="flex flex-col justify-between gap-3 rounded-lg border border-slate-200 p-4">
                <div>
                  <div className="flex items-center gap-2 font-semibold"><FlaskConical size={16} className="text-rose-600" aria-hidden /> {v.label}</div>
                  <p className="mt-1 text-sm text-slate-600">{HINTS[v.role]}</p>
                </div>
                <Button variant={user?.role === v.role ? "outline" : "default"} loading={busy === v.role} disabled={!!busy}
                        onClick={() => void open(v.role)} data-testid={`view-${v.role}`}>
                  {user?.role === v.role ? "You're in this view" : `Test as ${v.label}`}
                </Button>
              </div>
            ))}
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Reporting an issue" />
          <CardBody>
            <ol className="space-y-2">
              {STEPS.map((s, i) => (
                <li key={i} className="flex items-start gap-3 text-sm"><s.icon size={18} className="mt-0.5 shrink-0 text-rose-600" aria-hidden />{s.text}</li>
              ))}
            </ol>
            <p className="mt-4 text-sm text-slate-600">
              The administrator answers each report in <Link to="/queries" className="font-medium text-brand-700 hover:underline">Help & queries</Link>,
              where you can follow its status.
            </p>
            <div className="mt-3 flex flex-wrap gap-2 text-sm">
              <Button variant="outline" onClick={() => navigate("/queries")}><MessageCircleQuestion size={14} aria-hidden /> My reports</Button>
              <span className="flex items-center gap-1 text-slate-500"><Bug size={14} aria-hidden /> The administrator view isn't available for testing: it acts on real accounts.</span>
            </div>
          </CardBody>
        </Card>
      </div>
    </>
  );
}
