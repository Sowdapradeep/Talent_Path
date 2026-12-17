import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { FlaskConical, Undo2 } from "lucide-react";
import { useToast } from "@/components/toast";
import { useAuth } from "@/lib/auth";

export const VIEWS = [
  { role: "student", label: "Student" }, { role: "associate", label: "Associate" },
  { role: "mentor", label: "Mentor" }, { role: "manager", label: "Manager" },
];

/** Testers only: a slim bar above every screen showing which view is in use, with a switch. */
export function TesterBar() {
  const { user, testerMode, viewAs, backToTester } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  if (!testerMode || !user) return null;
  const current = user.role === "tester" ? "" : user.role;

  const switchTo = async (role: string) => {
    setBusy(true);
    try {
      if (role) await viewAs(role);
      else await backToTester();
      navigate(role ? "/" : "/testing");
    } catch (e) {
      toast.error(e);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex shrink-0 flex-wrap items-center gap-x-3 gap-y-1 border-b border-rose-200 bg-rose-50 px-3 py-1.5 text-xs text-rose-900 sm:px-4 dark:border-rose-900 dark:bg-rose-950 dark:text-rose-100">
      <Link to="/testing" className="flex items-center gap-1.5 font-semibold hover:underline"><FlaskConical size={14} aria-hidden /> Testing</Link>
      <label className="flex items-center gap-1.5">
        <span>View as</span>
        <select value={current} disabled={busy} onChange={(e) => void switchTo(e.target.value)} data-testid="view-as"
                className="rounded border border-rose-300 bg-surface px-1.5 py-0.5 text-xs text-slate-800">
          <option value="">Tester (my account)</option>
          {VIEWS.map((v) => <option key={v.role} value={v.role}>{v.label}</option>)}
        </select>
      </label>
      {current && (
        <button type="button" disabled={busy} onClick={() => void switchTo("")} className="flex items-center gap-1 hover:underline">
          <Undo2 size={12} aria-hidden /> Back to my account</button>
      )}
      <span className="hidden text-rose-700 md:inline dark:text-rose-300">Test data only: real people never see what you do here.</span>
    </div>
  );
}
