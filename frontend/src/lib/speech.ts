/** The parts of the Web Speech API the app uses. Browsers ship it as SpeechRecognition or webkitSpeechRecognition,
 *  and TypeScript's DOM library does not declare it, so it is described here. */
export type SpeechResultEvent = { results: ArrayLike<ArrayLike<{ transcript: string }>> };

export interface SpeechRecognizer {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onresult: ((e: SpeechResultEvent) => void) | null;
  onend: (() => void) | null;
  onerror: ((e: { error?: string }) => void) | null;
  start(): void;
  stop(): void;
  abort?(): void;
}

type RecognizerClass = new () => SpeechRecognizer;

/** The browser's speech recogniser, or null where speech input is not supported. */
export function speechRecognizer(): RecognizerClass | null {
  const w = window as unknown as { SpeechRecognition?: RecognizerClass; webkitSpeechRecognition?: RecognizerClass };
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null;
}

/** All recognised text so far, joined with spaces. */
export function transcriptOf(e: SpeechResultEvent): string {
  return Array.from(e.results).map((r) => r[0].transcript).join(" ");
}
