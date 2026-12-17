import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Inbox, Mail, Send } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, Empty, ErrorNote, Field, Input, PageSkeleton, Textarea } from "@/components/ui/primitives";
import { useToast } from "@/components/toast";
import { api } from "@/lib/api";
import { useApi } from "@/lib/auth";

type Received = { id: number; kind: "message" | "nudge"; subject: string; body: string; sent_at: string; read: boolean;
  from: { id: number; name: string; role: string } };
type Sent = { id: number; kind: "message" | "nudge"; subject: string; body: string; emailed: boolean; sent_at: string;
  recipients: number; read: number; to: string[] };
type Person = { id: number; name: string; email: string; role: string; college_id: number | null };

const ROLE = { admin: "Administrator", manager: "Manager", mentor: "Mentor", associate: "Associate", student: "Student", tester: "Tester" } as Record<string, string>;
const when = (iso: string) => new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });

/** Everyone: messages from their mentor, manager or the administrators. */
export default function MessagesPage() {
  const { data, error, loading, reload, setData } = useApi<Received[]>("/api/messages/inbox");
  const [open, setOpen] = useState<number | null>(null);
  const toggle = async (m: Received) => {
    setOpen(open === m.id ? null : m.id);
    if (!m.read) {
      setData((prev) => prev?.map((x) => (x.id === m.id ? { ...x, read: true } : x)) ?? prev);
      try { await api(`/api/messages/${m.id}/read`, { method: "POST" }); } catch { /* read state is cosmetic */ }
    }
  };
  return (
    <>
      <PageHeader title="Messages" subtitle="Reminders and announcements from your mentor, manager or the TalentPath administrators." />
      <div className={pageBody}>
        {loading && !data ? <PageSkeleton rows={3} /> : error ? <ErrorNote error={error} onRetry={() => void reload()} /> : !data?.length ? (
          <Empty icon={<Inbox size={28} />}>No messages yet. When your mentor or manager writes to you, it appears here and in your email.</Empty>
        ) : (
          <Card>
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
          </Card>
        )}
      </div>
    </>
  );
}

/** Administrators, managers and mentors: write to everyone they manage, or to chosen people. */
export function SendMessagePage() {
  const toast = useToast();
  const people = useApi<Person[]>("/api/messages/audience");
  const [subject, setSubject] = useState("");
  const [body, setBody] = useState("");
  const [everyone, setEveryone] = useState(true);
  const [chosen, setChosen] = useState<Set<number>>(new Set());
  const [filter, setFilter] = useState("");
  const [email, setEmail] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const list = people.data ?? [];
  const shown = useMemo(() => {
    const f = filter.trim().toLowerCase();
    return f ? list.filter((p) => `${p.name} ${p.email} ${p.role}`.toLowerCase().includes(f)) : list;
  }, [list, filter]);
  const count = everyone ? list.length : chosen.size;
  const toggle = (id: number) => setChosen((prev) => { const n = new Set(prev); n.has(id) ? n.delete(id) : n.add(id); return n; });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const r = await api<{ recipients: number; emailed: boolean }>("/api/messages", {
        method: "POST", json: { subject, body, user_ids: everyone ? null : [...chosen], email } });
      toast.success(`Sent to ${r.recipients} ${r.recipients === 1 ? "person" : "people"}${email ? (r.emailed ? " and emailed" : " (email is off on this server)") : ""}`);
      setSubject(""); setBody(""); setChosen(new Set());
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader title="Send a message" subtitle="A reminder or announcement to the people you manage. It appears in their Messages and, if you choose, in their email." />
      <div className={pageBody}>
        {people.error ? <ErrorNote error={people.error} onRetry={() => void people.reload()} /> : (
          <form onSubmit={submit} className="grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] [&>*]:min-w-0">
            <Card>
              <CardHeader title="Message" />
              <CardBody className="space-y-4">
                <Field label="Subject">{(id) => <Input id={id} value={subject} onChange={(e) => setSubject(e.target.value)} maxLength={150} required placeholder="For example: Checkpoint due on Friday" data-testid="message-subject" />}</Field>
                <Field label="Message" hint={`${body.length} / 5000`}>
                  {(id) => <Textarea id={id} value={body} onChange={(e) => setBody(e.target.value)} maxLength={5000} rows={8} required
                    placeholder="Write what you want them to do, and by when." data-testid="message-body" />}
                </Field>
                <label className="flex items-center gap-2 text-sm text-slate-700">
                  <input type="checkbox" checked={email} onChange={(e) => setEmail(e.target.checked)} className="h-4 w-4 accent-brand-600" />
                  Also send it by email
                </label>
                <p className="text-xs text-slate-500">The email says who it is from by role (for example "your mentor"), never by name.</p>
                {error != null && <ErrorNote error={error} />}
                <Button type="submit" disabled={busy || !subject.trim() || !body.trim() || count === 0} data-testid="send-message">
                  <Send size={16} aria-hidden /> {busy ? "Sending…" : `Send to ${count} ${count === 1 ? "person" : "people"}`}
                </Button>
              </CardBody>
            </Card>
            <Card>
              <CardHeader title="Recipients" subtitle={`${list.length} people you manage`} />
              <CardBody className="space-y-3">
                <div className="flex flex-wrap gap-4 text-sm">
                  <label className="flex items-center gap-2"><input type="radio" checked={everyone} onChange={() => setEveryone(true)} className="accent-brand-600" /> Everyone</label>
                  <label className="flex items-center gap-2"><input type="radio" checked={!everyone} onChange={() => setEveryone(false)} className="accent-brand-600" data-testid="choose-people" /> Choose people</label>
                </div>
                {!everyone && (
                  <>
                    <div className="flex items-center gap-2">
                      <Input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Search by name, email or role" aria-label="Search people" />
                      <Button type="button" variant="outline" size="sm" onClick={() => setChosen(new Set(shown.map((p) => p.id)))}>All shown</Button>
                      <Button type="button" variant="ghost" size="sm" onClick={() => setChosen(new Set())}>Clear</Button>
                    </div>
                    <ul className="max-h-80 divide-y divide-slate-100 overflow-auto rounded-md border border-slate-200">
                      {shown.map((p) => (
                        <li key={p.id}>
                          <label className="flex cursor-pointer items-center gap-3 px-3 py-2 text-sm hover:bg-slate-50">
                            <input type="checkbox" checked={chosen.has(p.id)} onChange={() => toggle(p.id)} className="h-4 w-4 accent-brand-600" />
                            <span className="min-w-0 flex-1"><span className="block truncate font-medium text-slate-800">{p.name}</span>
                              <span className="block truncate text-xs text-slate-500">{ROLE[p.role]} · {p.email}</span></span>
                          </label>
                        </li>
                      ))}
                      {!shown.length && <li className="px-3 py-4 text-center text-sm text-slate-500">No one matches.</li>}
                    </ul>
                  </>
                )}
              </CardBody>
            </Card>
          </form>
        )}
      </div>
    </>
  );
}

/** What the sender has sent, with how many have read it. */
export function SentMessagesPage() {
  const { data, error, loading, reload } = useApi<Sent[]>("/api/messages/sent");
  return (
    <>
      <PageHeader title="Sent messages" subtitle="Your messages and follow-up reminders, and how many people have read them."
        action={<Link to="/messages/send"><Button size="sm"><Send size={15} aria-hidden /> New message</Button></Link>} />
      <div className={pageBody}>
        {loading && !data ? <PageSkeleton rows={3} /> : error ? <ErrorNote error={error} onRetry={() => void reload()} /> : !data?.length ? (
          <Empty icon={<Mail size={28} />}>You have not sent any messages yet.</Empty>
        ) : (
          <div className="space-y-3">
            {data.map((m) => (
              <Card key={m.id}>
                <CardBody className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-medium text-slate-900">{m.subject}</span>
                    {m.kind === "nudge" && <Badge tone="amber">Reminder</Badge>}
                    {m.emailed && <Badge tone="slate">Emailed</Badge>}
                  </div>
                  <p className="text-xs text-slate-500">
                    {when(m.sent_at)} · to {m.recipients === 1 ? m.to[0] : `${m.recipients} people`} · read by {m.read} of {m.recipients}
                  </p>
                  <p className="line-clamp-3 whitespace-pre-line text-sm text-slate-700">{m.body}</p>
                </CardBody>
              </Card>
            ))}
          </div>
        )}
      </div>
    </>
  );
}
