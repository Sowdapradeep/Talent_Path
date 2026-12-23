import { useEffect, useRef, useState } from "react";
import { speechRecognizer, transcriptOf, type SpeechRecognizer } from "@/lib/speech";

/** How long a stopped recogniser may take to deliver its last words before it is closed. */
export const FINISH_MS = 1500;

/** Voice input with the browser's speech recogniser (viva answers, tutor questions).
 *
 *  Stop takes effect at once: the screen leaves "Listening…" when the button is pressed, not when the browser later
 *  reports the end, which Chrome can delay for seconds (or skip) in continuous mode. The last words still arrive while
 *  `finishing`; a recogniser that never reports the end is aborted after FINISH_MS. */
export function useSpeechInput(onText: (t: string) => void, { continuous = false }: { continuous?: boolean } = {}) {
  const recRef = useRef<SpeechRecognizer | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const textRef = useRef(onText);
  useEffect(() => { textRef.current = onText; });
  const [listening, setListening] = useState(false);
  const [finishing, setFinishing] = useState(false);
  const [denied, setDenied] = useState(false);
  const SR = speechRecognizer();

  const close = (r: SpeechRecognizer) => {  // r has ended (or been given up on): forget it
    if (recRef.current !== r) return;
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
    recRef.current = null;
    setListening(false);
    setFinishing(false);
  };

  const stop = () => {
    const r = recRef.current;
    if (!r) return;
    setListening(false);
    setFinishing(true);
    try { r.stop(); } catch { /* already stopped */ }
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      try { r.abort?.(); } catch { /* already ended */ }
      close(r);
    }, FINISH_MS);
  };

  const start = () => {
    if (!SR) return;
    const old = recRef.current;
    if (old) { try { old.abort?.(); } catch { /* ended */ } close(old); }
    const r = new SR();
    r.lang = "en-IN";
    r.interimResults = false;
    r.continuous = continuous;
    r.onresult = (e) => { if (recRef.current === r) textRef.current(transcriptOf(e)); };
    r.onend = () => close(r);
    r.onerror = (e: { error?: string }) => {
      if (e?.error === "not-allowed" || e?.error === "service-not-allowed") setDenied(true);
      close(r);
    };
    setDenied(false);
    recRef.current = r;
    setListening(true);
    setFinishing(false);
    try { r.start(); } catch { close(r); }
  };

  useEffect(() => () => {
    if (timer.current) clearTimeout(timer.current);
    try { recRef.current?.abort?.(); } catch { /* ended */ }
  }, []);

  return { supported: !!SR, listening, finishing, denied, start, stop, toggle: () => (recRef.current && listening ? stop() : start()) };
}
