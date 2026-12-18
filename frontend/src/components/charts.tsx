import type { ReactNode } from "react";
import { BarChart3 } from "lucide-react";
import { useTheme } from "@/lib/theme";
import { pct } from "@/lib/utils";

/**
 * One chart style for the whole app (validated categorical palette, recessive grid and axes).
 * Categorical slots are used in this fixed order and follow the entity, never its rank.
 * Slots 1-3 pass the colour-vision checks for any pair; slots 2-3 sit below 3:1 contrast on white,
 * so multi-series charts carry value labels or a table.
 */
const SERIES_LIGHT = ["#257de0", "#f47230", "#00b894"] as const;
const SERIES_DARK = ["#338ced", "#e76624", "#00a888"] as const; // same hues re-stepped for the dark surface

/** Series colours for the current theme. Axis, grid and label colours follow the theme through CSS (index.css). */
export function useSeries(): readonly string[] {
  return useTheme().dark ? SERIES_DARK : SERIES_LIGHT;
}
export const STATUS = { good: "#0aac23", warning: "#fbb315", critical: "#dc3c3d", none: "#c2c2c2" } as const;

const TICK = { fontSize: 12 };
export const gridProps = { vertical: false } as const;
export const xAxisProps = { tick: TICK, tickLine: false, interval: 0 as const, tickMargin: 6 };
export const yAxisProps = { tick: TICK, tickLine: false, axisLine: false, width: 44 };
export const pctAxis = { ...yAxisProps, domain: [0, 1] as [number, number], ticks: [0, 0.25, 0.5, 0.75, 1], tickFormatter: (v: number) => pct(v) };
/** Rounded data end (4px), 2px gap between adjacent bars. */
export const barProps = { radius: [4, 4, 0, 0] as [number, number, number, number], maxBarSize: 44 };
export const barGap = { barGap: 2, barCategoryGap: "24%" };
export const tooltipProps = {
  cursor: { fill: "var(--chart-cursor)" },
  contentStyle: { borderRadius: 8, borderColor: "var(--color-slate-200)", background: "var(--color-surface)", color: "var(--color-slate-700)", fontSize: 12, boxShadow: "0 4px 12px rgba(15,23,42,0.12)" },
  labelStyle: { color: "var(--color-slate-900)", fontWeight: 600 },
};
export const pctTooltip = { ...tooltipProps, formatter: (v: number) => pct(v) };
// Legend text stays in the text colour; only the marker carries the series colour.
export const legendProps = {
  iconType: "circle" as const,
  iconSize: 8,
  wrapperStyle: { fontSize: 12, paddingTop: 8 },
  formatter: (value: string) => <span style={{ color: "var(--chart-ink)" }}>{value}</span>,
};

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
