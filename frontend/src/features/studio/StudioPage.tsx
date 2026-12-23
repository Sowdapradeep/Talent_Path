import { useCallback, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Bot, ChevronLeft, ChevronRight, Code2, FlaskConical, Lock, Maximize2, Minimize2, PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Badge, ErrorNote, Progress, Skeleton, Tabs } from "@/components/ui/primitives";
import type { RunOut } from "@/components/RunPanel";
import { api } from "@/lib/api";
import { useTheme } from "@/lib/theme";
import { pct } from "@/lib/utils";
import type { PracticeProblem, PracticeRun, ScratchRun, StudioContext } from "@/types/studio";
import { CodePanel } from "./CodePanel";
import { LearningPanel } from "./LearningPanel";
import { TutorPanel } from "./TutorPanel";
import { TUTOR } from "@/lib/brand";

/**
 * Interactive AI Learning Studio: three sections sharing one context.
 * Every request carries the current concept + problem, so the Tutor sees the same
 * topic, exercise, latest code, errors and failed tests as the editor.
 */

type PanelId = "tutor" | "learn" | "code";
const PANELS: { id: PanelId; label: string; icon: typeof Bot }[] = [
  { id: "learn", label: "Learn & practise", icon: FlaskConical },
  { id: "code", label: "Code", icon: Code2 },
  { id: "tutor", label: TUTOR, icon: Bot },
];
// Lesson on the left, editor in the centre, tutor on the right.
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
  const [ctx, setCtx] = useState<StudioContext | null>(null);
  const [code, setCode] = useState("");
  const [run, setRun] = useState<RunOut | null>(null);
  const [scratch, setScratch] = useState<ScratchRun | null>(null);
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
  // updated before the effects below load the new topic, never during render
  useLayoutEffect(() => { currentTopic.current = conceptId; }, [conceptId]);
  const chosen = useRef(0);

  const loadContext = useCallback(async (pid: string | null) => {
    const q = new URLSearchParams({ concept_id: conceptId, ...(pid ? { problem_id: pid } : {}) });
    const data = await api<StudioContext>(`/api/studio/context?${q}`);
    if (currentTopic.current !== conceptId) return null;
    setCtx(data);
    return data;
  }, [conceptId]);

  const choose = useCallback((p: PracticeProblem | null, d?: StudioContext) => {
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
      setCode(draft ?? data.last_submission?.code ?? p?.starter ?? (d ?? data).concept.starter ?? (lang ? STARTERS[lang]?.((d ?? data).concept.name) : undefined) ?? "");
    });
  }, [conceptId, loadContext]);

  // a new topic clears the old one's lesson, error and scratch code at once (during render, not in an effect)
  const [shownTopic, setShownTopic] = useState(conceptId);
  if (shownTopic !== conceptId) {
    setShownTopic(conceptId);
    setCtx(null);
    setError(null);
    setScratch(null);
  }
  useEffect(() => {
    void loadContext(null).then((d) => { if (d) choose(d.practice[0] ?? null, d); }).catch(setError);
  }, [conceptId, loadContext, choose]);

  const topicName: string | undefined = ctx?.concept.name;
  useEffect(() => { if (topicName) document.title = `${topicName} · Learning Studio · TalentPath`; }, [topicName]);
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
  const theoryOnly = !!ctx && !language;
  const [theoryCodeOpen, setTheoryCodeOpen] = useState(false);
  const problem = ctx?.practice.find((p) => p.id === problemId) ?? ctx?.problem ?? null;

  const runTests = async () => {
    if (!problemId) return;
    setBusy("tests");
    setError(null);
    setOutputTab("tests");
    try {
      const out = await api<PracticeRun>("/api/studio/run", { method: "POST", json: { problem_id: problemId, code } });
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
      const out = await api<ScratchRun>("/api/studio/scratch", { method: "POST", json: { concept_id: conceptId, code, stdin } });
      if (currentTopic.current === conceptId) setScratch(out);
    } catch (e) {
      setError(e);
    } finally {
      setBusy(null);
    }
  };
  const resetCode = () => {
    if (!ctx) return;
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
  const toggleCollapse = (id: PanelId) => {
    if (id === "code" && theoryOnly) {
      // Theory topic: the strip opens Code for this visit. A Code panel hidden earlier (the layout is remembered)
      // must not keep it closed, so opening also clears that.
      const shown = theoryCodeOpen && !layout.collapsed.includes("code");
      setTheoryCodeOpen(!shown);
      if (!shown) setLayout((s) => ({ ...s, collapsed: s.collapsed.filter((x) => x !== "code") }));
      return;
    }
    setLayout((s) => {
      const isC = s.collapsed.includes(id);
      if (!isC && s.collapsed.length === PANELS.length - 1) return s; // keep one panel open
      return { ...s, collapsed: isC ? s.collapsed.filter((x) => x !== id) : [...s.collapsed, id] };
    });
  };

  if (!ctx) {
    return (
      <div className="p-4 sm:p-8">
        {error ? <ErrorNote error={error} onRetry={() => { setError(null); void loadContext(null).then((d) => { if (d) choose(d.practice[0] ?? null, d); }).catch(setError); }} />
          : <div className="grid gap-3 xl:grid-cols-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-[70vh] rounded-xl" />)}</div>}
      </div>
    );
  }

  const seq = ctx.sequence;
  const openIntervention = ctx.interventions.find((i) => i.status === "open");
  const failing = run ? run.passed < run.total : scratch ? scratch.exit_code !== 0 : false;

  // Theory-only topics (no editor, e.g. AWS): the Code panel starts as a thin strip and the tutor takes its width.
  const hideTheoryCode = theoryOnly && !theoryCodeOpen && !(layout.collapsed.includes("tutor") && layout.collapsed.includes("learn"));
  const shownCollapsed: PanelId[] = hideTheoryCode ? [...layout.collapsed.filter((x) => x !== "code"), "code"] : layout.collapsed;
  const shownWidth = (id: PanelId) =>
    id === "tutor" && hideTheoryCode ? layout.widths.tutor + layout.widths.code : layout.widths[id];

  const nextTopic = seq.next_locked ? null : seq.next;
  const panels: Record<PanelId, ReactNode> = {
    tutor: <TutorPanel ctx={ctx} problemId={problemId} locked={locked} failing={failing} onChange={() => loadContext(problemId)} />,
    learn: <LearningPanel ctx={ctx} problem={problem} intervention={openIntervention} locked={locked} onChoose={(p) => choose(p)} onQuiz={() => loadContext(problemId)}
      onNextTopic={nextTopic ? () => navigate(`/studio/${nextTopic.id}`) : null} />,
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
          {/* the next topic opens after this topic's check is passed; the span carries the reason (a disabled button shows no tooltip) */}
          <span title={seq.next_locked ? seq.next_locked_reason ?? undefined : seq.next?.name} data-testid="studio-next-wrap">
            <Button variant="ghost" size="icon" disabled={!nextTopic} onClick={() => nextTopic && navigate(`/studio/${nextTopic.id}`)}
                    aria-label={seq.next_locked ? `Next topic locked: ${seq.next_locked_reason ?? ""}` : seq.next ? `Next topic: ${seq.next.name}` : "No next topic"}
                    data-testid="studio-next">
              {seq.next_locked ? <Lock size={16} /> : <ChevronRight size={18} />}
            </Button>
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
          <Badge tone={locked ? "red" : "green"}>{locked ? <><Lock size={11} /> Assessment Mode · AI off</> : `Learning Mode · ${TUTOR} on`}</Badge>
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
          <span className="flex items-center gap-2"><Lock size={14} /> You have an independent assessment in progress. {TUTOR}, hints, quizzes and code runs here are off until you finish it.</span>
          <Link to="/assessment"><Button size="sm" variant="outline">Go to assessment</Button></Link>
        </div>
      )}

      {wide ? (
        <div ref={grid} className="flex min-h-0 flex-1 gap-0 p-3">
          {PANELS.map((p, i) => {
            const collapsed = shownCollapsed.includes(p.id);
            const next = PANELS[i + 1];
            const canResize = next && !collapsed && !shownCollapsed.includes(next.id);
            return (
              <div key={p.id} className="contents">
                {collapsed ? (
                  <button onClick={() => toggleCollapse(p.id)} aria-label={`Show ${p.label}`} title={`Show ${p.label}`}
                          className="flex w-10 shrink-0 flex-col items-center gap-2 rounded-xl border border-slate-200 bg-surface py-3 text-slate-500 hover:text-slate-900">
                    <PanelLeftOpen size={16} />
                    <span className="text-xs [writing-mode:vertical-rl]">{p.id === "code" && theoryOnly ? `Code (not used for ${ctx.concept.technology_name})` : p.label}</span>
                  </button>
                ) : (
                  <section aria-label={p.label} className="relative flex min-w-0 flex-col" style={{ flex: `${shownWidth(p.id)} 1 0%` }}>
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
