import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import Editor from "@monaco-editor/react";
import {
  ArrowLeft, Bot, ChevronLeft, Download, ChevronRight, CircleCheck, CircleX, Code2, FlaskConical, Lightbulb, Lock, Maximize2, Mic, MicOff,
  Minimize2, PanelLeftClose, PanelLeftOpen, Play, RotateCcw, Send, Sparkles, SquareTerminal,
} from "lucide-react";
import { useToast } from "@/components/toast";
import { QuestionText } from "@/components/QuestionText";
import { Button } from "@/components/ui/button";
import { Badge, ErrorNote, Progress, Skeleton, Tabs, Textarea } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { useTheme } from "@/lib/theme";
import { cn, pct } from "@/lib/utils";
import { Markdown } from "./Markdown";
import { languageName, phoneEditorOptions } from "@/lib/languages";

/**
 * Interactive AI Learning Studio: three sections sharing one context.
 * Every request carries the current concept + problem, so the Tutor sees the same
 * topic, exercise, latest code, errors and failed tests as the editor.
 */

type PanelId = "tutor" | "learn" | "code";
const PANELS: { id: PanelId; label: string; icon: typeof Bot }[] = [
  { id: "tutor", label: "AI Tutor", icon: Bot },
  { id: "code", label: "Code", icon: Code2 },
  { id: "learn", label: "Learn & practise", icon: FlaskConical },
];
// Editor in the centre, tasks on the right.
const DEFAULT_WIDTHS: Record<PanelId, number> = { tutor: 0.28, code: 0.42, learn: 0.3 };
const MIN_WIDTH = 0.18;
const LAYOUT_KEY = "talentpath.studio.layout";

const STARTERS: Record<string, (topic: string) => string> = {
  python: (t) => `# Scratchpad for: ${t}\n# Run it with the Run button; type program input in the terminal below.\n\nname = input()\nprint("Hello,", name)\n`,
  javascript: (t) => `// Scratchpad for: ${t}\n// Run it with the Run button; type program input in the terminal below.\n\nconst lines = require("fs").readFileSync(0, "utf8").trim().split("\\n");\nconsole.log("Hello,", lines[0]);\n`,
  java: (t) => `// Scratchpad for: ${t}\n// Run it with the Run button; type program input in the terminal below.\n// Keep the class named Main.\nimport java.util.Scanner;\n\npublic class Main {\n    public static void main(String[] args) {\n        Scanner in = new Scanner(System.in);\n        String name = in.hasNextLine() ? in.nextLine() : "";\n        System.out.println("Hello, " + name);\n    }\n}\n`,
};

function loadLayout(): { widths: Record<PanelId, number>; collapsed: PanelId[] } {
  try {
    const v = JSON.parse(localStorage.getItem(LAYOUT_KEY) ?? "");
    if (v?.widths && Array.isArray(v.collapsed)) return v;
  } catch { /* first visit */ }
  return { widths: DEFAULT_WIDTHS, collapsed: [] };
}

/** Wide screens: three panels with drag handles and collapse. Narrow screens: one panel at a time behind tabs. */
function useWide() {
  const q = "(min-width: 1280px)";
  const [wide, setWide] = useState(() => window.matchMedia(q).matches);
  useEffect(() => {
    const m = window.matchMedia(q);
    const on = () => setWide(m.matches);
    m.addEventListener("change", on);
    return () => m.removeEventListener("change", on);
  }, []);
  return wide;
}

export default function StudioPage() {
  const { conceptId = "" } = useParams();
  const navigate = useNavigate();
  const wide = useWide();
  const { dark } = useTheme();
  const [problemId, setProblemId] = useState<string | null>(null);
  const [ctx, setCtx] = useState<any>(null);
  const [code, setCode] = useState("");
  const [run, setRun] = useState<any>(null);
  const [scratch, setScratch] = useState<any>(null);
  const [stdin, setStdin] = useState("");
  const [outputTab, setOutputTab] = useState<"tests" | "terminal">("terminal");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState<"tests" | "run" | null>(null);
  const [tab, setTab] = useState<PanelId>("tutor");
  const [layout, setLayout] = useState(loadLayout);
  const [fullscreen, setFullscreen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const grid = useRef<HTMLDivElement>(null);

  const draftKey = (pid: string | null) => `talentpath.draft.${pid ?? `scratch.${conceptId}`}`;

  // The topic on screen now: a response for a topic the learner has already left is dropped (null),
  // so it cannot replace the new topic's lesson, tutor chat or code.
  const currentTopic = useRef(conceptId);
  currentTopic.current = conceptId;
  const chosen = useRef(0);

  const loadContext = useCallback(async (pid: string | null) => {
    const q = new URLSearchParams({ concept_id: conceptId, ...(pid ? { problem_id: pid } : {}) });
    const data = await api<any>(`/api/studio/context?${q}`);
    if (currentTopic.current !== conceptId) return null;
    setCtx(data);
    return data;
  }, [conceptId]);

  const choose = useCallback((p: any | null, d?: any) => {
    const pid = p?.id ?? null;
    const mine = ++chosen.current;
    setProblemId(pid);
    setRun(null);
    setOutputTab(pid ? "tests" : "terminal");
    void loadContext(pid).then((data) => {
      // another exercise was picked meanwhile: its code must not be overwritten (or saved as its draft)
      if (!data || mine !== chosen.current) return;
      const draft = localStorage.getItem(`talentpath.draft.${pid ?? `scratch.${conceptId}`}`);
      const lang = (d ?? data).concept.language;
      // The terminal starts with the exercise's first example input, so Run works straight away.
      setStdin(p?.tests?.[0]?.input ?? "");
      setCode(draft ?? data.last_submission?.code ?? p?.starter ?? (d ?? data).concept.starter ?? STARTERS[lang]?.((d ?? data).concept.name) ?? "");
    });
  }, [conceptId, loadContext]);

  useEffect(() => {
    setCtx(null);
    setError(null);
    setScratch(null);
    void loadContext(null).then((d) => { if (d) choose(d.practice[0] ?? null, d); }).catch(setError);
  }, [conceptId, loadContext, choose]);

  useEffect(() => { if (ctx) document.title = `${ctx.concept.name} · Learning Studio · TalentPath`; }, [ctx?.concept.name]);
  useEffect(() => { localStorage.setItem(LAYOUT_KEY, JSON.stringify(layout)); }, [layout]);
  useEffect(() => {
    const on = () => setFullscreen(document.fullscreenElement === root.current);
    document.addEventListener("fullscreenchange", on);
    return () => document.removeEventListener("fullscreenchange", on);
  }, []);
  // Drafts are kept per exercise in this browser, so switching topics never loses code.
  const [savedAt, setSavedAt] = useState<number | null>(null);
  useEffect(() => {
    if (!ctx) return;
    const t = setTimeout(() => { localStorage.setItem(draftKey(problemId), code); setSavedAt(Date.now()); }, 600);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [code]);

  const locked = ctx?.mode === "assessment";
  const language: string | null = ctx?.concept.language ?? null;
  const problem = ctx?.practice.find((p: any) => p.id === problemId) ?? ctx?.problem ?? null;

  const runTests = async () => {
    if (!problemId) return;
    setBusy("tests");
    setError(null);
    setOutputTab("tests");
    try {
      const out = await api<any>("/api/studio/run", { method: "POST", json: { problem_id: problemId, code } });
      if (currentTopic.current !== conceptId) return; // the learner moved to another topic meanwhile
      setRun(out.run);
      await loadContext(problemId); // the Coach may have triggered an intervention
    } catch (e) {
      setError(e);
    } finally {
      setBusy(null);
    }
  };
  const runScratch = async () => {
    setBusy("run");
    setError(null);
    setOutputTab("terminal");
    try {
      const out = await api<any>("/api/studio/scratch", { method: "POST", json: { concept_id: conceptId, code, stdin } });
      if (currentTopic.current === conceptId) setScratch(out);
    } catch (e) {
      setError(e);
    } finally {
      setBusy(null);
    }
  };
  const resetCode = () => {
    localStorage.removeItem(draftKey(problemId));
    setCode(problem?.starter ?? ctx.concept.starter ?? (language ? STARTERS[language]?.(ctx.concept.name) ?? "" : ""));
    setRun(null);
    setScratch(null);
  };
  const toggleFullscreen = () => {
    if (document.fullscreenElement) void document.exitFullscreen();
    else void root.current?.requestFullscreen?.();
  };

  // Drag a handle to resize the two panels beside it.
  const startResize = (left: PanelId, right: PanelId) => (e: React.PointerEvent) => {
    e.preventDefault();
    const box = grid.current?.getBoundingClientRect();
    if (!box) return;
    const startX = e.clientX;
    const start = { ...layout.widths };
    const total = start[left] + start[right];
    const move = (ev: PointerEvent) => {
      const delta = (ev.clientX - startX) / box.width;
      const l = Math.min(total - MIN_WIDTH, Math.max(MIN_WIDTH, start[left] + delta));
      setLayout((s) => ({ ...s, widths: { ...s.widths, [left]: l, [right]: total - l } }));
    };
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };
  const nudge = (left: PanelId, right: PanelId) => (e: React.KeyboardEvent) => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    const d = e.key === "ArrowLeft" ? -0.02 : 0.02;
    setLayout((s) => {
      const total = s.widths[left] + s.widths[right];
      const l = Math.min(total - MIN_WIDTH, Math.max(MIN_WIDTH, s.widths[left] + d));
      return { ...s, widths: { ...s.widths, [left]: l, [right]: total - l } };
    });
  };
  const toggleCollapse = (id: PanelId) =>
    setLayout((s) => {
      const isC = s.collapsed.includes(id);
      if (!isC && s.collapsed.length === PANELS.length - 1) return s; // keep one panel open
      return { ...s, collapsed: isC ? s.collapsed.filter((x) => x !== id) : [...s.collapsed, id] };
    });

  if (!ctx) {
    return (
      <div className="p-4 sm:p-8">
        {error ? <ErrorNote error={error} onRetry={() => { setError(null); void loadContext(null).then((d) => { if (d) choose(d.practice[0] ?? null, d); }).catch(setError); }} />
          : <div className="grid gap-3 xl:grid-cols-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-[70vh] rounded-xl" />)}</div>}
      </div>
    );
  }

  const seq = ctx.sequence;
  const openIntervention = ctx.interventions.find((i: any) => i.status === "open");
  const failing = run ? run.passed < run.total : scratch ? scratch.exit_code !== 0 : false;

  const panels: Record<PanelId, ReactNode> = {
    tutor: <TutorPanel ctx={ctx} problemId={problemId} locked={locked} failing={failing} onChange={() => loadContext(problemId)} />,
    learn: <LearningPanel ctx={ctx} problem={problem} intervention={openIntervention} locked={locked} onChoose={(p) => choose(p)} onQuiz={() => loadContext(problemId)}
      onNextTopic={seq.next ? () => navigate(`/studio/${seq.next.id}`) : null} />,
    code: (
      <CodePanel
        ctx={ctx} problem={problem} language={language} locked={locked} dark={dark} code={code} setCode={setCode}
        busy={busy} run={run} scratch={scratch} stdin={stdin} setStdin={setStdin} outputTab={outputTab} setOutputTab={setOutputTab}
        error={error} savedAt={savedAt} onRunTests={runTests} onRun={runScratch} onReset={resetCode}
        onPractiseFree={() => choose(null)}
      />
    ),
  };

  return (
    <div ref={root} className="flex h-full flex-col bg-slate-50">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-slate-200 bg-surface px-4 py-2.5 sm:px-5">
        <div className="flex min-w-0 items-center gap-2">
          <Link to="/studio" title="Back to Learning Studio: choose another goal, stack or topic" data-testid="studio-back">
            <Button variant="outline" size="sm"><ArrowLeft size={15} /> <span className="hidden sm:inline">All progress</span><span className="sr-only sm:hidden">Back to Learning Studio</span></Button>
          </Link>
          <span className="mx-1 h-6 w-px bg-slate-200" aria-hidden />
          <Button variant="ghost" size="icon" disabled={!seq.previous} onClick={() => seq.previous && navigate(`/studio/${seq.previous.id}`)}
                  aria-label={seq.previous ? `Previous topic: ${seq.previous.name}` : "No previous topic"} title={seq.previous?.name}>
            <ChevronLeft size={18} />
          </Button>
          <div className="min-w-0">
            <div className="truncate text-xs uppercase tracking-wide text-slate-500">
              Learning Studio · {ctx.concept.technology_name} · topic {seq.position} of {seq.total}{seq.source === "roadmap" ? " on your roadmap" : ""}
            </div>
            <h1 className="truncate font-heading font-bold">{ctx.concept.name}</h1>
          </div>
          <Button variant="ghost" size="icon" disabled={!seq.next} onClick={() => seq.next && navigate(`/studio/${seq.next.id}`)}
                  aria-label={seq.next ? `Next topic: ${seq.next.name}` : "No next topic"} title={seq.next?.name}>
            <ChevronRight size={18} />
          </Button>
        </div>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
          <Badge tone={locked ? "red" : "green"}>{locked ? <><Lock size={11} /> Assessment Mode · AI off</> : "Learning Mode · AI tutor on"}</Badge>
          <div className="flex items-center gap-2" title="Concept mastery from your evidence">
            <span>Mastery</span>
            <div className="w-24"><Progress value={ctx.mastery.score} label="Concept mastery" /></div>
            <span className="font-medium text-slate-700">{pct(ctx.mastery.score)}</span>
            <span className="hidden sm:inline">· {ctx.mastery.state.replace("_", " ")} · {ctx.mastery.evidence_count} evidence</span>
          </div>
          {seq.roadmap_progress != null && <Link to="/roadmap" className="hover:underline">Roadmap {pct(seq.roadmap_progress)}</Link>}
          <Button variant="ghost" size="icon" onClick={toggleFullscreen} aria-label={fullscreen ? "Exit full screen" : "Full screen"} title={fullscreen ? "Exit full screen" : "Full screen"}>
            {fullscreen ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
          </Button>
        </div>
      </div>

      {locked && (
        <div role="alert" className="flex flex-wrap items-center justify-between gap-2 border-b border-red-200 bg-red-50 px-5 py-2 text-sm text-red-800">
          <span className="flex items-center gap-2"><Lock size={14} /> You have an independent assessment in progress. The tutor, hints, quizzes and code runs here are off until you finish it.</span>
          <Link to="/assessment"><Button size="sm" variant="outline">Go to assessment</Button></Link>
        </div>
      )}

      {wide ? (
        <div ref={grid} className="flex min-h-0 flex-1 gap-0 p-3">
          {PANELS.map((p, i) => {
            const collapsed = layout.collapsed.includes(p.id);
            const next = PANELS[i + 1];
            const canResize = next && !collapsed && !layout.collapsed.includes(next.id);
            return (
              <div key={p.id} className="contents">
                {collapsed ? (
                  <button onClick={() => toggleCollapse(p.id)} aria-label={`Show ${p.label}`} title={`Show ${p.label}`}
                          className="flex w-10 shrink-0 flex-col items-center gap-2 rounded-xl border border-slate-200 bg-surface py-3 text-slate-500 hover:text-slate-900">
                    <PanelLeftOpen size={16} />
                    <span className="text-xs [writing-mode:vertical-rl]">{p.label}</span>
                  </button>
                ) : (
                  <section aria-label={p.label} className="relative flex min-w-0 flex-col" style={{ flex: `${layout.widths[p.id]} 1 0%` }}>
                    <button onClick={() => toggleCollapse(p.id)} aria-label={`Hide ${p.label}`} title={`Hide ${p.label}`}
                            className="absolute right-2 top-2 z-10 rounded-md p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-700">
                      <PanelLeftClose size={14} />
                    </button>
                    {panels[p.id]}
                  </section>
                )}
                {next && (
                  canResize ? (
                    <div role="separator" aria-orientation="vertical" aria-label={`Resize ${p.label} and ${next.label}`} tabIndex={0}
                         aria-valuemin={0} aria-valuemax={100}
                         aria-valuenow={Math.round(100 * layout.widths[p.id] / ((layout.widths[p.id] + layout.widths[next.id]) || 1))}
                         onPointerDown={startResize(p.id, next.id)} onKeyDown={nudge(p.id, next.id)}
                         className="group flex w-3 shrink-0 cursor-col-resize items-center justify-center focus-visible:outline-none">
                      <div className="h-10 w-1 rounded-full bg-slate-200 transition-colors group-hover:bg-brand-400 group-focus-visible:bg-brand-500" />
                    </div>
                  ) : <div className="w-3 shrink-0" />
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <div className="flex min-h-0 flex-1 flex-col gap-3 p-3">
          <Tabs<PanelId> value={tab} onChange={setTab}
            tabs={PANELS.map((p) => ({ id: p.id, label: <span className="flex items-center gap-1.5"><p.icon size={14} /> {p.label}</span> }))} />
          <div className="flex min-h-[32rem] flex-1 flex-col">{panels[tab]}</div>
        </div>
      )}
    </div>
  );
}

function PanelCard({ title, subtitle, action, children }: { title: ReactNode; subtitle?: ReactNode; action?: ReactNode; children: ReactNode }) {
  return (
    <div className="flex min-h-0 flex-1 flex-col overflow-hidden rounded-xl border border-slate-200 bg-surface shadow-sm">
      <div className="flex items-start justify-between gap-3 border-b border-slate-100 py-3 pl-4 pr-9">
        <div className="min-w-0">
          <h2 className="font-semibold">{title}</h2>
          {subtitle && <p className="mt-0.5 truncate text-xs text-slate-500">{subtitle}</p>}
        </div>
        {action}
      </div>
      {children}
    </div>
  );
}

/* ---------------------------------------------------------------- Tutor */

/** Download the topics discussed with the tutor (this topic, or all of them) as a printable HTML file. */
function NotesDownload({ conceptId, topicName, hasHistory }: { conceptId: string; topicName: string; hasHistory: boolean }) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);
  const download = async (all: boolean) => {
    setOpen(false);
    setBusy(true);
    const out = await toast.run(() => api<{ filename: string; html: string }>(`/api/studio/tutor/notes${all ? "" : `?concept_id=${encodeURIComponent(conceptId)}`}`));
    setBusy(false);
    if (!out) return;
    const url = URL.createObjectURL(new Blob([out.html], { type: "text/html" }));
    const a = Object.assign(document.createElement("a"), { href: url, download: out.filename });
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };
  return (
    <div ref={box} className="relative shrink-0">
      <Button size="sm" variant="outline" onClick={() => setOpen((o) => !o)} loading={busy} data-testid="notes-download"
              title="Download the topics you discussed with the tutor" aria-haspopup="menu" aria-expanded={open}>
        {!busy && <Download size={14} />} Notes
      </Button>
      {open && (
        <div role="menu" className="absolute right-0 z-20 mt-1 w-60 rounded-lg border border-slate-200 bg-surface p-1 text-sm shadow-lg">
          <button role="menuitem" disabled={!hasHistory} onClick={() => void download(false)} data-testid="notes-topic"
                  className="block w-full rounded-md px-3 py-2 text-left hover:bg-slate-100 disabled:opacity-50">
            This topic<span className="block truncate text-xs text-slate-500">{topicName}</span>
          </button>
          <button role="menuitem" onClick={() => void download(true)} data-testid="notes-all"
                  className="block w-full rounded-md px-3 py-2 text-left hover:bg-slate-100">
            All discussed topics<span className="block text-xs text-slate-500">Every topic you asked the tutor about</span>
          </button>
          <p className="px-3 pb-1 pt-1 text-[11px] text-slate-500">Opens in your browser; use Print to save as PDF.</p>
        </div>
      )}
    </div>
  );
}

function useSpeechInput(onText: (t: string) => void) {
  const rec = useRef<any>(null);
  const [listening, setListening] = useState(false);
  const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
  useEffect(() => () => rec.current?.stop(), []);
  return {
    supported: !!SR,
    listening,
    toggle: () => {
      if (listening) { rec.current?.stop(); return; }
      const r = new SR();
      r.lang = "en-IN";
      r.interimResults = false;
      r.onresult = (e: any) => onText(Array.from(e.results).map((x: any) => x[0].transcript).join(" "));
      r.onend = () => setListening(false);
      r.onerror = () => setListening(false);
      r.start();
      rec.current = r;
      setListening(true);
    },
  };
}

function TutorPanel({ ctx, problemId, locked, failing, onChange }: { ctx: any; problemId: string | null; locked: boolean; failing: boolean; onChange: () => void }) {
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const [hinting, setHinting] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const end = useRef<HTMLDivElement>(null);
  const speech = useSpeechInput((t) => setMsg(t));
  // Braces matter: newer browsers return a Promise from scrollIntoView, and React treats a returned value as cleanup.
  const top = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // the lesson greeting alone is read from its first line; later messages keep the newest in view
    if (ctx.history.length === 1 && ctx.history[0].author === "tutor") top.current?.scrollTo({ top: 0 });
    else end.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [ctx.history.length, busy]); // eslint-disable-line react-hooks/exhaustive-deps
  // A new topic: the tutor opens the lesson itself (greeting, the idea, the first task). Once per topic.
  const started = useRef(new Set<string>());
  useEffect(() => {
    const id = ctx.concept.id;
    if (locked || ctx.history.length > 0 || started.current.has(id)) return;
    started.current.add(id);
    setBusy(true);
    api<{ started: boolean }>("/api/studio/tutor/start", { method: "POST", json: { concept_id: id } })
      .then((out) => { if (out.started) onChange(); })
      .catch(() => { /* the panel still works; the learner can ask */ })
      .finally(() => setBusy(false));
  }, [ctx.concept.id, ctx.history.length, locked]); // eslint-disable-line react-hooks/exhaustive-deps

  const send = async (text = msg) => {
    if (!text.trim() || locked) return;
    setBusy(true);
    setError(null);
    try {
      await api("/api/studio/tutor", { method: "POST", json: { concept_id: ctx.concept.id, problem_id: problemId, message: text } });
      setMsg("");
      onChange();
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };
  const hint = async () => {
    if (!problemId) return;
    setHinting(true);
    setError(null);
    try {
      await api("/api/studio/hint", { method: "POST", json: { concept_id: ctx.concept.id, problem_id: problemId } });
      onChange();
    } catch (e) {
      setError(e);
    } finally {
      setHinting(false);
    }
  };

  const suggestions = [
    failing ? "Why does my code fail?" : null,
    `Explain ${ctx.concept.name} with a short example`,
    problemId ? "How should I approach this exercise?" : "What should I practise next?",
    "What is a common mistake here?",
  ].filter(Boolean) as string[];

  return (
    <PanelCard title={<span className="flex items-center gap-2"><Bot size={16} /> AI Tutor</span>} subtitle={ctx.section ? `Teaching section ${ctx.section.number} of ${ctx.section.of}: ${ctx.section.topics.map((t: any) => t.name).join(", ")}`
                 : "Teaches this topic step by step: why, how, an example and practice."}
               action={<NotesDownload conceptId={ctx.concept.id} topicName={ctx.concept.name} hasHistory={ctx.history.length > 0} />}>
      <div ref={top} className="min-h-0 flex-1 space-y-3 overflow-auto px-4 py-3 text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-500" aria-live="polite" role="log" aria-label="Tutor conversation" tabIndex={0}>
        {locked && <div className="rounded-lg bg-red-50 p-3 text-red-800">The tutor is off during your independent assessment.</div>}
        {!locked && ctx.history.length === 0 && !busy && (
          <div className="rounded-lg bg-slate-50 p-3 text-slate-600">
            Ask anything about <b>{ctx.concept.name}</b>. The tutor sees the exercise you picked, your latest code and any failing tests.
          </div>
        )}
        {ctx.history.map((h: any, i: number) => (
          <div key={i} className={cn("rounded-lg px-3 py-2", h.author === "user" ? "ml-8 bg-brand-600 text-white" : "mr-4 bg-slate-100")}>
            {h.author === "user" ? <div className="whitespace-pre-wrap">{h.content}</div> : <Markdown text={h.content} />}
          </div>
        ))}
        {busy && (
          <div className="mr-6 flex w-fit items-center gap-1 rounded-lg bg-slate-100 px-3 py-2.5" aria-label="Tutor is thinking">
            {[0, 1, 2].map((i) => <span key={i} className="h-1.5 w-1.5 animate-bounce rounded-full bg-slate-400" style={{ animationDelay: `${i * 120}ms` }} />)}
          </div>
        )}
        <div ref={end} />
      </div>
      <div className="space-y-2 border-t border-slate-100 p-3">
        <ErrorNote error={error} />
        {!locked && (
          <div className="flex flex-wrap gap-1.5" aria-label="Suggested questions">
            {suggestions.map((s) => (
              <button key={s} disabled={busy} onClick={() => void send(s)}
                      className="rounded-full border border-slate-200 px-2.5 py-1 text-xs text-slate-600 hover:border-brand-400 hover:text-brand-700 disabled:opacity-50">
                {s}
              </button>
            ))}
          </div>
        )}
        <Textarea rows={2} aria-label="Message to the AI tutor" disabled={locked} placeholder="Ask the tutor… e.g. why does my code fail?" value={msg}
                  onChange={(e) => setMsg(e.target.value)}
                  onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void send(); } }} />
        <div className="flex gap-2">
          <Button className="flex-1" onClick={() => void send()} disabled={busy || locked || !msg.trim()}><Send size={14} /> Ask</Button>
          {speech.supported && (
            <Button variant="outline" size="icon" onClick={speech.toggle} disabled={locked} aria-label={speech.listening ? "Stop voice input" : "Voice input"} title="Voice input">
              {speech.listening ? <MicOff size={15} className="text-red-600" /> : <Mic size={15} />}
            </Button>
          )}
          <Button variant="outline" onClick={hint} loading={hinting} disabled={!problemId || locked}
                  title={problemId ? "Progressive hints: concept, then your failing test, then structure" : "Pick a practice exercise to get hints"}>
            {!hinting && <Lightbulb size={14} />} Hint ({ctx.hints_used})
          </Button>
        </div>
      </div>
    </PanelCard>
  );
}

/* ------------------------------------------------------ Learn & practise */

type LearnTab = "learn" | "practice" | "quiz" | "resources";

/** The Learn tab: theory first (objective, explanation, key points, worked example, watch-outs), then the task in the editor. */
function Lesson({ ctx, problem, onOpen, onQuiz }: { ctx: any; problem: any; onOpen: (p: any) => void; onQuiz: () => void }) {
  const l = ctx.lesson;
  if (!l) return null;
  const task = l.task;
  const exercise = task.kind === "exercise" ? ctx.practice.find((p: any) => p.id === task.problem_id) : null;
  const fence = ["javascript", "java"].includes(l.example?.language) ? l.example.language : "python";
  return (
    <>
      {l.why && (
        <section className="rounded-lg border border-violet-200 bg-violet-50 px-3 py-2" data-testid="lesson-why">
          <h3 className="mb-1 font-semibold text-violet-900">Why we use it</h3>
          <p className="text-violet-900">{l.why}</p>
        </section>
      )}
      <section>
        <h3 className="mb-1 font-semibold">What you will learn</h3>
        <p>{l.objective}</p>
      </section>
      <section className="space-y-2">
        <h3 className="font-semibold">Theory</h3>
        {l.intro && <p className="leading-relaxed text-slate-700">{l.intro}</p>}
        {l.analogy && <Markdown text={l.analogy} />}
        <p className="leading-relaxed text-slate-700">{l.theory}</p>
      </section>
      {l.sections?.length > 0 && (
        <section className="space-y-3" data-testid="lesson-steps">
          <h3 className="font-semibold">Step by step ({l.sections.length} steps)</h3>
          {l.sections.map((s: any, i: number) => (
            <details key={s.heading} open={i === 0} className="rounded-lg border border-slate-200 px-3 py-2">
              <summary className="cursor-pointer font-medium">{s.heading}</summary>
              <div className="mt-2 space-y-2">
                <Markdown text={s.body} />
                {s.code && <Markdown text={"```" + (l.code_language ?? "") + "\n" + s.code + "\n```"} />}
                {s.output && (
                  <div>
                    <div className="text-xs font-medium text-slate-500">Output</div>
                    <pre className="whitespace-pre-wrap rounded-md bg-slate-100 px-3 py-2 font-mono text-xs text-slate-800">{s.output}</pre>
                  </div>
                )}
                {s.notes?.length > 0 && <Markdown text={s.notes.map((n: string) => "- " + n).join("\n")} />}
              </div>
            </details>
          ))}
        </section>
      )}
      {l.key_points.length > 0 && (
        <section>
          <h3 className="mb-1 font-semibold">Key points</h3>
          <ul className="list-disc space-y-1 pl-5 text-slate-700">{l.key_points.map((k: string) => <li key={k}>{k}</li>)}</ul>
        </section>
      )}
      {l.example && (
        <section>
          <h3 className="mb-1 font-semibold">Worked example</h3>
          <Markdown text={"```" + fence + "\n" + l.example.code.trim() + "\n```"} />
          {l.trace && (
            <details className="mt-2 rounded-md border border-slate-200 px-3 py-2">
              <summary className="cursor-pointer text-xs font-medium text-slate-600">Step by step</summary>
              <pre className="mt-2 whitespace-pre-wrap font-mono text-xs text-slate-700">{l.trace}</pre>
            </details>
          )}
        </section>
      )}
      {l.watch_out.length > 0 && (
        <section className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2">
          <h3 className="mb-1 font-semibold text-amber-900">Watch out</h3>
          <ul className="list-disc space-y-1 pl-5 text-amber-900">{l.watch_out.map((w: string) => <li key={w}>{w}</li>)}</ul>
        </section>
      )}
      <section className="rounded-lg border border-brand-200 bg-brand-50/60 p-3" data-testid="lesson-task">
        <h3 className="mb-1 flex items-center gap-2 font-semibold text-brand-800"><Code2 size={15} /> {task.kind === "write" ? "Your task: write it yourself" : "Your task in the editor"}</h3>
        <div className="font-medium">{task.title}{task.solved && <Badge tone="green" className="ml-2">solved</Badge>}</div>
        <QuestionText text={task.statement} />
        {task.expected && (
          <div className="mt-2">
            <div className="text-xs font-medium text-slate-500">Expected output</div>
            <pre className="whitespace-pre-wrap rounded-md border border-slate-200 bg-surface px-3 py-2 font-mono text-xs text-slate-800">{task.expected}</pre>
          </div>
        )}
        <ol className="mt-2 list-decimal space-y-1 pl-5 text-slate-700">{task.steps.map((s: string) => <li key={s}>{s}</li>)}</ol>
        <div className="mt-3 flex flex-wrap gap-2">
          {exercise && problem?.id !== exercise.id && <Button size="sm" onClick={() => onOpen(exercise)} data-testid="open-task">Open this exercise in the editor</Button>}
          {exercise && problem?.id === exercise.id && <Badge tone="blue">Open in the editor</Badge>}
          <Button size="sm" variant="outline" onClick={onQuiz}>Quick check</Button>
        </div>
      </section>
    </>
  );
}

const QUIZ_ROUND = 5;
const shuffled = <T,>(xs: T[]) => { const a = [...xs]; for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
type QuizQ = { item: any; order: number[] };  // order[k] = original index of the option shown in place k

/** A quiz round: up to 5 questions from the topic's pool, preferring ones not asked last round; options shuffled. */
function makeRound(pool: any[], lastAsked: Set<string>): QuizQ[] {
  const fresh = shuffled(pool.filter((q) => !lastAsked.has(q.id)));
  const seen = shuffled(pool.filter((q) => lastAsked.has(q.id)));
  return [...fresh, ...seen].slice(0, QUIZ_ROUND).map((item) => ({ item, order: shuffled(item.options.map((_: string, i: number) => i)) }));
}

function LearningPanel({ ctx, problem, intervention, locked, onChoose, onQuiz, onNextTopic }: { ctx: any; problem: any; intervention: any; locked: boolean; onChoose: (p: any) => void; onQuiz: () => void; onNextTopic: (() => void) | null }) {
  const [tab, setTab] = useState<LearnTab>("learn");
  const toast = useToast();
  const [quizChoice, setQuizChoice] = useState<number | null>(null);
  const [quizResult, setQuizResult] = useState<any>(null);
  const [checking, setChecking] = useState(false);
  const [quizIndex, setQuizIndex] = useState(0);
  const [quizScore, setQuizScore] = useState(0);
  const [round, setRound] = useState<QuizQ[]>(() => makeRound(ctx.quiz, new Set()));
  const quizTotal = round.length;
  const quizDone = quizIndex >= quizTotal;
  const current = quizDone ? null : round[quizIndex];
  const quiz = current?.item ?? null;
  useEffect(() => { setRound(makeRound(ctx.quiz, new Set())); setQuizIndex(0); setQuizScore(0); setQuizChoice(null); setQuizResult(null); }, [ctx.concept.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const nextQuestion = () => { setQuizIndex((i) => i + 1); setQuizChoice(null); setQuizResult(null); };
  const restartQuiz = () => {
    setRound(makeRound(ctx.quiz, new Set(round.map((q) => q.item.id))));
    setQuizIndex(0); setQuizScore(0); setQuizChoice(null); setQuizResult(null);
  };
  // a new coach suggestion opens the Learn tab, but never while the learner is on the Quiz tab: during a quiz it
  // would interrupt, and on the results it would hide them; the results show an "Open it in Learn" link instead
  useEffect(() => { if (intervention && tab !== "quiz") setTab("learn"); }, [intervention?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const answer = async () => {
    if (quizChoice == null) return;
    setChecking(true);
    const out = await toast.run(() => api("/api/studio/quiz", { method: "POST", json: { item_id: quiz.id, choice: current!.order[quizChoice] } }));
    setChecking(false);
    if (out) { setQuizResult(out); if (out.correct) setQuizScore((n) => n + 1); onQuiz(); }
  };
  const state = ctx.mastery.state as string;
  const stateTone = state === "mastered" ? "green" : state === "partial" ? "amber" : state === "not_understood" ? "red" : "slate";

  return (
    <PanelCard title="Learn & practise" subtitle={`Difficulty ${ctx.concept.difficulty} · ${ctx.practice.length} exercise${ctx.practice.length === 1 ? "" : "s"}`}>
      <div className="border-b border-slate-100 px-3 py-2">
        <Tabs<LearnTab> value={tab} onChange={setTab}
          tabs={[{ id: "learn", label: "Learn" }, { id: "practice", label: `Practice (${ctx.practice.length})` }, { id: "quiz", label: "Quiz" }, { id: "resources", label: "Resources" }]} />
      </div>
      <div className="min-h-0 flex-1 space-y-4 overflow-auto px-4 py-3 text-sm">
        {tab === "learn" && (
          <>
            {intervention && (
              <div className="rounded-lg border border-amber-300 bg-amber-50 p-3" data-testid="intervention">
                <div className="mb-1 flex items-center gap-2 font-medium text-amber-900"><Sparkles size={14} /> A different way to learn this</div>
                <div className="mb-2 text-xs text-amber-800">
                  Why you are seeing this: {intervention.reasons.join("; ")}. Strategy chosen by the Coach and Tutor agents: {intervention.strategy.replaceAll("_", " ")}.
                </div>
                <Markdown text={intervention.explanation} />
                {intervention.exercise_id && (
                  <Button size="sm" variant="outline" className="mt-2" onClick={() => { const p = ctx.practice.find((x: any) => x.id === intervention.exercise_id); if (p) { onChoose(p); setTab("practice"); } }}>
                    Open the targeted exercise
                  </Button>
                )}
              </div>
            )}
            <section>
              <h3 className="mb-1 font-semibold">Your mastery</h3>
              <div className="flex items-center gap-2">
                <Badge tone={stateTone as any}>{state.replace("_", " ")}</Badge>
                <span className="text-xs text-slate-500">{pct(ctx.mastery.score)} from {ctx.mastery.evidence_count} pieces of evidence (exercises, quizzes, diagnostic)</span>
              </div>
            </section>
            <Lesson ctx={ctx} problem={problem} onOpen={(p) => onChoose(p)} onQuiz={() => setTab("quiz")} />
          </>
        )}

        {tab === "practice" && (
          <>
            <div className="space-y-1.5">
              {ctx.practice.map((p: any) => (
                <button key={p.id} onClick={() => onChoose(p)}
                        className={cn("block w-full rounded-md border px-3 py-2 text-left transition-colors", problem?.id === p.id ? "border-brand-500 bg-brand-50" : "border-slate-200 hover:bg-slate-50")}>
                  <div className="flex items-center gap-2 font-medium">{p.title} {intervention?.exercise_id === p.id && <Badge tone="amber">targeted</Badge>}</div>
                  <div className="text-xs text-slate-500">difficulty {p.difficulty} · {p.tests.length} visible + {p.hidden_test_count} hidden tests</div>
                </button>
              ))}
              {ctx.practice.length === 0 && (
                <div className="rounded-lg bg-slate-50 p-3 text-slate-600">
                  No graded exercise for this topic yet. {ctx.concept.language ? "Use the editor's scratchpad to try ideas, and the quiz to check your understanding." : "Use the quiz and the tutor."}
                </div>
              )}
            </div>
            {problem && (
              <section className="space-y-2 border-t border-slate-100 pt-3">
                <h3 className="font-semibold">{problem.title}</h3>
                <p className="leading-relaxed">{problem.statement}</p>
                <div className="text-xs text-slate-500">Read the input from standard input and print the answer. Hidden tests check edge cases.</div>
                {problem.tests.map((t: any, i: number) => (
                  <div key={i} className="grid gap-2 text-xs sm:grid-cols-2">
                    <div><div className="mb-0.5 text-slate-500">Example {i + 1} input</div><pre className="overflow-x-auto rounded bg-slate-50 p-2">{t.input}</pre></div>
                    <div><div className="mb-0.5 text-slate-500">Expected output</div><pre className="overflow-x-auto rounded bg-slate-50 p-2">{t.output}</pre></div>
                  </div>
                ))}
              </section>
            )}
          </>
        )}

        {tab === "quiz" && (
          ctx.quiz.length === 0 ? <div className="text-slate-500">No quiz for this topic yet.</div>
          : quizDone ? (
            <section className="space-y-3 rounded-lg border border-slate-200 p-4" data-testid="quiz-done">
              <h3 className="font-semibold">Quiz finished: {quizScore} of {quizTotal} correct</h3>
              <p className="text-slate-600">
                {intervention && quizScore < quizTotal && (
                  <span className="mb-2 block rounded-md bg-brand-50 px-3 py-2 text-xs text-brand-800">
                    The coach has a different explanation for you. <button className="font-medium underline" onClick={() => setTab("learn")}>Open it in Learn</button>.
                  </span>
                )}
                {quizScore === quizTotal ? "All correct. Move on to the next topic, or take the topic check from your roadmap to clear this one."
                  : "Re-read the Learn tab for the ones you missed, ask the tutor about them, then try a new set of questions."}
              </p>
              <div className="flex flex-wrap gap-2">
                {onNextTopic && <Button size="sm" onClick={onNextTopic} data-testid="quiz-next-topic">Next topic: {ctx.sequence.next.name} <ChevronRight size={14} aria-hidden /></Button>}
                <Button size="sm" variant="outline" onClick={restartQuiz} data-testid="quiz-again">
                  {ctx.quiz.length > quizTotal ? "Try a new set of questions" : "Try the quiz again (new order)"}
                </Button>
              </div>
            </section>
          ) : quiz && (
            <section>
              <div className="mb-2 text-xs font-medium text-slate-500" data-testid="quiz-progress">Question {quizIndex + 1} of {quizTotal}</div>
              <QuestionText text={quiz.prompt} />
              <div className="mt-2 space-y-1.5" role="radiogroup" aria-label="Quiz options">
                {current!.order.map((orig, i) => {
                  const o: string = quiz.options[orig];
                  return (
                    <label key={`${quiz.id}-${orig}`} className={cn("flex cursor-pointer items-start gap-2 rounded-md border px-3 py-2", quizChoice === i ? "border-brand-500 bg-brand-50" : "border-slate-200 hover:bg-slate-50")}>
                      <input type="radio" className="mt-1 accent-brand-600" name="quiz" checked={quizChoice === i} onChange={() => setQuizChoice(i)} disabled={locked || !!quizResult} />
                      {quiz.type === "output" || o.includes("\n")
                        ? <pre className="whitespace-pre-wrap font-mono text-[13px] leading-snug">{o}</pre> : <span>{o}</span>}
                    </label>
                  );
                })}
              </div>
              {quizResult
                ? <Button size="sm" className="mt-3" onClick={nextQuestion} data-testid="quiz-next">{quizIndex + 1 < quizTotal ? "Next question" : "See your result"}</Button>
                : <Button size="sm" className="mt-3" onClick={answer} loading={checking} disabled={quizChoice == null || locked}>Check</Button>}
              {quizResult && (
                <div role="status" className={cn("mt-3 flex items-start gap-2 whitespace-pre-line rounded-md px-3 py-2 text-xs", quizResult.correct ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-800")}>
                  {quizResult.correct ? <CircleCheck size={14} className="mt-0.5 shrink-0" /> : <CircleX size={14} className="mt-0.5 shrink-0" />}
                  <div><b>{quizResult.correct ? "Correct." : "Not quite."}</b> {quizResult.explanation}</div>
                </div>
              )}
            </section>
          )
        )}

        {tab === "resources" && (
          <Resources res={ctx.resources} topic={ctx.concept.name} />
        )}
      </div>
    </PanelCard>
  );
}

type TopicRef = { concept_id: string; name: string; technology: string | null; summary: string; why: string };

/** Study material in plain language: key points, what the topic builds on, what it leads to, related reading. */
function Resources({ res, topic }: { res?: { key_points: string[]; builds_on: TopicRef[]; leads_to: TopicRef[]; related: TopicRef[] }; topic: string }) {
  if (!res) return null;
  const empty = !res.key_points.length && !res.builds_on.length && !res.leads_to.length && !res.related.length;
  const list = (title: string, hint: string, refs: TopicRef[]) => refs.length > 0 && (
    <section className="space-y-2">
      <div><h3 className="font-semibold">{title}</h3><p className="text-xs text-slate-500">{hint}</p></div>
      {refs.map((r) => (
        <Link key={r.concept_id} to={`/studio/${r.concept_id}`}
              className="block rounded-md border border-slate-200 p-3 transition-colors hover:border-brand-300 hover:bg-brand-50/40">
          <div className="flex items-center justify-between gap-2">
            <span className="font-medium">{r.name}</span>
            <span className="flex shrink-0 items-center gap-1 text-xs text-brand-600">Open <ChevronRight size={13} /></span>
          </div>
          {r.summary && <p className="mt-1 text-xs leading-relaxed text-slate-600">{r.summary}</p>}
        </Link>
      ))}
    </section>
  );
  return (
    <div className="space-y-5">
      {empty && <div className="text-slate-500">No study material for this topic yet. Ask the tutor for an explanation.</div>}
      {res.key_points.length > 0 && (
        <section className="space-y-2">
          <h3 className="font-semibold">Key points</h3>
          <ul className="space-y-2">
            {res.key_points.map((k, i) => (
              <li key={i} className="flex gap-2 rounded-md bg-slate-50 p-3 text-sm leading-relaxed text-slate-700">
                <Lightbulb size={15} className="mt-0.5 shrink-0 text-amber-500" aria-hidden />{k}
              </li>
            ))}
          </ul>
        </section>
      )}
      {list("Builds on", `Topics to be comfortable with before ${topic}.`, res.builds_on)}
      {list("Leads to", `Topics that use ${topic}: good next steps.`, res.leads_to)}
      {list("Related reading", "Other topics in the same technology.", res.related)}
    </div>
  );
}

/* ------------------------------------------------------------- Code */

/** Where a stack without a Studio editor is actually practised. */
const TOOLING_HINT: Record<string, string> = {
  git: "the git command line", linux: "a terminal", docker: "the Docker CLI", cicd: "pipelines such as GitHub Actions",
  aws: "the AWS console and CLI", azure: "the Azure portal and CLI", gcp: "the Google Cloud console and CLI",
  "html-css": "a browser and its developer tools", react: "a React project with a bundler", angular: "the Angular CLI",
  vue: "a Vue project", nextjs: "a Next.js project", java: "a Java compiler and JVM", "spring-boot": "a Spring Boot project",
  pandas: "a Python notebook with pandas installed",
};

function CodePanel(props: {
  ctx: any; problem: any; language: string | null; locked: boolean; dark: boolean; code: string; setCode: (c: string) => void;
  busy: "tests" | "run" | null; run: any; scratch: any; stdin: string; setStdin: (s: string) => void;
  outputTab: "tests" | "terminal"; setOutputTab: (t: "tests" | "terminal") => void; error: unknown; savedAt: number | null;
  onRunTests: () => void; onRun: () => void; onReset: () => void; onPractiseFree: () => void;
}) {
  const { ctx, problem, language, locked, dark, code, setCode, busy, run, scratch, stdin, setStdin, outputTab, setOutputTab, error, savedAt } = props;
  if (!language) {
    return (
      <PanelCard title="Code" subtitle={ctx.concept.technology_name}>
        <div className="flex flex-1 flex-col items-center justify-center gap-2 p-8 text-center text-sm text-slate-500">
          <Code2 size={28} className="text-slate-300" />
          <div className="font-medium text-slate-600">No code editor for {ctx.concept.technology_name}</div>
          <div className="max-w-sm text-xs">
            The Studio runs Python and JavaScript, and practises many other stacks in them (REST, auth, SQL, FastAPI, Node, TypeScript and more).
            {" "}{ctx.concept.technology_name} is used through its own tools ({TOOLING_HINT[ctx.concept.technology_id] ?? "outside the browser"}), so learn it here with the Learn tab, the quiz and the tutor.
          </div>
        </div>
      </PanelCard>
    );
  }
  return (
    <PanelCard
      title={<span className="flex items-center gap-2"><Code2 size={16} /> Code</span>}
      subtitle={<>{problem ? problem.title : "Scratchpad (not graded)"} · {language}{savedAt ? " · draft saved in this browser" : ""}</>}
      action={
        <div className="flex shrink-0 flex-wrap items-center gap-1.5">
          <Button size="sm" variant="ghost" onClick={props.onReset} title="Reset to the starter code" aria-label="Reset code"><RotateCcw size={14} /></Button>
          <Button size="sm" variant="outline" onClick={props.onRun} loading={busy === "run"} disabled={!!busy || locked} title="Run with your own input (not graded)">
            {busy !== "run" && <SquareTerminal size={14} />} Run
          </Button>
          {problem && (
            <Button size="sm" onClick={props.onRunTests} loading={busy === "tests"} disabled={!!busy || locked} data-testid="run-code" title="Run against the exercise's tests (graded)">
              {busy !== "tests" && <Play size={14} />} Run tests
            </Button>
          )}
        </div>
      }
    >
      {ctx.concept.practice_language && (
        <div className="border-b border-amber-100 bg-amber-50 px-4 py-1.5 text-xs text-amber-900" data-testid="practice-language-note">
          {ctx.concept.technology_name} is practised in {languageName(language)} here: the starter shows the idea with runnable code. Press Run to see it work, then change it.
        </div>
      )}
      {!problem && props.ctx.practice.length > 0 && (
        <div className="border-b border-slate-100 bg-slate-50 px-4 py-1.5 text-xs text-slate-500">Scratchpad mode. Pick an exercise under Practice to run graded tests.</div>
      )}
      <div className="min-h-[14rem] flex-1 border-b border-slate-100">
        <Editor height="100%" language={language} value={code} onChange={(v) => setCode(v ?? "")} theme={dark ? "vs-dark" : "light"}
                loading={<Skeleton className="h-full w-full rounded-none" />}
                options={{ minimap: { enabled: false }, fontSize: 14, scrollBeyondLastLine: false, automaticLayout: true, readOnly: locked, tabSize: 4, ...phoneEditorOptions() }} />
      </div>
      <div className="flex max-h-[45%] min-h-[9rem] flex-col">
        <div className="flex items-center gap-1 border-b border-slate-100 px-3 py-1.5" role="tablist" aria-label="Output">
          {(["tests", "terminal"] as const).map((t) => (
            <button key={t} role="tab" aria-selected={outputTab === t} onClick={() => setOutputTab(t)}
                    className={cn("rounded px-2.5 py-1 text-xs font-medium", outputTab === t ? "bg-slate-100 text-slate-900" : "text-slate-500 hover:text-slate-900")}>
              {t === "tests" ? `Test results${run ? ` (${run.passed}/${run.total})` : ""}` : "Terminal"}
            </button>
          ))}
        </div>
        <div className="min-h-0 flex-1 overflow-auto p-3 text-sm">
          <ErrorNote error={error} />
          {outputTab === "tests" && (run ? <RunResult run={run} /> : <div className="text-slate-500">{problem ? "Run tests to see which pass, with your output beside the expected output." : "Pick a practice exercise to run graded tests."}</div>)}
          {outputTab === "terminal" && (
            <div className="space-y-2">
              <label className="block text-xs text-slate-500" htmlFor="studio-stdin">Program input (stdin)</label>
              <textarea id="studio-stdin" rows={2} value={stdin} onChange={(e) => setStdin(e.target.value)} spellCheck={false}
                        className="w-full rounded-md border border-slate-300 bg-surface px-2 py-1 font-mono text-xs focus-visible:border-brand-500 focus-visible:outline-none" />
              {scratch ? (
                <div className="space-y-1">
                  <div className="flex flex-wrap gap-1.5 text-xs">
                    <Badge tone={scratch.exit_code === 0 && !scratch.timed_out ? "green" : "red"}>{scratch.timed_out ? "timed out" : `exit code ${scratch.exit_code}`}</Badge>
                    {scratch.error_type && <Badge tone="red">{scratch.error_type}</Badge>}
                  </div>
                  <pre className="max-h-48 overflow-auto whitespace-pre-wrap rounded-md bg-[#0f172a] p-3 font-mono text-xs text-[#e2e8f0]">
                    {scratch.stdout || (scratch.stderr ? "" : "(no output)")}
                    {scratch.stderr && <span className="text-[#fca5a5]">{scratch.stderr}</span>}
                  </pre>
                </div>
              ) : <div className="text-xs text-slate-500">Run prints your program's output and errors here. Free runs are not graded.</div>}
            </div>
          )}
        </div>
      </div>
    </PanelCard>
  );
}

function RunResult({ run }: { run: any }) {
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={run.passed === run.total ? "green" : "red"}>{run.passed}/{run.total} tests passed</Badge>
        <Badge>{run.status.replace("_", " ")}</Badge>
        {run.error_type && <Badge tone="red">{run.error_type}</Badge>}
      </div>
      {run.error && <pre className="whitespace-pre-wrap rounded bg-red-50 p-2 text-xs text-red-800">{run.error}</pre>}
      {run.tests.map((t: any) => (
        <div key={t.index} className={cn("rounded border p-2 text-xs", t.passed ? "border-emerald-200" : "border-red-200")}>
          <div className="flex items-center gap-1.5 font-medium">
            {t.passed ? <CircleCheck size={13} className="text-emerald-600" /> : <CircleX size={13} className="text-red-600" />}
            Test {t.index + 1} {t.hidden ? "(hidden)" : ""}: {t.passed ? "passed" : "failed"}
          </div>
          {!t.hidden && (
            <div className="mt-1 grid gap-2 sm:grid-cols-3">
              <div><div className="text-slate-500">input</div><pre className="overflow-x-auto">{t.input}</pre></div>
              <div><div className="text-slate-500">expected</div><pre className="overflow-x-auto">{t.expected}</pre></div>
              <div><div className="text-slate-500">actual</div><pre className="overflow-x-auto">{t.actual}</pre></div>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
