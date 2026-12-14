import { useEffect, useState, type ReactNode } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Briefcase, Check, Code2, Search, Sparkles } from "lucide-react";
import { useToast } from "@/components/toast";
import { PageHeader, pageBody } from "@/components/Layout";
import { AboutYouCard } from "@/components/AboutYouCard";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, ErrorNote, Input, LoadState, Skeleton, Tabs } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useApi, useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";

type Option = "role" | "technology" | "recommendation";
type StartBody = { entry_option: Option; role_id?: string; technology_ids?: string[] };

/** Case-insensitive match of every search word against any of the given fields. */
function matches(query: string, ...fields: (string | null | undefined)[]) {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  const hay = fields.filter(Boolean).join(" ").toLowerCase();
  return words.every((w) => hay.includes(w));
}

const PLACEHOLDER: Record<Option, string> = {
  role: "Search roles, e.g. backend, data, cloud",
  technology: "Search technologies, e.g. Python, React, AWS",
  recommendation: "Search suggestions, e.g. React, interests",
};

function NoMatch({ query, onClear }: { query: string; onClear: () => void }) {
  return (
    <div className="rounded-lg border border-dashed border-slate-300 p-6 text-center text-sm text-slate-500">
      Nothing matches “{query}”. <button className="text-brand-600 underline" onClick={onClear}>Clear search</button>
    </div>
  );
}

const cardsSkeleton = <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-44 rounded-xl" />)}</div>;

export default function StartLearningPage() {
  const navigate = useNavigate();
  const { user, refresh } = useAuth();
  const catalog = useApi<any>("/api/catalog");
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab");
  const option: Option = tab === "technology" || tab === "recommendation" ? tab : "role";
  const setOption = (o: Option) => setParams({ tab: o }, { replace: true });
  const focus = params.get("focus");
  const [techs, setTechs] = useState<string[]>(() => (tab === "technology" && focus ? [focus] : []));
  // Search can deep-link to a role or technology: bring it into view.
  useEffect(() => {
    if (!focus || !catalog.data) return;
    if (option === "technology") setTechs((s) => (s.includes(focus) ? s : [...s, focus]));
    document.getElementById(`opt-${focus}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [focus, option, catalog.data]);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState<string | null>(null);
  // One search box above the three sections; each section keeps its own search text.
  const [queries, setQueries] = useState<Record<Option, string>>({ role: "", technology: "", recommendation: "" });
  const query = queries[option];
  const setQuery = (q: string) => setQueries((s) => ({ ...s, [option]: q }));
  const [category, setCategory] = useState<string | null>(null);
  const techName = (id: string) => catalog.data?.technologies.find((t: any) => t.id === id)?.name ?? id;

  const toast = useToast();
  const start = async (body: StartBody, key: string) => {
    setBusy(key);
    setError(null);
    try {
      // goals run side by side: this adds one next to the goals already in progress
      const created = await api<any>("/api/goals", { method: "POST", json: body });
      // the Assessment Agent prepares the diagnostic on goal.selected
      const goal = (await api<any[]>("/api/goals")).find((g) => g.id === created.id) ?? created;
      if (created.existing) toast.success(`You are already learning ${goal.label}.`);
      navigate(goal.diagnostic?.status === "open" ? `/diagnostic/${goal.diagnostic.session_id}` : `/roadmap?goal=${goal.id}`);
    } catch (e) {
      setError(e);
      setBusy(null);
    }
  };

  return (
    <div>
      <PageHeader title="Start learning" subtitle="Choose one of three ways in. You can learn several roles or stacks at once: each goal gets its own diagnostic and roadmap." />
      <div className={pageBody}>
        {user && <AboutYouCard technologies={catalog.data?.technologies ?? []} user={user} onSaved={refresh} />}
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <Tabs<Option>
            value={option}
            onChange={setOption}
            tabs={[
              { id: "role", label: <span className="flex items-center gap-1.5"><Briefcase size={14} /> 1 · Career role</span> },
              { id: "technology", label: <span className="flex items-center gap-1.5"><Code2 size={14} /> 2 · Technology stack</span> },
              { id: "recommendation", label: <span className="flex items-center gap-1.5"><Sparkles size={14} /> 3 · AI recommendation</span> },
            ]}
          />
          <div className="relative w-full lg:w-80">
            <Search size={15} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-400" aria-hidden />
            <Input type="search" className="pl-8" aria-label={PLACEHOLDER[option]} placeholder={PLACEHOLDER[option]} value={query}
                   onChange={(e) => setQuery(e.target.value)} onKeyDown={(e) => { if (e.key === "Escape") setQuery(""); }} />
          </div>
        </div>
        <ErrorNote error={error} />

        {option === "role" && (
          <LoadState state={catalog} skeleton={cardsSkeleton}>
            {(c) => {
              const roles = c.roles.filter((r: any) => matches(query, r.name, r.description, ...Object.keys(r.technologies).map(techName)));
              if (roles.length === 0) return <NoMatch query={query} onClear={() => setQuery("")} />;
              return (
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {roles.map((r: any) => (
                  <Card key={r.id} id={`opt-${r.id}`} className={cn("flex flex-col transition-shadow hover:shadow-md", focus === r.id && "ring-2 ring-brand-500")}>
                    <CardBody className="flex-1">
                      <div className="font-semibold">{r.name}</div>
                      <p className="mt-1 text-sm text-slate-500">{r.description}</p>
                      <div className="mt-3 flex flex-wrap gap-1">
                        {Object.entries(r.technologies).map(([t, lvl]) => <Badge key={t}>{techName(t)} · L{String(lvl)}</Badge>)}
                      </div>
                    </CardBody>
                    <div className="border-t border-slate-100 p-3">
                      <Button className="w-full" loading={busy === r.id} disabled={!!busy} onClick={() => start({ entry_option: "role", role_id: r.id }, r.id)}>Choose {r.name}</Button>
                    </div>
                  </Card>
                ))}
              </div>
              );
            }}
          </LoadState>
        )}

        {option === "technology" && (
          <Card>
            <CardHeader title="Pick one or more technologies" subtitle="Prerequisites from other technologies are added automatically." action={
              <Button disabled={!techs.length || !!busy} loading={busy === "tech"} onClick={() => start({ entry_option: "technology", technology_ids: techs }, "tech")}>Start with {techs.length || "…"}</Button>
            } />
            <CardBody>
              <LoadState state={catalog} skeleton={<Skeleton className="h-20" />}>
                {(c) => {
                  const categories = [...new Set<string>(c.technologies.map((t: any) => t.category).filter(Boolean))].sort();
                  const shown = c.technologies.filter((t: any) => (!category || t.category === category) && matches(query, t.name, t.category));
                  return (
                  <div className="space-y-4">
                  <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter by category">
                    {[null, ...categories].map((cat) => (
                      <button key={cat ?? "all"} aria-pressed={category === cat} onClick={() => setCategory(cat)}
                              className={cn("rounded-md px-2.5 py-1 text-xs font-medium transition-colors", category === cat ? "bg-slate-900 text-surface" : "bg-slate-100 text-slate-600 hover:text-slate-900")}>
                        {cat ?? "All"}
                      </button>
                    ))}
                  </div>
                  {techs.length > 0 && (
                    <div className="text-xs text-slate-500">Selected: {techs.map(techName).join(", ")}</div>
                  )}
                  {shown.length === 0 && <NoMatch query={query || category || ""} onClear={() => { setQuery(""); setCategory(null); }} />}
                  <div className="flex flex-wrap gap-2" role="group" aria-label="Technologies">
                    {shown.map((t: any) => {
                      const on = techs.includes(t.id);
                      return (
                        <button key={t.id} id={`opt-${t.id}`} aria-pressed={on} onClick={() => setTechs((s) => (on ? s.filter((x) => x !== t.id) : [...s, t.id]))}
                                className={cn("flex items-center gap-1 rounded-full border px-3 py-1.5 text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500",
                                  on ? "border-brand-500 bg-brand-50 text-brand-700" : "border-slate-300 bg-surface hover:border-slate-400")}>
                          {on && <Check size={13} aria-hidden />}
                          {t.name}
                          {t.practical_verification && <span className="ml-1 text-xs text-emerald-700">● coding verified</span>}
                        </button>
                      );
                    })}
                  </div>
                  </div>
                  );
                }}
              </LoadState>
            </CardBody>
          </Card>
        )}

        {option === "recommendation" && <Recommendations busy={busy} onPick={start} query={query} onClear={() => setQuery("")} />}
      </div>
    </div>
  );
}

type RecKind = "technology" | "role";

function matchLabel(score: number) {
  return score <= 1 ? `${Math.round(score * 100)}% match` : `score ${score}`;
}

function Recommendations({ busy, onPick, query, onClear }: { busy: string | null; onPick: (b: StartBody, key: string) => void; query: string; onClear: () => void }) {
  const recs = useApi<any>("/api/recommendations");
  const [rejected, setRejected] = useState<string[]>([]);
  const column = (i: number) => <div className="space-y-3"><Skeleton className="h-5 w-48" />{[0, 1].map((k) => <Skeleton key={`${i}${k}`} className="h-36 rounded-xl" />)}</div>;
  return (
    <LoadState state={recs} skeleton={<div className="space-y-3"><div className="text-sm text-slate-500">Analysing your knowledge, interests and goals…</div><div className="grid gap-6 lg:grid-cols-2">{column(0)}{column(1)}</div></div>}>
      {(data) => {
        const techs = data.technologies.filter((t: any) => !rejected.includes(`t:${t.technology_id}`) && matches(query, t.name, ...t.reasons));
        const roles = data.roles.filter((r: any) => !rejected.includes(`r:${r.role_id}`) && matches(query, r.name, ...r.reasons));
        if (query && techs.length === 0 && roles.length === 0) return <NoMatch query={query} onClear={onClear} />;
        const reject = (key: string) => setRejected((x) => [...x, key]);
        const restore = (prefix: string) => setRejected((x) => x.filter((k) => !k.startsWith(prefix)));
        return (
          <div className="space-y-4">
            <div className="text-sm text-slate-500">{data.basis.note}</div>
            {/* Technologies and career roles side by side: two ways to act on the same analysis. */}
            <div className="grid items-start gap-6 lg:grid-cols-2">
              <RecColumn title="Recommended technologies" subtitle="Learn one technology or stack" count={techs.length}
                         empty={query ? "No technology matches your search." : data.technologies.length ? <>You declined every technology. <button className="text-brand-600 underline" onClick={() => restore("t:")}>Show them again</button></> : "No technology suggestions yet."}>
                {techs.map((t: any) => (
                  <RecCard key={t.technology_id} kind="technology" name={t.name} score={t.score} reasons={t.reasons}
                           meta={`≈ ${t.estimated_hours} h · ${t.estimated_days_at_your_pace} days at your pace`}
                           busy={busy} busyKey={`t:${t.technology_id}`}
                           onAccept={() => onPick({ entry_option: "recommendation", technology_ids: [t.technology_id] }, `t:${t.technology_id}`)}
                           onReject={() => reject(`t:${t.technology_id}`)} />
                ))}
              </RecColumn>
              <RecColumn title="Suggested career roles" subtitle="Work towards a whole role" count={roles.length}
                         empty={query ? "No role matches your search." : data.roles.length ? <>You declined every role. <button className="text-brand-600 underline" onClick={() => restore("r:")}>Show them again</button></> : "No role suggestions yet."}>
                {roles.map((r: any) => (
                  <RecCard key={r.role_id} kind="role" name={r.name} score={r.score} reasons={r.reasons}
                           busy={busy} busyKey={`r:${r.role_id}`}
                           onAccept={() => onPick({ entry_option: "recommendation", role_id: r.role_id }, `r:${r.role_id}`)}
                           onReject={() => reject(`r:${r.role_id}`)} />
                ))}
              </RecColumn>
            </div>
          </div>
        );
      }}
    </LoadState>
  );
}

function RecColumn({ title, subtitle, count, empty, children }: { title: string; subtitle: string; count: number; empty: ReactNode; children: ReactNode }) {
  return (
    <section className="space-y-3" aria-label={title}>
      <div className="flex items-baseline justify-between gap-2">
        <div>
          <h2 className="font-semibold">{title}</h2>
          <p className="text-xs text-slate-500">{subtitle}</p>
        </div>
        <span className="text-xs text-slate-400">{count} shown</span>
      </div>
      {count === 0 ? <div className="rounded-lg border border-dashed border-slate-300 p-4 text-sm text-slate-500">{empty}</div> : children}
    </section>
  );
}

function RecCard({ kind, name, score, reasons, meta, busy, busyKey, onAccept, onReject }: {
  kind: RecKind; name: string; score: number; reasons: string[]; meta?: string;
  busy: string | null; busyKey: string; onAccept: () => void; onReject: () => void;
}) {
  const Icon = kind === "role" ? Briefcase : Code2;
  return (
    <Card>
      <CardBody className="space-y-3">
        <div className="flex items-start justify-between gap-3">
          <div className="flex min-w-0 items-start gap-2.5">
            <span className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600"><Icon size={16} aria-hidden /></span>
            <div className="min-w-0">
              <div className="font-semibold">{name}</div>
              {meta && <div className="text-xs text-slate-500">{meta}</div>}
            </div>
          </div>
          <Badge tone="blue" title="How well this fits your skills, interests and goal">{matchLabel(score)}</Badge>
        </div>
        <ul className="list-disc space-y-1 pl-5 text-sm text-slate-600">{reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
        <div className="flex gap-2">
          <Button size="sm" loading={busy === busyKey} disabled={!!busy} onClick={onAccept}>Accept</Button>
          <Button size="sm" variant="outline" onClick={onReject}>Not for me</Button>
        </div>
      </CardBody>
    </Card>
  );
}
