import { TUTOR } from "@/lib/brand";
// Plain-language text for agent events (A2A topics), shared by notifications and the dashboard.

const TOPIC_TEXT: Record<string, (p: Record<string, unknown>) => string> = {
  "goal.selected": () => "You chose a learning goal",
  "diagnostic.ready": () => "Assessment Agent prepared your diagnostic assessment",
  "diagnostic.completed": () => "You finished the diagnostic assessment",
  "profile.updated": () => "Your skill profile was updated",
  "profile.assessed": () => "Skill Profiling Agent assessed your concept mastery",
  "gap.analyzed": () => "Role and Gap Analysis Agent worked out your skill gaps",
  "schedule.slipped": (p) => `Coach Agent noticed you are behind plan${p.slip_days ? ` (${p.slip_days} days)` : ""}`,
  "intervention.requested": (p) => `Coach Agent asked the Tutor for another way to teach ${p.concept_id ?? "a concept"}`,
  "code.executed": () => "You ran your code in the Learning Studio",
  "tutor.asked": () => `You asked ${TUTOR}, the AI tutor`,
  "hint.requested": () => "You asked for a hint",
  "quiz.answered": () => "You answered a quick check",
  "assessment.finished": () => "You finished an independent assessment",
  "viva.completed": () => "You completed a viva",
  "project.created": () => "A new project requirement was created",
  "recommendation.requested": () => "You asked for recommendations",
  "roadmap.tick": () => "Daily roadmap check",
  "roadmap.created": () => "Learning Path Agent created your personalised roadmap",
  "roadmap.modified": (p) =>
    p.why === "curriculum"
      ? "Curriculum Agent extended your roadmap: Foundations to Master class, every topic reviewed"
      : `Learning Path Agent updated your roadmap (${String(p.why ?? "").replaceAll("_", " ")})`,
  "weakness.detected": (p) => `Coach Agent noticed you are struggling with ${p.concept_id ?? "a concept"}`,
  "exercise.generated": (p) => `Tutor Agent prepared a new explanation and exercise for ${p.concept_id}`,
  "mentor.escalated": () => "Coach Agent asked your college mentor to help",
  "viva.ready": () => "Assessment Agent prepared your code-specific viva",
  "competency.verified": (p) => `Competency verified: ${p.technology_id} (level ${p.level})`,
  "competency.not_met": (p) => `Not yet verified: ${p.technology_id}. Targeted retraining added.`,
  "candidates.ranked": () => "Role and Gap Analysis Agent ranked candidates for your project",
  "recommendations.ready": () => "New recommendations are ready",
  "chat.message": (p) => `New message from ${String(p.from_name ?? "someone")}`,
  "message.received": (p) => `New announcement from ${String(p.from_name ?? "someone")}`,
  "query.new": (p) => `New query from a ${String(p.from_role ?? "user")}: ${String(p.subject ?? "")}`,
  "query.reply": (p) => p.from_role === "admin" ? `The TalentPath team replied: ${String(p.subject ?? "")}`
    : `New message on a query: ${String(p.subject ?? "")}`,
};

export function describeEvent(topic: string, payload: Record<string, unknown> = {}): string {
  const text = TOPIC_TEXT[topic];
  if (text) return text(payload);
  const words = topic.replaceAll(".", " ").replaceAll("_", " ");
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** Where a notification comes from, in the user's words (the bell shows only what people send or ask). */
export function noticeSource(topic: string): string {
  if (topic.startsWith("query.")) return "Help desk";
  if (topic === "mentor.escalated") return "Mentor request";
  return "Messages";
}

export function agentName(source: string): string {
  const s = source.replaceAll("_", " ").replace(/ agent$/i, "");
  return `${s.charAt(0).toUpperCase()}${s.slice(1)} agent`;
}

const UNITS: [Intl.RelativeTimeFormatUnit, number][] = [["day", 86_400], ["hour", 3_600], ["minute", 60]];
const rtf = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });

export function timeAgo(iso: string | undefined): string {
  if (!iso) return "";
  const t = Date.parse(iso.endsWith("Z") || iso.includes("+") ? iso : `${iso}Z`);
  if (Number.isNaN(t)) return "";
  const secs = Math.round((t - Date.now()) / 1000);
  for (const [unit, size] of UNITS) {
    if (Math.abs(secs) >= size) return rtf.format(Math.round(secs / size), unit);
  }
  return "just now";
}
