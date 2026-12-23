import { useState } from "react";
import { HelpCircle, LifeBuoy } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader, ErrorNote, Textarea } from "@/components/ui/primitives";
import { api } from "@/lib/api";
import type { AssessmentSession, Doubt } from "@/types/assessment";

/** The assessment's own chatbot. It explains without solving; any use makes the attempt practice. */
export function AssessmentChat({ session, codes, onAsked, helpUrl, note }: {
  session: AssessmentSession; codes: Record<string, string>; onAsked: (d: Doubt) => void;
  /** the help endpoint: the assessment's unless given */
  helpUrl?: string;
  /** shown before the chatbot is used */
  note?: string;
}) {
  const [problem, setProblem] = useState<string>(session.problems[0]?.id ?? "");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const doubts: Doubt[] = session.doubts ?? [];
  const ask = async () => {
    if (!message.trim()) return;
    setBusy(true); setError(null);
    try {
      const out = await api<{ reply: string }>(helpUrl ?? `/api/assessments/${session.id}/help`,
        { method: "POST", json: { problem_id: problem, message: message.trim(), code: codes[problem] || undefined } });
      onAsked({ item_id: problem, concept_id: "", message: message.trim(), reply: out.reply });
      setMessage("");
    } catch (e) { setError(e); } finally { setBusy(false); }
  };
  return (
    <Card>
      <CardHeader title={<span className="flex items-center gap-2"><LifeBuoy size={16} /> Chatbot</span>}
        subtitle={doubts.length ? "Used: this attempt is practice. Your questions shape the re-teach you get at the end."
          : note ?? "Stuck? Ask. It explains the idea without writing your code, but then this attempt will not go on to the viva."} />
      <CardBody className="space-y-3">
        <ErrorNote error={error} />
        {doubts.length > 0 && (
          <ol className="max-h-96 space-y-3 overflow-y-auto" aria-label="Your questions">
            {doubts.map((d, i) => (
              <li key={i} className="space-y-1 text-sm">
                <div className="ml-6 rounded-md bg-brand-50 px-3 py-2 text-slate-800">{d.message}</div>
                <div className="mr-6 whitespace-pre-wrap rounded-md bg-slate-50 px-3 py-2 text-slate-700" role="status">{d.reply}</div>
              </li>
            ))}
          </ol>
        )}
        {session.problems.length > 1 && (
          <select aria-label="Problem you are asking about" value={problem} onChange={(e) => setProblem(e.target.value)}
            className="w-full rounded-md border border-slate-200 bg-surface px-2 py-1.5 text-sm">
            {session.problems.map((p, i) => <option key={p.id} value={p.id}>{i + 1}. {p.title}</option>)}
          </select>
        )}
        <Textarea rows={3} placeholder="What are you stuck on?" aria-label="Ask the chatbot" value={message} onChange={(e) => setMessage(e.target.value)} />
        <Button size="sm" variant="outline" data-testid="assessment-help" disabled={!message.trim()} loading={busy} onClick={ask}>
          <HelpCircle size={14} /> Ask the chatbot
        </Button>
      </CardBody>
    </Card>
  );
}
