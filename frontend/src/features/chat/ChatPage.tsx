import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { ArrowLeft, Check, CheckCheck, Megaphone, MessageSquarePlus, Search, SendHorizontal, X } from "lucide-react";
import { PageHeader } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { ErrorNote, Input, Skeleton } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { cn } from "@/lib/utils";
import type { ChatMessage, ChatPerson, ChatThread, Conversation } from "@/types/chat";
import { Announcements } from "./Announcements";

const BODY_MAX = 2000;
const THREAD_POLL_MS = 4000;
const LIST_POLL_MS = 10000;
const ANNOUNCEMENTS = "announcements";

const ROLE_TONE: Record<string, string> = {
  admin: "bg-rose-100 text-rose-700", manager: "bg-amber-100 text-amber-800", mentor: "bg-emerald-100 text-emerald-700",
  associate: "bg-sky-100 text-sky-700", student: "bg-brand-100 text-brand-700",
};

function initials(name: string) {
  return name.split(/\s+/).filter((w) => /^[A-Za-z]/.test(w)).slice(0, 2).map((w) => w[0]!.toUpperCase()).join("") || "?";
}

function Avatar({ person, size = "md" }: { person: Pick<ChatPerson, "name" | "role">; size?: "md" | "lg" }) {
  return (
    <span aria-hidden className={cn("flex shrink-0 items-center justify-center rounded-full font-semibold",
      size === "lg" ? "h-10 w-10 text-sm" : "h-11 w-11 text-sm", ROLE_TONE[person.role] ?? "bg-slate-100 text-slate-700")}>
      {initials(person.name)}
    </span>
  );
}

const asDate = (iso: string) => new Date(iso);
const timeOf = (iso: string) => asDate(iso).toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit", timeZone: "Asia/Kolkata" }).replace(/\b(am|pm)\b/i, (m) => m.toLowerCase());
const dayKey = (iso: string) => asDate(iso).toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });

/** "Today", "Yesterday" or the Indian date, for the day separators and the list. */
function dayLabel(iso: string) {
  const key = dayKey(iso);
  const today = dayKey(new Date().toISOString());
  const yesterday = dayKey(new Date(Date.now() - 86_400_000).toISOString());
  return key === today ? "Today" : key === yesterday ? "Yesterday" : formatDate(iso);
}

/** Polls a path while the tab is visible. A new path starts from empty, so another chat never shows the old one. */
function usePoll<T>(path: string | null, every: number) {
  const [state, setState] = useState<{ path: string | null; data: T | null; error: unknown }>({ path, data: null, error: null });
  const [tick, setTick] = useState(0);
  if (state.path !== path) setState({ path, data: null, error: null });
  useEffect(() => {
    if (!path) return;
    let alive = true;
    const load = () => api<T>(path)
      .then((data) => { if (alive) setState({ path, data, error: null }); })
      .catch((error: unknown) => { if (alive) setState((s) => ({ ...s, path, error })); });
    void load();
    const timer = setInterval(() => { if (!document.hidden) void load(); }, every);
    return () => { alive = false; clearInterval(timer); };
  }, [path, every, tick]);
  const current = state.path === path ? state : { data: null, error: null };
  return { data: current.data, error: current.error, reload: () => setTick((t) => t + 1),
    setData: (fn: (d: T | null) => T | null) => setState((s) => ({ ...s, data: fn(s.data) })) };
}

export default function ChatPage() {
  const [params, setParams] = useSearchParams();
  const withParam = params.get("with");
  // Nothing chosen: the announcements show beside the list (on a phone, the list shows first).
  const selected = withParam ?? ANNOUNCEMENTS;
  const personId = selected !== ANNOUNCEMENTS && /^\d+$/.test(selected) ? Number(selected) : null;
  const list = usePoll<Conversation[]>("/api/chat/conversations", LIST_POLL_MS);
  const [picking, setPicking] = useState(false);
  const [filter, setFilter] = useState("");
  const open = (id: number | typeof ANNOUNCEMENTS) => { setPicking(false); setFilter(""); setParams({ with: String(id) }); };
  const back = () => setParams({});

  return (
    <>
      <PageHeader title="Messages" subtitle="Chat with your mentor, manager or the people you look after, and read announcements." />
      <div className="p-0 sm:p-6 lg:p-8">
        <div className="grid h-[calc(100dvh-11rem)] min-h-[26rem] grid-cols-1 overflow-hidden border-slate-200 bg-surface sm:rounded-xl sm:border sm:shadow-sm md:grid-cols-[22rem_minmax(0,1fr)]">
          {/* Left: conversations, or the people you can start one with */}
          <aside className={cn("flex min-h-0 flex-col border-slate-200 md:border-r", withParam && "hidden md:flex")} aria-label="Conversations">
            <div className="flex items-center justify-between gap-2 border-b border-slate-200 px-4 py-3">
              <h2 className="font-semibold">{picking ? "New chat" : "Chats"}</h2>
              {picking ? (
                <Button variant="ghost" size="icon" aria-label="Close new chat" onClick={() => { setPicking(false); setFilter(""); }}><X size={18} /></Button>
              ) : (
                <Button variant="ghost" size="sm" onClick={() => { setPicking(true); setFilter(""); }} data-testid="new-chat">
                  <MessageSquarePlus size={17} aria-hidden /> New chat
                </Button>
              )}
            </div>
            <div className="border-b border-slate-100 px-3 py-2">
              <div className="relative">
                <Search size={14} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500" aria-hidden />
                <Input type="search" className="h-9 pl-8" value={filter} onChange={(e) => setFilter(e.target.value)}
                       placeholder={picking ? "Search people you can message" : "Search chats"} aria-label={picking ? "Search people" : "Search chats"} />
              </div>
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto">
              {picking ? <ContactList filter={filter} onPick={open} />
                : <ConversationList list={list.data} error={list.error} filter={filter} selected={selected} onOpen={open} />}
            </div>
          </aside>

          {/* Right: the open chat, or the announcements */}
          <section className={cn("min-h-0 flex-col bg-slate-50/60", withParam ? "flex" : "hidden md:flex")} aria-label="Chat">
            {personId != null ? (
              <ThreadView key={personId} personId={personId} onBack={back} onChanged={list.reload} />
            ) : (
              <>
                <div className="flex items-center gap-3 border-b border-slate-200 bg-surface px-4 py-3">
                  <Button variant="ghost" size="icon" className="md:hidden" aria-label="Back to chats" onClick={back}><ArrowLeft size={18} /></Button>
                  <span className="flex h-10 w-10 items-center justify-center rounded-full bg-brand-100 text-brand-700"><Megaphone size={18} aria-hidden /></span>
                  <div>
                    <div className="font-semibold">Announcements</div>
                    <div className="text-xs text-slate-500">Reminders and announcements from your mentor, manager or the administrators</div>
                  </div>
                </div>
                <div className="min-h-0 flex-1 overflow-y-auto bg-surface"><Announcements /></div>
              </>
            )}
          </section>
        </div>
      </div>
    </>
  );
}

function matchesName(p: ChatPerson, filter: string) {
  const f = filter.trim().toLowerCase();
  return !f || `${p.name} ${p.role_name}`.toLowerCase().includes(f);
}

function ConversationList({ list, error, filter, selected, onOpen }: {
  list: Conversation[] | null; error: unknown; filter: string; selected: string; onOpen: (id: number | typeof ANNOUNCEMENTS) => void;
}) {
  const shown = (list ?? []).filter((c) => matchesName(c.person, filter));
  return (
    <ul data-testid="chat-list">
      <li>
        <button type="button" onClick={() => onOpen(ANNOUNCEMENTS)} aria-current={selected === ANNOUNCEMENTS ? "true" : undefined}
          className={cn("flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-slate-50", selected === ANNOUNCEMENTS && "bg-brand-50/70")}>
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-brand-100 text-brand-700"><Megaphone size={18} aria-hidden /></span>
          <span className="min-w-0 flex-1">
            <span className="block font-medium text-slate-900">Announcements</span>
            <span className="block truncate text-sm text-slate-500">Reminders from your mentor, manager or administrators</span>
          </span>
        </button>
      </li>
      {error != null && !list && <li className="p-3"><ErrorNote error={error} /></li>}
      {!list && error == null && [0, 1, 2].map((i) => <li key={i} className="flex items-center gap-3 px-4 py-3"><Skeleton className="h-11 w-11 rounded-full" /><Skeleton className="h-9 flex-1" /></li>)}
      {list && list.length === 0 && (
        <li className="px-4 py-6 text-center text-sm text-slate-500">No chats yet. Use <b>New chat</b> to write to your mentor, manager or the people you look after.</li>
      )}
      {list && list.length > 0 && shown.length === 0 && <li className="px-4 py-6 text-center text-sm text-slate-500">No chat matches “{filter}”.</li>}
      {shown.map((c) => {
        const active = selected === String(c.person.id);
        // the open chat is marked read on the server as it loads: show it read at once
        const unread = active ? 0 : c.unread;
        return (
          <li key={c.person.id}>
            <button type="button" onClick={() => onOpen(c.person.id)} aria-current={active ? "true" : undefined}
              className={cn("flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-slate-50", active && "bg-brand-50/70")}>
              <Avatar person={c.person} />
              <span className="min-w-0 flex-1">
                <span className="flex items-baseline justify-between gap-2">
                  <span className={cn("truncate", unread ? "font-semibold text-slate-900" : "font-medium text-slate-800")}>{c.person.name}</span>
                  <span className={cn("shrink-0 text-xs", unread ? "font-medium text-brand-700" : "text-slate-500")}>
                    {dayLabel(c.last.sent_at) === "Today" ? timeOf(c.last.sent_at) : dayLabel(c.last.sent_at)}
                  </span>
                </span>
                <span className="flex items-center justify-between gap-2">
                  <span className="truncate text-sm text-slate-500">
                    {c.last.mine && <span className="text-slate-500">You: </span>}{c.last.body}
                  </span>
                  {unread > 0 && (
                    <span className="flex h-5 min-w-5 shrink-0 items-center justify-center rounded-full bg-brand-600 px-1.5 text-[11px] font-semibold text-white" aria-label={`${unread} unread`}>{unread}</span>
                  )}
                </span>
                <span className="block text-[11px] uppercase tracking-wide text-slate-500">{c.person.role_name}</span>
              </span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}

/** One row of filter chips ("All" plus one per value, with counts). Hidden when there is nothing to choose. */
function ChipRow({ label, values, counts, value, onChange, testid }: {
  label: string; values: string[]; counts: Record<string, number>; value: string | null;
  onChange: (v: string | null) => void; testid: string;
}) {
  if (values.length < 2) return null;
  const chip = (v: string | null, text: string, n: number) => (
    <button key={text} type="button" onClick={() => onChange(v)} aria-pressed={value === v}
      data-testid={`${testid}-${v ?? "all"}`}
      className={cn("shrink-0 rounded-full border px-2.5 py-0.5 text-xs",
        value === v ? "border-brand-500 bg-brand-50 font-medium text-brand-700" : "border-slate-200 text-slate-600 hover:bg-slate-50")}>
      {text} <span className="text-slate-400">{n}</span>
    </button>
  );
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  return (
    <div className="flex items-center gap-1.5 overflow-x-auto px-4 py-1.5" role="group" aria-label={label}>
      <span className="shrink-0 text-xs text-slate-500">{label}</span>
      {chip(null, "All", total)}
      {values.map((v) => chip(v, v, counts[v] ?? 0))}
    </div>
  );
}

function countBy(people: ChatPerson[], key: (p: ChatPerson) => string | null | undefined): Record<string, number> {
  const out: Record<string, number> = {};
  for (const p of people) { const k = key(p); if (k) out[k] = (out[k] ?? 0) + 1; }
  return out;
}

function ContactList({ filter, onPick }: { filter: string; onPick: (id: number) => void }) {
  const contacts = usePoll<ChatPerson[]>("/api/chat/contacts", 60_000);
  const [role, setRole] = useState<string | null>(null);
  const [college, setCollege] = useState<string | null>(null);
  if (contacts.error && !contacts.data) return <div className="p-3"><ErrorNote error={contacts.error} onRetry={contacts.reload} /></div>;
  if (!contacts.data) return <div className="space-y-2 p-4">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-11" />)}</div>;
  if (!contacts.data.length) return <p className="px-4 py-6 text-center text-sm text-slate-500">There is no one you can start a chat with yet.</p>;
  // Role and college chips let someone with a long list (an administrator) narrow it; each count follows the other choice.
  const named = contacts.data.filter((p) => matchesName(p, filter));
  const byCollege = named.filter((p) => !college || p.college === college);
  const byRole = named.filter((p) => !role || p.role_name === role);
  const roles = [...new Set(contacts.data.map((p) => p.role_name))];
  const colleges = [...new Set(contacts.data.map((p) => p.college).filter((c): c is string => !!c))].sort();
  const shown = byCollege.filter((p) => !role || p.role_name === role);
  // Grouped by role, so a student sees "Mentor" and a mentor sees "Manager" and "Student" apart.
  const groups = [...new Set(shown.map((p) => p.role_name))];
  return (
    <div data-testid="contact-list">
      {(roles.length > 2 || colleges.length > 1) && (
        <div className="border-b border-slate-100 py-1" data-testid="contact-filters">
          {roles.length > 2 && <ChipRow label="Role" values={roles} counts={countBy(byCollege, (p) => p.role_name)} value={role} onChange={setRole} testid="contact-role" />}
          <ChipRow label="College" values={colleges} counts={countBy(byRole, (p) => p.college)} value={college} onChange={setCollege} testid="contact-college" />
        </div>
      )}
      {shown.length === 0 && <p className="px-4 py-6 text-center text-sm text-slate-500">{filter ? <>No one matches “{filter}”.</> : "No one matches these filters."}</p>}
      {groups.map((g) => (
        <div key={g}>
          <div className="bg-slate-50 px-4 py-1.5 text-xs font-medium uppercase tracking-wide text-slate-500">{g}</div>
          <ul>
            {shown.filter((p) => p.role_name === g).map((p) => (
              <li key={p.id}>
                <button type="button" onClick={() => onPick(p.id)} className="flex w-full items-center gap-3 px-4 py-2.5 text-left hover:bg-slate-50">
                  <Avatar person={p} />
                  <span className="min-w-0">
                    <span className="block truncate font-medium text-slate-800">{p.name}</span>
                    <span className="block text-xs text-slate-500">{p.role_name}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}

function ThreadView({ personId, onBack, onChanged }: { personId: number; onBack: () => void; onChanged: () => void }) {
  const thread = usePoll<ChatThread>(`/api/chat/${personId}`, THREAD_POLL_MS);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const end = useRef<HTMLDivElement>(null);
  const messages = useMemo(() => thread.data?.messages ?? [], [thread.data]);
  const lastId = messages.length ? messages[messages.length - 1]!.id : 0;
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [lastId]);

  const send = () => {
    const body = text.trim();
    if (!body || sending) return;
    setSending(true);
    setError(null);
    api<ChatMessage>(`/api/chat/${personId}`, { method: "POST", json: { body } })
      .then((m) => {
        setText("");
        thread.setData((d) => (d ? { ...d, messages: [...d.messages, m] } : d));
        onChanged();
      })
      .catch((e: unknown) => setError(e))
      .finally(() => setSending(false));
  };
  const onKey = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); }
  };

  const person = thread.data?.person;
  return (
    <>
      <div className="flex items-center gap-3 border-b border-slate-200 bg-surface px-4 py-3">
        <Button variant="ghost" size="icon" className="md:hidden" aria-label="Back to chats" onClick={onBack}><ArrowLeft size={18} /></Button>
        {person ? <Avatar person={person} size="lg" /> : <Skeleton className="h-10 w-10 rounded-full" />}
        <div className="min-w-0">
          <div className="truncate font-semibold" data-testid="chat-with">{person?.name ?? "…"}</div>
          <div className="text-xs text-slate-500">{person?.role_name}</div>
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto px-3 py-4 sm:px-6" data-testid="chat-thread" aria-live="polite">
        {thread.error != null && !thread.data && <ErrorNote error={thread.error} onRetry={thread.reload} />}
        {!thread.data && thread.error == null && <div className="space-y-3">{[0, 1, 2].map((i) => <Skeleton key={i} className={cn("h-10 w-2/3 rounded-2xl", i % 2 && "ml-auto")} />)}</div>}
        {thread.data && messages.length === 0 && (
          <p className="mx-auto mt-8 max-w-sm rounded-lg bg-surface px-4 py-3 text-center text-sm text-slate-500 shadow-sm">
            Say hello to {thread.data.person.name}. Messages here are only between the two of you.
          </p>
        )}
        <ol className="space-y-1.5">
          {messages.map((m, i) => {
            const newDay = i === 0 || dayKey(messages[i - 1]!.sent_at) !== dayKey(m.sent_at);
            return (
              <li key={m.id}>
                {newDay && (
                  <div className="my-3 flex justify-center"><span className="rounded-full bg-surface px-3 py-0.5 text-xs text-slate-500 shadow-sm">{dayLabel(m.sent_at)}</span></div>
                )}
                <div className={cn("flex", m.mine ? "justify-end" : "justify-start")}>
                  <div className={cn("max-w-[80%] rounded-2xl px-3.5 py-2 text-sm shadow-sm sm:max-w-[65%]",
                    m.mine ? "rounded-br-md bg-brand-600 text-white" : "rounded-bl-md bg-surface text-slate-800")}>
                    <div className="whitespace-pre-wrap break-words">{m.body}</div>
                    <div className={cn("mt-0.5 flex items-center justify-end gap-1 text-[11px]", m.mine ? "text-white/75" : "text-slate-500")}>
                      {timeOf(m.sent_at)}
                      {m.mine && (m.read ? <CheckCheck size={14} aria-label="Read" /> : <Check size={14} aria-label="Sent" />)}
                    </div>
                  </div>
                </div>
              </li>
            );
          })}
        </ol>
        <div ref={end} />
      </div>

      <div className="border-t border-slate-200 bg-surface px-3 py-2.5">
        {error != null && <div className="mb-2"><ErrorNote error={error} /></div>}
        {thread.data && !thread.data.can_reply ? (
          <p className="py-2 text-center text-sm text-slate-500">You can no longer reply in this chat.</p>
        ) : (
          <form className="flex items-end gap-2" onSubmit={(e) => { e.preventDefault(); send(); }}>
            <textarea value={text} onChange={(e) => setText(e.target.value)} onKeyDown={onKey} rows={1} maxLength={BODY_MAX}
              placeholder="Type a message" aria-label="Type a message" data-testid="chat-input"
              className="max-h-32 min-h-10 flex-1 resize-none rounded-2xl border border-slate-300 bg-surface px-4 py-2 text-sm outline-none [field-sizing:content] placeholder:text-slate-500 focus:border-brand-500 focus:ring-2 focus:ring-brand-500/30" />
            <Button type="submit" size="icon" className="h-10 w-10 shrink-0 rounded-full" disabled={!text.trim() || sending || !thread.data}
              aria-label="Send" data-testid="chat-send">
              <SendHorizontal size={18} aria-hidden />
            </Button>
          </form>
        )}
      </div>
    </>
  );
}
