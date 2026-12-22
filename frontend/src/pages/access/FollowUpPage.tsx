import { useState } from "react";
import { Link } from "react-router-dom";
import { BellRing, CheckCircle2, UserRoundSearch } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { Badge, Card, Empty, ErrorNote, PageSkeleton, Tabs } from "@/components/ui/primitives";
import { useToast } from "@/components/toast";
import { api } from "@/lib/api";
import { useApi, useAuth } from "@/lib/auth";

type Reason = { code: "not_started" | "inactive" | "failed_check" | "viva_failures" | "lead_never_signed_in" | "lead_inactive" | "team_stalled"; text: string };
type Scope = "managers" | "mentors" | "learners";
type Row = { user: { id: number; name: string; role: string; email: string }; last_active: string | null; reasons: Reason[];
  last_nudged: string | null; can_nudge: boolean };

const TONE = { not_started: "slate", inactive: "amber", failed_check: "red", viva_failures: "red",
  lead_never_signed_in: "slate", lead_inactive: "amber", team_stalled: "red" } as const;
const ROLE = { associate: "Associate", student: "Student", manager: "Manager", mentor: "Mentor" } as Record<string, string>;
const SUBTITLE: Record<Scope, string> = {
  managers: "Managers who have not signed in for 7 days, or whose own people need attention.",
  mentors: "Mentors who have not signed in for 7 days, or whose students need attention.",
  learners: "Learners who have not been active for 7 days, did not pass their last check, or failed their viva twice in a row.",
};
const EMPTY: Record<Scope, string> = {
  managers: "Every manager is active and their teams are on track.",
  mentors: "Every mentor is active and their students are on track.",
  learners: "Everyone you manage is on track. Nothing to follow up right now.",
};
const ago = (iso: string | null) => {
  if (!iso) return "Never";
  const days = Math.floor((Date.now() - new Date(iso).getTime()) / 86_400_000);
  return days <= 0 ? "Today" : days === 1 ? "Yesterday" : `${days} days ago`;
};

/** Mentors, managers and administrators: the people who need attention, with a one-click reminder. Administrators
 * start with their managers and can switch to mentors or learners; managers can also look at their mentors. */
export default function FollowUpPage() {
  const toast = useToast();
  const { user } = useAuth();
  const scopes: Scope[] = user?.role === "admin" ? ["managers", "mentors", "learners"] : user?.role === "manager" ? ["learners", "mentors"] : ["learners"];
  const [scope, setScope] = useState<Scope>(scopes[0]!);
  const { data, error, loading, reload, setData } = useApi<Row[]>(`/api/messages/follow-up?scope=${scope}`, [scope]);
  const [busy, setBusy] = useState<number | null>(null);
  const nudge = async (row: Row) => {
    setBusy(row.user.id);
    try {
      const r = await api<{ emailed: boolean }>(`/api/messages/follow-up/${row.user.id}/nudge`, { method: "POST" });
      setData((prev) => prev?.map((x) => x.user.id === row.user.id ? { ...x, can_nudge: false, last_nudged: new Date().toISOString() } : x) ?? prev);
      toast.success(`Reminder sent to ${row.user.name}${r.emailed ? " and emailed" : ""}`);
    } catch (err) {
      toast.error(err);
    } finally {
      setBusy(null);
    }
  };
  return (
    <>
      <PageHeader title="Follow-up" subtitle={SUBTITLE[scope]} />
      <div className={pageBody}>
        {scopes.length > 1 && (
          <Tabs value={scope} onChange={setScope} tabs={scopes.map((id) => ({ id, label: id.charAt(0).toUpperCase() + id.slice(1) }))} />
        )}
        {loading ? <PageSkeleton rows={3} /> : error ? <ErrorNote error={error} onRetry={() => void reload()} /> : !data?.length ? (
          <Empty icon={<CheckCircle2 size={28} className="text-emerald-600" />}>{EMPTY[scope]}</Empty>
        ) : (
          <Card>
            <p className="border-b border-slate-100 px-4 py-3 text-sm text-slate-600">
              <UserRoundSearch size={15} className="mr-1 inline align-[-2px]" aria-hidden />
              {data.length} {data.length === 1 ? "person needs" : "people need"} attention. <strong>Send reminder</strong> writes a short, encouraging
              message based on the reasons shown, to their Messages and email. You can remind each person once a day.
            </p>
            <ul className="divide-y divide-slate-100" data-testid="follow-up">
              {data.map((row) => (
                <li key={row.user.id} className="flex flex-col gap-3 px-4 py-3 sm:flex-row sm:items-center">
                  <div className="min-w-0 flex-1">
                    <Link to={`/people/${row.user.id}`} className="font-medium text-brand-700 hover:underline">{row.user.name}</Link>
                    <span className="ml-2 text-xs text-slate-500">{ROLE[row.user.role] ?? row.user.role} · last active {ago(row.last_active).toLowerCase()}</span>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {row.reasons.map((r) => <Badge key={r.code} tone={TONE[r.code]}>{r.text}</Badge>)}
                    </div>
                  </div>
                  <div className="shrink-0 text-right">
                    {row.can_nudge ? (
                      <Button size="sm" onClick={() => void nudge(row)} disabled={busy === row.user.id} data-testid={`nudge-${row.user.id}`}>
                        <BellRing size={15} aria-hidden /> {busy === row.user.id ? "Sending…" : "Send reminder"}
                      </Button>
                    ) : (
                      <span className="text-xs text-slate-500">Reminded {ago(row.last_nudged).toLowerCase()}</span>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </div>
    </>
  );
}
