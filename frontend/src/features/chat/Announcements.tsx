import { useState } from "react";
import { Inbox } from "lucide-react";
import { Badge, Empty, ErrorNote, PageSkeleton } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useApi } from "@/lib/auth";
import { formatDateTime } from "@/lib/dates";

type Received = { id: number; kind: "message" | "nudge"; subject: string; body: string; sent_at: string; read: boolean;
  from: { id: number; name: string; role: string } };

const ROLE = { admin: "Administrator", manager: "Manager", mentor: "Mentor", associate: "Associate", student: "Student", tester: "Tester" } as Record<string, string>;
const when = (iso: string) => formatDateTime(iso);

/** The announcements and reminders sent to this person (one-way), opened from the chat list. */
export function Announcements({ onRead }: { onRead?: () => void }) {
  const { data, error, loading, reload, setData } = useApi<Received[]>("/api/messages/inbox");
  const [open, setOpen] = useState<number | null>(null);
  const toggle = async (m: Received) => {
    setOpen(open === m.id ? null : m.id);
    if (!m.read) {
      setData((prev) => prev?.map((x) => (x.id === m.id ? { ...x, read: true } : x)) ?? prev);
      try { await api(`/api/messages/${m.id}/read`, { method: "POST" }); onRead?.(); } catch { /* read state is cosmetic */ }
    }
  };
  if (loading && !data) return <div className="p-4"><PageSkeleton rows={3} /></div>;
  if (error) return <div className="p-4"><ErrorNote error={error} onRetry={() => void reload()} /></div>;
  if (!data?.length) {
    return <div className="p-4"><Empty icon={<Inbox size={28} />}>No announcements yet. When your mentor or manager sends a reminder or announcement, it appears here and in your email.</Empty></div>;
  }
  return (
    <ul className="divide-y divide-slate-100" data-testid="inbox">
      {data.map((m) => (
        <li key={m.id}>
          <button type="button" onClick={() => void toggle(m)} aria-expanded={open === m.id}
            className="flex w-full items-start gap-3 px-4 py-3 text-left hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500">
            <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${m.read ? "bg-transparent" : "bg-brand-600"}`} aria-hidden />
            <span className="min-w-0 flex-1">
              <span className="flex flex-wrap items-center gap-2">
                <span className={`truncate ${m.read ? "text-slate-700" : "font-semibold text-slate-900"}`}>{m.subject}</span>
                {m.kind === "nudge" && <Badge tone="amber">Reminder</Badge>}
                {!m.read && <span className="sr-only">unread</span>}
              </span>
              <span className="block text-xs text-slate-500">{m.from.name} · {ROLE[m.from.role] ?? "TalentPath"} · {when(m.sent_at)}</span>
              {open === m.id && <span className="mt-2 block whitespace-pre-line text-sm text-slate-700">{m.body}</span>}
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
