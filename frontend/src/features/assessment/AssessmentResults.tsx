import { CircleAlert, RotateCcw, ShieldAlert, Sparkles, Target, ThumbsUp } from "lucide-react";
import { PageHeader, pageBody } from "@/components/Layout";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader, ErrorNote } from "@/components/ui/primitives";
import { languageName } from "@/lib/languages";
import { ReteachList } from "@/pages/CheckPage";
import type { AssessmentSession, PracticeOutcome } from "@/types/assessment";

/** The result of an attempt that used the chatbot: a practice score, the AI analysis and a re-teach. */
export function PracticeResult({ session, busy, error, onRetake, onClose }: { session: AssessmentSession; busy: boolean; error: unknown; onRetake: () => void; onClose: () => void }) {
  // shown only for an attempt that used the chatbot, whose result carries the review (counted: false)
  const r = session.result as PracticeOutcome;
  return (
    <div>
      <PageHeader title={`Practice result · ${languageName(session.technology_id)}`} subtitle="You used the chatbot, so this attempt does not go on to the viva. Study the re-teach, then retake it on your own." />
      <div className={pageBody}>
        <ErrorNote error={error} />
        <div className="grid items-start gap-6 lg:grid-cols-3">
          <Card>
            <CardBody className="space-y-3">
              <div className="flex items-center gap-2 text-sm font-medium text-amber-700"><CircleAlert size={18} /> Practice attempt</div>
              <div data-testid="practice-score" className="text-4xl font-semibold tabular-nums">{Math.round(r.score * 100)}%</div>
              <div className="text-xs text-slate-500">{r.help_used} question{r.help_used === 1 ? "" : "s"} to the chatbot · no viva, no verification</div>
              <div className="flex flex-wrap gap-2 pt-1">
                <Button size="sm" loading={busy} onClick={onRetake} data-testid="retake-assessment"><RotateCcw size={14} /> Retake on my own</Button>
                <Button size="sm" variant="outline" onClick={onClose}>Back</Button>
              </div>
            </CardBody>
          </Card>
          <Card className="lg:col-span-2">
            <CardHeader title={<span className="flex items-center gap-2"><Sparkles size={16} /> AI analysis</span>} subtitle="From your code, test results and the questions you asked." />
            <CardBody><p className="text-sm leading-relaxed text-slate-700">{r.analysis}</p></CardBody>
          </Card>
        </div>
        <div className="grid items-start gap-6 md:grid-cols-2">
          <Card>
            <CardHeader title={<span className="flex items-center gap-2"><ThumbsUp size={16} className="text-emerald-600" /> Strengths</span>} />
            <CardBody>{r.strengths.length ? <ul className="list-disc space-y-1 pl-5 text-sm">{r.strengths.map((s) => <li key={s}>{s}</li>)}</ul> : <p className="text-sm text-slate-500">None yet.</p>}</CardBody>
          </Card>
          <Card>
            <CardHeader title={<span className="flex items-center gap-2"><Target size={16} className="text-amber-600" /> To work on</span>} />
            <CardBody>{r.weaknesses.length ? <ul className="list-disc space-y-1 pl-5 text-sm">{r.weaknesses.map((s) => <li key={s}>{s}</li>)}</ul> : <p className="text-sm text-slate-500">Nothing.</p>}</CardBody>
          </Card>
        </div>
        <ReteachList items={r.reteach} />
      </div>
    </div>
  );
}

/** The proctor ended the attempt because the learner left the test too often: it does not count and has no viva. */
export function EndedResult({ session, busy, error, onRetake, onClose }: { session: AssessmentSession; busy: boolean; error: unknown; onRetake: () => void; onClose: () => void }) {
  const limit = session.integrity.leave_limit ?? 2;
  const submitted = Object.keys(session.submissions).length;
  return (
    <div>
      <PageHeader title={`Assessment ended · ${languageName(session.technology_id)}`} subtitle={`You left the test ${limit} times, so the assessment was ended. This attempt does not count and has no viva.`} />
      <div className={pageBody}>
        <ErrorNote error={error} />
        <Card className="max-w-xl" data-testid="assessment-ended">
          <CardBody className="space-y-3">
            <div className="flex items-center gap-2 text-sm font-medium text-red-700"><ShieldAlert size={18} aria-hidden /> Ended by the proctor</div>
            <p className="text-sm text-slate-600">
              Leaving the test means switching to another tab or window, or leaving full screen. Each time was recorded.
              {submitted > 0 ? ` You had submitted ${submitted} of ${session.problems.length} problems (${Math.round((session.result?.score ?? 0) * 100)}% on the hidden tests).` : " No problem had been submitted."}
            </p>
            <p className="text-sm text-slate-600">You can start a new attempt with new problems. Stay in full screen until you finish it.</p>
            <div className="flex flex-wrap gap-2 pt-1">
              <Button size="sm" loading={busy} onClick={onRetake} data-testid="retake-assessment"><RotateCcw size={14} aria-hidden /> Start a new attempt</Button>
              <Button size="sm" variant="outline" onClick={onClose}>Back</Button>
            </div>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
