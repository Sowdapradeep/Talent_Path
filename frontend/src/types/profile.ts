/** Skill profile, personal analytics and the skill passport (core/profiling.py skill_profile, core/analytics.py,
 *  core/passport.py view and report). */
import type { CertificateRef } from "@/components/CertificatePicker";

export type ConceptScore = { concept_id: string; name: string; score: number; evidence_count: number };

export type SkillGrant = { id: number; technology_id: string; technology: string; level: number; reason: string; granted_at: string };

/** GET /api/me/skill-profile: claimed (self-reported), assessed (mastery from evidence) and verified skills. */
export type SkillProfile = {
  /** Skill levels an administrator granted by hand, with the reason: shown as granted, never as verified. */
  granted: SkillGrant[];
  claimed: { technology_id: string; level: number; note: string; certificate: CertificateRef | null }[];
  assessed: { technology_id: string; mastered: ConceptScore[]; partial: ConceptScore[]; not_understood: ConceptScore[] }[];
  verified: {
    technology_id: string; technology: string; met: boolean; level: number; score: number;
    /** note: set on synthetic sample records (seed.py) */
    components: { values?: Record<string, number | null>; note?: string; [key: string]: unknown } | null;
    verified_concepts: string[]; remaining_weaknesses: string[]; last_verified: string;
  }[];
  verification_history: { technology_id: string; met: boolean; level: number; score: number; at: string }[];
};

export type MasteryByTechnology = { technology_id: string; avg_mastery: number; concepts: number };

/** GET /api/analytics/me */
export type PersonalAnalytics = {
  concept_states: Record<string, number>;
  mastery_by_technology: MasteryByTechnology[];
  roadmap_progress: number | null;
  verified: { technology_id: string; level: number; met: boolean }[];
  activity_by_day: { date: string; events: number }[];
  weak_concepts: { concept_id: string; name: string; score: number }[];
};

/** analytics.workforce: what a manager sees about associates */
export type Workforce = {
  associates: number; on_bench: number;
  skill_distribution: { technology_id: string; name: string; by_level: Record<string, number>; total: number }[];
  demand_vs_supply: { technology_id: string; name: string; projects_requiring: number; verified_associates: number }[];
  skill_gaps: { technology_id: string; name: string; projects_requiring: number; verified_associates: number }[];
  clusters: Record<string, number>;
};

/** passport.report: the learner's own record on the Skills & learning tab */
export type LearningReport = {
  mastery: MasteryByTechnology[]; days: Record<string, number>; streak: number; skills: SkillProfile;
  readiness: number | null; gaps: string[]; hours: number; done: number; total: number; completed: number;
  daily: number; remaining: number;
};

/** One row of a passport section: field label -> value as typed */
export type PassportRow = Record<string, string>;

/** GET /api/passport/person/{id}. Field specs are "Label*:kind|..." strings (passport.spec). */
export type PassportView = {
  schema: Record<string, string>; multiple: string[]; data: Record<string, PassportRow[]>; revision: number;
  editable: string[]; email_verified: boolean; bench: number | null;
  /** mentor or manager review of Education and Credentials: reviewer id and day */
  reviews: Record<string, { by: number; date: string }>;
  /** only on your own passport */
  factor?: boolean; missing?: string[]; completion?: number;
  report?: LearningReport;
  workforce?: Workforce; projects?: string[]; team_ready?: number | null;
  classroom?: { students: number; ready: number; mastery: number | null; completion: number | null };
};
