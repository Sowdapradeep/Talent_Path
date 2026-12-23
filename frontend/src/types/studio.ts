/** GET /api/studio/context and the Studio's run endpoints (backend/app/core/studio.py, section_pack.py). */
import type { RunOut } from "@/components/RunPanel";

export type MasteryState = string; // "unknown" | "learning" | "weak" | "mastered" ... as set by core/mastery.py

/** A practice problem as the learner sees it: hidden tests removed, only their count kept (catalog.public_problem). */
export type PracticeProblem = {
  id: string; tech: string; language: string; pool: string; difficulty: number; concepts: string[];
  title: string; statement: string; starter: string;
  tests: { input: string; output: string; explanation?: string }[];
  hidden_test_count: number;
  input_format?: string; output_format?: string; constraints?: string[]; edge_cases?: string[]; follow_up?: string;
  /** assessment problems fetched from Exercism, or stack projects written by TalentPath: origin and licence */
  source?: "exercism" | "project"; source_url?: string; license?: string;
  /** a stack project's files (backend core/projects): the learner edits all but the read-only ones */
  files?: ProjectFile[]; tier?: number; domain?: string;
};

export type ProjectFile = { name: string; language: string; starter: string; readonly?: boolean };

/** A quick-check question (assessment.public_item). */
export type QuizItem = {
  id: string; concept: string; type: string; difficulty: number; prompt: string; options: string[]; generated: boolean;
};

export type LessonTask = {
  kind: "exercise" | "scratch" | "write" | "quiz";
  title: string; statement: string; steps: string[];
  problem_id?: string; solved?: boolean; expected?: string; language?: string;
};

/** a curated lesson step (data/lessons.json): code lines are joined into one string by the server */
export type LessonSection = { heading: string; body: string; code: string | null; output?: string | null; notes?: string[] };

export type Lesson = {
  objective: string; why: string | null; theory: string; analogy: string | null; key_points: string[];
  /** null on theory-only topics (no editor) */
  example: { code: string; language: string | null } | null;
  trace: string | null; watch_out: string[]; task: LessonTask;
  intro: string | null; sections: LessonSection[]; code_language: string | null;
};

export type TopicRef = { id: string; name: string };
export type ResourceRef = { concept_id: string; name: string; technology: string | null; summary: string; why: string };

export type Intervention = {
  id: number; strategy: string; explanation: string; exercise_id: string | null; reasons: string[];
  status: string; created_at: string;
};

export type SectionTopic = { id: string; name: string; why: string | null; key_idea: string; mastery: MasteryState };

export type StudioContext = {
  learner: { name: string };
  lesson: Lesson;
  mode: "assessment" | "learning";
  concept: {
    id: string; name: string; notes: string; technology_id: string; difficulty: number; technology_name: string;
    /** the editor language; null for theory-only technologies */
    language: string | null; practice_language: string | null; starter: string | null; why: string | null;
  };
  sequence: {
    source: "roadmap" | "technology"; position: number; total: number;
    previous: TopicRef | null; next: TopicRef | null; roadmap_progress: number | null;
    /** On a roadmap the next topic opens only after this topic's check (and a section's checkpoint) is passed. */
    next_locked?: boolean; next_locked_reason?: string | null;
  };
  problem: PracticeProblem | null;
  last_submission: { id: number; code: string; result: RunOut | null; passed: number; total: number } | null;
  mastery: { score: number; state: MasteryState; evidence_count: number };
  history: { author: string; content: string }[];
  /** The tutor teaches in short steps: how many it has given, of how many. */
  lesson_progress?: { shown: number; of: number };
  interventions: Intervention[];
  practice: PracticeProblem[];
  quiz: QuizItem[];
  resources: { key_points: string[]; builds_on: ResourceRef[]; leads_to: ResourceRef[]; related: ResourceRef[] };
  hints_used: number;
  section: { number: number; of: number; phase: string; topics: SectionTopic[] } | null;
  roadmap_topics: (TopicRef & { section: number; phase: string; state: MasteryState; key_idea: string; why: string | null })[];
  other_technologies: string[];
  progress_note: string[];
};

/** POST /api/studio/run */
export type PracticeRun = { submission_id: number; run: RunOut; concepts: string[] };

/** POST /api/studio/scratch: a free run in the terminal, not graded */
export type ScratchRun = {
  language: string; stdout: string; stderr: string; exit_code: number; timed_out: boolean; error_type: string | null;
};
