import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { CheckCircle2, MessageSquarePlus, RotateCcw, Send } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, Empty, ErrorNote, Field, Input, Select, Spinner, Tabs, Textarea } from "@/components/ui/primitives";
import { useToast } from "@/components/toast";
import { api, tokenStore } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import * as v from "@/lib/validate";
import { formatDateTime } from "@/lib/dates";

type Status = "open" | "answered" | "resolved";
type Summary = { id: number; subject: string; category: string; status: Status; created_at: string; updated_at: string;
  messages: number; user: { id: number; name: string; email: string; role: string } | null };
type Detail = Summary & { thread: { id: number; body: string; created_at: string; from_admin: boolean;
  author: { id: number; name: string; role: string } | null }[]; attachments: { id: number }[] };

const STATUS_TONE = { open: "amber", answered: "blue", resolved: "green" } as const;
const STATUS_TEXT = { open: "Waiting for reply", answered: "Answered", resolved: "Resolved" } as const;
const CATEGORIES = [
  { id: "account", label: "Account and sign-in" }, { id: "learning", label: "Learning and the tutor" },
  { id: "assessment", label: "Assessment and viva" }, { id: "technical", label: "Something is not working" },
  { id: "other", label: "Other" },
];
const LABELS: Record<string, string> = { ...Object.fromEntries(CATEGORIES.map((c) => [c.id, c.label])), bug: "Issue report (testing)" };
const label = (id: string) => LABELS[id] ?? id;

/** A screenshot needs the sign-in header, so it is fetched and shown from a local copy. */
function Screenshot({ queryId, id }: { queryId: number; id: number }) {
  const [url, setUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let local = "";
    let live = true;
    void fetch(`/api/queries/${queryId}/attachments/${id}`, { headers: { Authorization: `Bearer ${tokenStore.get() ?? ""}` } })
      .then((r) => (r.ok ? r.blob() : Promise.reject(new Error(String(r.status)))))
      .then((b) => { local = URL.createObjectURL(b); if (live) setUrl(local); })
      .catch(() => live && setFailed(true));
    return () => { live = false; if (local) URL.revokeObjectURL(local); };
  }, [queryId, id]);
  if (failed) return <p className="text-sm text-slate-500">The screenshot couldn't be loaded.</p>;
  if (!url) return <Spinner />;
  return (
    <a href={url} target="_blank" rel="noreferrer" className="block" title="Open the full-size screenshot">
      <img src={url} alt="Screenshot sent with this report" className="max-h-[60vh] w-full rounded-md border border-slate-200 object-contain" data-testid="query-screenshot" />
    </a>
  );
}
const when = (iso: string) => formatDateTime(iso);

/** Admins: every query, filtered by status. Everyone else: their own queries and a form to raise one. */
export default function QueriesPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const isAdmin = user?.role === "admin";
  const [params] = useSearchParams();
  // ?status=resolved opens that tab (after marking a query resolved, it is shown there)
  const asked = params.get("status");
  const [filter, setFilter] = useState<"all" | Status>(
    asked === "open" || asked === "answered" || asked === "resolved" ? asked : isAdmin ? "open" : "all");
  const [rows, setRows] = useState<Summary[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  const latest = useRef(0);
  const load = useCallback(() => {
    const call = ++latest.current; // switching tabs quickly: only the last tab's answer is shown
    return api<Summary[]>(`/api/queries${filter === "all" ? "" : `?status=${filter}`}`).then(
      (out) => { if (call !== latest.current) return; setRows(out); setError(null); },
      (e) => { if (call === latest.current) setError(e); });
  }, [filter]);
  // a new tab shows the spinner, not the previous tab's rows (adjusted during render, not in an effect)
  const [shownFilter, setShownFilter] = useState(filter);
  if (shownFilter !== filter) {
    setShownFilter(filter);
    setRows(null);
  }
  useEffect(() => { void load(); }, [load]);

  const [subject, setSubject] = useState("");
  const [category, setCategory] = useState("other");
  const [body, setBody] = useState("");
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<unknown>(null);
  const subjectErr = v.shown(subject, v.required(subject, 3, "Subject"));
  const bodyErr = v.shown(body, v.required(body, 3, "Your question"));

  const submit = async () => {
    if (subjectErr || bodyErr) return;
    setBusy(true); setFormError(null);
    try {
      const q = await api<Detail>("/api/queries", { method: "POST", json: { subject, body, category } });
      navigate(`/queries/${q.id}`);
    } catch (e) { setFormError(e); } finally { setBusy(false); }
  };

  return (
    <>
      <PageHeader title={isAdmin ? "Queries" : "Help & queries"}
        subtitle={isAdmin ? "Questions and problems raised by users. Reply, then mark them resolved."
          : "Ask the TalentPath team about your account, learning or a problem. You get the reply here and by email."} />
    <div className={pageBody}>
      <div className={isAdmin ? "" : "grid gap-6 lg:grid-cols-[1fr_1.2fr]"}>
        {!isAdmin && (
          <Card>
            <CardHeader title="Raise a query" />
            <CardBody>
              <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); void submit(); }}>
                <Field label="Subject" error={subjectErr}>{(id) => <Input id={id} required minLength={3} maxLength={200} value={subject} onChange={(e) => setSubject(e.target.value)} data-testid="query-subject" />}</Field>
                <Field label="Topic">{(id) => (
                  <Select id={id} value={category} onChange={(e) => setCategory(e.target.value)}>
                    {CATEGORIES.map((c) => <option key={c.id} value={c.id}>{c.label}</option>)}
                  </Select>
                )}</Field>
                <Field label="Your question" error={bodyErr}>{(id) => <Textarea id={id} required minLength={3} maxLength={5000} rows={5} value={body} onChange={(e) => setBody(e.target.value)} data-testid="query-body" />}</Field>
                <ErrorNote error={formError} />
                <Button loading={busy} disabled={Boolean(subjectErr || bodyErr)} data-testid="send-query"><MessageSquarePlus size={14} aria-hidden /> Send query</Button>
              </form>
            </CardBody>
          </Card>
        )}
        <Card>
          <CardHeader title={isAdmin ? "All queries" : "My queries"} />
          <CardBody className="space-y-4">
            <Tabs value={filter} onChange={setFilter} tabs={[
              ...(isAdmin ? [] : [{ id: "all" as const, label: "All" }]),
              { id: "open" as const, label: "Waiting" }, { id: "answered" as const, label: "Answered" },
              { id: "resolved" as const, label: "Resolved" }, ...(isAdmin ? [{ id: "all" as const, label: "All" }] : []),
            ]} />
            {error ? <ErrorNote error={error} onRetry={() => void load()} /> : rows === null ? <Spinner /> : rows.length === 0 ? (
              <Empty>{isAdmin ? "No queries here." : "You have not raised any queries yet."}</Empty>
            ) : (
              <ul className="divide-y divide-slate-100">
                {rows.map((q) => (
                  <li key={q.id}>
                    <Link to={`/queries/${q.id}`} className="flex items-start justify-between gap-3 rounded-md px-1 py-3 hover:bg-slate-50">
                      <div className="min-w-0">
                        <div className="truncate font-medium text-slate-900">{q.subject}</div>
                        <div className="text-xs text-slate-500">
                          {isAdmin && q.user ? <>{q.user.name} · <span className="capitalize">{q.user.role}</span> · </> : null}
                          {label(q.category)} · {q.messages} message{q.messages === 1 ? "" : "s"} · {when(q.updated_at)}
                        </div>
                      </div>
                      <Badge tone={STATUS_TONE[q.status]}>{STATUS_TEXT[q.status]}</Badge>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </CardBody>
        </Card>
      </div>
    </div>
    </>
  );
}

export function QueryDetailPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const toast = useToast();
  const isAdmin = user?.role === "admin";
  const [q, setQ] = useState<Detail | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [reply, setReply] = useState("");
  const [busy, setBusy] = useState(false);
  const load = useCallback(() =>
    api<Detail>(`/api/queries/${id}`).then((d) => { setQ(d); setError(null); }, setError), [id]);
  useEffect(() => { void load(); }, [load]);

  const replyErr = v.shown(reply, v.required(reply, 1, "Message"));

  const send = async () => {
    if (replyErr) return;
    setBusy(true);
    try {
      setQ(await api<Detail>(`/api/queries/${id}/messages`, { method: "POST", json: { body: reply } }));
      setReply("");
      toast.success(isAdmin ? "Reply sent" : "Message sent");
    } catch (e) { toast.error(e); } finally { setBusy(false); }
  };
  const setStatus = async (status: Status) => {
    try {
      const out = await api<Detail>(`/api/queries/${id}/status`, { method: "PUT", json: { status } });
      if (status === "resolved") {
        // done with it: back to the list, on the Resolved tab where it now is
        toast.success("Query resolved and moved to Resolved");
        navigate("/queries?status=resolved");
        return;
      }
      setQ(out);
    } catch (e) { toast.error(e); }
  };

  if (error) return <><PageHeader title="Query" back="/queries" /><div className={pageBody}><ErrorNote error={error} onRetry={() => void load()} /></div></>;
  if (!q) return <div className={pageBody}><Spinner /></div>;
  return (
    <>
      <PageHeader title={q.subject} back="/queries"
        subtitle={`${label(q.category)}${isAdmin && q.user ? ` · from ${q.user.name} (${q.user.role}, ${q.user.email})` : ""}`}
        action={<Badge tone={STATUS_TONE[q.status]}>{STATUS_TEXT[q.status]}</Badge>} />
    <div className={pageBody}>
      {q.attachments?.length > 0 && (
        <Card>
          <CardHeader title={q.attachments.length === 1 ? "Screenshot" : "Screenshots"} />
          <CardBody className="space-y-3">{q.attachments.map((a) => <Screenshot key={a.id} queryId={q.id} id={a.id} />)}</CardBody>
        </Card>
      )}
      <Card>
        <CardBody className="space-y-3">
          {q.thread.map((m) => (
            <div key={m.id} className={m.from_admin ? "mr-auto max-w-[85%] rounded-lg bg-brand-50 p-3" : "ml-auto max-w-[85%] rounded-lg bg-slate-100 p-3"}>
              <div className="mb-1 text-xs text-slate-500">
                <span className="font-medium text-slate-700">{m.author?.name ?? "Unknown"}</span>
                {m.from_admin ? " · TalentPath team" : ""} · {when(m.created_at)}
              </div>
              <div className="whitespace-pre-wrap text-sm text-slate-800">{m.body}</div>
            </div>
          ))}
        </CardBody>
      </Card>
      <Card>
        <CardBody className="space-y-3">
          <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); void send(); }}>
            <Field label={isAdmin ? "Reply" : "Add a message"} error={replyErr}>{(fid) => <Textarea id={fid} required rows={4} maxLength={5000} value={reply} onChange={(e) => setReply(e.target.value)} data-testid="query-reply" />}</Field>
            <div className="flex flex-wrap gap-2">
              <Button loading={busy} disabled={Boolean(replyErr)} data-testid="send-reply"><Send size={14} aria-hidden /> {isAdmin ? "Send reply" : "Send"}</Button>
              {q.status !== "resolved" && (
                <Button type="button" variant="outline" onClick={() => void setStatus("resolved")} data-testid="mark-resolved"><CheckCircle2 size={14} aria-hidden /> Mark resolved</Button>
              )}
              {isAdmin && q.status === "resolved" && (
                <Button type="button" variant="ghost" onClick={() => void setStatus("open")}><RotateCcw size={14} aria-hidden /> Re-open</Button>
              )}
            </div>
          </form>
          {isAdmin && <p className="text-xs text-slate-500">The user sees your reply here, and gets it by email when email is set up.</p>}
        </CardBody>
      </Card>
    </div>
    </>
  );
}
