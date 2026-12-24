/** Rules for the "Verified by TalentPath" badge: which verifications earn one, and which are demo sample records. */

export type BadgeSkill = {
  technology_id: string;
  technology: string;
  level: number;
  met: boolean;
  last_verified: string;
  components?: { note?: string; [key: string]: unknown } | null;
};

/** A skill level an administrator granted by hand, with the reason. */
export type GrantedSkill = { id: number; technology_id: string; technology: string; level: number; reason: string; granted_at: string };

/** True for demo seed records, which carry a 'SYNTHETIC' note instead of real evidence. */
export function isSampleVerification(v: Pick<BadgeSkill, "components">): boolean {
  return Boolean(v.components?.note?.toUpperCase().startsWith("SYNTHETIC"));
}

/** Only verifications that were met earn a badge. */
export function badgeSkills<T extends BadgeSkill>(verified: T[]): T[] {
  return verified.filter((v) => v.met);
}
