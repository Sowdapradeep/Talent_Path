import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { BookOpen, Briefcase, Code2, CornerDownLeft, Search } from "lucide-react";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { Catalog, CatalogGraph } from "@/types/catalog";

export interface SearchTarget { label: string; hint: string; to: string; kind: "page" | "role" | "technology" | "topic" }

const KIND_ICON = { page: CornerDownLeft, role: Briefcase, technology: Code2, topic: BookOpen };
let catalogCache: SearchTarget[] | null = null;

async function loadCatalog(): Promise<SearchTarget[]> {
  if (catalogCache) return catalogCache;
  const [cat, graph] = await Promise.all([api<Catalog>("/api/catalog"), api<CatalogGraph>("/api/catalog/graph")]);
  const techName: Record<string, string> = Object.fromEntries(cat.technologies.map((t) => [t.id, t.name]));
  catalogCache = [
    ...cat.roles.map((r) => ({ label: r.name, hint: "Career role", to: `/start?tab=role&focus=${r.id}`, kind: "role" as const })),
    ...cat.technologies.map((t) => ({ label: t.name, hint: `Technology · ${t.category ?? ""}`, to: `/start?tab=technology&focus=${t.id}`, kind: "technology" as const })),
    ...graph.nodes
      .filter((n) => String(n.id).startsWith("concept:"))
      .map((n) => {
        const id = String(n.id).slice("concept:".length);
        return { label: n.name ?? id, hint: `Topic · ${(n.tech && techName[n.tech]) ?? n.tech ?? ""}`, to: `/studio/${id}`, kind: "topic" as const };
      }),
  ];
  return catalogCache;
}

/** Ctrl+K / ⌘K search across screens, career roles, technologies and learning topics. */
export function SearchPalette({ open, onClose, pages, learning = true }: {
  open: boolean; onClose: () => void; pages: SearchTarget[];
  /** roles, technologies and topics open learning screens: only for roles that learn (not administrators) */
  learning?: boolean;
}) {
  const navigate = useNavigate();
  const [q, setQ] = useState("");
  const [catalog, setCatalog] = useState<SearchTarget[]>([]);
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);

  // every opening starts with an empty search (adjusted during render, not in an effect)
  const [wasOpen, setWasOpen] = useState(open);
  if (wasOpen !== open) {
    setWasOpen(open);
    if (open) { setQ(""); setActive(0); }
  }

  useEffect(() => {
    if (!open) return;
    requestAnimationFrame(() => input.current?.focus());
    if (!learning) return;
    void loadCatalog().then(setCatalog).catch(() => setCatalog([]));
  }, [open, learning]);

  const results = useMemo(() => {
    const term = q.trim().toLowerCase();
    const all = learning ? [...pages, ...catalog] : pages;
    if (!term) return pages.slice(0, 8);
    return all
      .map((t) => ({ t, at: t.label.toLowerCase().indexOf(term) }))
      .filter((x) => x.at >= 0 || x.t.hint.toLowerCase().includes(term))
      .sort((a, b) => (a.at < 0 ? 99 : a.at) - (b.at < 0 ? 99 : b.at))
      .slice(0, 12)
      .map((x) => x.t);
  }, [q, pages, catalog, learning]);

  if (!open) return null;
  const go = (t: SearchTarget) => { onClose(); navigate(t.to); };

  return (
    <div className="tp-overlay fixed inset-0 z-[65] flex items-start justify-center bg-black/40 px-4 pt-[12vh] backdrop-blur-sm" onMouseDown={onClose}>
      <div role="dialog" aria-modal="true" aria-label="Search" className="tp-pop w-full max-w-xl overflow-hidden rounded-xl border border-slate-200 bg-surface shadow-2xl"
           onMouseDown={(e) => e.stopPropagation()}>
        <div className="flex items-center gap-2 border-b border-slate-200 px-4">
          <Search size={16} className="text-slate-500" aria-hidden />
          <input ref={input} value={q} placeholder={learning ? "Search screens, roles, technologies, topics…" : "Search screens…"} aria-label="Search"
                 className="h-12 flex-1 bg-transparent text-sm outline-none placeholder:text-slate-500"
                 onChange={(e) => { setQ(e.target.value); setActive(0); }}
                 onKeyDown={(e) => {
                   if (e.key === "Escape") onClose();
                   else if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, results.length - 1)); }
                   else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
                   else if (e.key === "Enter" && results[active]) go(results[active]);
                 }} />
          <kbd className="rounded border border-slate-200 px-1.5 text-[10px] text-slate-500">Esc</kbd>
        </div>
        <ul className="max-h-80 overflow-y-auto py-1" role="listbox">
          {results.length === 0 && <li className="px-4 py-6 text-center text-sm text-slate-500">Nothing matches “{q}”.</li>}
          {results.map((t, i) => {
            const Icon = KIND_ICON[t.kind];
            return (
              <li key={`${t.kind}:${t.to}`} role="option" aria-selected={i === active}>
                <button onClick={() => go(t)} onMouseEnter={() => setActive(i)}
                        className={cn("flex w-full items-center gap-3 px-4 py-2 text-left text-sm", i === active && "bg-brand-50")}>
                  <Icon size={15} className="shrink-0 text-slate-500" aria-hidden />
                  <span className="flex-1 truncate">{t.label}</span>
                  <span className="shrink-0 text-xs text-slate-500">{t.hint}</span>
                </button>
              </li>
            );
          })}
        </ul>
      </div>
    </div>
  );
}
