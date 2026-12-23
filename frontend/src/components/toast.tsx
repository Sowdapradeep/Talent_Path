import { createContext, useContext } from "react";

export interface ToastApi {
  success: (text: string) => void;
  error: (error: unknown) => void;
  /** Runs an action, reporting failure (and optionally success) as a toast. Returns undefined on failure. */
  run: <T>(action: () => Promise<T>, success?: string) => Promise<T | undefined>;
}

export const ToastContext = createContext<ToastApi | null>(null);

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast outside ToastProvider");
  return ctx;
}
