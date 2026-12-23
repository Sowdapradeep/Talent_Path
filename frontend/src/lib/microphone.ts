/** Microphone permission for the voice viva, asked for before an assessment starts. */
export type MicState = "checking" | "granted" | "prompt" | "denied" | "unsupported";

/** The current permission without prompting (where the browser can tell). */
export async function micPermission(): Promise<MicState> {
  if (!navigator.mediaDevices?.getUserMedia) return "unsupported";
  try {
    const status = await navigator.permissions?.query({ name: "microphone" as PermissionName });
    if (status?.state === "granted") return "granted";
    if (status?.state === "denied") return "denied";
  } catch { /* this browser can't report the microphone permission: ask */ }
  return "prompt";
}

/** Shows the browser's microphone prompt; the microphone is released at once (nothing is recorded here). */
export async function askForMic(): Promise<MicState> {
  if (!navigator.mediaDevices?.getUserMedia) return "unsupported";
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    stream.getTracks().forEach((t) => t.stop());
    return "granted";
  } catch {
    return "denied";
  }
}
