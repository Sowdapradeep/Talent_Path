import { useEffect, useState, type ReactNode } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Briefcase, Check, Code2, Search, Sparkles, WandSparkles } from "lucide-react";
import { useToast } from "@/components/toast";
import { PageHeader, pageBody } from "@/components/Layout";
import { AboutYouCard } from "@/components/AboutYouCard";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, ErrorNote, Input, LoadState, Skeleton, Tabs } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useApi, useAuth } from "@/lib/auth";
import { cn } from "@/lib/utils";
import * as v from "@/lib/validate";
import type { Catalog } from "@/types/catalog";
import type { CreatedGoal, Goal, Recommendations } from "@/types/learning";

type Option = "role" | "technology" | "recommendation";
type StartBody = { entry_option: Option; role_id?: string; technology_ids?: string[]; knows_it?: boolean };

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
  const catalog = useApi<Catalog>("/api/catalog");
  const [params, setParams] = useSearchParams();
  const tab = params.get("tab");
  const option: Option = tab === "technology" || tab === "recommendation" ? tab : "role";
  const setOption = (o: Option) => setParams({ tab: o }, { replace: true });
  const focus = params.get("focus");
  const [techs, setTechs] = useState<string[]>(() => (tab === "technology" && focus ? [focus] : []));
  // Search can deep-link to a role or technology: bring it into view.
  const picked = focus && catalog.data && option === "technology" ? focus : null;
  const [addedFocus, setAddedFocus] = useState<string | null>(null);
  if (picked && picked !== addedFocus) {
    setAddedFocus(picked);
    setTechs((s) => (s.includes(picked) ? s : [...s, picked]));
  }
  useEffect(() => {
    if (!focus || !catalog.data) return;
    document.getElementById(`opt-${focus}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [focus, option, catalog.data]);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState<string | null>(null);
  // One search box above the three sections; each section keeps its own search text.
  const [queries, setQueries] = useState<Record<Option, string>>({ role: "", technology: "", recommendation: "" });
  const query = queries[option];
  const setQuery = (q: string) => setQueries((s) => ({ ...s, [option]: q }));
  const [category, setCategory] = useState<string | null>(null);
  const techName = (id: string) => catalog.data?.technologies.find((t) => t.id === id)?.name ?? id;

  const toast = useToast();
  // Before a goal starts, ask whether the learner already knows it: only "I know it" runs the diagnostic.
  const [asking, setAsking] = useState<{ body: StartBody; key: string; label: string } | null>(null);
  const ask = (body: StartBody, key: string, label: string) => setAsking({ body, key, label });
  const labelFor = (b: StartBody) => (b.role_id ? catalog.data?.roles.find((r) => r.id === b.role_id)?.name ?? b.role_id
    : (b.technology_ids ?? []).map(techName).join(", "));
  // A stack or role that is not listed: the AI creates it (yours at once, everyone's after an administrator approves it).
  const created = async (out: CreatedItem) => {
    await catalog.reload();
    setQuery("");
    if (out.kind === "technology") {
      setCategory(null);
      setTechs((s) => (s.includes(out.id) ? s : [...s, out.id]));
    }
    setParams({ tab: out.kind, focus: out.id }, { replace: true });
    toast.success(out.created ? `${out.name} was created by AI${out.kind === "technology" ? ` with ${out.topics} topics` : ""}. You can start now; others see it after review.`
      : `${out.name} is already listed: selected it for you.`);
  };
  const start = async (body: StartBody, key: string) => {
    setAsking(null);
    setBusy(key);
    setError(null);
    try {
      // goals run side by side: this adds one next to the goals already in progress
      const created = await api<CreatedGoal>("/api/goals", { method: "POST", json: body });
      // the Assessment Agent prepares the diagnostic on goal.selected
      const goal = (await api<Goal[]>("/api/goals")).find((g) => g.id === created.id) ?? created;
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
      {asking && <KnowItDialog label={asking.label} role={asking.body.entry_option === "role"}
        onAnswer={(knows) => void start({ ...asking.body, knows_it: knows }, asking.key)} onCancel={() => setAsking(null)} />}
      <div className={pageBody}>
        {user && <AboutYouCard technologies={catalog.data?.technologies ?? []} user={user} onSaved={refresh} />}
        <div className="flex flex-col gap-3 xl:flex-row xl:flex-wrap xl:items-center">
          <Tabs<Option>
            value={option}
            onChange={setOption}
            tabs={[
              { id: "role", label: <span className="flex items-center gap-1.5"><Briefcase size={14} /> <span className="sm:hidden">Role</span><span className="hidden sm:inline">1 · Career role</span></span> },
              { id: "technology", label: <span className="flex items-center gap-1.5"><Code2 size={14} /> <span className="sm:hidden">Stack</span><span className="hidden sm:inline">2 · Technology stack</span></span> },
              { id: "recommendation", label: <span className="flex items-center gap-1.5"><Sparkles size={14} /> <span className="sm:hidden">AI pick</span><span className="hidden sm:inline">3 · AI recommendation</span></span> },
            ]}
          />
          {/* Not listed? Create it with AI, right beside the tabs (careers and stacks only). */}
          {option !== "recommendation" && (
            <div className="min-w-0 xl:min-w-[24rem] xl:flex-1"><CreateWithAI key={option} kind={option} initial={query} onCreated={created} /></div>
          )}
          <div className="relative w-full xl:w-72">
            <Search size={15} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500" aria-hidden />
            <Input type="search" className="pl-8" aria-label={PLACEHOLDER[option]} placeholder={PLACEHOLDER[option]} value={query}
                   onChange={(e) => setQuery(e.target.value)} onKeyDown={(e) => { if (e.key === "Escape") setQuery(""); }} />
          </div>
        </div>
        <ErrorNote error={error} />

        {option === "role" && (
          <LoadState state={catalog} skeleton={cardsSkeleton}>
            {(c) => {
              const roles = c.roles.filter((r) => matches(query, r.name, r.description, ...Object.keys(r.technologies).map(techName)));
              if (roles.length === 0) return <NoMatch query={query} onClear={() => setQuery("")} />;
              return (
              <div className="space-y-4">
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
                {roles.map((r) => (
                  <Card key={r.id} id={`opt-${r.id}`} className={cn("flex flex-col transition-shadow hover:shadow-md", focus === r.id && "ring-2 ring-brand-500")}>
                    <CardBody className="flex-1">
                      <div className="flex items-start justify-between gap-2"><div className="font-semibold">{r.name}</div><AiBadge status={r.ai} /></div>
                      <p className="mt-1 text-sm text-slate-500">{r.description}</p>
                      <div className="mt-3 flex flex-wrap gap-1">
                        {Object.entries(r.technologies).map(([t, lvl]) => <Badge key={t}>{techName(t)} · L{String(lvl)}</Badge>)}
                      </div>
                    </CardBody>
                    <div className="border-t border-slate-100 p-3">
                      <Button className="w-full" loading={busy === r.id} disabled={!!busy} onClick={() => ask({ entry_option: "role", role_id: r.id }, r.id, r.name)}>Choose {r.name}</Button>
                    </div>
                  </Card>
                ))}
              </div>
              </div>
              );
            }}
          </LoadState>
        )}

        {option === "technology" && (
          <Card>
            <CardHeader title="Pick one or more technologies" subtitle="Prerequisites from other technologies are added automatically." action={
              <Button disabled={!techs.length || !!busy} loading={busy === "tech"} onClick={() => ask({ entry_option: "technology", technology_ids: techs }, "tech", techs.map(techName).join(", "))}>Start with {techs.length || "…"}</Button>
            } />
            <CardBody>
              <LoadState state={catalog} skeleton={cardsSkeleton}>
                {(c) => {
                  const categories = [...new Set(c.technologies.map((t) => t.category).filter((x): x is string => !!x))].sort();
                  const shown = c.technologies.filter((t) => (!category || t.category === category) && matches(query, t.name, t.category));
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
                  {/* The same card as a career role; the button toggles, so several stacks can start together. */}
                  <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3" role="group" aria-label="Technologies">
                    {shown.map((t) => {
                      const on = techs.includes(t.id);
                      const topics = c.concepts.filter((x) => x.technology_id === t.id);
                      const hours = Math.round(topics.reduce((h, x) => h + x.est_hours, 0));
                      return (
                        <Card key={t.id} id={`opt-${t.id}`} className={cn("flex flex-col transition-shadow hover:shadow-md", (on || focus === t.id) && "ring-2 ring-brand-500")}>
                          <CardBody className="flex-1">
                            <div className="flex items-start justify-between gap-2">
                              <div className="font-semibold">{t.name}</div>
                              <div className="flex shrink-0 flex-wrap justify-end gap-1">
                                {t.practical_verification && <Badge tone="green">Coding verified</Badge>}
                                <AiBadge status={t.ai} />
                              </div>
                            </div>
                            <p className="mt-1 text-sm text-slate-500">
                              {[t.category, topics.length ? `${topics.length} topic${topics.length === 1 ? "" : "s"}` : null, hours ? `about ${hours} h` : null].filter(Boolean).join(" · ")}
                            </p>
                            {topics.length > 0 && (
                              <div className="mt-3 flex flex-wrap gap-1">
                                {topics.slice(0, 6).map((x) => <Badge key={x.id}>{x.name}</Badge>)}
                                {topics.length > 6 && <Badge>+{topics.length - 6} more</Badge>}
                              </div>
                            )}
                          </CardBody>
                          <div className="border-t border-slate-100 p-3">
                            <Button className="w-full" variant={on ? "outline" : "default"} aria-pressed={on} disabled={!!busy}
                                    onClick={() => setTechs((s) => (on ? s.filter((x) => x !== t.id) : [...s, t.id]))}>
                              {on ? <><Check size={15} aria-hidden /> {t.name} selected</> : `Choose ${t.name}`}
                            </Button>
                          </div>
                        </Card>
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

        {option === "recommendation" && <Recommendations busy={busy} onPick={(b, k) => ask(b, k, labelFor(b))} query={query} onClear={() => setQuery("")} />}
      </div>
    </div>
  );
}

type RecKind = "technology" | "role";

function matchLabel(score: number) {
  return score <= 1 ? `${Math.round(score * 100)}% match` : `score ${score}`;
}

function Recommendations({ busy, onPick, query, onClear }: { busy: string | null; onPick: (b: StartBody, key: string) => void; query: string; onClear: () => void }) {
  // recommendations follow the learner's interests and goal: saving new ones above reloads them
  const { user } = useAuth();
  const recs = useApi<Recommendations>("/api/recommendations", [(user?.interests ?? []).join("|"), user?.career_goal ?? ""]);
  const [rejected, setRejected] = useState<string[]>([]);
  const column = (i: number) => <div className="space-y-3"><Skeleton className="h-5 w-48" />{[0, 1].map((k) => <Skeleton key={`${i}${k}`} className="h-36 rounded-xl" />)}</div>;
  return (
    <LoadState state={recs} skeleton={<div className="space-y-3"><div className="text-sm text-slate-500">Analysing your knowledge, interests and goals…</div><div className="grid gap-6 lg:grid-cols-2">{column(0)}{column(1)}</div></div>}>
      {(data) => {
        const techs = data.technologies.filter((t) => !rejected.includes(`t:${t.technology_id}`) && matches(query, t.name, ...t.reasons));
        const roles = data.roles.filter((r) => !rejected.includes(`r:${r.role_id}`) && matches(query, r.name, ...r.reasons));
        if (data.basis.needs_interests) {
          return (
            <div className="rounded-xl border border-dashed border-slate-300 p-6 text-center text-sm text-slate-600" data-testid="recs-need-interests">
              <WandSparkles size={22} className="mx-auto mb-2 text-brand-600" aria-hidden />
              Add your <b>interests</b> above (for example web apps, data, AI) or a <b>career goal</b>, then save.
              Recommendations are matched to them, so you only see what fits you.
            </div>
          );
        }
        if (query && techs.length === 0 && roles.length === 0) return <NoMatch query={query} onClear={onClear} />;
        const reject = (key: string) => setRejected((x) => [...x, key]);
        const restore = (prefix: string) => setRejected((x) => x.filter((k) => !k.startsWith(prefix)));
        return (
          <div className="space-y-4">
            <div className="text-sm text-slate-500">{data.basis.note}</div>
            {/* Technologies and career roles side by side: two ways to act on the same analysis. */}
            <div className="grid items-start gap-6 lg:grid-cols-2">
              <RecColumn title="Recommended technologies" subtitle="Learn one technology or stack" count={techs.length}
                         empty={query ? "No technology matches your search." : data.technologies.length ? <>You declined every technology. <button className="text-brand-600 underline" onClick={() => restore("t:")}>Show them again</button></> : "No technology matches your interests yet. Try adding another interest."}>
                {techs.map((t) => (
                  <RecCard key={t.technology_id} kind="technology" name={t.name} score={t.score} reasons={t.reasons}
                           meta={`≈ ${t.estimated_hours} h · ${t.estimated_days_at_your_pace} days at your pace`}
                           busy={busy} busyKey={`t:${t.technology_id}`}
                           onAccept={() => onPick({ entry_option: "recommendation", technology_ids: [t.technology_id] }, `t:${t.technology_id}`)}
                           onReject={() => reject(`t:${t.technology_id}`)} />
                ))}
              </RecColumn>
              <RecColumn title="Suggested career roles" subtitle="Work towards a whole role" count={roles.length}
                         empty={query ? "No role matches your search." : data.roles.length ? <>You declined every role. <button className="text-brand-600 underline" onClick={() => restore("r:")}>Show them again</button></> : "No role matches your interests yet. Try adding another interest."}>
                {roles.map((r) => (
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
        <span className="text-xs text-slate-500">{count} shown</span>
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


/** "Do you already know it?" — I know it: a short diagnostic skips what you know. New to it: start from the basics. */
function KnowItDialog({ label, role, onAnswer, onCancel }: { label: string; role: boolean; onAnswer: (knows: boolean) => void; onCancel: () => void }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onCancel(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onCancel]);
  return (
    <div className="tp-overlay fixed inset-0 z-50 grid place-items-center bg-black/50 p-4 backdrop-blur-sm" role="dialog" aria-modal="true" aria-labelledby="know-it-title"
         onClick={(e) => { if (e.target === e.currentTarget) onCancel(); }}>
      <div className="tp-pop w-full max-w-md rounded-xl border border-slate-200 bg-surface p-5 shadow-2xl" data-testid="know-it-dialog">
        <h2 id="know-it-title" className="font-heading text-lg font-semibold text-slate-900">
          {role ? `Do you already know the technologies for ${label}?` : `Do you already know ${label}?`}
        </h2>
        <p className="mt-1 text-sm text-slate-600">Tell us honestly: it decides where your roadmap starts.</p>
        <div className="mt-4 grid gap-2">
          <button type="button" data-testid="know-it-yes" onClick={() => onAnswer(true)} autoFocus
            className="rounded-lg border border-brand-200 bg-brand-50 px-4 py-3 text-left hover:border-brand-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500">
            <div className="text-sm font-semibold text-brand-800">Yes, I know it</div>
            <div className="text-xs text-slate-600">Take a short diagnostic first, so you skip the topics you already know.</div>
          </button>
          <button type="button" data-testid="know-it-no" onClick={() => onAnswer(false)}
            className="rounded-lg border border-slate-200 px-4 py-3 text-left hover:border-slate-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500">
            <div className="text-sm font-semibold text-slate-900">No, I'm new to it</div>
            <div className="text-xs text-slate-600">No diagnostic: your roadmap starts from the fundamentals.</div>
          </button>
        </div>
        <div className="mt-3 text-right"><Button variant="ghost" size="sm" onClick={onCancel}>Cancel</Button></div>
      </div>
    </div>
  );
}


type CreatedItem = { kind: "technology" | "role"; id: string; name: string; created: boolean; status: string; topics?: number };

function AiBadge({ status }: { status?: string | null }) {
  if (!status) return null;
  return <Badge tone="violet" className="shrink-0">{status === "pending" ? "AI-created · in review" : "AI-created"}</Badge>;
}

/** "Not listed? Create it with AI": the learner names the stack or role; the AI writes the topics, notes, quizzes
 *  (or the role's technologies). Listed items are matched first, so nothing is created twice. */
function CreateWithAI({ kind, initial, onCreated }: { kind: "technology" | "role"; initial: string; onCreated: (out: CreatedItem) => void }) {
  const [wish, setWish] = useState(initial);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [seenInitial, setSeenInitial] = useState(initial);
  if (seenInitial !== initial) {
    setSeenInitial(initial);
    if (initial) setWish(initial);
  }
  const wishErr = v.shown(wish, v.wish(wish));
  const submit = async () => {
    if (wishErr || !wish.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const out = await api<CreatedItem>("/api/catalog/requests", { method: "POST", json: { kind, wish: wish.trim() } });
      setWish("");
      onCreated(out);
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };
  const what = kind === "technology" ? "technology stack" : "career role";
  const about = `${kind === "technology" ? "The AI writes the topics in learning order, short notes, why each one matters and quiz questions."
    : "The AI lists the technologies this role needs; any that are missing are created too."} You can start straight away; it is added for everyone after an administrator reviews it.`;
  return (
    <div data-testid={`create-${kind}`}>
      <form className="flex items-center gap-2 rounded-lg border border-dashed border-violet-300 bg-violet-50/40 py-1 pl-3 pr-1"
            title={about} onSubmit={(e) => { e.preventDefault(); void submit(); }}>
        <WandSparkles size={16} className="shrink-0 text-violet-600" aria-hidden />
        <span className="sr-only">Can't find your {what}? Create it with AI. {about}</span>
        <input aria-label={`New ${what}`} value={wish} maxLength={120} disabled={busy}
          className="h-8 min-w-[8rem] flex-1 bg-transparent text-sm outline-none placeholder:text-slate-500"
          placeholder={kind === "technology" ? "Not listed? Create a stack with AI, e.g. Svelte" : "Not listed? Create a role with AI, e.g. SRE"}
          onChange={(e) => setWish(e.target.value)} />
        <Button type="submit" size="sm" loading={busy} disabled={Boolean(wishErr) || !wish.trim()} className="shrink-0">
          <WandSparkles size={14} aria-hidden /> {busy ? "Creating…" : "Create with AI"}
        </Button>
      </form>
      {wishErr && <p role="alert" className="mt-1 text-xs font-medium text-red-600 dark:text-red-400">{wishErr}</p>}
      {busy && <p className="mt-1 text-xs text-slate-500">The AI is writing it. This can take up to a minute.</p>}
      <ErrorNote error={error} />
    </div>
  );
}
