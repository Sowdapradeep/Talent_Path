import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { Maximize, ShieldAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";

export type IntegrityKind =
  | "fullscreen_exit" | "tab_hidden" | "window_blur" | "copy_blocked" | "paste_blocked" | "cut_blocked"
  | "context_menu_blocked" | "drop_blocked" | "fullscreen_unavailable";

const fullscreenSupported = () => typeof document !== "undefined" && !!document.fullscreenEnabled;
const isFullscreen = () => !!document.fullscreenElement;

/** Leave full screen once the proctored part (assessment and viva) is over. */
export function exitFullscreen(): void {
  if (isFullscreen()) void document.exitFullscreen().catch(() => undefined);
}

/** Call from a click handler (a user gesture) so the browser allows full screen. */
export function enterFullscreen(): Promise<void> {
  if (!fullscreenSupported() || isFullscreen()) return Promise.resolve();
  return document.documentElement.requestFullscreen().catch(() => undefined);
}

const MESSAGES: Partial<Record<IntegrityKind, string>> = {
  copy_blocked: "Copying is disabled during this test.",
  cut_blocked: "Cutting is disabled during this test.",
  paste_blocked: "Pasting is disabled during this test. Type your answer yourself.",
  drop_blocked: "Dropping text in is disabled during this test.",
  context_menu_blocked: "The right-click menu is disabled during this test.",
  tab_hidden: "You left the test tab. This was recorded.",
  window_blur: "You switched to another window. This was recorded.",
};

/**
 * Proctored shell for the independent assessment and its viva.
 * Covers the app chrome, keeps the page in full screen, blocks copy / cut / paste / drop / right-click,
 * and reports leaving the tab or window to the server. Browsers do not let a page stop someone switching
 * tabs, so that is detected and recorded rather than prevented.
 */
export function Proctor({ assessmentId, phase, integrity, reportUrl, children }: {
  assessmentId?: number; phase: "assessment" | "viva" | "checkpoint"; integrity?: { total: number; counts: Record<string, number> };
  /** where events are sent; assessments and vivas use their assessment, a checkpoint its check */
  reportUrl?: string; children: ReactNode;
}) {
  const url = reportUrl ?? `/api/assessments/${assessmentId}/integrity`;
  const [full, setFull] = useState(isFullscreen());
  // events already on the server (earlier in the assessment, or before a reload)
  const [count, setCount] = useState(() => (integrity ? integrity.total - (integrity.counts.fullscreen_unavailable ?? 0) : 0));
  const [notice, setNotice] = useState<string | null>(null);
  const noticeTimer = useRef<number | undefined>(undefined);
  const supported = fullscreenSupported();

  const report = useCallback((kind: IntegrityKind) => {
    if (kind !== "fullscreen_unavailable") setCount((c) => c + 1);
    const msg = MESSAGES[kind];
    if (msg) {
      setNotice(msg);
      window.clearTimeout(noticeTimer.current);
      noticeTimer.current = window.setTimeout(() => setNotice(null), 4000);
    }
    void api(url, { method: "POST", json: { kind } }).catch(() => undefined);
  }, [url]);

  const warned = useRef(false);
  useEffect(() => {
    if (!supported && !warned.current) { warned.current = true; report("fullscreen_unavailable"); }
  }, [supported, report]);

  useEffect(() => {
    const onFull = () => {
      const now = isFullscreen();
      setFull(now);
      if (!now) report("fullscreen_exit");
    };
    let blurTimer: number | undefined;
    const onBlur = () => {
      // a tab switch fires blur and then hides the page; report it once, as the more specific event
      blurTimer = window.setTimeout(() => report(document.hidden ? "tab_hidden" : "window_blur"), 250);
    };
    const onFocus = () => window.clearTimeout(blurTimer);
    const block = (kind: IntegrityKind) => (e: Event) => {
      e.preventDefault();
      e.stopPropagation(); // capture phase on window: the editor never receives the event
      report(kind);
    };
    const onCopy = block("copy_blocked"), onCut = block("cut_blocked"), onPaste = block("paste_blocked");
    const onDrop = block("drop_blocked"), onMenu = block("context_menu_blocked");
    const onKey = (e: KeyboardEvent) => {
      const k = e.key.toLowerCase();
      const mod = e.ctrlKey || e.metaKey;
      const kind: IntegrityKind | null =
        mod && k === "v" ? "paste_blocked" : mod && k === "c" ? "copy_blocked" : mod && k === "x" ? "cut_blocked"
          : e.shiftKey && k === "insert" ? "paste_blocked" : mod && k === "insert" ? "copy_blocked" : null;
      if (kind) { e.preventDefault(); e.stopPropagation(); report(kind); }
    };
    const onLeave = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = ""; };
    const onDragOver = (e: DragEvent) => e.preventDefault();

    document.addEventListener("fullscreenchange", onFull);
    window.addEventListener("blur", onBlur);
    window.addEventListener("focus", onFocus);
    window.addEventListener("copy", onCopy, true);
    window.addEventListener("cut", onCut, true);
    window.addEventListener("paste", onPaste, true);
    window.addEventListener("drop", onDrop, true);
    window.addEventListener("dragover", onDragOver, true);
    window.addEventListener("contextmenu", onMenu, true);
    window.addEventListener("keydown", onKey, true);
    window.addEventListener("beforeunload", onLeave);
    return () => {
      document.removeEventListener("fullscreenchange", onFull);
      window.removeEventListener("blur", onBlur);
      window.removeEventListener("focus", onFocus);
      window.removeEventListener("copy", onCopy, true);
      window.removeEventListener("cut", onCut, true);
      window.removeEventListener("paste", onPaste, true);
      window.removeEventListener("drop", onDrop, true);
      window.removeEventListener("dragover", onDragOver, true);
      window.removeEventListener("contextmenu", onMenu, true);
      window.removeEventListener("keydown", onKey, true);
      window.removeEventListener("beforeunload", onLeave);
      window.clearTimeout(blurTimer);
      window.clearTimeout(noticeTimer.current);
    };
  }, [report]);

  return (
    <div className="fixed inset-0 z-40 overflow-auto bg-slate-50 select-none [&_textarea]:select-text [&_.monaco-editor]:select-text" data-testid="proctored">
      <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-2 border-b border-red-200 bg-red-50 px-4 py-2 text-xs text-red-800 sm:px-8">
        <span className="flex items-center gap-2 font-medium">
          <ShieldAlert size={14} /> Proctored {phase}: full screen, no copy or paste. Leaving the tab or window is recorded.
        </span>
        <span>{count === 0 ? "No integrity events" : `${count} integrity event${count === 1 ? "" : "s"} recorded`}</span>
      </div>
      {notice && (
        <div role="alert" className="pointer-events-none fixed inset-x-0 top-12 z-50 mx-auto w-fit max-w-[90vw] rounded-md bg-slate-900 px-4 py-2 text-sm text-white shadow-lg">
          {notice}
        </div>
      )}
      {children}
      {supported && !full && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-slate-900/80 p-4 backdrop-blur-sm" role="dialog" aria-modal="true" aria-labelledby="proctor-title">
          <div className="max-w-md space-y-3 rounded-xl bg-surface p-6 text-center shadow-xl">
            <Maximize className="mx-auto text-brand-600" size={28} />
            <h2 id="proctor-title" className="font-heading text-lg font-bold">Full screen is required</h2>
            <p className="text-sm text-slate-600">
              The {phase} runs in full screen. {count > 0 ? "Leaving full screen or the tab is recorded and shown with your verification result." : "Press the button to continue."}
            </p>
            <Button autoFocus onClick={() => void enterFullscreen()} data-testid="enter-fullscreen">Enter full screen and continue</Button>
          </div>
        </div>
      )}
    </div>
  );
}
