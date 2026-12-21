import { useState } from "react";
import { Check, ChevronDown, ChevronRight, WandSparkles, X } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { useToast } from "@/components/toast";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardBody, Empty, Input, LoadState, Skeleton, Tabs } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useApi } from "@/lib/auth";
import type { Catalog } from "@/types/catalog";
import { formatDateTime } from "@/lib/dates";

type Quiz = { id: string; prompt: string; options: string[]; answer: number; explanation: string };
type Topic = { id: string; name: string; notes: string; why: string | null; difficulty: number; hours: number; quiz: Quiz[] };
type Item = {
  id: number; kind: "technology" | "role"; ref_id: string; name: string; wish: string; status: "pending" | "approved" | "rejected";
  created_at: string; review_note: string; requested_by: { id: number; name: string; role: string }[];
  category: string | null; description: string | null; topics: Topic[];
  technologies: Record<string, number> | null; new_technologies: string[];
};
type Status = Item["status"];

const TONE: Record<Status, "amber" | "green" | "red"> = { pending: "amber", approved: "green", rejected: "red" };
const LEVEL = ["", "Fundamental", "Intermediate", "Advanced"];

/** Administrators check what the AI created for learners before everyone can use it. */
export default function CatalogReviewPage() {
  const [status, setStatus] = useState<Status>("pending");
  const items = useApi<Item[]>(`/api/catalog/requests?status=${status}`, [status]);
  const catalog = useApi<Catalog>("/api/catalog");
  const techName = (id: string) => catalog.data?.technologies.find((t) => t.id === id)?.name ?? id;
  return (
    <>
      <PageHeader title="AI-created items" subtitle="Technology stacks and career roles the AI created for learners. Check the content, then approve it for everyone or reject it." />
      <div className={pageBody}>
        <Tabs<Status> value={status} onChange={setStatus}
          tabs={[{ id: "pending", label: "Waiting for review" }, { id: "approved", label: "Approved" }, { id: "rejected", label: "Rejected" }]} />
        <LoadState state={items} skeleton={<div className="space-y-3"><Skeleton className="h-32 rounded-xl" /><Skeleton className="h-32 rounded-xl" /></div>}>
          {(list) => list.length === 0
            ? <Empty icon={<WandSparkles size={20} />}>{status === "pending" ? "Nothing is waiting for review." : `No ${status} items.`}</Empty>
            : <div className="space-y-4">{list.map((it) => <ReviewCard key={it.id} item={it} techName={techName} onDone={() => { void items.reload(); void catalog.reload(); }} />)}</div>}
        </LoadState>
      </div>
    </>
  );
}

function ReviewCard({ item, techName, onDone }: { item: Item; techName: (id: string) => string; onDone: () => void }) {
  const toast = useToast();
  const [note, setNote] = useState(item.review_note);
  const [busy, setBusy] = useState<"approve" | "reject" | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const review = async (approve: boolean) => {
    setBusy(approve ? "approve" : "reject");
    const ok = await toast.run(() => api(`/api/catalog/requests/${encodeURIComponent(item.ref_id)}/review`, { method: "POST", json: { approve, note } }),
      approve ? `${item.name} is now available to everyone.` : `${item.name} was rejected.`);
    setBusy(null);
    if (ok !== undefined) onDone();
  };
  const quizCount = item.topics.reduce((n, t) => n + t.quiz.length, 0);
  return (
    <Card data-testid="review-item">
      <CardBody className="space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="font-semibold text-slate-900">{item.name}</h2>
              <Badge tone="violet">{item.kind === "technology" ? "Technology stack" : "Career role"}</Badge>
              <Badge tone={TONE[item.status]}>{item.status}</Badge>
              {item.category && <Badge>{item.category}</Badge>}
            </div>
            {item.description && <p className="mt-1 text-sm text-slate-600">{item.description}</p>}
            <p className="mt-1 text-xs text-slate-500">
              Asked for as “{item.wish}” by {item.requested_by.map((u) => `${u.name} (${u.role})`).join(", ")} · {formatDateTime(item.created_at)}
            </p>
          </div>
        </div>

        {item.kind === "role" && item.technologies && (
          <div className="flex flex-wrap gap-1.5">
            {Object.entries(item.technologies).map(([t, lvl]) => (
              <Badge key={t} tone={item.new_technologies.includes(t) ? "violet" : "slate"}>{techName(t)} · L{lvl}{item.new_technologies.includes(t) ? " · new" : ""}</Badge>
            ))}
            {item.new_technologies.length > 0 && <p className="w-full text-xs text-slate-500">Technologies marked “new” were created for this role and are approved with it.</p>}
          </div>
        )}

        {item.kind === "technology" && (
          <div>
            <div className="text-xs text-slate-500">{item.topics.length} topics in learning order · {quizCount} quiz questions</div>
            <ol className="mt-2 divide-y divide-slate-100 rounded-lg border border-slate-200">
              {item.topics.map((t, i) => (
                <li key={t.id}>
                  <button type="button" onClick={() => setOpen(open === t.id ? null : t.id)} aria-expanded={open === t.id}
                    className="flex w-full items-center gap-2 px-3 py-2 text-left text-sm hover:bg-slate-50">
                    {open === t.id ? <ChevronDown size={14} aria-hidden /> : <ChevronRight size={14} aria-hidden />}
                    <span className="font-medium">{i + 1}. {t.name}</span>
                    <span className="ml-auto shrink-0 text-xs text-slate-500">{LEVEL[t.difficulty]} · {t.hours} h · {t.quiz.length} Q</span>
                  </button>
                  {open === t.id && (
                    <div className="space-y-2 px-9 pb-3 text-sm">
                      {t.why && <p><span className="font-medium text-slate-700">Why we use it: </span>{t.why}</p>}
                      <p className="text-slate-700">{t.notes}</p>
                      {t.quiz.map((q, k) => (
                        <div key={q.id} className="rounded-md bg-slate-50 p-2 text-xs">
                          <div className="font-medium">Q{k + 1}. {q.prompt}</div>
                          <ul className="mt-1 space-y-0.5">
                            {q.options.map((o, j) => <li key={j} className={j === q.answer ? "font-semibold text-emerald-700" : "text-slate-600"}>{j === q.answer ? "✓ " : "· "}{o}</li>)}
                          </ul>
                          {q.explanation && <div className="mt-1 text-slate-500">{q.explanation}</div>}
                        </div>
                      ))}
                    </div>
                  )}
                </li>
              ))}
            </ol>
          </div>
        )}

        {item.status === "pending" ? (
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <Input aria-label="Review note (optional)" placeholder="Note (optional), e.g. why it was rejected" value={note} maxLength={300} onChange={(e) => setNote(e.target.value)} />
            <div className="flex shrink-0 gap-2">
              <Button loading={busy === "approve"} disabled={!!busy} onClick={() => void review(true)} data-testid="approve"><Check size={15} aria-hidden /> Approve for everyone</Button>
              <Button variant="outline" loading={busy === "reject"} disabled={!!busy} onClick={() => void review(false)}><X size={15} aria-hidden /> Reject</Button>
            </div>
          </div>
        ) : item.review_note ? <p className="text-xs text-slate-500">Note: {item.review_note}</p> : null}
      </CardBody>
    </Card>
  );
}
