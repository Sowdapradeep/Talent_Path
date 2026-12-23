import { TUTOR } from "@/lib/brand";
import { useEffect, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Card } from "@/components/ui/primitives";

export const PRIVACY_VERSION = "2026-12-15.3";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-2">
      <h2 className="text-base font-semibold text-slate-900">{title}</h2>
      <div className="space-y-2 text-sm leading-6 text-slate-700">{children}</div>
    </section>
  );
}

export default function PrivacyPage() {
  useEffect(() => { document.title = "Privacy notice · TalentPath"; }, []);
  return (
    <div className="min-h-full bg-gradient-to-br from-brand-50 to-surface p-4 sm:p-8">
      <Card className="mx-auto max-w-3xl space-y-6 p-6 sm:p-10">
        <div>
          <h1 className="font-heading text-2xl font-bold text-brand-700">Privacy notice</h1>
          <p className="mt-1 text-xs text-slate-500">Version {PRIVACY_VERSION}</p>
        </div>
        <Section title="Who can use TalentPath">
          <p>TalentPath is invite-only. Virtusa gives access to managers, mentors and associates, and mentors give access to
            the students of their college. This notice explains what TalentPath stores about you and who can see it.</p>
        </Section>
        <Section title="What we store">
          <ul className="list-disc space-y-1 pl-5">
            <li><b>Account:</b> your name, email, role, password (stored only as a one-way hash), and your college and
              department or employee ID.</li>
            <li><b>Profile:</b> what you tell us about your skills, interests, goals and learning hours.</li>
            <li><b>Learning activity:</b> quiz and check answers, the code you write and run, questions you ask the AI tutor ({TUTOR})
              and its replies, assessment and viva answers, scores and the skills verified.</li>
            <li><b>Assessment integrity:</b> during an assessment or viva we record events such as leaving full screen,
              switching tabs or blocked copy and paste. We do not use your camera.</li>
            <li><b>Voice:</b> if you answer the viva by voice, we store the text of your answer, not the recording.</li>
            <li><b>Queries:</b> the questions you send to the TalentPath team and their replies.</li>
            <li><b>Messages:</b> reminders and announcements sent to you by your mentor, manager or the administrators,
              and whether you have opened them.</li>
            <li><b>New stacks and roles:</b> if you ask the AI to create a technology stack or career role that is not
              listed, we store what you asked for; an administrator reviews it before others see it.</li>
          </ul>
        </Section>
        <Section title="Who can see it">
          <ul className="list-disc space-y-1 pl-5">
            <li>You can see all of your own data.</li>
            <li>Your <b>mentor</b> can see the progress of the students of their own college, including when they were last
              active, and can send them reminders.</li>
            <li><b>Managers</b> can see students of the colleges they are responsible for, and associates, including when
              associates were last active, and can send them reminders.</li>
            <li>TalentPath <b>administrators</b> manage accounts and can remove access.</li>
          </ul>
        </Section>
        <Section title="Services that process your data">
          <ul className="list-disc space-y-1 pl-5">
            <li><b>Supabase</b> stores the database and <b>Amazon Web Services</b> runs the server, both in the EU (Ireland).</li>
            <li><b>Vercel</b> serves the web pages.</li>
            <li>Invitations, password reset links, replies to your queries and messages from your mentor, manager or the
              administrators are sent by <b>email</b> (through Google's
              Gmail service).</li>
            <li>When an AI model is switched on, your tutor questions, your code and viva answers are sent to it
              (<b>Groq</b>) to produce a reply. Without it, a built-in tutor answers and nothing leaves TalentPath.</li>
            <li>Voice answers use your browser's speech recognition. In Google Chrome the audio is processed by Google.
              You can always type instead.</li>
            <li>The code you run is executed on TalentPath's own server.</li>
          </ul>
        </Section>
        <Section title="How long we keep it, and your choices">
          <p>We keep your data while you have access to TalentPath. You can ask your mentor or administrator to see,
            correct or delete your data, or to remove your account. Assessment and viva results are used only to verify
            your skills and to plan your learning; they are marked on technical content only.</p>
        </Section>
        <Link to="/login" className="inline-block text-sm font-medium text-brand-700 hover:underline">Back to sign in</Link>
      </Card>
    </div>
  );
}
