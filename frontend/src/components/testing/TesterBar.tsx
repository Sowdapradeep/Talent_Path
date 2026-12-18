import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Undo2 } from "lucide-react";
import { useToast } from "@/components/toast";
import { useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";

export const VIEWS = [
  { role: "student", label: "Student" }, { role: "associate", label: "Associate" },
  { role: "mentor", label: "Mentor" }, { role: "manager", label: "Manager" },
];

/** Testers viewing as a test account: a small button in the sidebar, next to Sign out, back to their own account.
 * Views are chosen on the Testing page. */
export function BackToTester({ compact = false }: { compact?: boolean }) {
  const { user, testerMode, backToTester } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  if (!testerMode || !user || user.role === "tester") return null;

  const back = async () => {
    setBusy(true);
    try {
      await backToTester();
      navigate("/testing");
    } catch (e) {
      toast.error(e);
    } finally {
      setBusy(false);
    }
  };

  return (
    <button type="button" disabled={busy} onClick={() => void back()} data-testid="back-to-tester"
            aria-label={compact ? "Back to tester account" : undefined} title="Back to tester account"
            className={cn("flex items-center gap-1.5 rounded-md text-xs font-medium text-brand-700 hover:bg-slate-100 disabled:opacity-50",
                          compact ? "p-1.5" : "px-2 py-1")}>
      <Undo2 size={14} aria-hidden />{!compact && "Back to tester account"}
    </button>
  );
}
