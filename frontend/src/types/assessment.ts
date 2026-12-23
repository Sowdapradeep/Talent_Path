/** Independent assessments, verifications and the viva (backend/app/api/routes/assessment.py). */
import type { Spec } from "@/components/ProblemSpec";
import type { RunOut } from "@/components/RunPanel";
import type { Reteach } from "@/pages/CheckPage";
import type { PracticeProblem } from "@/types/studio";

/** Proctoring events of an assessment (assessment.integrity_summary). */
export type IntegritySummary = {
  total: number; counts: Record<string, number>; left_assessment: number; flagged: boolean;
  /** times the learner left during the independent assessment itself (the viva is not counted) */
  left_in_assessment?: number;
  /** leaving this many times ends the independent assessment */
  leave_limit?: number;
  /** the assessment was ended because the learner left too often */
  ended?: boolean;
};

export type Doubt = { item_id: string; concept_id: string; message: string; reply: string };

/** Set when the attempt is finished. With chatbot help it is a practice result with a re-teach (help_review.review). */
export type AssessmentResult = {
  score: number; per_problem: Record<string, number>; viva_submission_id: number | null; counted: boolean;
  /** "left_limit": ended by the proctor after the learner left the test too often */
  ended?: "left_limit";
  analysis?: string; strengths?: string[]; weaknesses?: string[]; reteach?: Reteach[]; help_used?: number;
};

export type AssessmentSession = {
  id: number; technology_id: string; status: string; mode: "assessment"; ai_assistance: string;
  doubts: Doubt[];
  problems: (PracticeProblem & { spec: Spec })[];
  submissions: Record<string, EarlierSubmission>;
  result: AssessmentResult | null;
  viva_id: number | null;
  integrity: IntegritySummary;
};

/** The result of an attempt that used the chatbot: a practice score with a review and re-teach. */
export type PracticeOutcome = AssessmentResult & {
  analysis: string; strengths: string[]; weaknesses: string[]; reteach: Reteach[]; help_used: number;
};

/** POST /api/assessments/{id}/finish */
export type FinishedAssessment = AssessmentSession & { result: AssessmentResult };

/** POST /api/assessments/{id}/submit: hidden tests show only passed or failed */
export type SubmitOut = { submission_id: number | null; run: RunOut; quality: { score: number } | null; score: number };
/** A problem submitted before this page was opened: only its totals are kept on the session. */
export type EarlierSubmission = { id: number; passed: number; total: number; score: number };

/** A verified (or not yet verified) skill (verification.report). */
export type Verification = {
  technology_id: string; technology: string; met: boolean; level: number; level_name: string; score: number;
  components: {
    values: Record<string, number | null>; weights: Record<string, number>; gates: Record<string, boolean>;
    [key: string]: unknown;
  };
  verified_concepts: string[]; remaining_weaknesses: string[]; verified_at: string;
  integrity: IntegritySummary | null;
};

// ---- viva ----

export type VivaRound = { round: string; name: string; about?: string; weight: number; score: number; questions: number; passed: boolean };
export type VivaSummary = { rounds: VivaRound[]; score: number; passed: boolean; pass_mark: number; round_min: number };
export type VivaProgress = {
  question: number; planned: number; round: string | null; round_name: string; round_about?: string; round_number: number | null; rounds: number;
  followups_used: number; followups_max: number;
};
export type VivaTurn = {
  role: "examiner" | "candidate" | "system"; text: string; kind?: string; round?: string;
  evaluation?: { score: number; matched: string[]; missing: string[]; note?: string };
};

export type Viva = {
  id: number; status: "open" | "completed" | string; score: number | null; assessment_id: number;
  problem_id: string; code: string; language: string;
  progress: VivaProgress | null; summary: VivaSummary | null; reteach: Reteach[];
  retakes_left: number; latest: boolean; current_question: string | null; transcript: VivaTurn[];
  planned_focus: string[]; integrity: IntegritySummary; fairness_note: string;
};

/** POST /api/viva/{id}/answer and /end: the verification is there once the viva is over. */
export type VivaStep = { done?: boolean; verification?: Verification | null };
