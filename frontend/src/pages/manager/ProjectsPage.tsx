import { useState } from "react";
import { Briefcase, MapPin, Plus, Trash2, Users } from "lucide-react";
import { PageHeader } from "@/components/Layout";
import { useToast } from "@/components/toast";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, CardHeader, Empty, ErrorNote, Field, Input, LoadState, Select, Skeleton } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useApi } from "@/lib/auth";
import { cn } from "@/lib/utils";
import type { Catalog } from "@/types/catalog";
import type { Candidates, Project } from "@/types/monitoring";
import * as v from "@/lib/validate";

export default function ProjectsPage() {
  const projects = useApi<Project[]>("/api/manager/projects");
  const catalog = useApi<Catalog>("/api/catalog");
  const [active, setActive] = useState<number | null>(null);
  const current = active ?? projects.data?.[0]?.id ?? null;
  return (
    <div>
      <PageHeader title="Project talent selection" subtitle="Transparent matching on verified competencies, availability and location. You make the final decision." />
      <div className="grid gap-6 p-4 sm:p-8 lg:grid-cols-3 [&>*]:min-w-0">
        <div className="space-y-4">
          <Card>
            <CardHeader title="Upcoming projects" />
            <CardBody className="space-y-2">
              <ErrorNote error={projects.error} onRetry={projects.reload} />
              {projects.loading && !projects.data && [0, 1].map((i) => <Skeleton key={i} className="h-14" />)}
              {projects.data?.length === 0 && <div className="text-sm text-slate-500">No projects yet. Create one below.</div>}
              {projects.data?.map((p) => (
                <button key={p.id} onClick={() => setActive(p.id)} aria-current={current === p.id}
                        className={cn("block w-full rounded-md border px-3 py-2 text-left text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500",
                          current === p.id ? "border-brand-500 bg-brand-50" : "border-slate-200 hover:bg-slate-50")}>
                  <div className="font-medium">{p.name}</div>
                  <div className="mt-0.5 flex flex-wrap gap-x-3 text-xs text-slate-600">
                    <span>starts {p.start_date}</span>
                    <span className="flex items-center gap-1"><MapPin size={11} aria-hidden />{p.location}</span>
                    <span className="flex items-center gap-1"><Users size={11} aria-hidden />{p.headcount} needed</span>
                  </div>
                </button>
              ))}
            </CardBody>
          </Card>
          <NewProject catalog={catalog.data} onCreated={(id) => { void projects.reload(); setActive(id); }} />
        </div>
        <div className="lg:col-span-2">
          {current ? <Candidates key={current} projectId={current} />
            : !projects.loading && <Empty icon={<Briefcase size={24} />}>Create a project to see ranked candidates.</Empty>}
        </div>
      </div>
    </div>
  );
}

function NewProject({ catalog, onCreated }: { catalog: Catalog | null; onCreated: (id: number) => void }) {
  const toast = useToast();
  // number boxes are kept as typed, so clearing one leaves it empty instead of showing 0
  const blank: { name: string; start_date: string; duration_weeks: number | ""; location: string; headcount: number | "" } =
    { name: "", start_date: "", duration_weeks: 12, location: "Chennai", headcount: 1 };
  const [form, setForm] = useState(blank);
  const [reqs, setReqs] = useState<{ technology_id: string; required_level: number }[]>([{ technology_id: "python", required_level: 2 }]);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const techs = catalog?.technologies ?? [];
  const unused = techs.find((t) => !reqs.some((r) => r.technology_id === t.id));
  const duplicate = new Set(reqs.map((r) => r.technology_id)).size !== reqs.length;
  const errs = {
    name: v.shown(form.name, v.required(form.name, 2, "Project name")),
    location: v.required(form.location, 1, "Location") ?? v.location(form.location),
    start_date: v.startDate(form.start_date),
    weeks: form.duration_weeks === "" ? null : wholeIn(form.duration_weeks, 1, 260, "A project lasts 1 to 260 weeks (up to 5 years)"),
    headcount: form.headcount === "" ? null : wholeIn(form.headcount, 1, 100, "Headcount is 1 to 100 people"),
  };
  // an old server error no longer applies once the form changes
  const [checked, setChecked] = useState({ form, reqs });
  if (checked.form !== form || checked.reqs !== reqs) {
    setChecked({ form, reqs });
    setError(null);
  }
  const valid = !Object.values(errs).some(Boolean) && form.name.trim().length >= 2 && form.start_date && form.duration_weeks !== "" && form.duration_weeks >= 1 && form.headcount !== "" && form.headcount >= 1 && reqs.length > 0 && !duplicate;

  const create = async () => {
    setBusy(true);
    setError(null);
    try {
      const p = await api<Project>("/api/manager/projects", { method: "POST", json: { ...form, requirements: reqs } });
      toast.success(`Created ${p.name ?? form.name}; candidates ranked`);
      setForm(blank);
      onCreated(p.id);
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card>
      <CardHeader title="New project requirement" />
      <CardBody>
        <form className="space-y-3 text-sm" onSubmit={(e) => { e.preventDefault(); if (valid) void create(); }}>
          <Field label="Project name" error={errs.name}>{(id) => <Input id={id} maxLength={200} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />}</Field>
          <div className="grid grid-cols-2 gap-3 [&>*]:min-w-0">
            <Field label="Start date" error={errs.start_date}>{(id) => <Input id={id} type="date" value={form.start_date} onChange={(e) => setForm({ ...form, start_date: e.target.value })} />}</Field>
            <Field label="Location" error={errs.location}>{(id) => <Input id={id} maxLength={100} value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} />}</Field>
            <Field label="Weeks" error={errs.weeks}>{(id) => <Input id={id} type="number" min={1} max={260} step={1} value={form.duration_weeks} onChange={(e) => setForm({ ...form, duration_weeks: e.target.value === "" ? "" : Number(e.target.value) })} />}</Field>
            <Field label="Headcount" error={errs.headcount}>{(id) => <Input id={id} type="number" min={1} max={100} step={1} value={form.headcount} onChange={(e) => setForm({ ...form, headcount: e.target.value === "" ? "" : Number(e.target.value) })} />}</Field>
          </div>
          <div className="space-y-2">
            <div className="text-sm font-medium text-slate-700">Required verified levels</div>
            {reqs.map((r, i) => (
              <div key={i} className="flex gap-2">
                <Select className="min-w-0 flex-1" aria-label={`Requirement ${i + 1} technology`} value={r.technology_id}
                        onChange={(e) => setReqs(reqs.map((x, j) => (j === i ? { ...x, technology_id: e.target.value } : x)))}>
                  {techs.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
                </Select>
                <Select aria-label={`Requirement ${i + 1} level`} value={r.required_level}
                        onChange={(e) => setReqs(reqs.map((x, j) => (j === i ? { ...x, required_level: Number(e.target.value) } : x)))}>
                  {[1, 2, 3, 4].map((l) => <option key={l} value={l}>L{l}</option>)}
                </Select>
                <Button type="button" variant="ghost" size="icon" aria-label={`Remove requirement ${i + 1}`} disabled={reqs.length === 1}
                        onClick={() => setReqs(reqs.filter((_, j) => j !== i))}><Trash2 size={14} /></Button>
              </div>
            ))}
            {duplicate && <div className="text-xs text-red-600">Each technology can appear only once.</div>}
            <Button type="button" variant="ghost" size="sm" disabled={!unused || reqs.length >= 20}
                    onClick={() => unused && setReqs([...reqs, { technology_id: unused.id, required_level: 2 }])}><Plus size={14} /> Add requirement</Button>
          </div>
          <ErrorNote error={error} />
          <Button className="w-full" disabled={!valid} loading={busy}>Create & rank candidates</Button>
        </form>
      </CardBody>
    </Card>
  );
}

function Candidates({ projectId }: { projectId: number }) {
  const toast = useToast();
  const data = useApi<Candidates>(`/api/manager/projects/${projectId}/candidates`, [projectId]);
  const [picked, setPicked] = useState<number[]>([]);
  const [saving, setSaving] = useState(false);
  const save = async () => {
    setSaving(true);
    const ok = await toast.run(() => api(`/api/manager/projects/${projectId}/select`, { method: "POST", json: { user_ids: picked } }), "Selection saved");
    setSaving(false);
    if (ok !== undefined) { setPicked([]); void data.reload(); }
  };
  return (
    <LoadState state={data} skeleton={<div className="space-y-3"><div className="text-sm text-slate-500">Ranking candidates…</div>{[0, 1, 2].map((i) => <Skeleton key={i} className="h-32 rounded-xl" />)}</div>}>
      {(d) => {
        const selected = d.project.selected_user_ids as number[];
        return (
          <Card>
            <CardHeader title={d.project.name} subtitle={d.note} action={
              <Button disabled={!picked.length} loading={saving} onClick={save}>Select {picked.length || ""}</Button>
            } />
            <CardBody className="space-y-3">
              <div className="flex flex-wrap gap-1 text-xs">{d.project.requirements.map((r) => <Badge key={r.technology_id} tone="blue">{r.technology_id} ≥ L{r.required_level}</Badge>)}</div>
              {d.candidates.length === 0 && <Empty>No associates to rank yet.</Empty>}
              {d.candidates.map((c, rank) => (
                <div key={c.user_id} className={cn("rounded-lg border p-4 transition-colors", selected.includes(c.user_id) ? "border-emerald-400 bg-emerald-50/30" : picked.includes(c.user_id) ? "border-brand-400" : "border-slate-200")}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <label className="flex cursor-pointer items-center gap-2 font-medium">
                      <input type="checkbox" className="h-4 w-4 accent-brand-600" checked={picked.includes(c.user_id)}
                             onChange={() => setPicked((p) => (p.includes(c.user_id) ? p.filter((x) => x !== c.user_id) : [...p, c.user_id]))} />
                      <span className="text-xs text-slate-500">#{rank + 1}</span>
                      {c.name} <span className="text-xs font-normal text-slate-500">{c.employee_id}</span>
                      {selected.includes(c.user_id) && <Badge tone="green">selected</Badge>}
                    </label>
                    <div className="flex flex-wrap gap-1">
                      <Badge tone={c.requirements_met === c.requirements_total ? "green" : "amber"}>{c.requirements_met}/{c.requirements_total} verified</Badge>
                      <Badge tone={c.available ? "green" : "red"}>{c.available ? "available" : "allocated"}</Badge>
                      <Badge tone={c.location_fit ? "green" : "slate"}>{c.location_fit ? "location fit" : "relocation"}</Badge>
                    </div>
                  </div>
                  <div className="mt-3 grid gap-2 text-xs sm:grid-cols-2 xl:grid-cols-3">
                    {c.requirements.map((r) => (
                      <div key={r.technology_id} className={cn("rounded-md px-2.5 py-1.5", r.met ? "bg-emerald-50" : "bg-amber-50")}>
                        <b>{r.technology_id}</b>: verified L{r.verified_level} / need L{r.required_level}
                        {r.claimed_level_unverified > r.verified_level && <div className="text-slate-500">claims L{r.claimed_level_unverified} (unverified)</div>}
                        {r.learning_in_progress && <div className="text-brand-700">currently learning</div>}
                      </div>
                    ))}
                  </div>
                  <ul className="mt-3 list-disc space-y-0.5 pl-5 text-xs text-slate-600">{c.explanation.map((e: string, i: number) => <li key={i}>{e}</li>)}</ul>
                </div>
              ))}
            </CardBody>
          </Card>
        );
      }}
    </LoadState>
  );
}

/** A whole number between lo and hi, or the message to show. */
function wholeIn(n: number, lo: number, hi: number, message: string): string | null {
  return Number.isInteger(n) && n >= lo && n <= hi ? null : message;
}
