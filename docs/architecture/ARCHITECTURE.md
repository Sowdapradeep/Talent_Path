---
title: Architecture Document for TalentPath
project: TalentPath
component: Platform
document_id: TalentPath-Platform-AD-1.42
version: "1.42"
date: 2026-12-08
company: Virtusa Corporation
client: Virtusa Jatayu Season 6
header_company: Team Inspira
approval_party: Team Inspira
team: Inspira
authors:
  - PRADEEP SA
  - CHIDAMBARAM N
  - SIRANJEEVI E
  - NIVETHIKA P
  - GANAPATHI M
---

# Document Revisions

| Date | Version | Description | Author |
|---|---|---|---|
| 2026-12-07 | 1.0 | First full architecture baseline for the finalized TalentPath scope (four roles, three learning entry options, seven agents). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.1 | Layout aligned with template TMP-AD-AD-5-002; agent worker process and event-log-backed notifications (Sections 4.5, 5.2). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.2 | Grok as main LLM with Gemini as backup (C17); AWS production deployment (4.6, C27); MCP wire protocol (C20); xAPI forwarding to SQL LRS (C23); coding problems in the diagnostic (C07). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.3 | Hybrid keyword + embedding retrieval (C25); Redis Streams retry and replica takeover (C18); Judge0 and Whisper retries and service-fault handling (C11, C26); embeddings service in the deployment (4.6). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.4 | Web client usability: responsive layout for phones and tablets, loading, empty and error states, accessibility, per-screen code loading, one chart style (C01; 2.10, 4.4, 5.4). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.5 | Learning Studio workspace: resizable and collapsible panels, previous/next topic, free-run terminal, Learn / Practice / Quiz / Resources tabs, Assessment Mode lock in the Studio (C10). Web client: light and dark theme, mode switcher for mentors and managers, global search, agent activity screen (C01). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.6 | Self-reported skills are personal: each user adds their own skills from the full catalog with a level and a source (self, certificate, work experience), and saved skills are read back before editing (C06). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.7 | Start learning: each of the three entry options (career role, technology stack, AI recommendation) has its own search box; technologies can be filtered by category; recommended technologies and suggested career roles are shown side by side with a match score; the "About you" card collapses to a one-line summary once saved (C01, C05, C06). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.8 | Independent assessment and viva are proctored in the browser (full screen; copy, paste, drag-and-drop and right-click blocked; leaving the tab, window or full screen recorded and shown with the verification result). The assessment asks for confirmation before it ends, and the viva can be ended early, with unanswered questions scoring zero (C01, C07, C13, C14). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.9 | Learning Studio opens on a home page that shows what is in progress (current goal, active roadmap and its stacks, recently studied topics, earlier goals) with Continue and Resume, instead of jumping straight to a topic (C10). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.10 | Learning Studio layout: the code editor is the centre panel and the learning tasks are on the right; on wide screens the app top bar is hidden in the Studio (Ctrl + K search still works) (C01, C10). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.11 | Narrower navigation sidebar (224 px instead of 256 px) to give pages more room; every link shows its full name on hover (C01). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.12 | Top navigation bar removed on wide screens: mode switcher, search, current goal, theme and notifications moved into the sidebar. In a Studio topic the sidebar folds to an icon rail and an "All progress" button returns to the Studio home (C01, C10). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.13 | Studio home layout: the current goal and the roadmap in progress are shown side by side, with stacks, recently studied topics and earlier goals in columns below (C10). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.14 | Compact page title bar on every screen; the diagnostic and student detail pages have a Back button that returns to the previous screen (C01). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.15 | A learner can follow several goals at once (up to four), each with its own roadmap. The daily study hours are shared between the roadmaps, and a topic needed by two goals is learned once and counts for both. The roadmap page has an Overall tab and one tab per goal; a goal can be stopped and resumed later (C01, C09, C10). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.16 | Studio Resources stay on the topic: retrieval is limited to the topic's technology and its prerequisites, and resources are shown as key points, what the topic builds on, what it leads to and related reading. Questions that contain code show the code as a code block, separate from the question (C01, C07, C10, C25). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.17 | Topic checks: a roadmap topic or checkpoint is marked done only by passing a short check (pass mark 70%) taken without the AI tutor. The check has its own help button; help is recorded and that question earns half credit. The result shows strengths, weaknesses and an AI analysis (C01, C03, C07, C09, C17). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.18 | Studio home in two columns, technology stacks and career roles, each showing its goals and the stacks they include; a stack is shown only once (C10). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.19 | Every assessment (topic check, checkpoint and independent assessment) has its own chatbot. Asking it is allowed, but that attempt is practice: it completes nothing and the independent assessment does not go on to the viva. At the end the doubts asked and the answers given are analysed into strengths and weaknesses, each weak concept is taught again, and the learner retakes it. Only an attempt finished without the chatbot completes the item (C01, C03, C07, C13, C17). Replaces the half-credit rule of 1.17. | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.20 | TalentPath logo (the team's hummingbird artwork with a transparent background, and a serif wordmark) in the sidebar and the sign-in page; the browser tab uses a crop of the wings and head on a white rounded tile, so it reads at 16 px on any tab colour (C01). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.21 | Stacks without their own runtime get a Studio editor in a practice language: REST APIs, authentication, SQL (through Python's sqlite3), PostgreSQL, MySQL, FastAPI, Django, testing, security and ML basics in Python; TypeScript and Node.js in JavaScript. Each topic opens with a runnable starter that shows the idea. Stacks used only through their own tools (Git, Docker, cloud, HTML/CSS and others) explain where they are practised (C01, C04, C10, C11). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.22 | The curated tutor used when no model is configured answers the kind of question asked: "how do I write…" gets the approach and a worked example (the topic's starter when it is practised in another language), "what/why" gets an explanation, and it mentions tests only when an exercise is open (C17). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.23 | Independent assessment problems are laid out as questions: the task, how input and output work, and each sample test as Input and Expected output, with a note that hidden tests check other inputs (C01, C07). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-08 | 1.24 | The Assessment & viva page has a Back button (to the previous screen, or the dashboard). The viva page has one to Assessment & viva once the viva is over; while it is open, End viva is the way out (C01, C13). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-09 | 1.25 | The tutor starts each new topic itself: it greets the learner by first name ("Hi Ravi! Let's start Python: Dictionaries"), teaches the idea with an example and hands over the first task. The Learn tab is a full lesson: what you will learn, theory, key points, a worked example (with a step-by-step trace where available), what to watch out for, and "Your task in the editor" with numbered steps (C01, C10, C17). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-09 | 1.26 | Beginner lessons: curated step-by-step lessons (backend/app/data/lessons.json) teach a stack from zero, each step with code, its output and notes; Java basics, OOP and collections are authored first, with a "write it yourself" task and its expected output. 15 authored Java questions replace the single generated one, and the Studio quiz now moves question by question with a final score. The offline tutor (used when no AI model is configured) answers beginner questions from a glossary of terms ("what is syntax?") and the matching lesson step, and never repeats its previous reply (C10, C17). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-14 | 1.27 | The AI tutor teaches (the Learn tab is the reference): every reply follows one structure, Why we use it, Explanation, Example, How it works (line by line), Practice and the matching Learn-tab step; failing code gets What happened, Why it happens, How to fix it (taught on a similar example) and Practice. Replies stay under about 170 words (code not counted), never repeat, and "more" explains the idea another way; the same limits apply to model and offline replies (backend/app/ai/reply_format.py). A reviewed "why we use it" for all 88 topics and 28 beginner terms (backend/app/data/why.json) opens every reply, lesson and Learn tab. A Notes button beside the tutor downloads the topics discussed (this topic or all) as a printable HTML document (GET /api/studio/tutor/notes, backend/app/core/notes_export.py) (C10, C17). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-14 | 1.28 | Sections and checkpoints for every stack: a roadmap splits each technology's topics into sections of 3 to 6 topics (at most about 8 study hours), each closed by a checkpoint (about 6 questions over the section's topics, plus up to 2 coding tasks for a stack that runs in the browser). The next section stays locked until the checkpoint before it is passed (403 `section_locked`). Topic strength in a check comes from answers and doubts together (correct +1, correct after a doubt +0.5, wrong 0, each doubt -0.25, at most -0.5): strong 0.8 or more, needs practice 0.5 or more, weak below. The result shows the three labels, then the chatbot re-teaches every topic that is not strong, one at a time, and the retake asks new questions (including new "why do we use it" questions). The chatbot during a check teaches the idea (Why we use it, Explanation, an unrelated Example), never the answer. The tutor receives only a section pack: the current section's topics and a progress note of up to 5 lines built from data (mastered, weak, asked about before, pace); an earlier topic gets a refresher, a later one "comes in section N". Code: core/roadmap.py, core/topic_check.py, core/help_review.py, core/section_pack.py, CheckPage, RoadmapPage. | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-14 | 1.29 | Viva redesign: 15 planned questions in 6 rounds built from the candidate's own submission (understanding 3, code-specific 4, trace the output 2, complexity 2, edge cases and bugs 2, change and concept 2), plus up to 5 follow-ups (a simpler probe after a weak answer, a deeper question after a strong one), so 15 to 20 questions. When a model is configured it writes the questions as JSON (one call, temperature 0.2); the server validates them (rounds and counts, line numbers that exist, rubric of 2 to 4 key ideas, no near-duplicates, no repeats of earlier vivas) and fills any gap from templates that quote the code. Trace questions are marked against the real output of the candidate's program, never a model's answer. Other answers are marked by meaning when a model is configured, otherwise by the key-idea rubric. Round weights 15/25/20/15/15/10; the viva passes at 85% or more with no round below 60%, and this is the viva gate of verification. Below that the candidate sees the round scores, the chatbot re-teaches each weak round, and the viva can be retaken with new questions up to 3 times; after that a mentor review is raised. The viva page shows "Question n of 15 · Round k of 6" and a timer, and the transcript stays editable before sending. Code: core/viva_plan.py (new), core/viva.py, ai/llm.py (viva_questions, viva_mark), POST /api/viva/{id}/retake, VivaPage. | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-14 | 1.30 | Step-by-step lessons for all 10 Python and 6 JavaScript topics (backend/app/data/lessons.json), in the format of the Java lessons: an intro, three teaching steps and a Common mistakes step, each with code, its output and notes. Every example with an output was run with Python or Node and its output checked. The runnable editor exercise stays the topic's task. | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-14 | 1.31 | Typography: main headings (page titles) use Publico Headline Bold, subheadings and body text use Synthese (Regular for body). Set once in the web client's theme (`--font-heading`, `--font-sans` in frontend/src/index.css). Both are licensed fonts: they are used when installed on the device, otherwise the fallbacks apply (Georgia for headings; Inter or Segoe UI for text). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-14 | 1.32 | Agents and viva retakes: an agent audit (every published event against every subscribed agent) found no missed events; two fixes and one addition. (1) Retraining is added once: the Learning Path Agent adds targeted practice only for weak concepts without open practice, and a reassessment and viva only when none is open; a failed viva retake (`competency.not_met` with `viva_retake`) closes no roadmap item, and `competency.verified` closes every open assessment, viva and retraining item of that technology (new MCP tool `close_verified`). (2) The viva answer and end replies report the latest verification of the assessment, so a passed retake shows as verified. (3) Finishing a topic check or checkpoint publishes `check.finished` with the topics that were not strong; the Coach Agent runs weakness detection on them (interventions and mentor escalation as for other evidence) and the event shows in Agent activity. | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-14 | 1.33 | Hosted deployment option (docs/deploy.md): the frontend on Netlify (`netlify.toml`; a build step writes `_redirects` that forward `/api`, `/a2a`, `/mcp` and `/health` to the backend, so the browser calls one origin, and serve the single-page app on every other path), the backend on Render (`render.yaml`, one Docker instance with the agents in-process), PostgreSQL on Supabase (session pooler, port 5432) and Judge0 on a separate VM. New settings: `TALENTPATH_CORS_ORIGINS`, `TALENTPATH_SEED_DEMO` (synthetic demo accounts on or off), `JUDGE0_AUTH_TOKEN` (sent as `X-Auth-Token`) and `VITE_WS_URL` (the frontend's WebSocket address, because Netlify cannot forward WebSockets). The backend listens on `$PORT`, and `postgres://` URLs use the psycopg 3 driver. | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-15 | 1.34 | Backend hosting on an Oracle Cloud Always Free VM (Ampere A1, Ubuntu 22.04): `deploy/oracle/` holds a Docker Compose file (the API and Caddy, which obtains and renews the HTTPS certificate for a free `<ip>.sslip.io` name), `setup.sh` (opens the VM firewall, installs Docker, writes `.env` with a generated JWT secret, builds and starts, checks `/health`) and `update.sh` (pull and rebuild). Render stays documented as the alternative. Judge0 images are x86-only, so Judge0 runs separately. CI also runs the backend tests on PostgreSQL 16, and the backend package now includes only `app` and its data files. | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-15 | 1.35 | Chosen hosted deployment: the frontend on Vercel (`frontend/vercel.json`: Vite build, rewrites that forward `/api`, `/a2a`, `/mcp` and `/health` to the backend, single-page fallback; `VITE_WS_URL` for the WebSocket), the backend and Judge0 together on one AWS EC2 t3.small in eu-west-1 next to the Supabase database (`deploy/aws/`: Docker Compose with Caddy HTTPS, Judge0 with one worker and memory limits, 4 GB swap, cgroup v1; Judge0 has no public port and requires a token). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-15 | 1.36 | Deployment live: frontend at https://talentpath-rose.vercel.app, backend and Judge0 at https://52-50-216-240.sslip.io on the AWS t3.small; server disk raised to 40 GB gp3 because the Judge0 image does not fit in 20 GB. Checked through the live site: sign-in, Python code run on Judge0, agent activity, WebSocket upgrade. | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-15 | 1.37 | Real use instead of demo: invite-only access (administrator role invites managers, mentors and associates and adds colleges; mentors invite their students), privacy notice with recorded consent, forgot-password and hand-over reset links, removing and giving back access, limits on failed sign-ins, Groq as the first AI model backend (Grok and Gemini remain backups), optional email through Resend, demo accounts and open sign-up switched off on the deployment (Section 5.3). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-15 | 1.38 | Stage 2 (POC, being built now) described side by side with Stage 3 (full product): new Section 1.5 Delivery Stages with a comparison table and Figure 8 (Stage 2 deployment); Stage 2 notes in 1.2, the constraints, 2.2, 2.7, 2.8, 2.9, 3.3, 4.1, 4.6, 5.1, 5.2, 5.5 and 5.7; risks R10–R12; Appendix 4 points to the live POC. | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-15 | 1.39 | Stage 2 POC: Groq switched on in the live deployment with the model `openai/gpt-oss-120b` (the earlier default is not offered by Groq); first administrator invited. | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-15 | 1.40 | Help desk: users raise queries, administrators answer and resolve them on a separate Queries screen; email through SMTP (Gmail app password) for invites, resets and replies; access management split into separate Invite & colleges, Invites and People screens; show/hide button on password fields; plain-language sign-in text; privacy notice version 2026-12-15.2 (queries and email). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-15 | 1.41 | Document brought in line with the build: TalentPath stated as built exclusively for Virtusa (1.1, 1.2, constraints, Section 7); the Administrator role, invites, help desk and Stage terms added to the scope, definitions, reuse table (3.1), logical view (4.2), use cases UC12–UC14 and Figure 3, implementation view (4.4) and expected responses; corrected statements that no longer matched the code (bcrypt instead of passlib, the error types, start-up creating tables instead of running migrations, PostgreSQL tests in CI, agents in the API process in Stage 2). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |
| 2026-12-15 | 1.42 | Managers invite mentors for the colleges granted to them (capability `mentors.invite`) and manage those mentors (reset link, remove and give back access); new Mentor access screens for managers; `GET /api/invites/scope` gives each inviter the roles and colleges they may invite into (1.1, 3.1, 4.3, 5.3, Appendix 1). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M |

**Note:** These documents are strictly for specific Virtusa/client use only. They shall not be shared with an external party other than the client concerned. These documents should always be kept securely and employees shall use reasonable care protecting these documents from unauthorized use or disclosure to a third party. This category also covers client intellectual property where Virtusa has a non-disclosure agreement with the client.

# Document Approval

Virtusa Corporation and Team Inspira have reviewed this document and hereby agree that the contents herein are accurate. Any changes to this document must be communicated in writing and signed-off by both parties.

| Signature | Signature |
|---|---|
| Date: | Date: |
| Name: | Name: |
| Client: Team Inspira | Virtusa Corporation |

# 1 Introduction

## 1.1 Purpose

This document provides a comprehensive architectural overview of the **TalentPath** platform, an agentic AI-powered smart learning and skill recommendation system **built exclusively for Virtusa**. It serves Virtusa's associates and managers, and the mentors and students of Virtusa's partner colleges. Only Virtusa grants access: Virtusa administrators invite managers, mentors and associates, managers invite mentors for the colleges they are responsible for, and mentors invite their own students (Section 5.3). There is no public sign-up. It uses several architectural views (logical, use case, implementation, process and deployment) to describe different aspects of the system. It captures and explains the significant architectural decisions made for the system.

The intended readers are the Virtusa Jatayu evaluators, the Team Inspira developers and any engineer who later extends the platform.

This document is prepared by Team Inspira (PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, GANAPATHI M) for Virtusa Jatayu Season 6 and is kept in the same repository as the source code. Every component named here is linked to its implementation and tests in `docs/architecture/traceability.yaml`, and `scripts/check_sync.py` fails the build when the two drift apart.

## 1.2 Scope

TalentPath is one learning engine shared by four learning roles: **Student**, **Mentor**, **Associate** and **Manager**. A fifth role, **Administrator**, is held by Virtusa staff who manage access (colleges, invites, accounts) and answer users' queries; administrators do not use the learning screens. A user starts learning in one of three ways: by choosing a career role, by choosing a technology stack, or by accepting an AI recommendation. From there the platform:

- assesses what the user already knows with its own diagnostic assessment;
- finds technology-level and concept-level gaps;
- generates a personalized, time-aware roadmap;
- teaches through the three-section Interactive AI Learning Studio (AI Tutor, Learning and Practical Tasks, Live Coding Environment);
- detects concept-level weaknesses from observed evidence and adapts teaching and the roadmap;
- verifies competency through an independent coding assessment and a code-specific voice viva;
- maintains a verified skill profile;
- gives mentors college-scoped monitoring and gives managers academic analysis, associate analysis and project talent selection;
- lets Virtusa administrators give and remove access, and run a help desk where any user can raise a query and get a reply.

**In scope:** everything listed above, the seven cooperating agents, role-based and college-scoped access control, invite-only access managed by Virtusa, the help desk, and analytics for every role.

**Out of scope** (by decision, see Section 7):

- Bayesian evidence fusion for proficiency estimation.
- Monte Carlo time-to-competency forecasting.
- CP-SAT workforce optimization.
- Automated reskill-versus-hire decisions.
- Automatic employee allocation. Project talent selection uses verified competency profiles, transparent skill matching and a human decision by the manager.
- HR system and payroll integration, and live LMS integration through LTI.
- Proctoring that controls the user's device (webcam monitoring, lockdown browser). The platform proctors only within the browser (see 2.10 and 4.5); the viva remains the main integrity check.

All workforce, college and student records in the delivered system are **clearly labelled synthetic data**.

> **Stage 2 POC:** everything in scope above is built and runs in the POC. Coding tasks, the diagnostic's coding items and the viva's trace questions run for **Python and JavaScript**; Java has lessons, quizzes and checks, but Java code does not run yet. The live POC is a **pilot with real, invited users**, so it holds no synthetic records; synthetic demo data is used only in development and automated tests. See Section 1.5.

## 1.3 Definitions, Acronyms and Abbreviations

| Term | Definition |
|---|---|
| A2A | Agent-to-Agent protocol. An open protocol in which agents publish an *Agent Card* describing their skills and exchange JSON-RPC messages. |
| MCP | Model Context Protocol. A standard way to expose tools and resources to AI models with explicit input schemas. |
| Agent | A Python component that subscribes to platform events, reasons (rules plus LLM) and emits events or calls tools. |
| Learning entry option | One of the three ways to start learning: Role, Technology or AI Recommendation. |
| Concept | The smallest teachable unit (for example *Python dictionaries*). Technologies are made of concepts. |
| Concept mastery | A score from 0 to 1 per user per concept, computed from logged evidence, with a state: *not understood*, *partial* or *mastered*. |
| Claimed skill | A skill the user reports, or one inferred from a certificate or experience. It only decides **what to assess**. |
| Assessed skill | A skill measured by TalentPath's diagnostic assessment. It decides **what to teach**. |
| Verified skill | A skill confirmed by the independent assessment **and** the viva. Only verified skills are used for talent selection. |
| Competency level | L0 No knowledge, L1 Awareness, L2 Working knowledge, L3 Practitioner, L4 Expert. |
| Learning Mode | Studio mode with the AI Tutor, hints and assisted debugging on. |
| Assessment Mode | Studio mode with the tutor, hints and AI suggestions off. The assessment's own chatbot stays available, but an attempt that uses it is practice. |
| Viva | A code-specific technical oral examination built from the user's own submitted code. |
| Evidence | A logged, timestamped observation (quiz answer, test result, hint use, viva answer) that supports a mastery or competency value. |
| RAG | Retrieval-Augmented Generation. The relevant curated content and learner context are retrieved and given to the LLM. |
| xAPI | Experience API. The standard "actor – verb – object" statement format for learning activity. |
| LRS | Learning Record Store. The store for xAPI statements. |
| RBAC | Role-Based Access Control. |
| STT / TTS | Speech-to-Text / Text-to-Speech. |
| ESCO, O*NET | Public skill and occupation taxonomies used to seed roles and technologies. |
| Bench days | The days an associate has between project allocations. |
| Synthetic data | Generated records clearly labelled as not real. |
| Administrator | A Virtusa staff role that adds colleges, invites people, removes or gives back access and answers queries. It has no learning screens. |
| Invite | A one-time link, valid for 7 days, through which a person invited by an administrator or a mentor creates their account. |
| Query | A question or problem a user raises on the help desk; administrators reply and resolve it. |
| Stage 2 / Stage 3 | Stage 2 is the proof of concept being built and run now; Stage 3 is the full product (Section 1.5). |

## 1.4 References

| # | Title | Identifier / Version | Source |
|---|---|---|---|
| R1 | TalentPath — Finalized Project Idea | Team Inspira, Jatayu S6 | Project repository `docs/idea.md` |
| R2 | Architecture Document Template | TMP-AD-AD-5-002 | Virtusa Corporation |
| R3 | Agent2Agent (A2A) Protocol Specification | current public draft | a2a-protocol.org |
| R4 | Model Context Protocol Specification | current release | modelcontextprotocol.io |
| R5 | Experience API (xAPI) Specification | 1.0.3 | github.com/adlnet/xAPI-Spec |
| R6 | ESCO Classification | v1.2 | esco.ec.europa.eu |
| R7 | O*NET Database | 29.x | onetcenter.org |
| R8 | Judge0 CE Documentation | 1.13 | judge0.com |
| R9 | FastAPI Documentation | 0.11x | fastapi.tiangolo.com |
| R10 | Implementation traceability matrix | living | `docs/architecture/traceability.yaml` |

## 1.5 Delivery Stages

This document describes two stages side by side:

- **Stage 3 – Full product** is the target architecture. It is the main text of every section.
- **Stage 2 – Proof of concept (POC)** is what Team Inspira is building and running now. Where Stage 2 differs from Stage 3, the section has a **Stage 2 POC** note or a side-by-side table. Where a section has no such note, Stage 2 already works as described.

Both stages run the **same code**: the same learning loop, the same seven agents, the same access rules and the same tests. They differ in hosting, scale and which external services are switched on. Every Stage 3 service already sits behind an interface with a working Stage 2 implementation (Section 2.4), so moving from Stage 2 to Stage 3 changes configuration and hosting, not the learning logic.

| Area | Stage 2 – POC (now) | Stage 3 – Full product |
|---|---|---|
| Purpose | Prove the full learning and verification loop with a pilot group of real users | Run TalentPath for Virtusa associates and partner colleges at scale |
| Users and access | Invite-only: a Virtusa administrator invites managers, mentors and associates; mentors invite their students (Section 5.3) | Same access model, for all users |
| Learning features | The whole loop is built: entry options, diagnostic, roadmap, Learning Studio, checkpoints, weakness detection, assessment, viva, verification, analytics | Same |
| Languages that run code | Python and JavaScript | More languages through Judge0 (Java first) |
| Web client hosting | Vercel (static build; forwards `/api` to the backend) | Amazon CloudFront + S3 |
| Backend | One AWS EC2 t3.small (eu-west-1) running Docker Compose: one API instance with the seven agents in the same process | Amazon ECS on Fargate: 2+ API tasks and separate agent workers |
| Event bus | In-memory bus inside the API process | Redis Streams with consumer groups (Amazon ElastiCache) |
| Database | Supabase PostgreSQL (eu-west-1, session pooler); tables are created at start-up | Amazon RDS for PostgreSQL, Multi-AZ, pgvector, Alembic migrations, point-in-time recovery |
| Code execution | Judge0 1.13.1 on the same EC2 instance, one worker, token-protected, no public port | Judge0 on an ECS EC2 Auto Scaling group |
| AI model | Groq (`openai/gpt-oss-120b`), with the built-in curated tutor as the fallback (Grok and Gemini can be added as backups) | Grok (main) and Gemini (backup) |
| Speech | Browser speech synthesis and speech recognition | Whisper speech-to-text service; browser speech synthesis |
| Content retrieval (RAG) | Keyword ranking plus a built-in hashing embedder | BGE-M3 embedding service and pgvector |
| Activity records (xAPI) | Kept in the `Evidence` table | Also forwarded to a SQL LRS |
| Email | Gmail (SMTP with an app password) for invites, password resets and query replies; if a send fails, the link is shown to hand over | Email for invites, password resets and query replies through the organisation's mail service |
| HTTPS and addresses | Caddy with Let's Encrypt certificates on `*.sslip.io`; `talentpath-rose.vercel.app` | AWS Certificate Manager; an organisation domain |
| Secrets | `.env` file on the server, never in Git | AWS Secrets Manager |
| Logs and monitoring | Container logs on the server | Amazon CloudWatch logs and metrics |
| Backups | None scheduled yet | Automated RDS backups and point-in-time recovery |
| Capacity | A pilot group; one code run at a time; not load-tested | About 5,000 active learners (Section 2.2) |
| Availability | One server, no redundancy; containers restart automatically | 99.5% target (Section 2.8) |
| Cost | AWS free plan credits and free tiers of Vercel, Supabase and Groq | Pay-as-you-go AWS services |

The Stage 2 deployment is drawn in Figure 8 (Section 4.6), next to the Stage 3 deployment in Figure 7.

# 2 Architectural Goals and Constraints

The following requirements and objectives significantly shape the architecture. Each goal lists the assumptions it relies on.

**Constraints:**

- The technology stack is fixed by the project brief (Section 20 of R1): React, TypeScript, Vite, Tailwind and shadcn on the frontend; Python, FastAPI, Pydantic and SQLAlchemy on the backend; PostgreSQL with pgvector; Redis; A2A; MCP; Judge0; Whisper. The team chose **xAI Grok as the main LLM and Google Gemini as the backup**, and **AWS** as the production cloud.
- The project scope (Section 22 of R1) forbids Bayesian fusion, Monte Carlo forecasting, CP-SAT optimization and automated reskill-versus-hire decisions.
- Learner code must never run inside the main backend process in production.
- All demonstration data is synthetic.
- TalentPath is built exclusively for Virtusa: every account is created through a Virtusa administrator's or a mentor's invite.
- **Stage 2 POC:** hosting uses free tiers and the AWS free plan credits to keep the cost near zero: Vercel, one AWS EC2 instance, Supabase PostgreSQL, and Groq for the LLM. The pilot has real, invited users instead of synthetic data, so a privacy notice and recorded consent are required (Section 5.3).

## 2.1 Reusability

One learning engine serves all four learning roles. Roles differ **only** in the extra monitoring and management screens and in the data scope that the access policy allows. The Administrator role uses only the access management and help desk screens. The seven agents are common to all roles; there is no agent specific to one role.

Business rules live in `backend/app/core/` as plain functions that take a database session as their first argument. They have no FastAPI imports, so the same rules are reused by the REST API, the agents and the tests.

## 2.2 Scalability

The API is stateless (JWT), so it scales horizontally behind a load balancer. Agents are separate consumers of the event stream, so each agent can be scaled out independently through Redis Streams consumer groups. Code execution is moved to a Judge0 worker pool, which scales separately from the API. PostgreSQL is the single system of record. Analytics read from aggregate queries, which can move to a read replica later.

*Assumption:* a cohort of up to about 5,000 active learners in the demonstration phase.

> **Stage 2 POC:** one EC2 t3.small (2 vCPU, 2 GB memory plus 4 GB swap) runs one API instance with the agents in process and one Judge0 worker, so learners' code runs one submission at a time. This suits a pilot group and has not been load-tested. Only one API instance can run, because the in-memory event bus lives inside that process. To grow, first move to a larger instance, then to the Stage 3 layout.

## 2.3 Customizability

Roles, technologies, concepts, prerequisites and related-technology edges are **data** (the skill catalog), not code. Adding a new career role or technology does not need a deployment. Competency thresholds, verification weights and coach intervention rules are configuration values in one module (`backend/app/core/policy.py`).

## 2.4 Extendibility

Agents talk only through events and A2A messages, so a new agent (for example a *Project Readiness Agent*) can subscribe to existing events without changing the others. Tools are registered in the MCP tool registry with explicit schemas and per-agent grants. The LLM, code runner, event bus and speech services are each behind an interface with a development implementation and a production implementation.

## 2.5 Use of Existing Business Logic

TalentPath is a new system, so there is no legacy logic to move over. It reuses established public knowledge instead:

- ESCO and O*NET occupation-to-skill relations seed the role catalog.
- xAPI is used for the activity format.
- Judge0 is used for code execution, so no sandbox is built from scratch.

## 2.6 Time to Market

The project runs on a competition timeline. The architecture is therefore a **modular monolith** (one FastAPI service plus agent workers from the same codebase) rather than many microservices.

Agents use deterministic, rule-based decisions for anything that affects records, such as mastery, gaps, roadmap order and verification. The LLM is used for teaching, generating content and phrasing questions. This keeps the core testable without paid API calls. A predictable fake LLM provider lets the whole system run and be tested without any model API key.

## 2.7 Portability

Everything runs in Docker containers: on Docker Compose locally, and on AWS in production (Section 4.6), so the platform runs on any OS with Docker. SQLAlchemy keeps the data layer database-neutral: development and tests run on SQLite, and production runs on PostgreSQL with pgvector. The frontend is a static Vite build served from any static host or CDN.

> **Stage 2 POC:** production runs on Supabase PostgreSQL. The continuous integration build runs the backend tests on PostgreSQL 16 as well as SQLite, so the PostgreSQL path is tested on every change.

## 2.8 Availability

*Target:* 99.5% availability during evaluation windows.

- The API and agents are stateless and restart safely.
- Events are persisted in Redis Streams with consumer groups. An event that a crashed or failing agent did not acknowledge is reclaimed after an idle time and delivered again, by the same worker or another replica.
- The LLM has two providers. If Grok (main) fails or returns nothing, the same request goes to Gemini (backup). If both are unavailable, the tutor degrades to curated content and fixed hint ladders. Learning Mode keeps working.
- If Judge0 is unavailable or reports an internal error, the submission is retried once, then the user sees a clear "execution service busy" message and can submit again. Nothing is silently graded.

> **Stage 2 POC:** there is no availability target. Everything runs on one server; its containers restart automatically after a crash or a reboot, but while the server is down the app is down. The in-memory event bus does not redeliver: an event that an agent is handling when the API restarts is not handled again. The model chain is Groq, then Grok, then Gemini (each used only when its key is set), then the curated tutor, so learning never waits for a model.

## 2.9 Performance

These are targets, and they are verified in Appendix 2.

| Operation | Target |
|---|---|
| Non-AI API request | p95 < 300 ms |
| AI Tutor first response | p95 < 4 s (streamed) |
| Code execution with test cases | p95 < 5 s; 2 s CPU limit per test |
| Roadmap generation after diagnostic | < 2 s |
| Viva turn (STT + question generation) | p95 < 5 s |
| Manager candidate ranking (1,000 associates) | < 1 s |

> **Stage 2 POC:** these targets are for Stage 3 and have not been measured on the POC. With one Judge0 worker, code runs queue when several learners run code at the same moment.

## 2.10 Any Other Critical Goals Applicable

- **Data isolation between colleges:** a mentor sees only students from their own college. A manager sees only colleges they are explicitly authorized for. This is enforced on the server by a single access policy (`backend/app/core/access.py`), never only in the UI.
- **Evidence-backed decisions:** every mastery value, weakness, verification result and candidate recommendation can be traced to the logged evidence behind it and shown to the user.
- **Separating claims from verification:** self-reported skills, certificates and experience never produce a *verified* competency. Each user records their own claims (any catalog technology, with a level and whether it comes from self-assessment, a certificate or work experience); claims only decide what the diagnostic checks first.
- **Integrity of assessment:** Assessment Mode turns off the Studio tutor, hints and AI code suggestions on the server, not just in the UI. Each assessment has its own chatbot instead, so a learner who is stuck can still ask; every question asked is recorded, and an attempt that used the chatbot is practice that completes nothing (see the topic check and verification flows in 4.5). The independent assessment and its viva run proctored in the browser: full screen, copy, cut, paste, drag-and-drop and the right-click menu are blocked, and leaving full screen, the tab or the window is recorded on the server. A browser cannot stop someone switching tabs, so this is detected and recorded rather than prevented; three or more departures flag the verification result for human review without changing the score. The code-specific viva provides further evidence of understanding.
- **Fair viva:** answers are judged on technical reasoning in the transcript, never on accent, voice identity or speaking style. A text-based alternative is always available.
- **Human authority:** managers make the final selection. The system only ranks and explains.
- **Usable on any device and accessible:** the web client works on phones, tablets and desktops (the navigation becomes a drawer below 1024 px wide). Every control has a label that a screen reader can read and can be reached with the keyboard, and colour never carries meaning alone. Charts share one colour-blind-safe palette with text labels or a table beside them. Light and dark themes are both designed (dark is its own set of colour steps, not an inverted light theme), and the choice follows the system setting unless the user picks one.

# 3 Productization Assessment

## 3.1 Re-Usable Components

**Commonality and variability analysis**

| Common to all four learning roles (one implementation) | Varies by role |
|---|---|
| Profile and skill profile, three entry options, diagnostic assessment, gap analysis, roadmap, Learning Studio, weakness detection, adaptive teaching, independent assessment, viva, verification, personal analytics | Mentor: college monitoring mode (own college). Manager: academic analysis (authorized colleges), associate analysis, project talent selection. Associate: bench days and project dates used in roadmap scheduling. Student: escalations to the college mentor. |
| Help & queries (raise a query, follow the reply); show/hide password; privacy notice | Mentor: invites and manages the students of their own college. Manager: invites and manages mentors of the colleges granted to them. Administrator (Virtusa): colleges, invites for managers, mentors and associates, manager college grants, removing access, answering queries. |

**Components designed for reuse outside TalentPath:**

- **Skill knowledge graph** (`core/knowledge_graph.py`) — a NetworkX graph of roles, technologies, concepts, prerequisites and related technologies.
- **Concept mastery engine** (`core/mastery.py`) — evidence-weighted mastery that works for any concept catalog.
- **Code runner interface** (`core/code_runner.py`) — Judge0 and local adapters behind one interface.
- **Viva generator** (`core/viva.py`) — builds questions from code structure for any Python submission.
- **Event bus and A2A layer** (`agents/bus.py`, `agents/a2a.py`) — reusable for any multi-agent system.

## 3.2 Analyze Architectural Frameworks in Repository

| Framework | Used for | Reuse decision |
|---|---|---|
| FastAPI + Pydantic | REST API, request validation, OpenAPI docs | Reuse |
| SQLAlchemy 2 + Alembic | ORM and schema migrations | Reuse |
| NetworkX | Knowledge graph, prerequisite ordering (topological sort) | Reuse |
| Redis Streams | Persistent event bus with consumer groups | Reuse (in-memory bus with the same interface for development and tests) |
| Monaco Editor | Live coding environment | Reuse |
| shadcn/ui + Tailwind | UI primitives | Reuse (components are copied into the repository) |
| Recharts | Analytics charts | Reuse |
| Built in-house | Mastery engine, weakness detection, roadmap scheduler, viva generator, verification, talent matching, agents | Build — these are the core innovation |

## 3.3 Identify and Analyze Open Source and COTS Products

Licences must be confirmed by the legal reviewer before production use. Judge0 is GPL-3.0 and runs as a **separate network service**; TalentPath does not link to or change its code.

| Product | Type | Licence | Usage |
|---|---|---|---|
| React, Vite, TypeScript | Open source | MIT / Apache-2.0 | Frontend |
| Tailwind CSS, shadcn/ui | Open source | MIT | Styling |
| Monaco Editor | Open source | MIT | Code editor |
| Recharts | Open source | MIT | Charts |
| FastAPI, Pydantic, SQLAlchemy, Alembic | Open source | MIT | Backend |
| PostgreSQL, pgvector | Open source | PostgreSQL Licence | Database, vectors |
| Redis | Source-available / open source | RSALv2/SSPLv1/AGPLv3 (version-dependent) | Cache, event streams |
| NetworkX | Open source | BSD-3 | Knowledge graph |
| Judge0 CE | Open source | GPL-3.0 | Code execution service |
| Whisper | Open source | MIT | Speech-to-text |
| BGE-M3 | Open model | MIT | Embeddings |
| SQL LRS | Open source | Apache-2.0 | xAPI Learning Record Store |
| ESCO | Public dataset | EU open-data reuse terms | Skill taxonomy |
| O*NET | Public dataset | CC BY 4.0 | Occupation taxonomy |
| xAI Grok API | Commercial service | xAI API terms | LLM (main) |
| Gemini API | Commercial service | Google API terms | LLM (backup) |
| Amazon Web Services | Commercial cloud | AWS Customer Agreement | Production hosting (Section 4.6); in Stage 2, one EC2 instance |
| Vercel | Commercial service | Vercel terms (Hobby plan: personal, non-commercial use) | Stage 2: web client hosting |
| Supabase | Managed PostgreSQL | Supabase terms | Stage 2: database |
| Groq API | Commercial service | Groq API terms | Stage 2: LLM |
| Caddy | Open source | Apache-2.0 | Stage 2: HTTPS reverse proxy with automatic certificates |
| Gmail SMTP | Commercial service | Google terms | Stage 2: email (invites, password reset, query replies) |
| Resend | Commercial service | Resend terms | Alternative email service (optional) |

# 4 System Architecture

This section describes the software architecture of TalentPath and how it is represented. Five views are used: Logical, Use Case, Implementation, Process and Deployment. Diagrams are kept as `.svg` (with `.png` copies for this document) in `docs/architecture/diagrams/` and are produced from `docs/architecture/diagrams/build_diagrams.py`.

| Models | Traceability matrix — `docs/architecture/traceability.yaml` (YAML, machine-checked) |
|---|---|
| Diagrams | .svg format — `docs/architecture/diagrams/*.svg` |

## 4.1 Overview

TalentPath is made of key components that work independently and relate only through defined interfaces: REST APIs, domain functions, events and MCP tools.

The application is divided into three tiers:

1. **User Interface Services:** the React single-page app with role-aware dashboards and the Learning Studio.
2. **Business Services:** the FastAPI application layer, the core domain modules and the seven agents, which communicate through the event bus and A2A.
3. **Data Services:** PostgreSQL with pgvector, Redis, the xAPI Learning Record Store, and external AI and execution services (Grok, Gemini, Judge0, Whisper).

> **Stage 2 POC:** the data services are Supabase PostgreSQL and Judge0, with Groq as the optional AI service. Redis, the Learning Record Store, Whisper and the embedding service are not used; each has a working built-in alternative (Section 1.5).

Each layer handles one well-defined area of the application.

**The learning loop**, from start to finish:

1. **Entry:** Role / Technology / Recommendation → **Skill profiling:** claimed skills decide what to assess.
2. **Diagnostic assessment:** the measured results decide what to teach → **Gap analysis** at technology and concept level.
3. **Roadmap:** prerequisite graph combined with the available time → **Learning Studio:** Tutor + Tasks + Editor sharing one context.
4. **Weakness detection** from evidence → **adaptive intervention and roadmap change** → reassessment.
5. **Independent assessment** → **code-specific viva** → **verification**.
6. Result: the verified profile is updated, **or** targeted retraining starts.

![Figure 1: TalentPath learning and verification loop](diagrams/learning_loop.png)

## 4.2 Logical/Functional View

The diagram below shows the logical components of each layer and how they depend on each other. Dependencies only point downward. Agents reach the domain through MCP tools, not by importing the API layer.

![Figure 2: Package and layering diagram](diagrams/logical_layers.png)

| Layer | Components (ID) | Responsibility |
|---|---|---|
| User Interface | C01 Web client | Role dashboards, three entry options, Learning Studio (Tutor / Monaco editor / Tasks), Assessment Mode, voice viva, analytics, invite acceptance, password reset, access management (Invite & colleges, Invites, People), help desk (Help & queries, Queries) |
| Application / API | C02 REST API, C03 Authentication & RBAC, C24 Real-time channel | HTTP endpoints, JWT, role and college-scope policy, invites, password reset, sign-in limits, help desk, email, WebSocket notifications |
| Agents | C21 Seven agents, C18 Event bus, C19 A2A layer, C20 MCP tool registry | Autonomous reactions to events, adaptive teaching, re-planning, escalation |
| Domain (core) | C04 Catalog & knowledge graph, C05 Recommendation, C06 Skill profile & mastery, C07 Assessment engine, C08 Gap analysis, C09 Roadmap scheduler, C10 Studio context, C12 Weakness detection, C13 Viva engine, C14 Verification, C15 Talent selection, C16 Analytics, C23 Activity log (xAPI), C25 Content retrieval (RAG) | All business rules, testable against a real database |
| Integration | C11 Code runner, C17 LLM provider, C26 Speech services | Adapters to Judge0, Grok (main LLM), Gemini (backup LLM), Whisper and browser speech |
| Data | C22 Persistence | SQLAlchemy models, PostgreSQL/pgvector (SQLite in development) |

**The seven agents (C21):**

| # | Agent | Subscribes to | Emits / acts |
|---|---|---|---|
| A1 | Skill Profiling Agent | `profile.updated`, `diagnostic.completed`, `competency.verified`, `competency.not_met` | Updates claimed, assessed and verified skills; keeps verification history → `profile.assessed` |
| A2 | Role and Gap Analysis Agent | `goal.selected`, `profile.assessed`, `project.created` | Required competencies, technology and concept gaps, recommendations, candidate matching → `gap.analyzed`, `candidates.ranked` |
| A3 | Learning Path Agent | `gap.analyzed`, `weakness.detected`, `schedule.slipped`, `competency.not_met` | Builds and changes roadmaps, targeted retraining → `roadmap.created`, `roadmap.modified` |
| A4 | Content Curation and Tutor Agent | `tutor.asked`, `intervention.requested` | Context-aware teaching, progressive hints, targeted exercises → `exercise.generated` |
| A5 | Assessment Agent | `goal.selected`, `assessment.submitted`, `viva.answered` | Diagnostics, grading, viva questions and follow-ups, final verification → `diagnostic.ready`, `viva.completed`, `competency.verified`/`competency.not_met` |
| A6 | Coach Agent | `code.executed`, `quiz.answered`, `hint.requested`, `tutor.asked`, `roadmap.tick`, `check.finished` | Weakness detection, hint-dependence and delay detection, interventions, reassessment requests, mentor escalation → `weakness.detected`, `intervention.requested`, `mentor.escalated` |
| A7 | Analytics Agent | all events | Progress, mastery, college and workforce aggregates |

## 4.3 Use Case View

These use cases are architecturally significant: they exercise most components or show a key point of the architecture.

![Figure 3: Use case diagram](diagrams/use_cases.png)

| ID | Use case | Actors | Architectural significance |
|---|---|---|---|
| UC1 | Start learning through Role / Technology / AI Recommendation | All roles | Knowledge graph, recommendation explanations, A2 |
| UC2 | Take diagnostic assessment | All roles | Adaptive question choice, claimed vs assessed separation, A1 and A5 |
| UC3 | Follow personalized roadmap | All roles | Prerequisite ordering, time budget (bench days for associates), A3 |
| UC4 | Learn in the AI Learning Studio | All roles | Studio home: the current goal, the active roadmap with its stacks and next topics, recently studied topics and earlier goals, each with Continue or Resume; shared context across Tutor, Tasks and Editor; code runner (graded tests and an ungraded free-run terminal); RAG; A4 |
| UC5 | Receive adaptive intervention | All roles (system-initiated) | Event-driven chain A6 → A4 + A3 → reassessment |
| UC6 | Take independent assessment and voice viva | All roles | Assessment Mode enforced on the server, AST-based viva, STT/TTS, A5 |
| UC7 | View verified profile and personal analytics | All roles | Evidence trace, A1 and A7 |
| UC8 | Monitor own college's students; receive escalations | Mentor | College-scoped RBAC, A6 escalation |
| UC9 | Analyze authorized colleges and compare them | Manager | Scoped aggregates, A7 |
| UC10 | Analyze associate competencies | Manager | Workforce aggregates, A7 |
| UC11 | Create project requirement and select talent | Manager | Transparent matching on verified skills only, human decision, A2 |
| UC12 | Raise a query and follow the reply | All learning roles | Help desk (`core/queries.py`); only the owner and administrators see a query; email on each reply |
| UC13 | Invite people, add colleges, manage access | Administrator; Manager (mentors of granted colleges); Mentor (own students) | Invite-only access, one-time hashed links, college scoping of invites, removing access refused at sign-in and on every request (C03) |
| UC14 | Answer and resolve queries | Administrator | Status flow open → answered → resolved; email to the user |

## 4.4 Implementation/System View

The implementation model is one repository with a Python backend and a TypeScript frontend. The table lists the architecturally significant parts; `traceability.yaml` maps each component ID to its code and tests.

![Figure 4: Implementation view](diagrams/implementation.png)

| Path | Contents |
|---|---|
| `backend/app/core/` | Domain modules (C04–C16, C23, C25) and `policy.py` (thresholds and weights) |
| `backend/app/agents/` | `bus.py`, `a2a.py`, `mcp_tools.py`, `runtime.py`, and one module per agent (A1–A7) |
| `backend/app/ai/` | LLM provider interface, Groq, Grok and Gemini backends behind one fallback chain, deterministic fake provider; speech adapters |
| `backend/app/api/` | FastAPI routers, JWT authentication, dependencies, WebSocket, sign-in attempt limits (`ratelimit.py`), access management (`routes/admin.py`) and help desk (`routes/queries.py`) |
| `backend/app/db/` | SQLAlchemy models and session; `backend/alembic/` holds migrations |
| `backend/app/seed.py` | Synthetic catalog, colleges, users and projects (labelled synthetic); used only when `TALENTPATH_SEED_DEMO` is on (development and tests) |
| `backend/app/core/accounts.py`, `queries.py`, `mailer.py` | Invites, password reset, removing access, consent; help desk; email (SMTP or Resend) |
| `backend/app/admin_cli.py` | Server commands: invite the first administrator, empty the database |
| `deploy/aws/`, `frontend/vercel.json` | Stage 2 deployment: Docker Compose for the EC2 server, setup and update scripts, Vercel rewrites |
| `backend/tests/` | Pytest: domain tests against a real database, agent-chain tests, API tests |
| `frontend/src/` | `pages/` per role and mode, `features/studio/` (Tutor, Editor in the centre, Tasks on the right; resizable panels on wide screens, where the sidebar folds to an icon rail to give the workspace full width, and an "All progress" button returns to the Studio home, one panel per tab on narrow screens; safe Markdown rendering of tutor replies), `features/viva/`, `components/ui/` (shadcn primitives with loading, empty and error states), `components/Layout.tsx` (responsive shell with no top bar on wide screens: the sidebar holds the mode switcher for mentors and managers, search, the current goal, theme and agent notifications; phones keep a slim top bar with the menu button), `components/SearchPalette.tsx` (Ctrl+K search over screens, roles, technologies and topics), `lib/theme.ts` (light, dark or system theme), `components/toast.tsx`, `components/charts.tsx` (shared chart style), `lib/api.ts`. Screens other than sign-in and the dashboard are loaded when first opened, so the code editor and charts are not part of the first download. |
| `docs/architecture/` | This document, diagrams, traceability matrix, Word export tooling |
| `scripts/check_sync.py` | Document ↔ code consistency check (run in CI) |

## 4.5 Process/Thread View

**Processes:**

- **api:** a Uvicorn process with an async event loop. It handles HTTP and WebSocket traffic and publishes events.
- **agents:** the agent worker (`python -m app.agents.worker`, same image as the API) runs one consumer thread per agent, each reading its own Redis Streams consumer group under a per-process consumer name (`<agent>@<host>:<pid>`). More worker replicas can be added for load: they share each agent's events, and a replica takes over events that a crashed one read but did not acknowledge. In development and tests, all agents run in-process on the in-memory bus, which delivers events in a fixed, predictable order.
- **judge0-server and judge0-workers:** run the code in a sandbox.
- **whisper:** the STT service.
- **postgres, redis, lrs:** data services.

> **Stage 2 POC:** there is no separate agents process: the seven agents run inside the single `api` process on the in-memory bus. Email is sent from the `api` process after the response (FastAPI background tasks) for query notifications, and during the request for invites, so the administrator sees whether the email went out.

**Adaptive intervention flow (UC5):**

1. The learner runs code in the Studio. The API calls the code runner, stores the result as evidence (an xAPI statement) and publishes `code.executed`. A free run in the terminal (the learner's own input, `POST /api/studio/scratch`) is not graded and is not recorded as evidence: only graded exercises, quizzes and assessments move mastery. The code runner executes Python and JavaScript only; a technology without its own runtime can name a `practice_language` in the catalog (for example REST APIs, authentication and SQL in Python, using only the standard library such as `sqlite3`, `hashlib` and `hmac`; TypeScript and Node.js in JavaScript). Its topics then open in that language with a runnable starter from `data/starters.json`, and the editor says which language is used. Every topic opens as a lesson: the context (`GET /api/studio/context`) carries a `lesson` (objective, theory, key points, worked example, watch-outs and the task in the editor: the next unsolved practice exercise, otherwise a task from the starter, otherwise the quick check), and on a topic the learner has not discussed yet the tutor writes the first message itself (`POST /api/studio/tutor/start`, once per topic): a greeting by first name, the idea, and the task.

The Studio home (`GET /api/studio/overview`) lists what is in progress in two columns, technology stacks and career roles. Each goal in progress (up to four at once) shows its diagnostic when no roadmap exists yet, or its roadmap with per-stack progress, mastery and next topic; a stack is shown once even when several goals need it. Below are recently studied topics from learning-mode evidence and stopped goals. `POST /api/studio/resume` makes a stopped goal active again and rebuilds its roadmap from today's mastery, without a new diagnostic.

Several goals run side by side, each with its own roadmap (`GET /api/roadmaps` returns them with overall progress). The learner's daily study hours are split between the active roadmaps and every roadmap is rescheduled when a goal is added or stopped (`POST /api/goals/{id}/stop`). A topic that two goals need is learned once: clearing it marks it done in every active roadmap.
2. The **Coach Agent (A6)** reads the recent evidence for the current concept: repeated failures, error types, hint use and time spent. If the weakness rule fires, it publishes `weakness.detected` with the evidence IDs.
3. The **Tutor Agent (A4)** reacts with a simpler explanation plus a targeted exercise (`exercise.generated`). The teaching strategy changes on each attempt: analogy → worked example → step-by-step trace.
4. The **Learning Path Agent (A3)** inserts a remediation step before the next roadmap item (`roadmap.modified`).
5. When the targeted exercise passes, A6 requests a reassessment. If the concept is mastered, the roadmap continues.
6. If the learner still struggles after the configured number of strategies, A6 publishes `mentor.escalated`. Escalation applies to students and goes to their college mentor.

![Figure 5: Agent event flow for adaptive intervention](diagrams/agent_flow.png)

**Topic check flow:**

1. A learn, remediation or checkpoint item on a roadmap is not marked done by hand (`POST /api/roadmap/items/{id}/complete` returns 403 `check_required` for these). The learner starts a topic check instead (`POST /api/checks`). A topic check has the topic's own questions, a generated one and, for an executable technology, a short coding task; a topic with few questions borrows questions from its direct prerequisites so the check has at least four. A checkpoint covers the topics of its roadmap section (sections hold 3 to 6 topics, at most about 8 hours); it asks about 6 questions spread over those topics plus up to 2 coding tasks, and the next section stays locked (403 `section_locked`) until it is passed. A retake asks questions the learner has not seen, where the bank allows.
2. While a check is open, the Studio tutor and hint endpoints return 403 `topic_check_active` (same server-side lock as Assessment Mode), so every doubt goes through the check's own chatbot (`POST /api/checks/{id}/help`). The chatbot teaches the idea (Why we use it, Explanation, an unrelated Example) without giving the answer. Asking is allowed, but each doubt is recorded and the attempt becomes practice. An abandoned check stops locking the tutor after 60 minutes.
3. Answers are recorded as evidence (source `topic_check`; an answer given after asking the chatbot counts only as a quiz answer) with no feedback until the end. On finish (`POST /api/checks/{id}/finish`) the score is the share of correct answers. The roadmap item is marked done only when the score is 70% or more **and** the chatbot was not used.
4. The result (`core/help_review.py`, shared with the independent assessment) labels each topic from its answers and doubts (correct +1, correct after a doubt +0.5, wrong 0, each doubt -0.25 up to -0.5): strong (0.8 or more), needs practice (0.5 or more) or weak, with the reasons. Every topic that is not strong is re-taught, one at a time. Each weak concept is taught again (LLM worked example built from the doubts; curated content when no model is configured), and the LLM writes a short analysis with a next step. The learner then retakes the check on their own.

**Verification flow (UC6):**

1. The learner submits an independent assessment in Assessment Mode. Studio tutor and hint endpoints return 403 while an assessment session is open; the assessment has its own chatbot (`POST /api/assessments/{id}/help`, which also sees the learner's current code). If the chatbot was used, finishing the assessment does not start the viva: the result is marked `counted: false`, the doubts and test results are analysed and the weak concepts re-taught (as in the topic check flow), and the learner retakes the assessment. A viva cannot be started for an attempt that is not counted.
2. The **Assessment Agent (A5)** grades the submission against hidden test cases and quality checks.
3. A5 parses the submitted code (Python AST) to find functions, data structures, loops, recursion and error handling, runs it on two inputs, and plans 15 questions in 6 rounds (`core/viva_plan.py`): understanding 3, code-specific 4, trace the output 2, complexity 2, edge cases and bugs 2, change and concept 2. With a model configured, the model writes them as JSON and the server validates them (rounds, real line numbers, 2 to 4 key ideas, no duplicates or repeats); templates that quote the code fill any gap.
4. Viva turns: TTS reads the question → microphone → Whisper STT (or typed text, always editable before sending) → answer evaluation (trace answers against the program's real output; others by meaning with a model, otherwise by rubric) → a simpler probe or a deeper follow-up (at most 5), so 15 to 20 questions. The learner can end the viva early; unanswered questions then score zero, so ending early never raises the result.
5. The viva score is the weighted average of the round scores (15/25/20/15/15/10). It passes at 85% or more with no round below 60%; below that the weak rounds are re-taught and the viva can be retaken with new questions (`POST /api/viva/{id}/retake`) up to 3 times, then a mentor review is raised. A5 computes the verification result, with the proctoring summary attached (not scored). A1 updates the verified profile, or A3 creates a retraining plan.

Proctoring events are posted to `POST /api/assessments/{id}/integrity` while the assessment or its viva is open; `POST /api/viva/{id}/end` ends the viva early.

![Figure 6: Viva sequence](diagrams/viva_sequence.png)

## 4.6 Deployment View

**Local production-like deployment (Docker Compose, one host):**

| Node / container | Software | Talks to |
|---|---|---|
| Browser | React SPA, Monaco, Web Speech API (TTS), MediaRecorder | `web` over HTTPS, WSS |
| `web` | Nginx serving the Vite build; reverse proxy for `/api` and `/ws` | `api` |
| `api` | FastAPI + Uvicorn (2+ replicas) | `postgres`, `redis`, `judge0`, `whisper`, Grok API, Gemini API |
| `agents` | Agent workers (same image as `api`, different command) | `redis` (streams), `postgres`, `lrs`, Grok API, Gemini API |
| `postgres` | PostgreSQL 16 + pgvector | — |
| `redis` | Redis 7 (cache + streams) | — |
| `judge0` | Judge0 CE server + workers (+ own Postgres/Redis) | — (no outbound network for submissions) |
| `whisper` | Whisper STT service | — |
| `lrs` | SQL LRS | `postgres` |
| `embeddings` | Text Embeddings Inference serving BAAI/bge-m3 | — |
| External | xAI Grok API (main LLM), Google Gemini API (backup LLM) | HTTPS |

**Production deployment (AWS):** the same container images run on AWS. Each Compose service maps to a managed service:

| Compose service | AWS service | Notes |
|---|---|---|
| Browser entry | Amazon CloudFront + Amazon S3 (static Vite build); Application Load Balancer for `/api`, `/mcp` and `/ws` | ALB supports WebSocket. TLS certificates from AWS Certificate Manager. |
| `api` | Amazon ECS on AWS Fargate, 2+ tasks with auto scaling | Private subnets; images in Amazon ECR |
| `agents` | Amazon ECS on AWS Fargate (same image, worker command) | One service; scales with Redis Streams lag |
| `postgres` | Amazon RDS for PostgreSQL 16, Multi-AZ, `pgvector` extension | Automated backups and point-in-time recovery |
| `redis` | Amazon ElastiCache for Redis | Cache and Streams |
| `judge0` | Amazon ECS on EC2 (Auto Scaling group) | Judge0 needs privileged containers, which Fargate does not allow. Its subnet has no route to the internet. |
| `whisper` | Amazon ECS on EC2 (GPU instance optional) | Private, reached only by `api` |
| `lrs` | Amazon ECS on AWS Fargate (SQL LRS on its own RDS PostgreSQL database) | Private, reached only by `agents` |
| `embeddings` | Amazon ECS on EC2 (GPU instance optional) | Private, reached by `api` and `agents` |
| Secrets | AWS Secrets Manager | JWT secret, MCP token, LRS secret, `XAI_API_KEY`, `GEMINI_API_KEY`, injected into ECS tasks |
| Logs and metrics | Amazon CloudWatch Logs and metrics | Structured JSON logs (Section 5.5) |
| Outbound to Grok and Gemini | NAT gateway from the private subnets | Security groups allow only the needed ports between services |

The infrastructure-as-code for AWS is not written yet (see C27 in Section 6). Compose is the tested reference for the AWS layout.

**Stage 2 POC deployment (live now):** the web client is at `https://talentpath-rose.vercel.app` and the backend at `https://52-50-216-240.sslip.io`. Setup scripts are in `deploy/aws/` and the steps are in `docs/deploy.md`.

| Node / container | Software | Talks to |
|---|---|---|
| Browser | React SPA, Monaco, browser speech synthesis and speech recognition | Vercel over HTTPS; the backend directly over WSS for `/ws` (Vercel does not forward WebSockets) |
| Vercel | Static Vite build; rewrites `/api`, `/a2a`, `/mcp` and `/health` to the backend | `caddy` |
| `caddy` (EC2) | Caddy reverse proxy, automatic Let's Encrypt certificate for `52-50-216-240.sslip.io` | `api` |
| `api` (EC2) | FastAPI + Uvicorn, one instance, the seven agents on the in-memory bus | Supabase, `judge0`, Groq API |
| `judge0`, `judge0-workers` (EC2) | Judge0 CE 1.13.1, one worker, token required, no public port, no network for user code | its own `judge0-db` (PostgreSQL) and `judge0-redis` |
| Supabase | PostgreSQL, eu-west-1, session pooler on port 5432, TLS | — |
| External | Groq API (when `GROQ_API_KEY` is set and `TALENTPATH_LLM=live`) | HTTPS |

The EC2 instance is a t3.small with a 40 GB disk (the Judge0 image does not fit in 20 GB), 4 GB swap and cgroup v1 (Judge0 1.13 needs it). Its security group opens ports 80 and 443 to everyone and SSH only to the team's address. Each container has a memory limit so that the backend and Judge0 fit in 2 GB.

| Stage 2 POC | Becomes in Stage 3 |
|---|---|
| Vercel | CloudFront + S3 |
| `caddy` on EC2 with an `sslip.io` address | Application Load Balancer with an ACM certificate and an organisation domain |
| One `api` container with in-process agents | ECS Fargate `api` tasks (2+) and a separate `agents` service on Redis Streams |
| Supabase PostgreSQL | Amazon RDS for PostgreSQL, Multi-AZ, pgvector |
| `judge0` on the same EC2 instance | Judge0 on an ECS EC2 Auto Scaling group in a subnet with no internet route |
| `.env` file on the server | AWS Secrets Manager |
| Groq API | Grok API (main) and Gemini API (backup) |

**Development deployment:** one process (`uvicorn`) running the API and the in-process agents, SQLite, the fake LLM, and a local code runner limited to Python with a timeout. The local runner is **only for development and is refused when `TALENTPATH_ENV=production`**. The frontend runs on the Vite dev server.

![Figure 7: Deployment view (Stage 3 full product)](diagrams/deployment.png)

![Figure 8: Stage 2 POC deployment (live)](diagrams/deployment_poc.png)

# 5 General Architecture for Core Technical Services

## 5.1 Persistence

**Strategy:** PostgreSQL is the single system of record, accessed through SQLAlchemy 2. Schema changes go through Alembic migrations. pgvector stores content embeddings for RAG. Evidence is **append-only**: mastery and verification values are derived from it and can always be recomputed.

**Main entities:**

- Identity and organisation: `User` (role, college, employee fields), `College`, `ManagerCollegeGrant`, and for access management `Invite`, `PasswordReset`, `AccountStatus` and `ConsentRecord`.
- Help desk: `SupportQuery`, `SupportMessage`.
- Catalog: `Role`, `Technology`, `Concept`, and the edge tables in the catalog graph.
- Learning: `LearningGoal`, `SkillClaim`, `ConceptMastery`, `Evidence`, `Roadmap`/`RoadmapItem`.
- Assessment: `AssessmentSession`, `Submission`, `VivaSession`/`VivaTurn`.
- Results and workforce: `VerifiedSkill`, `Escalation`, `Project`/`ProjectRequirement`.
- Integration: `EventLog`.

**Trade-offs:**

- We use SQLite for development and tests, which means no Postgres server and fast tests. The continuous integration build also runs every backend test on PostgreSQL 16. pgvector is not used yet (Section 5.7).
- The knowledge graph is stored relationally and loaded into NetworkX in memory. The catalog is small (hundreds to a few thousand nodes), so a graph database is not justified.

**Decision:** *Reuse* (PostgreSQL / SQLAlchemy).

> **Stage 2 POC:** the database is Supabase PostgreSQL, reached through its session pooler (port 5432) with TLS; the transaction pooler is not used. Tables are created at start-up (`create_all`), and new tables are added the same way; the Alembic migrations are not kept up to date yet, so Stage 3 must bring them in line before RDS. pgvector is not used: retrieval similarity is computed in the application. `python -m app.admin_cli wipe --yes` empties the database (used once, to remove the demo data before the pilot).

## 5.2 Inter-process Communication

**Strategy:**

- **Frontend ↔ backend:** REST/JSON. The OpenAPI schema is generated by FastAPI.
- **Server → browser:** WebSocket pushes for interventions, escalations and roadmap changes. Notifications are read from the `EventLog` table with a cursor, not from process memory, so events produced by the separate agent worker reach the browser exactly like events produced inside the API. `GET /api/notifications?after=` is the polling fallback.
- **Agent ↔ agent:** platform events on an **event bus** with one interface, `publish(topic, payload)` and `subscribe(topic, handler)`. There are two implementations: `InMemoryBus` (development and tests; delivery order is fixed) and `RedisStreamsBus` (production; consumer groups, at-least-once delivery, idempotent handlers keyed by event ID).
- **A2A:** each agent publishes an **Agent Card** (name, description, skills, events handled) at `/a2a/agents`. It accepts JSON-RPC `message/send` requests at `/a2a/{agent}`, so agents or external A2A clients can address an agent directly.
- **MCP:** agents reach data and side effects only through registered **MCP tools**, such as `get_concept_mastery`, `run_code`, `insert_roadmap_step`, `create_escalation` and `search_content`. Each tool has a JSON input schema, and each agent has an explicit grant list. The registry checks every call. The same registry is served over the MCP wire protocol (JSON-RPC 2.0, protocol version 2025-06-18) at `POST /mcp?agent=<name>`. The endpoint supports `initialize`, `ping`, `tools/list` and `tools/call`. A caller authenticates with a service token (`TALENTPATH_MCP_TOKEN`), and acts as one named agent, so it sees and can call only the tools granted to that agent. A tool that is refused or given invalid input returns an MCP error result and changes nothing in the database.

> **Stage 2 POC:** the agents run on `InMemoryBus` inside the single API process, and the WebSocket connects straight to the backend address (`VITE_WS_URL`) because Vercel does not forward WebSockets. REST calls go through Vercel's rewrites, so the browser sees one address for the app and the API.

**Alternatives:** Kafka, rejected as too much to operate at this scale; direct function calls between agents, rejected because they couple the agents and give up autonomy.

## 5.3 Authentication and Authorization

**Authentication:** email and password, with passwords hashed using bcrypt. On login the server issues a **JWT** access token (HS256, short expiry) containing `sub`, `role` and `college_id`.

**Authorization** works in two layers, both in `core/access.py`:

1. **Role capability matrix:** the table in Section 16 of R1, plus three capabilities added for real use: `admin.manage` (Administrator only), `mentors.invite` (Manager, granted colleges only) and `students.invite` (Mentor). For example, `project.create` is for managers only.
2. **Data scope:** these rules are enforced in every query.
   - Mentors see students where `student.college_id == mentor.college_id`.
   - Managers see students only from colleges in their `ManagerCollegeGrant` list. Managers see all associates.
   - Students and associates see only their own data.

**Access is given, not taken (invite-only):** on a real deployment (`TALENTPATH_OPEN_SIGNUP=false`, `TALENTPATH_SEED_DEMO=false`) nobody signs up openly. A Virtusa **administrator** (role `admin`, capability `admin.manage`, no learning screens) adds colleges and invites managers (with their college grants), mentors (with their college), associates and other administrators. A **manager** invites mentors, only for the colleges granted to them (capability `mentors.invite`), and can create reset links for, remove and give back access to the mentors of those colleges. A **mentor** invites the students of their own college (capability `students.invite`). An invite is a one-time link valid for 7 days; the person sets their name and password and must accept the privacy notice (a `ConsentRecord` stores the notice version). The first administrator is created on the server with `python -m app.admin_cli invite-admin EMAIL`. Code: `core/accounts.py`, `api/routes/admin.py`.

**Account recovery and removal:** "Forgot password" emails a one-time reset link (60 minutes) when email (Resend) is configured, and gives the same answer whether or not the address has an account. An administrator (any account) or a mentor (their students) can also create a reset link to hand over. They can remove and give back access (`AccountStatus`); a removed account is refused at sign-in and on every request. Only SHA-256 hashes of invite and reset tokens are stored.

**Help desk:** every signed-in user except administrators can raise a query (account, learning, assessment, technical or other) on the Help & queries screen and follow the conversation there. Administrators see all queries on a separate Queries screen, filter them by status (open, answered, resolved), reply and resolve them. A reply from an administrator sets the query to *answered*; a reply from the user re-opens it; the user can mark it resolved. Administrators are emailed about new queries and the user about each reply. Code: `core/queries.py`, `api/routes/queries.py`, tables `SupportQuery` and `SupportMessage`.

**Email:** invites, password reset links and help-desk replies are sent through an SMTP server (in Stage 2, Gmail with an app password, port 587 with STARTTLS) or through Resend. A failed send never blocks the action: the invite or reset link is still shown to the administrator or mentor to hand over (`core/mailer.py`).

**Sign-in attempt limits:** failed sign-ins are limited to 5 a minute per email and 20 a minute per client address; forgot-password, reset and invite links are limited per address too (`api/ratelimit.py`, in-process, enough for one instance).

**Assessment Mode lock:** while a user has an open assessment session or topic check, the tutor, hint and exercise-generation endpoints refuse requests. This is checked on the server. The assessment's own chatbot is the only AI help available, and using it makes the attempt practice.

**Decision:** *Build* the policy (it is domain-specific); *reuse* PyJWT and bcrypt.

## 5.4 Error Handling

- Domain functions raise typed errors: `NotFound`, `Forbidden`, `Conflict`, `Invalid` and `ExternalServiceError`, plus `Unauthorized` (401) and `TooManyRequests` (429, Section 5.3). One FastAPI exception handler maps them to HTTP 404/403/409/422/503 (and 401/429) with a JSON body `{error, message, request_id}`. Pydantic validates every request.
- **Agent handlers** catch their own exceptions, log them with the event ID and do **not** acknowledge the event. The worker reclaims unacknowledged events after an idle time (`XAUTOCLAIM`) and delivers them again. After 3 deliveries the event goes to a dead-letter stream for inspection. Handlers are idempotent per event ID, so a redelivered event that was already handled changes nothing.
- **External services** (Grok, Gemini, Judge0, Whisper, embeddings) are wrapped with timeouts and one retry, then a graceful fallback. Examples: Gemini when Grok fails and curated hints when both fail; "execution service busy" instead of a false fail, including when Judge0 reports its own internal error; keyword-only retrieval when the embedding service is down.
- **Web client:** every screen shows a placeholder while it loads, a message with a Retry button when a request fails, and a guiding message when there is nothing to show yet. Actions (save, mark done, send feedback, select candidates) show progress on their button and report success or failure in a short notice. An expired session returns the user to sign-in and then back to the page they were on. A screen that crashes shows a recoverable error instead of blanking the whole app. The notification channel reconnects automatically if the connection drops.

## 5.5 Logging

- **Application logs:** structured JSON logs with `request_id`, `user_id` and `event_id`.
- **Learning activity:** every learning interaction is logged as an **xAPI statement** (actor, verb, object, result, context). Examples: *answered* a quiz, *executed* code, *requested* a hint, *passed* an assessment. These statements are stored in the `Evidence` table. The agent worker forwards them in batches to SQL LRS. A cursor records the last forwarded statement, so a failed batch is retried, and no statement is sent twice. Each statement has a stable ID, and its actor is a pseudonymous account (`user-<id>`), so no name or email address leaves the platform. A learner can read their own statements at `GET /api/me/statements`. Evidence is the basis for mastery, weakness detection and analytics.
- **Agent decisions:** every event published by an agent is stored in `EventLog`, with the IDs of the evidence it relied on. This gives an audit trail that explains every decision.

> **Stage 2 POC:** application logs are the container logs on the server (`docker compose logs`). xAPI statements stay in the `Evidence` table; no Learning Record Store is connected. The agent audit trail (`EventLog`) works as described and is shown on the Agent activity screen.

## 5.6 Transaction Management

- One SQLAlchemy session (unit of work) per HTTP request or per agent event, committed at the end. A domain operation that writes several rows (for example, roadmap regeneration) runs in a single transaction.
- **Events are published only after the transaction commits** (outbox-style ordering), so agents never react to data that was rolled back.
- Agent handlers are idempotent: they check `EventLog` for the event ID before acting, so redelivery is safe.

## 5.7 Other Applicable Technical Services

- **Code execution sandbox:**
  - **Production:** Judge0 with per-submission CPU and memory limits, no network, and an isolated filesystem.
  - **Development:** `LocalPythonRunner`, a subprocess with a timeout, which is turned off in production.
  - Test cases are compared on standard output. Hidden test cases are never sent to the client in Assessment Mode.
- **RAG and context management:** the tutor prompt is built from these parts:
  - the current concept and its curated notes, retrieved by **hybrid search**: a keyword (BM25-style) ranking and an embedding ranking (cosine similarity) merged by reciprocal rank fusion. Embeddings come from BGE-M3 (served by Text Embeddings Inference) in production, and from a deterministic hashing embedder in development and tests. They are stored in the `content_chunk` table, built at startup and recomputed only for changed content. Matches below a minimum similarity are dropped, so weak matches never reach the prompt;
  - the current exercise;
  - the latest code;
  - the latest run errors and failed tests;
  - the concept mastery;
  - the last N tutor turns.

  The tutor is told not to give complete solutions. It uses a hint ladder instead.
- **Speech:**
  - TTS uses the browser Speech Synthesis API.
  - STT uses a Whisper service in production, or the browser Web Speech API in development.
  - A text-based alternative is always available.
- **Caching:** Redis caches catalog and knowledge-graph lookups and analytics aggregates (60 s TTL).

> **Stage 2 POC:** speech-to-text uses the browser only (in Chrome the audio is processed by Google, which the privacy notice states); retrieval uses the built-in hashing embedder; there is no Redis cache, and the catalog and knowledge graph are held in process memory.
- **Validation framework:** Pydantic models on every API boundary and on every MCP tool input.
- **Internationalization:** UI text is kept in one module, ready for translation. The content language is English for this version.
- **Initialization:** at startup the app creates any missing tables (`create_all`; Alembic migrations are planned for Stage 3, Section 5.1), seeds the demo data only when `TALENTPATH_SEED_DEMO` is on, loads the catalog into the knowledge graph, registers the agents on the bus and publishes their Agent Cards.

# 6 Risks/Limitation

| # | Risk / limitation | Impact | Mitigation |
|---|---|---|---|
| R1 | The LLM explains something wrongly or invents content | Learner is misled | Tutor is grounded in curated content (RAG); decisions that change records use rules, not LLM output; learners can flag answers |
| R2 | External AI help (for example a phone or another tab) during Assessment Mode | Verification is inflated | Code-specific viva; viva carries a large weight and acts as a gate (see `policy.py`); in-browser proctoring blocks copy and paste and records leaving the tab, window or full screen, and flags the result for review |
| R3 | STT errors with accents or noise | Unfair viva | Evaluate the meaning of the transcript, not wording; learner can review and edit the transcript before it is evaluated; text alternative |
| R4 | LLM cost and rate limits (Grok, Gemini) | Higher cost, slower tutor | Gemini answers when Grok is rate-limited or down; cache per concept, use a cheaper model for hints, fall back to curated hints |
| R5 | Running learner code | Security breach | Judge0 sandbox only in production; local runner turned off in production |
| R6 | Mastery thresholds are heuristic | Wrong mastery labels | Thresholds are in configuration; every label shows its evidence; to be calibrated on pilot data |
| R7 | Synthetic data | Analytics and talent matching not validated on real data | Data clearly labelled; the Stage 2 pilot with real invited Virtusa users is the first real-world validation |
| R8 | Event redelivery | Duplicate interventions | Handlers are idempotent, keyed by event ID |
| R9 | Mistakes in college scoping | Privacy breach between colleges | One access-policy module with dedicated tests for every scope rule |
| R10 | Stage 2 POC runs on one server | The app is down while that server is down; no scheduled backups | Containers restart automatically; the pilot is small; Stage 3 moves to Multi-AZ RDS with backups and several API tasks |
| R11 | Stage 2 free tiers end or limit use | The AWS free plan credits last up to 6 months; Vercel's Hobby plan is for non-commercial use | Track the AWS credit balance; move the web client to Vercel Pro or CloudFront before wider company use |
| R12 | Real personal data in the Stage 2 pilot | Privacy breach | Invite-only access, privacy notice with recorded consent, college scoping, removing access, limited sign-in attempts, hashed passwords and link tokens |

**Current implementation limitations** (kept in step with the code by `scripts/check_sync.py`):

<!-- BEGIN:STATUS -->
| ID | Component | Status | Limitation / note |
|---|---|---|---|
| C01 | Web client | implemented | — |
| C02 | REST API | implemented | — |
| C03 | Authentication & RBAC (college scope, Assessment Mode lock) | implemented | — |
| C04 | Catalog & knowledge graph | partial | Catalog is authored seed data informed by ESCO/O*NET; automated ESCO/O*NET import is planned. |
| C05 | Recommendation (entry option 3) | implemented | — |
| C06 | Skill profile & concept mastery | implemented | — |
| C07 | Assessment engine (adaptive diagnostic, independent assessment) | partial | Coding items (in the diagnostic and in practical verification) cover the executable technologies, Python and JavaScript; other technologies are assessed with option items only. |
| C08 | Gap analysis | implemented | — |
| C09 | Roadmap scheduler | implemented | — |
| C10 | Learning Studio shared context | implemented | — |
| C11 | Code runner | partial | The Judge0 adapter is tested against a stand-in Judge0 and runs against a real Judge0 1.13.1 in the Stage 2 deployment (checked by hand, not by an automated test); one Judge0 worker. |
| C12 | Weakness detection | implemented | — |
| C13 | Viva engine | implemented | — |
| C14 | Verification | implemented | — |
| C15 | Talent selection | implemented | — |
| C16 | Analytics | implemented | — |
| C17 | LLM provider | partial | Groq, then Grok, then Gemini, then curated content is tested with stand-in HTTP responses. Groq (openai/gpt-oss-120b) runs live in the Stage 2 deployment (checked by hand); Grok and Gemini have not run against their live APIs. |
| C18 | Event bus | partial | The Redis Streams bus (delivery, retry, dead letter, replica takeover, API + separate worker) is tested against an in-memory Redis (fakeredis); it has not yet run against a real Redis server. |
| C19 | A2A layer (Agent Cards, JSON-RPC message/send) | implemented | — |
| C20 | MCP tool registry | implemented | — |
| C21 | Seven agents and runtime | implemented | — |
| C22 | Persistence | partial | Development uses SQLite; CI runs the backend tests on PostgreSQL 16 too; Stage 2 runs on Supabase PostgreSQL with tables created at start-up (Alembic migrations not up to date); pgvector is not used yet. |
| C23 | Activity log (xAPI) | partial | Forwarding to SQL LRS is built and tested against a stand-in LRS; it has not yet run against a real SQL LRS container. |
| C24 | Real-time channel (WebSocket) | implemented | — |
| C25 | Content retrieval (RAG) | partial | Hybrid retrieval is tested with the hashing embedder and a stand-in embedding service; it has not yet run against the BGE-M3 service. Similarity is computed in the application over the curated corpus; a pgvector index is planned for when content grows beyond it. |
| C26 | Speech services | partial | Browser TTS and browser speech recognition work; the Whisper adapter (retry, limits, errors) is tested against a stand-in service, not yet a real Whisper server. |
| C27 | Cloud deployment (AWS) | planned | Stage 2 runs on one AWS EC2 instance with Docker Compose (deploy/aws) and the web client on Vercel. The Stage 3 AWS layout (ECS, RDS, ElastiCache, CloudFront, Secrets Manager) is designed; its infrastructure-as-code is not written. |
| A1 | Skill Profiling Agent | implemented | — |
| A2 | Role and Gap Analysis Agent | implemented | — |
| A3 | Learning Path Agent | implemented | — |
| A4 | Content Curation and Tutor Agent | implemented | — |
| A5 | Assessment Agent | implemented | — |
| A6 | Coach Agent | implemented | — |
| A7 | Analytics Agent | implemented | — |

*24 of 34 elements fully implemented; the rest are built and tested for the development configuration with the noted limitation. Generated from `traceability.yaml`.*
<!-- END:STATUS -->

# 7 Alternative Solutions Considered

| Alternative | Decision | Rationale |
|---|---|---|
| Bayesian evidence fusion for proficiency; Monte Carlo time-to-competency; CP-SAT workforce optimization; automated staff/reskill/hire engine (earlier TalentPath concept) | **Rejected** | Section 22 of R1 narrows the scope to learning, weakness detection, adaptive teaching and verification. Opaque optimizers conflict with *transparent skill matching and human decision-making*. Transparent evidence-weighted mastery and explainable matching replace them. |
| Microservice per agent | Rejected for v1 | Too much operating work for the timeline. The modular monolith keeps agent boundaries (events, A2A, MCP) so agents can be split out later. |
| LLM-only agents (the LLM decides every action) | Rejected | Results are not repeatable, hard to test and costly. Rules decide; the LLM teaches and phrases questions. |
| Separate agents per user role | Rejected | The brief requires seven common agents. Role differences are handled by the access policy. |
| Custom Docker sandbox for code | Rejected | Judge0 is a proven, isolated sandbox that supports many languages. |
| Kafka for events | Rejected | Redis is already required for caching. Streams with consumer groups are enough at this scale. |
| Graph database (Neo4j) for the knowledge graph | Rejected | The catalog is small. NetworkX in memory plus relational storage is simpler. |
| Self-reported skills as verified competency | Rejected | Claims decide only *what to assess*. Verification needs the independent assessment plus the viva. |
| Open self sign-up | Rejected | TalentPath is for Virtusa only. Access is given by Virtusa administrators and mentors through one-time invites, so only people Virtusa approves can sign in. |
| Commercial proctoring | Rejected | Intrusive and costly. The code-specific viva targets understanding directly. |

# Appendix

## 1. Expected Software Response

| Scenario | Expected response |
|---|---|
| Learner selects "Full Stack Developer" and already knows HTML/CSS/JS/React (diagnostic) | Roadmap contains backend, REST, authentication, database and deployment concepts; already-mastered concepts are excluded |
| Learner fails a dictionary exercise 3 times | `weakness.detected` for *Python dictionaries*; simpler explanation and targeted exercise appear in the Studio; a remediation item is inserted in the roadmap |
| Student still fails after all teaching strategies | Escalation visible on their own college mentor's dashboard, and nowhere else |
| Tutor called during an open assessment | HTTP 403 `assessment_mode_active` |
| Submission uses a dict and recursion | Viva asks about the dictionary choice, the recursion base case and complexity |
| Assessment score high but viva low | Competency **not met**; retraining plan targets the concepts the viva exposed |
| Mentor requests a student of another college | HTTP 403 |
| Manager ranks associates for a project | Only *verified* skills count; each candidate shows coverage, missing skills, availability and location fit |
| Someone opens the sign-up endpoint on the live site | HTTP 403 `invite_only` |
| A mentor invites a student | The invite is tied to the mentor's own college; the student gets the link by email and must accept the privacy notice |
| A manager invites a mentor for a college not granted to them | HTTP 403 `college_out_of_scope`; only mentors, and only for granted colleges, can be invited by a manager |
| Five wrong passwords for one email within a minute | The sixth attempt gets HTTP 429 `too_many_requests` |
| An administrator removes a user's access | The user's next request returns 401 and sign-in is refused until access is given back |
| A student raises a query | Administrators see it as *waiting* and are emailed; the reply sets it to *answered* and emails the student |

## 2. Performance Bounds

See the targets in Section 2.9. Measurement method: Locust load test against the Compose deployment with 500 simulated learners. AI latency is measured separately with Grok and Gemini configured. Results will be recorded here after the performance test run.

## 3. Identification of Critical Components

These components need particular attention during testing:

1. **C03 Access policy** — college scoping and the Assessment Mode lock.
2. **C11 Code runner** — sandbox isolation and hidden test cases.
3. **C14 Verification** — weights, gates and the claim/verification separation.
4. **C12 Weakness detection and the A6 intervention chain** — autonomy and idempotency.
5. **C15 Talent selection** — uses only verified skills and gives explainable output.
6. **C13 Viva engine** — questions match the submitted code.

## 4. Review Comments on Architectural POC

The Stage 2 proof of concept is live at `https://talentpath-rose.vercel.app` as an invite-only pilot (Section 1.5 and the Stage 2 part of Section 4.6). It runs the full loop with real Judge0 code execution on PostgreSQL, the curated tutor (Groq when its key is set), and the critical components are covered by automated tests that run on every change. Review comments will be recorded here after the Jatayu review.

## 5. Justification of Changes to Existing Architecture (Optional)

Compared with the earlier TalentPath concept (workforce-optimization focus), this version:

- adds the Student and Mentor roles and the academic ecosystem;
- adds the three learning entry options and the diagnostic assessment;
- renames the agents to *Role and Gap Analysis*, *Learning Path* and *Content Curation and Tutor*;
- replaces Bayesian, Monte Carlo and CP-SAT decision making with evidence-weighted mastery and transparent, human-decided talent selection, as required by Section 22 of R1.
