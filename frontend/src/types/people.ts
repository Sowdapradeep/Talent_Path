/** People and profiles (backend/app/core/accounts.py person_out, people_profile.profile, learner_progress.for_mentor). */
import type { Role } from "@/lib/api";
import type { CertificateRef } from "@/components/CertificatePicker";

/** GET /api/me/claims (profiling.claims_out): self-reported levels decide what to assess, never what is verified. */
export type Claim = {
  technology_id: string; level: number; source: "self" | "certificate" | "experience";
  certificate?: CertificateRef | null;
};

export type PersonSummary = {
  id: number; name: string; email: string; role: Role; college_id: number | null; manager_college_ids: number[];
  disabled: boolean; is_synthetic: boolean; last_login: string | null;
};

export type TopicPointer = { concept_id: string; name: string; technology: string | null };

export type PracticeWeek = { week_start: string; accuracy: number | null; answers: number };

/** What a mentor follows up on for a student or associate. */
export type LearnerProgress = {
  activity: {
    last_login: string | null; last_seen: string | null; last_practice: string | null;
    last_practised: TopicPointer | null;
    current_module: { title: string; phase: string; kind: string; topic: TopicPointer | null } | null;
  };
  stage: { stage: string; detail: string; goal: string | null; done: number | null; total: number | null };
  mistakes: {
    concept_id: string; topic: string; technology: string | null; mistakes: number; attempts: number; kind: string;
    last: string | null; now_mastered: boolean;
  }[];
  /** first and latest are the first and latest weeks with scored answers; only set when there are two such weeks */
  improvement: { weeks: PracticeWeek[] } & (
    | { enough: false; first: null; latest: null; change: null }
    | { enough: true; first: PracticeWeek & { accuracy: number }; latest: PracticeWeek & { accuracy: number }; change: number }
  );
};

/** Optional "about" fields: only the ones that are filled in are sent. */
export type About = {
  daily_learning_hours?: number; department?: string; year_of_study?: number; employee_id?: string;
  experience_years?: number; skill_cluster?: string; current_project?: string; current_location?: string;
  permanent_location?: string; career_goal?: string; interests?: string[]; certifications?: string[];
};

/** GET /api/people/{id} */
export type PersonProfile = {
  person: PersonSummary & { role_title: string; college: string | null; avatar: string | null };
  about: About;
  account: {
    joined: string | null; invited_as: string | null; invited_by_role: string | null; privacy_accepted: string | null;
    privacy_version: string | null; last_active: string | null; open_queries: number;
  };
  learning?: {
    goals: { label: string; status: string; started: string | null }[];
    roadmap_progress: number | null; avg_mastery: number | null; mastered_concepts: number;
    weak_concepts: number; open_escalations: number;
    claimed: { technology_id: string; level: number; note: string; certificate: CertificateRef | null }[];
    verified: { technology: string; level: number; met: boolean; score: number; when: string }[];
    weak_topics: { concept_id: string; name: string; score: number }[];
  };
  progress?: LearnerProgress;
  mentor?: { students: number; open_escalations: number };
  manager?: { colleges: string[]; mentors: number };
  admin?: { people: Record<string, number>; colleges: number; open_invites: number; invites_sent: number; open_queries: number };
};
