import type { ReactNode } from "react";
import { BarChart3 } from "lucide-react";
import { TICK, wrapLabel } from "./chartOptions";

/** X-axis tick for long names (colleges, projects): wraps onto two lines so neighbouring names never overlap. */
export function WrappedTick({ x = 0, y = 0, payload }: { x?: number; y?: number; payload?: { value?: unknown } }) {
  const lines = wrapLabel(String(payload?.value ?? ""));
  return (
    <text x={x} y={y} textAnchor="middle" fontSize={TICK.fontSize} className="recharts-cartesian-axis-tick-value">
      <title>{String(payload?.value ?? "")}</title>
      {lines.map((l, i) => <tspan key={i} x={x} dy={i === 0 ? "0.9em" : "1.2em"}>{l}</tspan>)}
    </text>
  );
}

/** Chart area that tells screen readers what it shows, with a fallback when there is no data. */
export function ChartFrame({ label, empty, height = "h-64", children }: { label: string; empty?: boolean; height?: string; children: ReactNode }) {
  // An empty chart is a short note, not a tall blank box.
  if (empty) {
    return (
      <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed border-slate-300 px-6 py-8 text-center text-sm text-slate-500">
        <BarChart3 size={22} className="text-slate-500" aria-hidden />
        No data to show yet.
      </div>
    );
  }
  return <div className={height} role="img" aria-label={label}>{children}</div>;
}
