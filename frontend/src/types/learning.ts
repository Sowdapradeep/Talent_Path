import type { Spec } from "@/components/ProblemSpec";
import type { RunOut } from "@/components/RunPanel";

/** Goals and recommendations (backend/app/api/routes/learning.py goal_out, core/recommendation.py). */

export type Goal = {
  id: number; entry_option: "role" | "technology" | "recommendation"; role_id: string | null; label: string | null;
  technology_ids: string[]; required_levels: Record<string, number>; required_concepts: number;
  diagnostic: { session_id: number; status: string } | null;
};

/** POST /api/goals: existing is true when that goal was already in progress (nothing new is started). */
export type CreatedGoal = Goal & { existing: boolean };

export type TechnologyRecommendation = {
  technology_id: string; name: string; category: string; score: number; components: Record<string, number>;
  reasons: string[]; builds_on: string[]; estimated_hours: number; estimated_days_at_your_pace: number;
};

export type RoleRecommendation = {
  role_id: string; name: string; score: number; components: Record<string, number>; reasons: string[];
  technologies_known: string[]; technologies_to_learn: string[];
};

/** GET /api/recommendations: related knowledge makes learning easier; it is not verified competency. */
export type Recommendations = {
  basis: { known_technologies: string[]; interests: string[]; career_goal: string | null; daily_learning_hours: number; note: string;
    /** no interests and no career goal yet: nothing is recommended until the learner adds some */
    needs_interests?: boolean };
  technologies: TechnologyRecommendation[];
  roles: RoleRecommendation[];
};

/** A diagnostic question (assessment.current_item). Coding questions carry their problem fields; spec is only
 *  read when present: the server does not send it for diagnostic items (see FRONTEND_CODE_QUALITY_REPORT.md). */
export type DiagnosticItem = {
  id: string; concept: string; type: string; difficulty: number; prompt: string; options: string[]; generated: boolean;
  tech: string; tech_name: string; concept_name: string; level: string; claimed: string;
  title?: string; language?: string; starter?: string; examples?: { input: string; output: string }[];
  input_format?: string; output_format?: string; constraints?: string[]; hidden_tests?: number;
  spec?: Spec;
};

export type DiagnosticResult = {
  answered: number; correct: number; score: number;
  concepts: { mastered: string[]; partial: string[]; not_understood: string[]; not_assessed: string[] };
  names: Record<string, string>;
};

/** GET /api/diagnostic/{id} */
export type DiagnosticState = {
  id: number; goal_id: number | null; status: string; item: DiagnosticItem | null;
  progress: { answered: number; max_items: number }; result: DiagnosticResult | null;
};

export type DiagnosticFeedback = { correct: boolean; skipped: boolean; explanation: string; run?: RunOut };

/** POST /api/diagnostic/{id}/answer */
export type DiagnosticAnswer =
  | { feedback: DiagnosticFeedback; done: true; result: DiagnosticResult }
  | { feedback: DiagnosticFeedback; done: false; next: DiagnosticItem | null; progress: { answered: number; max_items: number } };

// ---- roadmaps (core/roadmap.py to_dict) ----

export type RoadmapItem = {
  id: number; position: number; phase: string; kind: string; concept_id: string | null; technology_id: string | null;
  title: string; est_hours: number; date: string; week: number; status: string; reason: string;
  section?: number | null; locked?: boolean;
};

export type Roadmap = {
  id: number; goal_id: number; goal: { id: number; label: string; entry_option: string }; version: number;
  start_date: string; daily_hours: number; deadline: string | null; notes: string[];
  progress: { done: number; total: number; ratio: number }; slip_days: number; items: RoadmapItem[];
};

export type ConceptGap = {
  concept_id: string; name: string; technology_id: string; difficulty: number; state: string; score: number | null;
  reason: string; is_prerequisite_outside_goal: boolean; evidence_ids: number[];
};

/** GET /api/goals/{id}/gaps (gap_analysis.analyze) */
export type GapAnalysis = {
  goal_id: number;
  technologies: {
    technology_id: string; name: string; required_level: number; required_concepts: number; mastered_concepts: number;
    coverage: number; status: "covered" | "gap";
  }[];
  concept_gaps: ConceptGap[];
  missing_prerequisites: ConceptGap[];
  summary: { required_concepts: number; gap_concepts: number; covered_technologies: string[] };
};

// ---- agent activity (administrators) ----

/** GET /a2a/agents: one A2A agent card per agent (agents/a2a.py AgentCard; skills left out here) */
export type AgentCard = { name: string; description: string; url: string; version: string; subscribes: string[]; emits: string[] };

/** GET /api/agent-activity */
export type AgentEvent = {
  topic: string; source: string; payload: Record<string, unknown>; at: string;
  user: { id: number; name: string; role: string } | null;
};
