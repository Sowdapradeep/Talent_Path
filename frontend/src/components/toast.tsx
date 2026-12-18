import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import { AlertTriangle, CheckCircle2, X } from "lucide-react";
import { errorMessage } from "@/components/ui/primitives";
import { cn } from "@/lib/utils";

/** Short-lived confirmations and failures for user actions (save, mark done, send…). */
type Toast = { id: number; tone: "success" | "error"; text: string };

interface ToastApi {
  success: (text: string) => void;
  error: (error: unknown) => void;
  /** Runs an action, reporting failure (and optionally success) as a toast. Returns undefined on failure. */
  run: <T>(action: () => Promise<T>, success?: string) => Promise<T | undefined>;
}

const ToastContext = createContext<ToastApi | null>(null);
let nextId = 1;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const dismiss = (id: number) => setToasts((t) => t.filter((x) => x.id !== id));
  const push = useCallback((tone: Toast["tone"], text: string) => {
    const id = nextId++;
    setToasts((t) => [...t.slice(-3), { id, tone, text }]);
    setTimeout(() => dismiss(id), tone === "error" ? 8000 : 4000);
  }, []);

  const value: ToastApi = {
    success: (text) => push("success", text),
    error: (e) => push("error", errorMessage(e)),
    run: async (action, success) => {
      try {
        const out = await action();
        if (success) push("success", success);
        return out;
      } catch (e) {
        push("error", errorMessage(e));
        return undefined;
      }
    },
  };

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className="pointer-events-none fixed inset-x-0 top-4 z-[60] flex flex-col items-center gap-2 px-4" aria-live="polite">
        {toasts.map((t) => (
          <div key={t.id} role={t.tone === "error" ? "alert" : "status"}
               className={cn("pointer-events-auto flex w-full max-w-md items-start gap-2 rounded-lg border bg-surface px-3 py-2 text-sm shadow-lg",
                 t.tone === "error" ? "border-red-200" : "border-emerald-200")}>
            {t.tone === "error" ? <AlertTriangle size={16} className="mt-0.5 shrink-0 text-red-600" /> : <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-emerald-600" />}
            <div className="flex-1">{t.text}</div>
            <button onClick={() => dismiss(t.id)} aria-label="Dismiss" className="text-slate-500 hover:text-slate-700"><X size={14} /></button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast outside ToastProvider");
  return ctx;
}
