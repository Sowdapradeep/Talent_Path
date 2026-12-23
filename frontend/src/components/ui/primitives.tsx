import { errorMessage } from "@/lib/errorMessage";
import { useId, useState, type HTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes, type TextareaHTMLAttributes } from "react";
import { AlertTriangle, Eye, EyeOff, Inbox, Loader2, RotateCw } from "lucide-react";
import { cn } from "@/lib/utils";

// shadcn/ui-style primitives (Card, Badge, Input, Select, Textarea, Progress, Tabs, Stat, Empty, Skeleton, LoadState)

export function Card({ className, ...p }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("rounded-xl border border-slate-200 bg-surface shadow-sm transition-shadow duration-200 hover:shadow-md", className)} {...p} />;
}
export function CardHeader({ title, subtitle, action }: { title: ReactNode; subtitle?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2 border-b border-slate-100 px-5 py-4">
      <div className="min-w-0">
        <h3 className="font-semibold">{title}</h3>
        {subtitle && <p className="mt-0.5 text-sm text-slate-500">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}
export function CardBody({ className, ...p }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("px-5 py-4", className)} {...p} />;
}

const badgeTones = {
  slate: "bg-slate-100 text-slate-700",
  green: "bg-emerald-100 text-emerald-800",
  amber: "bg-amber-100 text-amber-800",
  red: "bg-red-100 text-red-800",
  blue: "bg-brand-100 text-brand-700",
  violet: "bg-violet-100 text-violet-800",
};
export type Tone = keyof typeof badgeTones;
export function Badge({ tone = "slate", className, ...p }: HTMLAttributes<HTMLSpanElement> & { tone?: Tone }) {
  return <span className={cn("inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium", badgeTones[tone], className)} {...p} />;
}

const field =
  "w-full min-w-0 rounded-md border border-slate-300 bg-surface text-sm transition-colors placeholder:text-slate-500 focus-visible:border-brand-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/30 disabled:cursor-not-allowed disabled:opacity-60 aria-[invalid=true]:border-red-400";

/** Number boxes take digits only, plus one decimal point when the step allows fractions (and a minus sign only when
 *  the minimum is below zero): browsers otherwise let e, E, + and - be typed, pasted or dropped into them. */
function numberRules(p: InputHTMLAttributes<HTMLInputElement>) {
  const decimals = p.step === "any" || (p.step !== undefined && !Number.isInteger(Number(p.step)));
  const negative = p.min !== undefined && Number(p.min) < 0;
  const allowed = (ch: string) => /[0-9]/.test(ch) || (decimals && ch === ".") || (negative && ch === "-");
  const pattern = new RegExp("^" + (negative ? "-?" : "") + "[0-9]*" + (decimals ? "(\\.[0-9]*)?" : "") + "$");
  return { decimals, allowed, pattern };
}

export function Input({ className, ...p }: InputHTMLAttributes<HTMLInputElement>) {
  if (p.type !== "number") return <input className={cn(field, "h-9 px-3", className)} {...p} />;
  const { decimals, allowed, pattern } = numberRules(p);
  return (
    <input className={cn(field, "h-9 px-3", className)} inputMode={decimals ? "decimal" : "numeric"} {...p}
      onKeyDown={(e) => {
        if (e.key.length === 1 && !e.ctrlKey && !e.metaKey && !e.altKey && !allowed(e.key)) e.preventDefault();
        p.onKeyDown?.(e);
      }}
      onPaste={(e) => {
        if (!pattern.test(e.clipboardData.getData("text").trim())) e.preventDefault();
        p.onPaste?.(e);
      }}
      onDrop={(e) => { e.preventDefault(); p.onDrop?.(e); }} />
  );
}

/** A password field with a button that shows or hides what was typed. */
export function PasswordInput({ className, ...p }: Omit<InputHTMLAttributes<HTMLInputElement>, "type">) {
  const [visible, setVisible] = useState(false);
  return (
    <div className="relative">
      <input type={visible ? "text" : "password"} className={cn(field, "h-9 pl-3 pr-10", className)} {...p} />
      <button type="button" onClick={() => setVisible((v) => !v)} aria-label={visible ? "Hide password" : "Show password"}
        aria-pressed={visible} title={visible ? "Hide password" : "Show password"}
        className="absolute inset-y-0 right-0 flex w-9 items-center justify-center rounded-r-md text-slate-500 hover:text-slate-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500">
        {visible ? <EyeOff size={16} aria-hidden /> : <Eye size={16} aria-hidden />}
      </button>
    </div>
  );
}
export function Textarea({ className, ...p }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea className={cn(field, "px-3 py-2", className)} {...p} />;
}
export function Select({ className, ...p }: SelectHTMLAttributes<HTMLSelectElement>) {
  return <select className={cn(field, "h-9 w-auto px-2 pr-7", className)} {...p} />;
}

/** A labelled form control: the label is tied to the control for screen readers. */
export function Field({ label, hint, error, className, children }: { label: ReactNode; hint?: ReactNode; error?: string | null; className?: string; children: (id: string) => ReactNode }) {
  const id = useId();
  return (
    <div className={cn("space-y-1", className)} data-invalid={error ? "true" : undefined}>
      <label htmlFor={id} className="block text-sm font-medium text-slate-700">{label}</label>
      {children(id)}
      {error
        ? <p id={`${id}-error`} role="alert" className="text-xs font-medium text-red-600">{error}</p>
        : hint && <p className="text-xs text-slate-500">{hint}</p>}
    </div>
  );
}

export function Progress({ value, className, label }: { value: number; className?: string; label?: string }) {
  const v = Math.max(0, Math.min(1, Number.isFinite(value) ? value : 0));
  return (
    <div className={cn("h-2 w-full overflow-hidden rounded-full bg-slate-100", className)} role="progressbar"
         aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(v * 100)} aria-label={label}>
      <div className="h-full rounded-full bg-brand-500 transition-[width] duration-500" style={{ width: `${v * 100}%` }} />
    </div>
  );
}

export function Tabs<T extends string>({ tabs, value, onChange }: { tabs: { id: T; label: ReactNode }[]; value: T; onChange: (v: T) => void }) {
  return (
    <div className="inline-flex max-w-full overflow-x-auto rounded-lg bg-slate-100 p-1" role="tablist">
      {tabs.map((t) => (
        <button
          key={t.id}
          role="tab"
          aria-selected={value === t.id}
          onClick={() => onChange(t.id)}
          className={cn(
            "whitespace-nowrap rounded-md px-3 py-1.5 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500",
            value === t.id ? "bg-surface text-slate-900 shadow-sm" : "text-slate-600 hover:text-slate-900",
          )}
        >
          {t.label}
        </button>
      ))}
    </div>
  );
}

export function Stat({ label, value, hint, icon, loading }: { label: string; value: ReactNode; hint?: ReactNode; icon?: ReactNode; loading?: boolean }) {
  return (
    <Card className="px-5 py-4">
      <div className="flex items-center justify-between text-sm text-slate-500">
        {label}
        {icon && <span className="text-slate-500">{icon}</span>}
      </div>
      {loading ? <Skeleton className="mt-2 h-7 w-16" /> : <div className="mt-1 text-2xl font-semibold">{value}</div>}
      {hint && <div className="mt-1 text-xs text-slate-500">{hint}</div>}
    </Card>
  );
}

export function Empty({ children, icon, action }: { children: ReactNode; icon?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed border-slate-300 px-6 py-8 text-center text-sm text-slate-500">
      <span className="text-slate-500" aria-hidden>{icon ?? <Inbox size={22} />}</span>
      <div className="max-w-prose">{children}</div>
      {action}
    </div>
  );
}

export function ErrorNote({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  if (!error) return null;
  return (
    <div role="alert" className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
      <AlertTriangle size={16} className="mt-0.5 shrink-0" aria-hidden />
      <div className="min-w-0 flex-1 break-words">{errorMessage(error)}</div>
      {onRetry && (
        <button type="button" onClick={onRetry} className="flex shrink-0 items-center gap-1 rounded font-medium underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-400">
          <RotateCw size={14} aria-hidden /> Retry
        </button>
      )}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-md bg-slate-200/70", className)} aria-hidden />;
}

export function Spinner({ className, label = "Loading" }: { className?: string; label?: string }) {
  return <Loader2 className={cn("animate-spin", className)} size={16} aria-label={label} />;
}

/** Skeleton card stack shown while a page's first request is in flight. */
export function PageSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="space-y-4" aria-busy="true" aria-live="polite">
      <span className="sr-only">Loading…</span>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-24 rounded-xl" />)}
      </div>
      {Array.from({ length: rows }, (_, i) => <Skeleton key={i} className="h-40 rounded-xl" />)}
    </div>
  );
}

/**
 * Renders the three states of a request: first load (skeleton), failure (message + retry), data.
 * Later reloads keep the old data on screen instead of flashing a skeleton.
 */
export function LoadState<T>({ state, skeleton, children }: {
  state: { data: T | null; error: unknown; loading: boolean; reload: () => unknown };
  skeleton?: ReactNode;
  children: (data: T) => ReactNode;
}) {
  if (state.data != null) return <>{children(state.data)}</>;
  if (state.error) return <ErrorNote error={state.error} onRetry={() => void state.reload()} />;
  if (state.loading) return <>{skeleton ?? <PageSkeleton />}</>;
  return null;
}
