/** Studio: the AI tutor panel, with speech input and the notes download. */
import { useEffect, useRef, useState } from "react";
import { ArrowRight, Bot, Download, Lightbulb, Mic, MicOff, Send } from "lucide-react";
import { useToast } from "@/components/toast";
import { Button } from "@/components/ui/button";
import { ErrorNote, Textarea } from "@/components/ui/primitives";
import { api, tokenStore } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Markdown } from "./Markdown";
import { speechRecognizer, transcriptOf, type SpeechRecognizer } from "@/lib/speech";
import type { StudioContext } from "@/types/studio";
import { PanelCard } from "./PanelCard";

/** Download the notes as a PDF: this topic, or every topic of the subject (lesson content plus the tutor chat). */
function NotesDownload({ conceptId, topicName, subjectName }: { conceptId: string; topicName: string; subjectName: string }) {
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
  const download = async (scope: "topic" | "subject") => {
    setOpen(false);
    setBusy(true);
    await toast.run(async () => {
      const res = await fetch(`/api/studio/tutor/notes?concept_id=${encodeURIComponent(conceptId)}&scope=${scope}`,
        { headers: { Authorization: `Bearer ${tokenStore.get() ?? ""}` } });
      if (!res.ok) throw new Error("The notes could not be prepared. Try again.");
      const name = /filename="([^"]+)"/.exec(res.headers.get("content-disposition") ?? "")?.[1] ?? "talentpath-notes.pdf";
      const url = URL.createObjectURL(await res.blob());
      const a = Object.assign(document.createElement("a"), { href: url, download: name });
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }, "Notes downloaded");
    setBusy(false);
  };
  return (
    <div ref={box} className="relative shrink-0">
      <Button size="sm" variant="outline" onClick={() => setOpen((o) => !o)} loading={busy} data-testid="notes-download"
              title="Download study notes as a PDF" aria-haspopup="menu" aria-expanded={open}>
        {!busy && <Download size={14} />} Notes
      </Button>
      {open && (
        <div role="menu" className="absolute right-0 z-20 mt-1 w-64 rounded-lg border border-slate-200 bg-surface p-1 text-sm shadow-lg">
          <button role="menuitem" onClick={() => void download("topic")} data-testid="notes-topic"
                  className="block w-full rounded-md px-3 py-2 text-left hover:bg-slate-100">
            This topic<span className="block truncate text-xs text-slate-500">{topicName}: lesson and your questions</span>
          </button>
          <button role="menuitem" onClick={() => void download("subject")} data-testid="notes-all"
                  className="block w-full rounded-md px-3 py-2 text-left hover:bg-slate-100">
            Whole subject: {subjectName}<span className="block text-xs text-slate-500">Every {subjectName} topic, in learning order</span>
          </button>
          <p className="px-3 pb-1 pt-1 text-[11px] text-slate-500">Downloads as a PDF.</p>
        </div>
      )}
    </div>
  );
}

function useSpeechInput(onText: (t: string) => void) {
  const rec = useRef<SpeechRecognizer | null>(null);
  const [listening, setListening] = useState(false);
  const SR = speechRecognizer();
  useEffect(() => () => rec.current?.stop(), []);
  return {
    supported: !!SR,
    listening,
    toggle: () => {
      if (listening) { rec.current?.stop(); return; }
      if (!SR) return;
      const r = new SR();
      r.lang = "en-IN";
      r.interimResults = false;
      r.onresult = (e) => onText(transcriptOf(e));
      r.onend = () => setListening(false);
      r.onerror = () => setListening(false);
      r.start();
      rec.current = r;
      setListening(true);
    },
  };
}

export function TutorPanel({ ctx, problemId, locked, failing, onChange }: { ctx: StudioContext; problemId: string | null; locked: boolean; failing: boolean; onChange: () => void }) {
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
  // The tutor teaches the topic in short steps; the learner asks for each next one (or asks a question first).
  const progress = ctx.lesson_progress;
  const moreSteps = !locked && progress != null && progress.shown > 0 && progress.shown < progress.of;
  const nextStep = async () => {
    setBusy(true);
    setError(null);
    try {
      await api("/api/studio/tutor/next", { method: "POST", json: { concept_id: ctx.concept.id } });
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
    <PanelCard title={<span className="flex items-center gap-2"><Bot size={16} /> AI Tutor</span>} subtitle={ctx.section ? `Teaching section ${ctx.section.number} of ${ctx.section.of}: ${ctx.section.topics.map((t) => t.name).join(", ")}`
                 : "Teaches this topic step by step: why, how, an example and practice."}
               action={<NotesDownload conceptId={ctx.concept.id} topicName={ctx.concept.name} subjectName={ctx.concept.technology_name} />}>
      <div ref={top} className="min-h-0 flex-1 space-y-3 overflow-auto px-4 py-3 text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-500" aria-live="polite" role="log" aria-label="Tutor conversation" tabIndex={0}>
        {locked && <div className="rounded-lg bg-red-50 p-3 text-red-800">The tutor is off during your independent assessment.</div>}
        {!locked && ctx.history.length === 0 && !busy && (
          <div className="rounded-lg bg-slate-50 p-3 text-slate-600">
            Ask anything about <b>{ctx.concept.name}</b>. The tutor sees the exercise you picked, your latest code and any failing tests.
          </div>
        )}
        {ctx.history.map((h, i) => (
          <div key={i} className={cn("rounded-lg px-3 py-2", h.author === "user" ? "ml-8 bg-brand-600 text-white" : "mr-4 bg-slate-100")}>
            {h.author === "user" ? <div className="whitespace-pre-wrap">{h.content}</div> : <Markdown text={h.content} />}
          </div>
        ))}
        {moreSteps && !busy && (
          <div className="mr-4 flex flex-wrap items-center gap-2">
            <Button size="sm" onClick={() => void nextStep()} data-testid="tutor-next-step">
              Next step <ArrowRight size={14} aria-hidden />
            </Button>
            <span className="text-xs text-slate-500">Step {progress.shown} of {progress.of} · or ask a question below</span>
          </div>
        )}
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
