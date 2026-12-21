/** Studio: the Learn & practise panel (lesson, practice problems, quick-check quiz and resources). */
import { useState } from "react";
import { Link } from "react-router-dom";
import { ChevronRight, CircleCheck, CircleX, Code2, Lightbulb, Sparkles } from "lucide-react";
import { useToast } from "@/components/toast";
import { QuestionText } from "@/components/QuestionText";
import { Button } from "@/components/ui/button";
import { Badge, Tabs, type Tone } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import { cn, pct } from "@/lib/utils";
import { Markdown } from "./Markdown";
import type { Intervention, PracticeProblem, QuizItem, ResourceRef, StudioContext } from "@/types/studio";
import { PanelCard } from "./PanelCard";

type LearnTab = "learn" | "practice" | "quiz" | "resources";

/** The Learn tab: theory first (objective, explanation, key points, worked example, watch-outs), then the task in the editor. */
function Lesson({ ctx, problem, onOpen, onQuiz }: { ctx: StudioContext; problem: PracticeProblem | null; onOpen: (p: PracticeProblem) => void; onQuiz: () => void }) {
  const l = ctx.lesson;
  if (!l) return null;
  const task = l.task;
  const exercise = task.kind === "exercise" ? ctx.practice.find((p) => p.id === task.problem_id) : null;
  const exampleLanguage = l.example?.language ?? "";
  const fence = ["javascript", "java"].includes(exampleLanguage) ? exampleLanguage : "python";
  return (
    <>
      {l.why && (
        <section className="rounded-lg border border-violet-200 bg-violet-50 px-3 py-2" data-testid="lesson-why">
          <h3 className="mb-1 font-semibold text-violet-900">Why we use it</h3>
          <p className="text-violet-900">{l.why}</p>
        </section>
      )}
      <section>
        <h3 className="mb-1 font-semibold">What you will learn</h3>
        <p>{l.objective}</p>
      </section>
      <section className="space-y-2">
        <h3 className="font-semibold">Theory</h3>
        {l.intro && <p className="leading-relaxed text-slate-700">{l.intro}</p>}
        {l.analogy && <Markdown text={l.analogy} />}
        <p className="leading-relaxed text-slate-700">{l.theory}</p>
      </section>
      {l.sections?.length > 0 && (
        <section className="space-y-3" data-testid="lesson-steps">
          <h3 className="font-semibold">Step by step ({l.sections.length} steps)</h3>
          {l.sections.map((s, i) => (
            <details key={s.heading} open={i === 0} className="rounded-lg border border-slate-200 px-3 py-2">
              <summary className="cursor-pointer font-medium">{s.heading}</summary>
              <div className="mt-2 space-y-2">
                <Markdown text={s.body} />
                {s.code && <Markdown text={"```" + (l.code_language ?? "") + "\n" + s.code + "\n```"} />}
                {s.output && (
                  <div>
                    <div className="text-xs font-medium text-slate-500">Output</div>
                    <pre className="whitespace-pre-wrap rounded-md bg-slate-100 px-3 py-2 font-mono text-xs text-slate-800">{s.output}</pre>
                  </div>
                )}
                {s.notes && s.notes.length > 0 && <Markdown text={s.notes.map((n) => "- " + n).join("\n")} />}
              </div>
            </details>
          ))}
        </section>
      )}
      {l.key_points.length > 0 && (
        <section>
          <h3 className="mb-1 font-semibold">Key points</h3>
          <ul className="list-disc space-y-1 pl-5 text-slate-700">{l.key_points.map((k: string) => <li key={k}>{k}</li>)}</ul>
        </section>
      )}
      {l.example && (
        <section>
          <h3 className="mb-1 font-semibold">Worked example</h3>
          <Markdown text={"```" + fence + "\n" + l.example.code.trim() + "\n```"} />
          {l.trace && (
            <details className="mt-2 rounded-md border border-slate-200 px-3 py-2">
              <summary className="cursor-pointer text-xs font-medium text-slate-600">Step by step</summary>
              <pre className="mt-2 whitespace-pre-wrap font-mono text-xs text-slate-700">{l.trace}</pre>
            </details>
          )}
        </section>
      )}
      {l.watch_out.length > 0 && (
        <section className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2">
          <h3 className="mb-1 font-semibold text-amber-900">Watch out</h3>
          <ul className="list-disc space-y-1 pl-5 text-amber-900">{l.watch_out.map((w: string) => <li key={w}>{w}</li>)}</ul>
        </section>
      )}
      <section className="rounded-lg border border-brand-200 bg-brand-50/60 p-3" data-testid="lesson-task">
        <h3 className="mb-1 flex items-center gap-2 font-semibold text-brand-800"><Code2 size={15} /> {task.kind === "write" ? "Your task: write it yourself" : "Your task in the editor"}</h3>
        <div className="font-medium">{task.title}{task.solved && <Badge tone="green" className="ml-2">solved</Badge>}</div>
        <QuestionText text={task.statement} />
        {task.expected && (
          <div className="mt-2">
            <div className="text-xs font-medium text-slate-500">Expected output</div>
            <pre className="whitespace-pre-wrap rounded-md border border-slate-200 bg-surface px-3 py-2 font-mono text-xs text-slate-800">{task.expected}</pre>
          </div>
        )}
        <ol className="mt-2 list-decimal space-y-1 pl-5 text-slate-700">{task.steps.map((s: string) => <li key={s}>{s}</li>)}</ol>
        <div className="mt-3 flex flex-wrap gap-2">
          {exercise && problem?.id !== exercise.id && <Button size="sm" onClick={() => onOpen(exercise)} data-testid="open-task">Open this exercise in the editor</Button>}
          {exercise && problem?.id === exercise.id && <Badge tone="blue">Open in the editor</Badge>}
          <Button size="sm" variant="outline" onClick={onQuiz}>Quick check</Button>
        </div>
      </section>
    </>
  );
}

const QUIZ_ROUND = 5;
const shuffled = <T,>(xs: T[]) => { const a = [...xs]; for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
type QuizQ = { item: QuizItem; order: number[] };  // order[k] = original index of the option shown in place k

/** A quiz round: up to 5 questions from the topic's pool, preferring ones not asked last round; options shuffled. */
function makeRound(pool: QuizItem[], lastAsked: Set<string>): QuizQ[] {
  const fresh = shuffled(pool.filter((q) => !lastAsked.has(q.id)));
  const seen = shuffled(pool.filter((q) => lastAsked.has(q.id)));
  return [...fresh, ...seen].slice(0, QUIZ_ROUND).map((item) => ({ item, order: shuffled(item.options.map((_: string, i: number) => i)) }));
}

export function LearningPanel({ ctx, problem, intervention, locked, onChoose, onQuiz, onNextTopic }: { ctx: StudioContext; problem: PracticeProblem | null; intervention: Intervention | undefined; locked: boolean; onChoose: (p: PracticeProblem) => void; onQuiz: () => void; onNextTopic: (() => void) | null }) {
  const [tab, setTab] = useState<LearnTab>("learn");
  const toast = useToast();
  const [quizChoice, setQuizChoice] = useState<number | null>(null);
  const [quizResult, setQuizResult] = useState<{ correct: boolean; explanation: string } | null>(null);
  const [checking, setChecking] = useState(false);
  const [quizIndex, setQuizIndex] = useState(0);
  const [quizScore, setQuizScore] = useState(0);
  const [round, setRound] = useState<QuizQ[]>(() => makeRound(ctx.quiz, new Set()));
  const quizTotal = round.length;
  const quizDone = quizIndex >= quizTotal;
  const current = quizDone ? null : round[quizIndex];
  const quiz = current?.item ?? null;
  // a new topic starts a fresh quiz round (adjusted during render, not in an effect)
  const [quizTopic, setQuizTopic] = useState(ctx.concept.id);
  if (quizTopic !== ctx.concept.id) {
    setQuizTopic(ctx.concept.id);
    setRound(makeRound(ctx.quiz, new Set())); setQuizIndex(0); setQuizScore(0); setQuizChoice(null); setQuizResult(null);
  }
  const nextQuestion = () => { setQuizIndex((i) => i + 1); setQuizChoice(null); setQuizResult(null); };
  const restartQuiz = () => {
    setRound(makeRound(ctx.quiz, new Set(round.map((q) => q.item.id))));
    setQuizIndex(0); setQuizScore(0); setQuizChoice(null); setQuizResult(null);
  };
  // a new coach suggestion opens the Learn tab, but never while the learner is on the Quiz tab: during a quiz it
  // would interrupt, and on the results it would hide them; the results show an "Open it in Learn" link instead
  const [seenIntervention, setSeenIntervention] = useState(intervention?.id);
  if (seenIntervention !== intervention?.id) {
    setSeenIntervention(intervention?.id);
    if (intervention && tab !== "quiz") setTab("learn");
  }
  const answer = async () => {
    if (quizChoice == null || !quiz || !current) return;
    setChecking(true);
    const out = await toast.run(() => api<{ correct: boolean; explanation: string }>("/api/studio/quiz", { method: "POST", json: { item_id: quiz.id, choice: current.order[quizChoice] } }));
    setChecking(false);
    if (out) { setQuizResult(out); if (out.correct) setQuizScore((n) => n + 1); onQuiz(); }
  };
  const state = ctx.mastery.state as string;
  const stateTone: Tone = state === "mastered" ? "green" : state === "partial" ? "amber" : state === "not_understood" ? "red" : "slate";

  return (
    <PanelCard title="Learn & practise" subtitle={`Difficulty ${ctx.concept.difficulty} · ${ctx.practice.length} exercise${ctx.practice.length === 1 ? "" : "s"}`}>
      <div className="border-b border-slate-100 px-3 py-2">
        <Tabs<LearnTab> value={tab} onChange={setTab}
          tabs={[{ id: "learn", label: "Learn" }, { id: "practice", label: `Practice (${ctx.practice.length})` }, { id: "quiz", label: "Quiz" }, { id: "resources", label: "Resources" }]} />
      </div>
      <div className="min-h-0 flex-1 space-y-4 overflow-auto px-4 py-3 text-sm">
        {tab === "learn" && (
          <>
            {intervention && (
              <div className="rounded-lg border border-amber-300 bg-amber-50 p-3" data-testid="intervention">
                <div className="mb-1 flex items-center gap-2 font-medium text-amber-900"><Sparkles size={14} /> A different way to learn this</div>
                <div className="mb-2 text-xs text-amber-800">
                  Why you are seeing this: {intervention.reasons.join("; ")}. Strategy chosen by the Coach and Tutor agents: {intervention.strategy.replaceAll("_", " ")}.
                </div>
                <Markdown text={intervention.explanation} />
                {intervention.exercise_id && (
                  <Button size="sm" variant="outline" className="mt-2" onClick={() => { const p = ctx.practice.find((x) => x.id === intervention.exercise_id); if (p) { onChoose(p); setTab("practice"); } }}>
                    Open the targeted exercise
                  </Button>
                )}
              </div>
            )}
            <section>
              <h3 className="mb-1 font-semibold">Your mastery</h3>
              <div className="flex items-center gap-2">
                <Badge tone={stateTone}>{state.replace("_", " ")}</Badge>
                <span className="text-xs text-slate-500">{pct(ctx.mastery.score)} from {ctx.mastery.evidence_count} pieces of evidence (exercises, quizzes, diagnostic)</span>
              </div>
            </section>
            <Lesson ctx={ctx} problem={problem} onOpen={(p) => onChoose(p)} onQuiz={() => setTab("quiz")} />
          </>
        )}

        {tab === "practice" && (
          <>
            <div className="space-y-1.5">
              {ctx.practice.map((p) => (
                <button key={p.id} onClick={() => onChoose(p)}
                        className={cn("block w-full rounded-md border px-3 py-2 text-left transition-colors", problem?.id === p.id ? "border-brand-500 bg-brand-50" : "border-slate-200 hover:bg-slate-50")}>
                  <div className="flex items-center gap-2 font-medium">{p.title} {intervention?.exercise_id === p.id && <Badge tone="amber">targeted</Badge>}</div>
                  <div className="text-xs text-slate-500">difficulty {p.difficulty} · {p.tests.length} visible + {p.hidden_test_count} hidden tests</div>
                </button>
              ))}
              {ctx.practice.length === 0 && (
                <div className="rounded-lg bg-slate-50 p-3 text-slate-600">
                  No graded exercise for this topic yet. {ctx.concept.language ? "Use the editor's scratchpad to try ideas, and the quiz to check your understanding." : "Use the quiz and the tutor."}
                </div>
              )}
            </div>
            {problem && (
              <section className="space-y-2 border-t border-slate-100 pt-3">
                <h3 className="font-semibold">{problem.title}</h3>
                <p className="leading-relaxed">{problem.statement}</p>
                <div className="text-xs text-slate-500">Read the input from standard input and print the answer. Hidden tests check edge cases.</div>
                {problem.tests.map((t, i) => (
                  <div key={i} className="grid gap-2 text-xs sm:grid-cols-2">
                    <div><div className="mb-0.5 text-slate-500">Example {i + 1} input</div><pre className="overflow-x-auto rounded bg-slate-50 p-2">{t.input}</pre></div>
                    <div><div className="mb-0.5 text-slate-500">Expected output</div><pre className="overflow-x-auto rounded bg-slate-50 p-2">{t.output}</pre></div>
                  </div>
                ))}
              </section>
            )}
          </>
        )}

        {tab === "quiz" && (
          ctx.quiz.length === 0 ? <div className="text-slate-500">No quiz for this topic yet.</div>
          : quizDone ? (
            <section className="space-y-3 rounded-lg border border-slate-200 p-4" data-testid="quiz-done">
              <h3 className="font-semibold">Quiz finished: {quizScore} of {quizTotal} correct</h3>
              <p className="text-slate-600">
                {intervention && quizScore < quizTotal && (
                  <span className="mb-2 block rounded-md bg-brand-50 px-3 py-2 text-xs text-brand-800">
                    The coach has a different explanation for you. <button className="font-medium underline" onClick={() => setTab("learn")}>Open it in Learn</button>.
                  </span>
                )}
                {quizScore === quizTotal ? "All correct. Move on to the next topic, or take the topic check from your roadmap to clear this one."
                  : "Re-read the Learn tab for the ones you missed, ask the tutor about them, then try a new set of questions."}
              </p>
              <div className="flex flex-wrap gap-2">
                {onNextTopic && <Button size="sm" onClick={onNextTopic} data-testid="quiz-next-topic">Next topic: {ctx.sequence.next?.name} <ChevronRight size={14} aria-hidden /></Button>}
                <Button size="sm" variant="outline" onClick={restartQuiz} data-testid="quiz-again">
                  {ctx.quiz.length > quizTotal ? "Try a new set of questions" : "Try the quiz again (new order)"}
                </Button>
              </div>
            </section>
          ) : quiz && (
            <section>
              <div className="mb-2 text-xs font-medium text-slate-500" data-testid="quiz-progress">Question {quizIndex + 1} of {quizTotal}</div>
              <QuestionText text={quiz.prompt} />
              <div className="mt-2 space-y-1.5" role="radiogroup" aria-label="Quiz options">
                {current!.order.map((orig, i) => {
                  const o: string = quiz.options[orig];
                  return (
                    <label key={`${quiz.id}-${orig}`} className={cn("flex cursor-pointer items-start gap-2 rounded-md border px-3 py-2", quizChoice === i ? "border-brand-500 bg-brand-50" : "border-slate-200 hover:bg-slate-50")}>
                      <input type="radio" className="mt-1 accent-brand-600" name="quiz" checked={quizChoice === i} onChange={() => setQuizChoice(i)} disabled={locked || !!quizResult} />
                      {quiz.type === "output" || o.includes("\n")
                        ? <pre className="whitespace-pre-wrap font-mono text-[13px] leading-snug">{o}</pre> : <span>{o}</span>}
                    </label>
                  );
                })}
              </div>
              {quizResult
                ? <Button size="sm" className="mt-3" onClick={nextQuestion} data-testid="quiz-next">{quizIndex + 1 < quizTotal ? "Next question" : "See your result"}</Button>
                : <Button size="sm" className="mt-3" onClick={answer} loading={checking} disabled={quizChoice == null || locked}>Check</Button>}
              {quizResult && (
                <div role="status" className={cn("mt-3 flex items-start gap-2 whitespace-pre-line rounded-md px-3 py-2 text-xs", quizResult.correct ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-800")}>
                  {quizResult.correct ? <CircleCheck size={14} className="mt-0.5 shrink-0" /> : <CircleX size={14} className="mt-0.5 shrink-0" />}
                  <div><b>{quizResult.correct ? "Correct." : "Not quite."}</b> {quizResult.explanation}</div>
                </div>
              )}
            </section>
          )
        )}

        {tab === "resources" && (
          <Resources res={ctx.resources} topic={ctx.concept.name} />
        )}
      </div>
    </PanelCard>
  );
}

type TopicRef = ResourceRef;

/** Study material in plain language: key points, what the topic builds on, what it leads to, related reading. */
function Resources({ res, topic }: { res?: { key_points: string[]; builds_on: TopicRef[]; leads_to: TopicRef[]; related: TopicRef[] }; topic: string }) {
  if (!res) return null;
  const empty = !res.key_points.length && !res.builds_on.length && !res.leads_to.length && !res.related.length;
  const list = (title: string, hint: string, refs: TopicRef[]) => refs.length > 0 && (
    <section className="space-y-2">
      <div><h3 className="font-semibold">{title}</h3><p className="text-xs text-slate-500">{hint}</p></div>
      {refs.map((r) => (
        <Link key={r.concept_id} to={`/studio/${r.concept_id}`}
              className="block rounded-md border border-slate-200 p-3 transition-colors hover:border-brand-300 hover:bg-brand-50/40">
          <div className="flex items-center justify-between gap-2">
            <span className="font-medium">{r.name}</span>
            <span className="flex shrink-0 items-center gap-1 text-xs text-brand-600">Open <ChevronRight size={13} /></span>
          </div>
          {r.summary && <p className="mt-1 text-xs leading-relaxed text-slate-600">{r.summary}</p>}
        </Link>
      ))}
    </section>
  );
  return (
    <div className="space-y-5">
      {empty && <div className="text-slate-500">No study material for this topic yet. Ask the tutor for an explanation.</div>}
      {res.key_points.length > 0 && (
        <section className="space-y-2">
          <h3 className="font-semibold">Key points</h3>
          <ul className="space-y-2">
            {res.key_points.map((k, i) => (
              <li key={i} className="flex gap-2 rounded-md bg-slate-50 p-3 text-sm leading-relaxed text-slate-700">
                <Lightbulb size={15} className="mt-0.5 shrink-0 text-amber-500" aria-hidden />{k}
              </li>
            ))}
          </ul>
        </section>
      )}
      {list("Builds on", `Topics to be comfortable with before ${topic}.`, res.builds_on)}
      {list("Leads to", `Topics that use ${topic}: good next steps.`, res.leads_to)}
      {list("Related reading", "Other topics in the same technology.", res.related)}
    </div>
  );
}
