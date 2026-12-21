import { cn } from "@/lib/utils";

export function initials(name: string) {
  return name.split(/\s+/).filter((w) => /^\p{L}/u.test(w)).slice(0, 2).map((w) => w[0]!.toUpperCase()).join("") || "?";
}

/** A profile picture, or the person's initials when there is none. Decorative: the name is always shown next to it. */
export function Avatar({ name, src, className }: { name: string; src?: string | null; className?: string }) {
  return src ? (
    <img src={src} alt="" aria-hidden className={cn("shrink-0 rounded-full object-cover", className)} data-testid="avatar-image" />
  ) : (
    <div aria-hidden className={cn("flex shrink-0 items-center justify-center rounded-full bg-brand-100 font-semibold text-brand-700", className)}>
      {initials(name)}
    </div>
  );
}
