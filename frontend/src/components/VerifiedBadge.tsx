/** "Verified by TalentPath" badge for one verified skill (for example Python, L3 Practitioner).
 *  It is drawn only from a real verification record (a passed proctored assessment plus a voice viva).
 *  Demo seed records are drawn as a SAMPLE badge, so sample data can never pass for a real verification. */
import { BadgeCheck, ShieldCheck } from "lucide-react";
import { levelName } from "@/lib/api";
import { formatDate } from "@/lib/dates";
import { cn } from "@/lib/utils";
import { type BadgeSkill, type GrantedSkill, badgeSkills, isSampleVerification } from "@/lib/verifiedBadge";

export function VerifiedBadge({ skill, className }: { skill: BadgeSkill; className?: string }) {
  const sample = isSampleVerification(skill);
  const status = sample ? "Sample" : "Verified";
  return (
    <figure
      role="img"
      aria-label={`${status} by TalentPath: ${skill.technology}, level ${skill.level} ${levelName[skill.level] ?? ""}${sample ? " (sample data, not a real verification)" : ""}`}
      data-testid="verified-badge"
      className={cn(
        "relative flex w-52 flex-col items-center overflow-hidden rounded-2xl border bg-surface px-4 pb-4 pt-3 text-center shadow-sm transition-transform duration-200 hover:-translate-y-0.5 hover:shadow-md",
        sample ? "border-dashed border-amber-400" : "border-emerald-300",
        className,
      )}
    >
      <div className="flex items-center gap-1.5" aria-hidden>
        <img src="/logo-mark.png" alt="" className="h-5 w-5 object-contain" />
        <span className="font-logo text-sm font-bold text-[#6E1F6F] dark:text-[#E7B6E8]">TalentPath</span>
      </div>
      <div
        aria-hidden
        className={cn(
          "mt-3 flex h-14 w-14 items-center justify-center rounded-full ring-4",
          sample ? "bg-amber-100 text-amber-700 ring-amber-50" : "bg-emerald-100 text-emerald-700 ring-emerald-50",
        )}
      >
        <ShieldCheck size={30} strokeWidth={2.2} />
      </div>
      <div className={cn("mt-2 text-[11px] font-bold uppercase tracking-[0.18em]", sample ? "text-amber-700" : "text-emerald-700")} aria-hidden>
        {status}
      </div>
      <div className="mt-0.5 text-lg font-semibold leading-tight text-slate-900" aria-hidden>{skill.technology}</div>
      <div className="mt-1 text-xs font-medium text-slate-600" aria-hidden>L{skill.level} · {levelName[skill.level]}</div>
      <figcaption className="mt-2 text-[11px] text-slate-500">
        {sample ? "Sample data · not a real verification" : `Assessment + voice viva · ${formatDate(skill.last_verified)}`}
      </figcaption>
    </figure>
  );
}

/** A skill level an administrator granted by hand: violet, says "Granted" and shows the reason, never "Verified". */
export function GrantedBadge({ grant, className }: { grant: GrantedSkill; className?: string }) {
  return (
    <figure
      role="img"
      aria-label={`Granted by a TalentPath administrator: ${grant.technology}, level ${grant.level} ${levelName[grant.level] ?? ""}. Reason: ${grant.reason}`}
      data-testid="granted-badge"
      className={cn(
        "relative flex w-52 flex-col items-center overflow-hidden rounded-2xl border border-violet-300 bg-surface px-4 pb-4 pt-3 text-center shadow-sm transition-transform duration-200 hover:-translate-y-0.5 hover:shadow-md",
        className,
      )}
    >
      <div className="flex items-center gap-1.5" aria-hidden>
        <img src="/logo-mark.png" alt="" className="h-5 w-5 object-contain" />
        <span className="font-logo text-sm font-bold text-[#6E1F6F] dark:text-[#E7B6E8]">TalentPath</span>
      </div>
      <div aria-hidden className="mt-3 flex h-14 w-14 items-center justify-center rounded-full bg-violet-100 text-violet-700 ring-4 ring-violet-50">
        <BadgeCheck size={30} strokeWidth={2.2} />
      </div>
      <div className="mt-2 text-[11px] font-bold uppercase tracking-[0.18em] text-violet-700" aria-hidden>Granted</div>
      <div className="mt-0.5 text-lg font-semibold leading-tight text-slate-900" aria-hidden>{grant.technology}</div>
      <div className="mt-1 text-xs font-medium text-slate-600" aria-hidden>L{grant.level} · {levelName[grant.level]}</div>
      <figcaption className="mt-2 text-[11px] text-slate-500">
        By administrator · {formatDate(grant.granted_at)}
        <span className="mt-0.5 block line-clamp-2 italic" title={grant.reason}>{grant.reason}</span>
      </figcaption>
    </figure>
  );
}

/** A row of badges: one for each verification that was met, then each administrator grant; nothing when there are none. */
export function VerifiedBadges({ verified, granted = [] }: { verified: BadgeSkill[]; granted?: GrantedSkill[] }) {
  const earned = badgeSkills(verified);
  if (earned.length === 0 && granted.length === 0) return null;
  return (
    <div className="flex flex-wrap gap-4" data-testid="verified-badges">
      {earned.map((v) => <VerifiedBadge key={v.technology_id} skill={v} />)}
      {granted.map((g) => <GrantedBadge key={g.id} grant={g} />)}
    </div>
  );
}
