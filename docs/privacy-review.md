# TalentPath: privacy review pack

**For:** Virtusa's privacy and legal reviewers
**About:** the Stage 2 pilot of TalentPath, as deployed on 15 December 2026
**Privacy notice under review:** version 2026-12-15.3, shown at `/privacy` and accepted by every user when they first join

This pack describes what TalentPath actually stores, who can see it, and which outside services receive it. Section 5 lists the decisions we need from you before the pilot is opened to more users.

## 1. What TalentPath is

TalentPath is an invite-only learning platform built for Virtusa. It finds what a learner already knows, builds a learning roadmap, teaches each topic with an AI tutor, and verifies skills through coding tasks, assessments and a viva (spoken or typed questions about the learner's own code).

**Who uses it**

| Role | Who they are | How they get access |
|---|---|---|
| Administrator | Virtusa staff running the platform | Created on the server |
| Manager | Virtusa managers | Invited by an administrator |
| Associate | Virtusa employees | Invited by an administrator or manager |
| Mentor | College staff working with Virtusa | Invited by an administrator or manager |
| Student | College students | Invited by their mentor or an administrator |

There is no open sign-up. Every account starts from a one-time invite link, and the person must accept the privacy notice before the account is created. The acceptance is recorded with the notice version and time.

## 2. Personal data stored

| Category | What is stored | Why | Who can see it |
|---|---|---|---|
| Account | Name, email, role, college, department or employee ID, password as a one-way bcrypt hash | Sign-in and access control | The person; the people who manage them; administrators |
| Profile | Skills, interests, goals, daily learning hours, and for associates experience, project and location fields | Building the roadmap | The person; the people who manage them |
| Learning activity | Quiz and check answers, code written and run, tutor questions and replies, scores, mastery per topic, last activity time | Teaching, adapting the roadmap, reporting progress | The person; their mentor (students) or manager (associates) |
| Assessments and viva | Submitted code, viva questions and typed or transcribed answers, scores, verified skill level | Verifying skills | The person; their mentor or manager; managers when choosing project candidates |
| Assessment integrity | Events such as leaving full screen, switching tab, blocked copy or paste. No camera, no screen recording | Fairness of assessments | The person; their mentor or manager |
| Voice | Only the text of a spoken viva answer; the audio is not stored | Viva | As for assessments |
| Messages | Reminders and announcements from mentors, managers and administrators, and whether each was opened | Following up on learners | Sender and recipient |
| Follow-up list | Worked out when viewed, not stored: who has been inactive for 7 days, failed their last check, or failed two vivas in a row | Helping mentors and managers support learners | Mentors (their students), managers (their associates), administrators |
| Queries | Questions sent to the help desk and the replies | Support | The person; administrators |
| AI-created stacks and roles | What the learner asked the AI to create | Catalog growth, with administrator review | The learner; administrators |
| Agent activity log | A record of automated decisions about each learner (roadmap changes, weaknesses found) | Audit and debugging | Administrators only |

**Not stored:** camera or screen recordings, viva audio, plain-text passwords, and invite or password-reset links (only their hashes).

## 3. Where the data goes

| Service | What it receives | Location |
|---|---|---|
| Supabase (PostgreSQL) | The whole database | EU, Ireland (eu-west-1) |
| Amazon Web Services EC2 | Runs the backend and the code sandbox; holds the server settings and Judge0's log of code runs | EU, Ireland (eu-west-1) |
| Vercel | Serves the website files; sees normal web request logs, no account data | Global edge network |
| Google Gmail (SMTP) | Invite, password-reset, query and message emails: the recipient's email and the message text | Google |
| Groq (AI model) | Tutor questions, the learner's code, and viva answers, to generate a reply. No names or emails are sent | To be confirmed with Groq |
| Google speech recognition | Viva audio, only if the learner chooses to speak and uses Chrome; typing is always possible | Google, through the learner's own browser |

The code a learner runs is executed on TalentPath's own server, in a sandbox with no network access.

## 4. How the data is protected

- **Access by role and scope:** a mentor sees only their own college's students, a manager only their associates and the mentors of the colleges assigned to them. The server enforces these rules on every request, and they are covered by automated tests.
- **Passwords and links:** passwords are bcrypt-hashed. Invite links expire after 7 days and work once; password-reset links expire after 60 minutes.
- **Sign-in protection:** repeated failed sign-ins are slowed down. Administrators can remove a person's access immediately.
- **Encryption in transit:** HTTPS between the browser, the website and the server, and TLS to the database.
- **Emails:** they name the sender's role ("your mentor"), never a person, and never contain passwords.

## 5. Decisions needed from you

1. **Retention.** The notice says data is kept while the person has access. We need a period for accounts that are removed, and for learners who leave a college or Virtusa.
2. **Deletion and export.** Today a request to see, correct or delete data goes to a mentor or administrator, who handles it by hand. Is that acceptable for the pilot, or must self-service export and deletion come first?
3. **Lawful basis.** For associates (employees) and for students (outside Virtusa), is consent at sign-up the right basis, or should it be legitimate interest or contract, with the notice as information only?
4. **Students under 18.** Can any invited students be minors? If so, parental consent rules may apply.
5. **Processors outside the EU.** Groq (the AI model), Vercel and Gmail may process data outside the EU. We need to know which of them require a data processing agreement or a different provider.
6. **Email sender.** Emails are sent from a personal Gmail address. For a wider rollout they should come from a Virtusa domain.
7. **Monitoring transparency.** Is the notice's description of assessment integrity events, and of mentors and managers seeing last-active times, clear enough?
8. **Backups.** No backups are taken in the pilot. Is that acceptable, given that losing the data would also lose learners' verified skills?
9. **Impact assessment.** Does Virtusa need a DPIA (data protection impact assessment) before more users join, given the profiling of skills and use of an AI model?

## 6. Where to look

- The privacy notice: `https://talentpath-rose.vercel.app/privacy`
- The architecture document, sections 4.6 (deployment), 5.2 (security) and Appendix 4 (findings)
- The code that enforces access: `backend/app/core/access.py` and `backend/app/core/accounts.py`
