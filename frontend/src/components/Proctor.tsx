import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { Maximize, ShieldCheck, TriangleAlert } from "lucide-react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { consumeExpectedExit, enterFullscreen, exitFullscreen, fullscreenSupported, isFullscreen } from "@/lib/fullscreen";

export type IntegrityKind =
  | "fullscreen_exit" | "tab_hidden" | "window_blur" | "copy_blocked" | "paste_blocked" | "cut_blocked"
  | "context_menu_blocked" | "drop_blocked" | "fullscreen_unavailable";

const LEAVE_KINDS: IntegrityKind[] = ["fullscreen_exit", "tab_hidden", "window_blur"];
/** How long to wait after the first sign of leaving, so a tab switch (full screen ends, then the page hides) is one event. */
const SETTLE_MS = 300;

const MESSAGES: Partial<Record<IntegrityKind, string>> = {
  copy_blocked: "Copying is disabled during this test.",
  cut_blocked: "Cutting is disabled during this test.",
  paste_blocked: "Pasting is disabled during this test. Type your answer yourself.",
  drop_blocked: "Dropping text in is disabled during this test.",
  context_menu_blocked: "The right-click menu is disabled during this test.",
};

type ReportReply = { ended?: boolean; left_in_assessment?: number };

/**
 * Proctored shell for the independent assessment, its viva and checkpoints.
 *
 * Covers the app chrome, keeps the page in full screen and blocks copy / cut / paste / drop / right-click.
 * Leaving the test (another tab, another window or out of full screen) is reported once per time away, as the most
 * specific kind, and full screen is closed so the learner must press "Enter full screen" to come back. Blocked
 * actions are recorded but do not count as leaving. With `leaveLimit`, the server ends the test when the learner has
 * left that many times, and `onEnded` is called.
 */
export function Proctor({ assessmentId, phase, integrity, reportUrl, leaveLimit, onEnded, children }: {
  assessmentId?: number; phase: "assessment" | "viva" | "checkpoint";
  integrity?: { total: number; counts: Record<string, number>; left_in_assessment?: number };
  /** where events are sent; assessments and vivas use their assessment, a checkpoint its check */
  reportUrl?: string;
  /** leaving this many times ends the test (enforced by the server) */
  leaveLimit?: number;
  onEnded?: () => void;
  children: ReactNode;
}) {
  const url = reportUrl ?? `/api/assessments/${assessmentId}/integrity`;
  const [full, setFull] = useState(isFullscreen());
  // times already left (earlier in the test, or before a reload)
  const [left, setLeft] = useState(() => {
    if (!integrity) return 0;
    if (phase === "assessment" && integrity.left_in_assessment != null) return integrity.left_in_assessment;
    return LEAVE_KINDS.reduce((n, k) => n + (integrity.counts[k] ?? 0), 0);
  });
  const [notice, setNotice] = useState<string | null>(null);
  const noticeTimer = useRef<number | undefined>(undefined);
  const supported = fullscreenSupported();
  const onEndedRef = useRef(onEnded);
  useEffect(() => { onEndedRef.current = onEnded; }, [onEnded]);

  const send = useCallback((kind: IntegrityKind) => {
    void api<ReportReply>(url, { method: "POST", json: { kind } })
      .then((out) => { if (out?.ended) onEndedRef.current?.(); })
      .catch(() => undefined);
  }, [url]);

  const flash = useCallback((msg: string) => {
    setNotice(msg);
    window.clearTimeout(noticeTimer.current);
    noticeTimer.current = window.setTimeout(() => setNotice(null), 4000);
  }, []);

  const warned = useRef(false);
  useEffect(() => {
    if (!supported && !warned.current) { warned.current = true; send("fullscreen_unavailable"); }
  }, [supported, send]);

  useEffect(() => {
    // One "time away" lasts until the learner is back: in full screen again (or, without full screen support,
    // focused and visible again). Every signal during it is the same leave.
    let away = false;
    let settleTimer: number | undefined;
    const back = () => (supported ? isFullscreen() : !document.hidden && document.hasFocus());
    const decide = () => {
      settleTimer = undefined;
      if (away) return;
      const kind: IntegrityKind | null = document.hidden ? "tab_hidden" : !document.hasFocus() ? "window_blur"
        : supported && !isFullscreen() ? "fullscreen_exit" : null;
      if (!kind) return; // a blur that came straight back (for example the browser's own pop-up) is not leaving
      away = true;
      setLeft((n) => n + 1);
      send(kind);
      if (kind !== "fullscreen_exit") exitFullscreen(); // leaving the tab or window also ends full screen
    };
    const maybeLeft = () => {
      if (away || settleTimer !== undefined) return;
      settleTimer = window.setTimeout(decide, SETTLE_MS);
    };
    const onFull = () => {
      const now = isFullscreen();
      setFull(now);
      if (now) { away = false; return; }
      if (consumeExpectedExit()) return; // the app closed full screen itself
      maybeLeft();
    };
    const onVisibility = () => { if (document.hidden) maybeLeft(); else if (back()) away = false; };
    const onBlur = () => maybeLeft();
    const onFocus = () => { if (back()) away = false; };
    const block = (kind: IntegrityKind) => (e: Event) => {
      e.preventDefault();
      e.stopPropagation(); // capture phase on window: the editor never receives the event
      const msg = MESSAGES[kind];
      if (msg) flash(msg);
      send(kind); // recorded, but not counted as leaving the test
    };
    const onCopy = block("copy_blocked"), onCut = block("cut_blocked"), onPaste = block("paste_blocked");
    const onDrop = block("drop_blocked"), onMenu = block("context_menu_blocked");
    const onKey = (e: KeyboardEvent) => {
      const k = e.key.toLowerCase();
      const mod = e.ctrlKey || e.metaKey;
      const kind: IntegrityKind | null =
        mod && k === "v" ? "paste_blocked" : mod && k === "c" ? "copy_blocked" : mod && k === "x" ? "cut_blocked"
          : e.shiftKey && k === "insert" ? "paste_blocked" : mod && k === "insert" ? "copy_blocked" : null;
      if (kind) block(kind)(e);
    };
    const onLeave = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = ""; };
    const onDragOver = (e: DragEvent) => e.preventDefault();

    document.addEventListener("fullscreenchange", onFull);
    document.addEventListener("visibilitychange", onVisibility);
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
      document.removeEventListener("visibilitychange", onVisibility);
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
      window.clearTimeout(settleTimer);
      window.clearTimeout(noticeTimer.current);
    };
  }, [send, flash, supported]);

  const remaining = leaveLimit != null ? Math.max(leaveLimit - left, 0) : null;
  const leaveText = leaveLimit != null ? `Left the test ${left} of ${leaveLimit} times`
    : left === 0 ? "Never left the test" : `Left the test ${left} time${left === 1 ? "" : "s"}`;
  return (
    <div className="fixed inset-0 z-40 overflow-auto bg-slate-50 select-none [&_textarea]:select-text [&_.monaco-editor]:select-text" data-testid="proctored">
      {/* A quiet status strip, as in common proctoring tools: what is watched, and how many times the learner left. */}
      <div className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-surface px-4 py-1.5 text-xs text-slate-600 sm:px-8">
        <span className="flex items-center gap-2">
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700">
            <ShieldCheck size={13} aria-hidden /> Proctored {phase}
          </span>
          <span className="hidden sm:inline">Full screen · copy and paste off{leaveLimit != null ? ` · leaving ${leaveLimit} times ends the test` : ""}</span>
        </span>
        <span data-testid="leave-count"
              className={`rounded-full px-2 py-0.5 font-medium ${left > 0 ? "bg-amber-50 text-amber-800" : "bg-slate-100 text-slate-600"}`}>
          {leaveText}
        </span>
      </div>
      {notice && (
        <div role="status" className="pointer-events-none fixed inset-x-0 top-12 z-50 mx-auto w-fit max-w-[90vw] rounded-md border border-slate-200 bg-surface px-4 py-2 text-sm text-slate-700 shadow-md">
          {notice}
        </div>
      )}
      {children}
      {supported && !full && (
        <div className="tp-overlay fixed inset-0 z-50 grid place-items-center bg-slate-900/40 p-4 backdrop-blur-sm" role="dialog" aria-modal="true" aria-labelledby="proctor-title">
          <div className="w-full max-w-sm space-y-3 rounded-xl border border-slate-200 bg-surface p-6 text-center shadow-xl">
            {left > 0
              ? <span className="mx-auto grid size-11 place-items-center rounded-full bg-amber-50 text-amber-600"><TriangleAlert size={22} aria-hidden /></span>
              : <span className="mx-auto grid size-11 place-items-center rounded-full bg-brand-50 text-brand-600"><Maximize size={22} aria-hidden /></span>}
            <h2 id="proctor-title" className="font-heading text-lg font-semibold text-slate-900">{left > 0 ? "You left the test window" : "Full screen is required"}</h2>
            <p className="text-sm text-slate-600" data-testid="proctor-warning">
              {left === 0 ? `The ${phase} runs in full screen. Press the button to continue.`
                : remaining === 1 ? "This was recorded. If you leave once more, the assessment ends and does not count."
                : remaining === 0 ? "This was recorded. The assessment is ending."
                : "This was recorded and is shown with your result. Return to full screen to continue."}
            </p>
            {leaveLimit != null && left > 0 && (
              <div className="flex justify-center gap-1.5" aria-label={`Warning ${Math.min(left, leaveLimit)} of ${leaveLimit}`}>
                {Array.from({ length: leaveLimit }, (_, i) => (
                  <span key={i} className={`h-1.5 w-8 rounded-full ${i < left ? "bg-amber-500" : "bg-slate-200"}`} />
                ))}
              </div>
            )}
            {remaining !== 0 && <Button autoFocus className="w-full" onClick={() => void enterFullscreen()} data-testid="enter-fullscreen">Return to full screen</Button>}
          </div>
        </div>
      )}
    </div>
  );
}
