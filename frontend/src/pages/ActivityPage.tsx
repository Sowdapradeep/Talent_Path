import { useState } from "react";
import { Activity, Bot } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { Badge, Card, CardBody, CardHeader, Empty, ErrorNote, Skeleton } from "@/components/ui/primitives";
import { Navigate } from "react-router-dom";
import { useApi, useAuth } from "@/lib/auth";
import { describeEvent, timeAgo } from "@/lib/topics";
import { cn } from "@/lib/utils";
import { formatDateTime } from "@/lib/dates";
import type { AgentCard, AgentEvent } from "@/types/learning";

/** Section 19, administrators only: the eight agents and the real events they produced, for every user (event log). */
export default function ActivityPage() {
  const { user } = useAuth();
  const admin = user?.role === "admin";
  const cards = useApi<AgentCard[]>(admin ? "/a2a/agents" : null);
  const events = useApi<AgentEvent[]>(admin ? "/api/agent-activity" : null);
  const [agent, setAgent] = useState<string | null>(null);

  const agents = (cards.data ?? []).map((c) => ({ ...c, id: String(c.url).split("/a2a/")[1] }));
  const byAgent = (events.data ?? []).reduce<Record<string, number>>((acc, e) => ({ ...acc, [e.source]: (acc[e.source] ?? 0) + 1 }), {});
  const nameOf = (source: string) => agents.find((a) => a.id === source)?.name ?? (source === "user" || source === "api" ? "User action" : source.replaceAll("-", " "));
  const shown = (events.data ?? []).filter((e) => !agent || e.source === agent);

  if (user && !admin) return <Navigate to="/" replace />;
  return (
    <div>
      <PageHeader title="Agent activity" subtitle="What each of the eight agents did, for every user, from the platform's event log. Nothing here is simulated." />
      <div className={pageBody}>
        <ErrorNote error={cards.error ?? events.error} onRetry={() => { void cards.reload(); void events.reload(); }} />
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {cards.loading && !cards.data && Array.from({ length: 7 }, (_, i) => <Skeleton key={i} className="h-28 rounded-xl" />)}
          {agents.map((a) => {
            const on = agent === a.id;
            return (
              <button key={a.id} onClick={() => setAgent(on ? null : a.id)} aria-pressed={on}
                      className={cn("rounded-xl border bg-surface p-4 text-left shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500",
                        on ? "border-brand-500 ring-1 ring-brand-500" : "border-slate-200 hover:border-slate-300")}>
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2 font-medium"><Bot size={16} className="shrink-0 text-brand-600" aria-hidden /> {a.name}</div>
                  <Badge tone={byAgent[a.id] ? "blue" : "slate"}>{byAgent[a.id] ?? 0}</Badge>
                </div>
                <p className="mt-1.5 line-clamp-2 text-xs text-slate-500">{a.description}</p>
              </button>
            );
          })}
        </div>
        <Card>
          <CardHeader title={<span className="flex items-center gap-2"><Activity size={16} /> {agent ? nameOf(agent) : "All events"}</span>}
            subtitle={agent ? "Click the agent again to show every event" : "The 100 most recent events across all users"} />
          <CardBody className="p-0">
            {events.loading && !events.data && <div className="space-y-2 p-5">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-10" />)}</div>}
            {events.data && shown.length === 0 && (
              <div className="p-5"><Empty>No events {agent ? "from this agent " : ""}yet. Agents act as people choose goals, answer diagnostics and practise.</Empty></div>
            )}
            <ol className="divide-y divide-slate-100">
              {shown.map((e, i) => (
                <li key={i} className="flex flex-col gap-1 px-5 py-3 text-sm sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0">
                    <div>{describeEvent(e.topic, e.payload)}</div>
                    <div className="mt-0.5 text-xs text-slate-500">{nameOf(e.source)}{e.user ? <> · for {e.user.name} ({e.user.role})</> : null} · <code>{e.topic}</code></div>
                  </div>
                  <time className="shrink-0 text-xs text-slate-500" dateTime={e.at} title={formatDateTime(e.at)}>{timeAgo(e.at)}</time>
                </li>
              ))}
            </ol>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
