import { useEffect, useState } from "react";
import { CheckCircle2, CircleAlert, ClipboardList, Mic } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader, ErrorNote } from "@/components/ui/primitives";
import { fullscreenSupported } from "@/lib/fullscreen";
import { askForMic, micPermission, type MicState } from "@/lib/microphone";

const rules = (leaveLimit: number) => [
  "You get a few coding problems. Run tries your code on the examples or on your own input; Submit also runs hidden tests and can be repeated.",
  "The test runs in full screen. Copy, paste, cut, drag-and-drop and right-click are turned off.",
  "Switching tabs, opening another window or leaving full screen counts as leaving the test.",
  leaveLimit === 2 ? "You can leave the test at most once. Leaving a second time ends the assessment, and it does not count."
    : `Leaving the test ${leaveLimit} times ends the assessment, and it does not count.`,
  "Asking the chatbot is allowed, but it turns the attempt into practice: you get a re-teach instead of a viva.",
  "When you end the assessment, a short voice viva about your own code follows.",
];

type Check = { label: string; ok: boolean; hint: string; action?: React.ReactNode };

/**
 * Shown after choosing a technology and before the assessment starts: the rules, a simple system check and an
 * agreement. The assessment (and full screen) starts only from the button here. A section checkpoint shows it
 * too, with its own title and rules and without the microphone (it has no viva).
 */
export function AssessmentInstructions({ technology, leaveLimit = 2, busy, error, onBegin, onCancel, title, rules: ownRules,
  needsMic = true, micWhy, what = "assessment" }: {
  technology: string; leaveLimit?: number; busy: boolean; error: unknown;
  onBegin: () => void; onCancel: () => void;
  /** heading instead of "Before you start · <technology> assessment" */
  title?: string;
  rules?: string[];
  /** the microphone row (on by default) */
  needsMic?: boolean;
  /** why the microphone is needed, instead of the assessment's "for the voice viva" wording */
  micWhy?: { label: string; hint: string };
  /** what is being started, in the agreement and on the button */
  what?: string;
}) {
  const [agreed, setAgreed] = useState(false);
  // The viva is answered by voice only: the microphone is allowed here, before the test, not discovered blocked after it.
  // A separate button, because Start must enter full screen straight from its own click.
  const [mic, setMic] = useState<MicState>("checking");
  useEffect(() => { let live = true; void micPermission().then((m) => { if (live) setMic(m); }); return () => { live = false; }; }, []);
  const micReady = !needsMic || mic === "granted" || mic === "unsupported";
  const checks: Check[] = [
    { label: "Full screen available", ok: fullscreenSupported(), hint: "This browser cannot go full screen; this is recorded with your result." },
    { label: "Connected to the internet", ok: navigator.onLine, hint: "Reconnect before starting: your code is run on the server." },
    { label: "Test window in focus", ok: document.hasFocus(), hint: "Close other windows and click on this page before starting." },
    ...(!needsMic ? [] : [{ label: micWhy?.label ?? "Microphone allowed (for the voice viva)", ok: micReady,
      hint: mic === "denied"
        ? "The microphone is blocked. Allow it from the icon in the address bar (site settings), then press Allow microphone again."
        : micWhy?.hint ?? "The viva after the test is answered by voice. Allow the microphone before you start.",
      action: !micReady && mic !== "checking" && (
        <Button size="sm" variant="outline" className="mt-1.5" onClick={async () => setMic(await askForMic())} data-testid="allow-mic">
          <Mic size={14} aria-hidden /> Allow microphone
        </Button>) }]),
  ];
  return (
    <div className="mx-auto max-w-3xl p-4 sm:p-8" data-testid="assessment-instructions">
      <Card>
        <CardHeader title={title ?? `Before you start · ${technology} assessment`} />
        <CardBody className="space-y-5 text-sm">
          <section aria-labelledby="rules-title" className="space-y-2">
            <h3 id="rules-title" className="flex items-center gap-2 font-semibold text-slate-800"><ClipboardList size={16} className="text-brand-600" /> Instructions</h3>
            <ol className="list-decimal space-y-1.5 pl-5 text-slate-700">
              {(ownRules ?? rules(leaveLimit)).map((r) => <li key={r}>{r}</li>)}
            </ol>
          </section>
          <section aria-labelledby="check-title" className="space-y-2">
            <h3 id="check-title" className="font-semibold text-slate-800">System check</h3>
            <ul className="divide-y divide-slate-100 rounded-md border border-slate-200" data-testid="system-check">
              {checks.map((c) => (
                <li key={c.label} className="flex items-start gap-2 px-3 py-2">
                  {c.ok ? <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-emerald-600" aria-hidden />
                    : <CircleAlert size={16} className="mt-0.5 shrink-0 text-amber-600" aria-hidden />}
                  <span><span className="text-slate-800">{c.label}</span>
                    <span className="sr-only">{c.ok ? ": ready" : ": needs attention"}</span>
                    {!c.ok && <span className="block text-xs text-slate-500">{c.hint}</span>}
                    {!c.ok && c.action}</span>
                </li>
              ))}
            </ul>
          </section>
          <label className="flex items-start gap-2 text-slate-700">
            <input type="checkbox" className="mt-0.5 size-4 accent-brand-600" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} data-testid="agree-instructions" />
            I have read the instructions and agree to take this {what} under proctoring.
          </label>
          <ErrorNote error={error} />
          <div className="flex flex-wrap justify-end gap-2">
            <Button variant="outline" onClick={onCancel}>Back</Button>
            <Button onClick={onBegin} disabled={!agreed || !micReady} loading={busy} data-testid="begin-assessment"
                    title={micReady ? undefined : "Allow the microphone first: the viva is answered by voice"}>Start {what}</Button>
          </div>
        </CardBody>
      </Card>
    </div>
  );
}
