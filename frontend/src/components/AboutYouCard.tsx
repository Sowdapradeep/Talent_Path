import { useEffect, useMemo, useRef, useState } from "react";
import { Plus, Search, X } from "lucide-react";
import { useToast } from "@/components/toast";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, ErrorNote, Field, Input, Select, Skeleton } from "@/components/ui/primitives";
import { api, levelName } from "@/lib/api";
import { useApi } from "@/lib/auth";
import { cn } from "@/lib/utils";
import * as v from "@/lib/validate";
import { useUnsavedWarning } from "@/lib/unsaved";
import { CertificatePicker, type CertificateRef } from "@/components/CertificatePicker";

type Claim = { technology_id: string; level: number; source: "self" | "certificate" | "experience"; certificate?: CertificateRef | null };
const SOURCES: { id: Claim["source"]; label: string }[] = [
  { id: "self", label: "Self-assessed" },
  { id: "certificate", label: "Certificate" },
  { id: "experience", label: "Work experience" },
];

/**
 * "Tell us about yourself": the user's own interests and the skills they say they have.
 * Nothing is pre-filled from a fixed list: each person adds what they actually know, from the
 * whole catalog. Claims only decide what the diagnostic checks first; they never verify anything.
 */
export function AboutYouCard({ technologies, user, onSaved }: {
  technologies: { id: string; name: string; category?: string }[];
  user: { interests: string[]; career_goal: string | null; daily_learning_hours: number };
  onSaved: () => void;
}) {
  const toast = useToast();
  const saved = useApi<Claim[]>("/api/me/claims");
  const [claims, setClaims] = useState<Claim[] | null>(null);
  const [interests, setInterests] = useState<string[]>(user.interests);
  const [goal, setGoal] = useState(user.career_goal ?? "");
  // kept as typed: clearing the box leaves it empty instead of turning it into 0
  const [hoursText, setHoursText] = useState(String(user.daily_learning_hours));
  const hours = Number(hoursText);
  const [dirty, setDirty] = useState(false);
  useUnsavedWarning(dirty);
  const goalErr = v.place(goal) ?? (goal.length > 300 ? "Career goal is too long (at most 300 characters)" : null);
  const [saving, setSaving] = useState(false);
  // Once someone has told us about themselves, show a one-line summary so the three ways in stay in view.
  const [open, setOpen] = useState<boolean | null>(null);
  useEffect(() => {
    if (open === null && saved.data) setOpen(!(saved.data.length > 0 || user.interests.length > 0 || user.career_goal));
  }, [saved.data, open, user]);

  // Start from what this user saved before, so saving never drops skills they already added.
  useEffect(() => { if (saved.data && claims === null) setClaims(saved.data.filter((c) => c.level > 0)); }, [saved.data, claims]);

  const name = (id: string) => technologies.find((t) => t.id === id)?.name ?? id;
  const hoursEmpty = hoursText.trim() === "";
  const hoursValid = !hoursEmpty && hours >= 1 && hours <= 24;
  const touch = <T,>(set: (v: T) => void) => (v: T) => { set(v); setDirty(true); };

  const save = async () => {
    setSaving(true);
    const ok = await toast.run(async () => {
      await api("/api/me/profile", { method: "PUT", json: { interests, career_goal: goal, daily_learning_hours: hours } });
      await api("/api/me/claims", { method: "PUT", json: (claims ?? []).map((c) => ({
        technology_id: c.technology_id, level: c.level, source: c.source,
        certificate_id: c.source === "certificate" ? c.certificate?.id ?? null : null })) });
      return true;
    }, "Profile saved");
    setSaving(false);
    if (ok) { setDirty(false); setOpen(false); onSaved(); }
  };

  if (open === false) {
    return (
      <Card className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
        <div className="min-w-0 text-sm">
          <div className="font-medium">About you</div>
          <div className="truncate text-slate-500">
            {claims?.length ?? 0} skill{claims?.length === 1 ? "" : "s"}{claims?.length ? ` (${claims.slice(0, 4).map((c) => name(c.technology_id)).join(", ")}${claims.length > 4 ? "…" : ""})` : ""}
            {goal ? ` · goal: ${goal}` : ""}{interests.length ? ` · interests: ${interests.join(", ")}` : ""} · {hours} h/day
          </div>
        </div>
        <Button size="sm" variant="outline" onClick={() => setOpen(true)}>Edit</Button>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader title="Tell us about yourself" subtitle="Self-reported skills only decide what to assess first, never your verified competency."
        action={
          <div className="flex gap-2">
            {!dirty && (claims?.length || interests.length || goal) ? <Button variant="ghost" onClick={() => setOpen(false)}>Done</Button> : null}
            <Button variant={dirty ? "default" : "outline"} loading={saving} disabled={!hoursValid || Boolean(goalErr) || !dirty || claims === null} onClick={save}>{dirty ? "Save changes" : "Saved"}</Button>
          </div>
        } />
      <CardBody className="space-y-5">
        <div className="grid gap-4 md:grid-cols-3">
          <Field label="Interests" hint="Press Enter or comma to add">{(id) => <TagInput id={id} tags={interests} onChange={touch(setInterests)} placeholder="e.g. web apps, data, AI" />}</Field>
          <Field label="Career goal" error={goalErr}>{(id) => <Input id={id} value={goal} placeholder="e.g. Backend developer" onChange={(e) => touch(setGoal)(e.target.value)} />}</Field>
          <Field label="Learning hours per day" hint={hoursValid || hoursEmpty ? "Between 1 and 24" : <span className="text-red-600">Enter a value between 1 and 24</span>}>
            {(id) => <Input id={id} type="number" min={1} max={24} step={1} aria-invalid={!hoursValid && !hoursEmpty} value={hoursText} onChange={(e) => touch(setHoursText)(e.target.value)} />}
          </Field>
        </div>

        <div>
          <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
            <div className="text-sm font-medium text-slate-700">Skills you already have</div>
            <div className="text-xs text-slate-500">{claims?.length ?? 0} added</div>
          </div>
          {claims === null ? (
            // The saved skills could not be loaded: say so and offer a retry instead of loading forever.
            saved.error ? <ErrorNote error={saved.error} onRetry={() => void saved.reload()} /> : <Skeleton className="h-24" />
          ) : (
            <div className="space-y-3">
              {claims.length === 0 && (
                <div className="rounded-lg border border-dashed border-slate-300 px-4 py-3 text-sm text-slate-500">
                  No skills added yet. Add the technologies you already know: the diagnostic checks those first, so you don't relearn them.
                </div>
              )}
              <div className="grid gap-2 lg:grid-cols-2">
              {claims.map((c, i) => (
                <div key={c.technology_id} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] items-center gap-2 rounded-lg border border-slate-200 py-1.5 pl-3 pr-1 sm:grid-cols-[minmax(0,1fr)_auto_auto_auto] sm:py-1">
                  <span className="col-span-2 truncate text-sm font-medium sm:col-span-1" title={name(c.technology_id)}>{name(c.technology_id)}</span>
                  <Button variant="ghost" size="icon" className="sm:order-last" aria-label={`Remove ${name(c.technology_id)}`} onClick={() => touch(setClaims)(claims.filter((_, j) => j !== i))}>
                    <X size={15} />
                  </Button>
                  <Select className="h-8 w-full min-w-0 text-xs sm:w-auto" aria-label={`${name(c.technology_id)} level`} value={c.level}
                          onChange={(e) => touch(setClaims)(claims.map((x, j) => (j === i ? { ...x, level: Number(e.target.value) } : x)))}>
                    {[1, 2, 3, 4].map((l) => <option key={l} value={l}>L{l} · {levelName[l]}</option>)}
                  </Select>
                  <Select className="h-8 w-full min-w-0 text-xs sm:w-auto" aria-label={`${name(c.technology_id)} source`} value={c.source}
                          onChange={(e) => touch(setClaims)(claims.map((x, j) => (j === i ? { ...x, source: e.target.value as Claim["source"] } : x)))}>
                    {SOURCES.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
                  </Select>
                  {c.source === "certificate" && (
                    <div className="col-span-full pb-1 pr-2">
                      <CertificatePicker skill={name(c.technology_id)} value={c.certificate}
                        onChange={(cert) => touch(setClaims)(claims.map((x, j) => (j === i ? { ...x, certificate: cert } : x)))} />
                    </div>
                  )}
                </div>
              ))}
              </div>
              <SkillPicker technologies={technologies} taken={claims.map((c) => c.technology_id)}
                onAdd={(id) => touch(setClaims)([...claims, { technology_id: id, level: 1, source: "self" }])}
                onAddInterest={(text) => { if (!interests.includes(text)) touch(setInterests)([...interests, text]); }} />
            </div>
          )}
        </div>
      </CardBody>
    </Card>
  );
}

function TagInput({ id, tags, onChange, placeholder }: { id: string; tags: string[]; onChange: (t: string[]) => void; placeholder?: string }) {
  const [text, setText] = useState("");
  const add = () => {
    const parts = text.split(",").map((s) => s.trim()).filter(Boolean).filter((s) => !tags.some((t) => t.toLowerCase() === s.toLowerCase()));
    if (parts.length) onChange([...tags, ...parts]);
    setText("");
  };
  return (
    <div className="flex min-h-9 flex-wrap items-center gap-1 rounded-md border border-slate-300 bg-surface px-1.5 py-1 focus-within:border-brand-500 focus-within:ring-2 focus-within:ring-brand-500/30">
      {tags.map((t) => (
        <Badge key={t} tone="blue" className="gap-0.5 pr-1">
          {t}
          <button type="button" aria-label={`Remove ${t}`} className="rounded-full p-0.5 hover:bg-brand-50" onClick={() => onChange(tags.filter((x) => x !== t))}><X size={11} /></button>
        </Badge>
      ))}
      <input id={id} value={text} placeholder={tags.length ? "" : placeholder}
             className="h-7 min-w-24 flex-1 bg-transparent px-1 text-sm outline-none placeholder:text-slate-500"
             onChange={(e) => setText(e.target.value)}
             onKeyUp={(e) => { if (e.key === ",") add(); }}
             onKeyDown={(e) => {
               if (e.key === "Enter") { e.preventDefault(); add(); }
               else if (e.key === "Backspace" && !text && tags.length) onChange(tags.slice(0, -1));
             }}
             onBlur={add} />
    </div>
  );
}

function rank(name: string, term: string): number {
  const at = name.toLowerCase().indexOf(term);
  return at < 0 ? 1000 : at;
}

function SkillPicker({ technologies, taken, onAdd, onAddInterest }: {
  technologies: { id: string; name: string; category?: string }[]; taken: string[];
  onAdd: (id: string) => void; onAddInterest: (text: string) => void;
}) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const term = q.trim().toLowerCase();
  const matches = useMemo(
    () => technologies
      .filter((t) => !taken.includes(t.id))
      .filter((t) => !term || t.name.toLowerCase().includes(term) || (t.category ?? "").toLowerCase().includes(term))
      // Name matches first (earliest match wins), then category-only matches.
      .sort((a, b) => rank(a.name, term) - rank(b.name, term) || a.name.localeCompare(b.name))
      .slice(0, 8),
    [technologies, taken, term],
  );
  useEffect(() => {
    const onDown = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", onDown);
    return () => document.removeEventListener("mousedown", onDown);
  }, []);
  const pick = (id: string) => { onAdd(id); setQ(""); setActive(0); };

  return (
    <div ref={box} className="relative max-w-md">
      <div className="relative">
        <Search size={14} className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-slate-500" aria-hidden />
        <Input className="pl-8" placeholder="Add a skill: search Python, React, AWS…" aria-label="Add a skill" role="combobox" aria-expanded={open} aria-autocomplete="list"
               value={q} onFocus={() => setOpen(true)}
               onChange={(e) => { setQ(e.target.value); setOpen(true); setActive(0); }}
               onKeyDown={(e) => {
                 if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, matches.length - 1)); }
                 else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
                 else if (e.key === "Enter") { e.preventDefault(); if (matches[active]) pick(matches[active]!.id); }
                 else if (e.key === "Escape") setOpen(false);
               }} />
      </div>
      {open && (term || matches.length > 0) && (
        <ul role="listbox" className="absolute z-30 mt-1 max-h-72 w-full overflow-y-auto rounded-lg border border-slate-200 bg-surface py-1 shadow-lg">
          {matches.map((t, i) => (
            <li key={t.id} role="option" aria-selected={i === active}>
              <button type="button" onMouseEnter={() => setActive(i)} onClick={() => pick(t.id)}
                      className={cn("flex w-full items-center justify-between gap-2 px-3 py-1.5 text-left text-sm", i === active && "bg-brand-50")}>
                <span className="flex items-center gap-2"><Plus size={13} className="text-slate-500" aria-hidden /> {t.name}</span>
                {t.category && <span className="text-xs text-slate-500">{t.category}</span>}
              </button>
            </li>
          ))}
          {matches.length === 0 && term && (
            <li className="space-y-2 px-3 py-2 text-sm text-slate-600">
              <div>“{q.trim()}” isn't in the TalentPath catalog yet, so it can't be assessed or verified.</div>
              <Button size="sm" variant="outline" type="button" onClick={() => { onAddInterest(q.trim()); setQ(""); setOpen(false); }}>Add it to your interests instead</Button>
            </li>
          )}
        </ul>
      )}
    </div>
  );
}
