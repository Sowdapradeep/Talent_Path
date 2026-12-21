/** College monitoring and manager screens (backend/app/api/routes/mentor.py, manager.py, core/analytics.py,
 *  core/talent_selection.py). */
import type { PersonalAnalytics, SkillProfile } from "@/types/profile";

/** analytics.student_summary: one row of a student (or associate) list */
export type StudentSummary = {
  user_id: number; name: string; department: string | null; year: number | null; college_id: number | null;
  career_goal: string | null; avg_mastery: number | null; mastered_concepts: number; weak_concepts: number;
  verified: { technology_id: string; level: number }[];
  roadmap_progress: number | null; open_escalations: number; needs_guidance: boolean; is_synthetic: boolean;
  last_login: string | null;
};

/** GET /api/college/students/{id} and /api/manager/associates/{id} */
export type LearnerDetail = { summary: StudentSummary; profile: SkillProfile; analytics: PersonalAnalytics };

/** GET /api/college/analytics/{id} */
export type CollegeAnalytics = {
  college: { id: number; name: string; city: string; is_synthetic: boolean };
  students: number; avg_mastery: number | null; campus_to_corporate_ready: number;
  departments: { department: string; students: number; avg_mastery: number | null; verified_students: number }[];
  technology_mastery: { technology_id: string; avg_mastery: number }[];
  verified_by_technology: { technology_id: string; students: number; avg_level: number }[];
  needs_guidance: StudentSummary[]; top_students: StudentSummary[];
};

/** GET /api/college/escalations: the Coach Agent asked a mentor to help a student with a topic */
export type Escalation = {
  id: number; student_id: number; student: string; concept_id: string; concept: string; reason: string;
  evidence_count: number; status: string; feedback: string | null; created_at: string;
};

export type ManagedCollege = { id: number; name: string; city: string };

/** GET /api/manager/colleges/compare */
export type CollegeComparison = {
  college_id: number; name: string; students: number; avg_mastery: number | null; ready: number; needs_guidance: number;
};

/** GET /api/manager/associates */
export type AssociateSummary = StudentSummary & {
  employee_id: string | null; skill_cluster: string | null; resource_status: string; bench_days: number | null;
  available_from: string | null; current_project: string | null; current_location: string | null;
};

export type Project = {
  id: number; name: string; role_id: string | null; start_date: string; duration_weeks: number; location: string;
  headcount: number; selected_user_ids: number[];
  requirements: { technology_id: string; required_level: number }[];
};

/** GET /api/manager/projects/{id}/candidates: ranked by verified competencies, availability and location */
export type Candidate = {
  user_id: number; name: string; employee_id: string | null; skill_cluster: string | null;
  requirements_met: number; requirements_total: number; coverage: number;
  available: boolean; location_fit: boolean; bench_days: number | null;
  requirements: {
    technology_id: string; required_level: number; verified_level: number; met: boolean; verified_at: string | null;
    claimed_level_unverified: number; learning_in_progress: boolean; remaining_weaknesses: string[];
  }[];
  missing: string[]; explanation: string[]; is_synthetic: boolean;
};
export type Candidates = { project: Project; candidates: Candidate[]; note: string };
