import type { ReactNode } from "react";
import { Card } from "@/components/ui/primitives";

/** The centred card used by the screens a person sees before signing in. */
export function AuthShell({ title, subtitle, children }: { title: string; subtitle?: ReactNode; children: ReactNode }) {
  return (
    <div className="flex min-h-full items-center justify-center bg-gradient-to-br from-brand-50 to-surface p-4 sm:p-6">
      <Card className="w-full max-w-md p-6 sm:p-8">
        <div className="mb-4 flex items-center gap-2">
          <img src="/logo-mark.png" alt="" aria-hidden className="size-8 object-contain" />
          <span className="font-logo text-lg font-bold text-brand-700">TalentPath</span>
        </div>
        <h1 className="font-heading text-2xl font-bold text-brand-700">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
        <div className="mt-6">{children}</div>
      </Card>
    </div>
  );
}
