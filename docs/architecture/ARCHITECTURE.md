---
title: Architecture Document for TalentPath
project: TalentPath
component: Platform
document_id: TalentPath-Platform-AD-4.0
version: "4.0"
date: 2026-12-15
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
  - RAJA GANAPATHI M
---

# Document Revisions

| Date | Version | Description | Author |
|---|---|---|---|
| 2026-12-07 | 1.0 | Review 1 – Architecture baseline. First full architecture for the finalized TalentPath scope: four learning roles, three learning entry options, the adaptive diagnostic, roadmap, three-section Learning Studio, assessment, code-specific viva, verification and the seven cooperating agents (A2A, MCP, xAPI), laid out on template TMP-AD-AD-5-002. | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, RAJA GANAPATHI M |
| 2026-12-09 | 2.0 | Review 2 – Learning experience and core services. Grok and Gemini model chain, Judge0 runner with retries, Redis Streams bus, hybrid retrieval, xAPI forwarding and the AWS target deployment; the responsive web client and the Learning Studio (editor, tasks, tutor, quiz, resources); personal skill claims; several goals at once; topic checks with their own chatbot; in-browser proctoring of the assessment and viva; step-by-step beginner lessons. | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, RAJA GANAPATHI M |
| 2026-12-14 | 3.0 | Review 3 – Teaching, checkpoints, viva and agents. Structured tutor replies (Why we use it, Explanation, Example, How it works, Practice) and downloadable notes; sections and checkpoints for every stack with strong / needs practice / weak scoring from answers and doubts; viva redesigned to 15–20 questions in 6 rounds from the candidate's own code with an 85% pass mark; agent audit fixes; lessons for Python and JavaScript; typography. | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, RAJA GANAPATHI M |
| 2026-12-15 | 4.0 | Review 4 – Stage 2 POC live for real use at Virtusa. Deployed on Vercel, one AWS EC2 server (API, agents, Judge0) and Supabase PostgreSQL; Groq as the live model; invite-only access with an Administrator role, managers inviting mentors and mentors inviting students; privacy consent, password reset, sign-in limits and a help desk with detailed, name-free emails; an animated hummingbird loading screen, shown for at least 2 seconds when the site is opened; a profile page for every person an administrator, manager or mentor manages, and a My profile page for every user; light theme by default with a moon/sun switch; managers choose the role (associate or mentor) and can add a college while inviting, and administrators invite every role including students; bulk invites (a whole class at once from a pasted list or a CSV file, up to 100 per send, each person emailed their own link); the Studio practice quiz draws up to 5 questions a round from a pool (authored questions, "why do we use it", and "what does this code print?" built from the lesson's run examples with near-miss wrong answers), shuffles the options, offers a new set on retry and a Next topic button at the end, and a coach suggestion no longer interrupts a quiz; a weakness adds at most one open practice step per topic and is skipped without a roadmap; checks and checkpoints are proctored in a three-panel layout (chatbot, editor or answers, task); diagnostic coding items with full problem descriptions, the code editor beside the problem on wide screens and difficulty set by the learner's own level; the app reloads itself once when a new version has been deployed; before a goal starts the learner is asked whether they already know it ("Yes, I know it" runs the diagnostic; "No, I'm new to it" skips it and the roadmap starts from the fundamentals); learners can ask for a technology stack or career role that is not listed and the AI creates it (topics in learning order with notes, why-texts and checked quiz questions, or the role's required technologies, creating up to 3 missing ones), usable by them at once and by everyone after an administrator approves it on the AI catalog review page; daily learning hours from 1 to 24; clearer sidebar icons; phone layouts fixed (skill rows, people lists, page grids, tabs, page headers); search and share previews (page description, share image, structured data); the server updates itself from GitHub after the tests of each commit pass, and a code-only update rebuilds in seconds because the Python packages are a cached image layer (CI also builds the image); the Agent activity screen is for administrators only and shows every user's agent events; the synthetic-data notice was removed from every page; Java code now runs in the editor, the diagnostic, topic checks, the independent assessment and the viva (Judge0 language 62; seven Java problems whose reference solutions are tested on a real JDK; start-up now brings an existing database's technologies in line with the catalog file); administrators, managers and mentors message the people they manage and see a follow-up list of stalled learners with a one-click reminder; phone fixes for the Studio, assessment and diagnostic (wrapped code, smaller agent pop-ups, topic names); privacy notice 2026-12-15.3 and a review pack for Virtusa legal (docs/privacy-review.md); Stage 2 described beside Stage 3 (Section 1.5), references verified, performance measured on the POC (Appendix 2) and POC review findings recorded (Appendix 4); a site-wide bug review fixed 29 defects with regression tests (agent messages checked against record ownership so a skill can't be verified from another learner's viva, sessions ended on password reset, case-insensitive emails, input limits, viva marking and retake fixes, AI-created stacks available at once, failed check answers now reach weakness detection, the verified skill profile moved to /skills, times shown in local time, dark-mode contrast and phone layout polish). | PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, RAJA GANAPATHI M Topic checks now get new AI-written questions on the topic itself for every check, never repeating what the learner was asked, coding tasks have a separate Run code step, and answers stay editable until the check is finished. Added a Tester role for development: "View as" test accounts in a separate test college, and a floating Report issue button with an automatic, marked-up screenshot that lands in the Help desk (UC18). People lists (the administrator's People, a manager's Associates & mentors, a mentor's My students) can be searched by name, email or college and filtered by role. The independent assessment has a Run code button that checks the visible examples only (nothing saved or graded) and shows each example's expected and actual output and compile errors; Submit also shows which hidden tests passed. Fixed a lost update: a proctoring event, chatbot doubt, answer or submission saved at the same moment could erase the others, because each request rewrote the session's JSON state; the row is now locked (SELECT ... FOR UPDATE) for each change. Input rules on every form (names, colleges, places, employee IDs, passwords, blank text, list sizes), shown under each field as you type, with clear error messages and negative tests. Full test sweep: every API operation called as every role with no server errors, every screen opened by every role on desktop and phone (screens of other roles show a plain "no access" message), 93% backend coverage; code editor sanitizer (DOMPurify) pinned to a patched version. Forgot password now tells the user when an email is not registered. Assessment-mode coding questions use a LeetCode-style format, checked on the server (missing Output Format or a vague explanation fails); all 26 coding questions were rewritten to it. A UI validation checklist suite (152 cases, Playwright with axe-core WCAG 2.1 AA, `npm run test:qa`) found 10 defects, all fixed: every role-specific screen opened by address shows a plain "no access" message; a manager invite needs at least one college; with no network the app keeps the session and offers Retry instead of showing Sign in; number limits and refusals are explained in plain words and stale errors clear; Edit profile and About you warn before unsaved changes are lost; screen-reader names of the sidebar Search and profile controls include their visible text; faint small text darkened to meet 4.5:1 contrast; the Studio's resize handles report their position. Name boxes keep only letters, spaces and . ' - while typing. The testing bar above every screen was removed; testers pick a view on the Testing page and return with a sidebar button. The Studio no longer leaves the Quiz tab by itself when a Coach suggestion arrives (it hid the quiz results). Administrators can re-invite a removed account with a new role (accepting restores the same account) and change anyone's role from People. The WebSocket now receives the sign-in token as its first message instead of in the address, and repeated notifications are no longer shown twice. A locked roadmap section now says its checks are locked and reading ahead is allowed, and a manager's project demand counts only their own projects. Clearing a number box (learning hours, project weeks, headcount) leaves it empty instead of showing 0. Topic-check analysis renders formatted text safely; People shows loading and retry states, and the bulk invite previews invalid and repeated entries. The logo opens each role's home page (also on Testing and on phones); profiles show a picture that everyone can change, and for students and associates their activity (last sign-in, visit, practice and topic), learning stage, major mistakes and weekly improvement. A skill claimed from a certificate can have an uploaded or existing certificate attached, which is also added to the profile's Credentials. Lists show each person's last sign-in; dates and times are in Indian style (IST). The Studio puts the lesson on the left and the tutor on the right, keeps theory topics free of code, and downloads notes as a PDF for a topic or the whole subject. Frontend code quality pass: every API response typed (no untyped values left), React hook issues fixed, ESLint and Vitest added to CI, Studio page split by panel, the dashboard loaded on demand (first download halved). The Code strip on theory-only topics now opens even when the Code panel was hidden on an earlier topic. Technology stacks are listed as the same cards as the career roles (category, topics, hours, first topics, a Choose button), still picked several at a time; Create with AI sits beside the Start learning tabs. Ending an assessment with nothing submitted now says to submit at least one problem first. Messages became chats along the reporting chain (UC19): everyone can write to the people directly above or below them and reply, beside the announcements; administrators now have Messages in their menu. Profile Preferences (portfolio visibility, learning reminders, message notifications) are shown to mentors only; everyone else keeps the defaults. The roadmap no longer shows the "Skipped N fully covered technologies" note (also hidden on older roadmaps); the remaining plan notes (bench-day fit, shared hours, added practice) pop up once in a corner, can be hidden and come back from a Plan tips button. The Studio lesson no longer shows the "Your mastery" line. The independent assessment opens with an instructions page and a simple system check (full screen available, online, window in focus) and starts only after the learner agrees. It then uses a coding-workspace layout: problem tabs, Run and Submit in the top bar, the description or chatbot on the left, and the editor above the test cases and results on the right. Test cases can be edited, and learners can add up to 5 of their own (10,000 characters each). Run shows everything the program prints and any error for each case, and checks only the cases that match an example. Proctoring counts one leave per time away (tab, window or full screen), whichever signal arrives first, and leaving the tab also closes full screen. Blocked copy, paste and right-click are recorded but not counted as leaving. Leaving the assessment twice ends it: the attempt does not count and there is no viva. The proctor bar and warnings use a calm, neutral style with a warnings counter. Sign-in fixes: a 401 from an older token no longer signs out a newer session, and data requests are cancelled when a screen closes. Assessment problems now come from Exercism (MIT licensed) for every attempt instead of a stored list. Each attempt gets one easy, one medium and one hard problem, none the learner has had before (when every problem of a level has been used, the oldest returns). Each problem is verified before it is shown: Exercism's own reference solution must pass every test case through our code runner. Problems are function calls, LeetCode style: the editor starts with the function to complete, and Run and Submit show what each call returned and anything it printed. The chosen problems are kept with the attempt for Submit, the viva and the result, and fetched files are cached for a day (core/exercism.py; tests use saved Exercism files). Generated topic questions now offer wrong options from the same technology only, never another one (a Linux question no longer offers Selenium facts), and a topic without enough material gets no generated question. AI recommendations follow the learner's interests and career goal: with neither filled in, the tab asks for them, and only matching technologies and roles are suggested. The notification bell keeps its unread count across reloads, opening it marks everything read, and new help-desk queries and replies now ring it. Marking a query resolved goes back to the list on its Resolved tab. The administrator's Follow-up starts with managers (not signed in for a week, or people in their team need attention), with Mentors and Learners tabs, and managers can also follow up their mentors. Location fields refuse @ and other symbols, keeping only the letters, numbers and punctuation an address uses. A page whose code is still downloading shows its loading skeleton at once. Chat contacts carry each person's college, and the new-chat list offers Role and College filter chips with counts (shown when the list has more than one role or college, in practice for administrators). The viva is answered by voice only: the answer box is a read-only transcript with Start speaking / Record again, and browsers without speech recognition are told to use Chrome or Edge. Lesson Key points come only from what the topic's questions teach and skip any sentence the Theory or lesson sections already say. The assessment page no longer shows the practical-coverage note. Stack assessments (core/projects) are three projects, Easy → Medium → Hard, that build an application until every test passes, shaped by what the stack covers: an HTTP API (create_app → handle(request)) for Node.js, REST APIs, FastAPI and Django; sign-up, expiring sessions with lockout, then roles for Authentication; a schema and named queries on SQLite for SQL, PostgreSQL and MySQL; plain-JavaScript components (h() from a read-only ui.js, initialState / update / App) for React, Vue and Angular; a page checked for structure, accessibility and responsive CSS for HTML & CSS; and the API plus its pages tested together for Next.js. The runner has only the standard library, so projects are framework-free and say so. Each project comes in six variants (domains or rule sets) so retakes differ; its reference solution must pass every test through the runner before it is used; files travel as one text with `===== FILE: name =====` markers and the assessment editor shows them as tabs (read-only files locked). Tests are scenarios (request sequences, inserts and queries, clicks and typing, page checks) checked on the server; visible ones are listed with their steps, hidden ones only counted. Python, JavaScript and Java stay on Exercism; the viva asks about the project that was written. The light/dark switch spreads the new theme from the button as an ink splash (View Transitions API with an SVG mask; instant when the browser lacks it or the user prefers reduced motion), pages fade in, the sidebar highlight slides to the current item (matched by full URL including `?tab=`, so Explore roles and Explore technologies no longer light up together) and overlays use a frosted backdrop; colours, type and layout are unchanged. Concept mastery no longer comes from one question: `mastered` needs a score of at least 0.70 from at least 3 direct observations worth at least 3.0 (`MASTERED_MIN_EVIDENCE`, `MASTERED_MIN_WEIGHT`); inferred answers and hints shape the score but never prove mastery, so a single right answer shows as partial. The roadmap still skips a concept shown strongly in the diagnostic (`mastery.is_shown`), so known topics are not taught again. Profile input rules: interests are words only; certifications are uploaded with a provider and a certificate name (letters, numbers and spaces) plus the file, and appear on the profile as "name · provider"; the name is edited as first, middle (optional) and last (optional) and stored joined in `users.name` (no schema change). Every Skill passport text field has its own rule (`passport.RULES`, mirrored in `frontend/src/lib/passportRules.ts`): country in words, preferred language in words with commas, About me words and numbers, mobile number + and digits only, time zone chosen from a list of IANA zones; Headline was removed (old values are dropped on the next save) and the passport banner shows the role with the person's name under it. Managers, who grew from associates, keep the associate experience, skill cluster and Career section. Active sessions and the sign-in history under Privacy & security are shown to administrators only; the server sends them to no other role. Country is a search box that suggests countries as you type and only accepts one from the list, and the mobile number is a country-code picker plus digits whose length is checked for that country; both use `GET /api/passport/countries`, built from the phone-number library's 245 regions (name, dialling code, valid mobile lengths). Every form on the profile tabs is checked as you type with the server's rules: links (https, and the right site for LinkedIn, GitHub, LeetCode and HackerRank), dates that can't be in the future, number ranges, start before end, document type and size before upload, new password, password confirmation, email address and digit-only codes. Students have an Internship section instead of Career (looking for an internship, preferred role, technology stack, preferred location, available from, internship experience; finished internships go under Experience); answers from an old student Career section are shown as Internship and stored that way on the next save, so the record's revision is not changed by reading it. The banner no longer carries the "Skill passport · TP-n" label, and the profile completeness bar disappears once the profile is complete. Administrators, who do not learn, have a contact-only profile: the passport is an Introduction with country, preferred language, time zone and mobile number (no About me or portfolio sections), Edit profile has no learning hours, career goal, interests or certifications, the About card shows only locations, and there is no Documents tab (the server refuses those fields and uploads for administrators). **Curriculum Agent (A8):** every technology is taught in four stages, Foundations → Intermediate → Advanced → Master class, and each stage is its own roadmap phase ("Python · Foundations") ending in a checkpoint. The agent completes a technology's stages once (the listed topics keep their stage; 4–6 topics a stage): an AI writer drafts the missing topics with notes, why-texts and quizzes; rule checks drop repeats, topics in an unknown stage, prerequisites that point to later topics, and quiz questions without 4 distinct options, a valid answer and an explanation, or that ask about versions or install steps; an AI reviewer then lists factual and stage problems, flagged topics are rewritten once and reviewed again, and whatever is still flagged is dropped. Lessons for the next three roadmap topics are written and reviewed the same way, ahead of the learner. AI work runs in the background and publishes `curriculum.ready`, on which the Learning Path Agent re-plans an existing roadmap (done topics stay done). Stages above the level a goal needs come last, as optional "go deeper" sections after every assessment. Without an AI model nothing is invented: the listed topics are used, staged by difficulty. New tables `tech_ladders` and `topic_contents`. **AI keys:** a second Groq key backs up the tutor and is used first for long content generation, so writing content never uses up the tutor key's rate limit; Gemini (`gemini-3.5-flash-lite`) is the last backup. **Messages badge:** the sidebar Messages count refreshes as soon as a chat message or announcement arrives (also every 30 seconds and when the tab regains focus), pulses when it rises, and shows the unread count in the browser tab title; sending an announcement now notifies each recipient (`message.received`, without the message text). **Dark theme:** the dark theme re-steps the light colour scale, so screens use only the light classes and `bg-surface` for raised panels; per-theme `dark:` overrides and plain white backgrounds were removed (country suggestions, profile stat cards, certificate panel, form errors), and "Next skills to verify" names technologies instead of ids. **Profile picture:** after choosing a picture the learner positions it in a round frame (drag with mouse, touch or pen, zoom with a slider, the mouse wheel or + / −, arrow keys to move, Reset); the frame always stays covered, the small preview is exactly what is saved, and only the 256×256 crop inside the circle is uploaded. **Country search:** the suggestions list country names only (the dialling code belongs to the mobile number field), every matching country scrolls into the list instead of the first eight, in language-aware alphabetical order, and the country picked with the arrow keys stays in view. **Introduction fields:** Preferred language and Time zone are removed for every role (the Introduction keeps About me, Country and Mobile number; administrators Country and Mobile number); values saved earlier are no longer shown and are dropped when the section is next saved. **Number fields:** every number box takes digits only (one decimal point where fractions are allowed, such as CGPA or daily hours); e, E, + and - cannot be typed, pasted or dropped. Admission and graduation years run up to 2030, and an out-of-range value names the allowed range. **Studio topic order:** on a roadmap the Learning Studio's next-topic arrow stays locked until the current topic's check is passed and, at the end of a section, until that section's checkpoint is passed (the same rule as the roadmap's locks); the reason is shown on the arrow, and the previous-topic arrow stays free. **Review order:** targeted practice added after a failed assessment is placed prerequisites-first (basics before harder topics), and roadmaps saved in the old hardest-first order are put right at startup. **Studio buttons:** "Run code" runs the learner's program without grading; "Submit" runs the exercise's graded tests. **Notifications:** the bell and pop-ups show only what people send or ask (messages, announcements, help-desk queries and replies, mentor requests); the agents' own steps stay in the event log for the admin's agent view. Review topics from several stacks stay grouped per stack, each from its basics. **Phone layout:** the Messages and My roadmaps pages fit a 390 px screen (single-column grids no longer widen to their longest line), and chart category names wrap onto two lines instead of overlapping. **Tutor in short steps:** the Learning Studio tutor teaches a topic one short message at a time (the idea, then each lesson step or one example with a quick check, the common mistakes, then the task; the AI version is limited to about 90 words a step) and the learner asks for each Next step (POST /api/studio/tutor/next) or asks a question first; when the next topic is locked, the quiz panel says why. **Viva round names:** the six rounds are shown by what they mean here, always about the candidate's own code: Explain your solution (15%), Questions on your own code (25%), Predict your program's output (20%, checked against a real run), Speed and memory of your code (15%), Tricky inputs and bugs (15%), Extend your code (10%); each round carries a one-line description on the viva screen and in the result. The round ids and weights are unchanged. **Security headers (OWASP ZAP scan):** every API response carries X-Content-Type-Options nosniff, X-Frame-Options DENY, Referrer-Policy no-referrer, a deny-all Content-Security-Policy and, over HTTPS, Strict-Transport-Security; the interactive API docs (/docs, /redoc, /openapi.json) are off in production unless TALENTPATH_API_DOCS is set. The website (vercel.json) sends a Content-Security-Policy that allows only its own files, the Monaco editor from jsDelivr and the server's websocket, plus X-Frame-Options, nosniff, Referrer-Policy and a Permissions-Policy (no camera; microphone and fullscreen for the site itself); the dark-mode starter script is a file (theme-init.js) so scripts need no inline allowance, and `npm run preview` serves the same headers for local checks. **AI model check (real keys):** Groq's gpt-oss model reasons before it answers and the reasoning counts against the answer limit, so short answers (every viva mark, some lesson steps) came back empty or cut off and fell through to the slower Gemini backup; Groq requests now ask for brief reasoning with 1,024 tokens of room for it, and an answer cut off at the limit goes to the next backend instead of being shown. The task step names the editor's Run code and Submit buttons. **Load test:** a burst larger than the database connection pool (50 users at once locally) hung every request until the 30-second pool timeout, because requests holding a connection waited for a worker thread that requests waiting for a connection were holding; a gate now lets only as many requests use the database at once as the pool serves, less two kept for the agents' background work (8 in production, TALENTPATH_DB_CONCURRENCY overrides), and the rest wait without holding a thread, so 200 users at once were all served. **Safari:** plain calendar days from the server (the weekly improvement's week starts) were read as "2026-12-21Z", which Safari rejects, and crashed the learner profile there; they are now read as midnight UTC, and a space between date and time is accepted too. The picture cropper keeps dragging when a browser refuses pointer capture. Checked in Firefox and WebKit (every screen, every role, the code editor, the live connection and the security policy) and on emulated Pixel 7 and iPhone 13 (touch drag, zoom, save). **Voice Stop button:** in the viva and the Studio tutor, Stop waited for the browser to report the end of speech recognition, which Chrome can delay for seconds or skip in continuous mode, so the button stayed on Stop and Send answer stayed disabled; Stop now takes effect at once, the last words still arrive for up to 1.5 s (Send waits for them), and a recogniser that never reports the end is closed (one shared hook, `useSpeechInput`). **JavaScript assessment start:** only about a quarter of Exercism's JavaScript reference solutions passed our runner, so all eight tries of a difficulty could fail and the start said "Couldn't prepare the assessment problems"; the function the starter file exports is now called when Exercism's shared data names it differently (`total` for `cost`), class-only and Date exercises are left out (not plain JSON function calls), and problems already known to be unusable no longer use up a try, so about four in five now pass. **View as:** two view switches at the same moment both created the tester's test college and the second failed with a server error; the loser now starts again once and finds the accounts the other created. **JavaScript on the live code runner:** Judge0 1.13.1 runs JavaScript on Node.js 12.14.0, which has no `??` operator; one `??` in the test driver made every JavaScript reference fail there, so every JavaScript assessment start failed in production while local checks (Node 24) passed. The driver now uses Node 12 syntax, a test keeps Node 14+ syntax out of it, and the references were re-checked on Node 12.14.0 (about three in four pass). **Microphone before the assessment:** the system check asks for the microphone (Allow microphone, its own button so Start still enters full screen from its own click) and Start stays off until it is allowed, because the viva afterwards is answered by voice only; a blocked microphone is explained with how to allow it. Section checkpoints now match the independent assessment: an instructions page with a system check and agreement starts them in full screen (the microphone must be allowed there too, ready for the voice viva), and leaving twice ends the checkpoint without counting it (topic checks still only record leaving). Their coding question opens the same coding workspace (description or chatbot, editable test cases, Run, Submit with hidden tests). It is an Exercism problem verified by its reference solution, chosen so that every topic it needs is already learned (the section, its prerequisites and topics cleared) and at least one is from the section; one of our practice problems on the section's topics is the fallback. The coding question is mandatory: a checkpoint clears only when that code passes every test, the hidden ones too, and the score reaches the pass mark. The viva pass mark is now 50% overall with no round below 40% (was 85% and 60%). Targeted practice added to a roadmap is no longer listed in the Plan tips pop-up for any role (older saved lines are hidden too); the practice item itself still shows on the roadmap with its reason. **AI tutor name:** the AI tutor (the Content and Tutor Agent) is called E.D.I.T.H. everywhere the learner meets it: the Learning Studio panel and its Learning Mode badge, the tutor's prompts, help-desk emails, notes exports and the privacy notice (one constant, `TUTOR` in `frontend/src/lib/brand.ts`). **Security fixes (OWASP ZAP re-scan):** every JSON response from the API escapes <, > and & as \u003c, \u003e and \u0026 (`app/api/responses.py`, the app's default response class), so saved text can never be read as HTML even if a browser ignored the content type; a college name refuses .., // and a leading or trailing / (server and website rules match); the API root `GET /` now answers with the API name and the health address instead of 404, so scanners and monitors reach it. The website's Content-Security-Policy keeps allowing inline styles because the Monaco editor creates its styles at run time (removing the allowance blocked 34 styles on the code-editor page); this is an accepted risk. A re-scan signed in as student, mentor, manager and administrator found no confirmed high- or medium-risk issue; its one Path Traversal alert (low confidence, the word "colleges" sent as a college name) is a false positive, because no file is ever opened from user input. **README brought up to date:** the repository README now lists the live app and GitHub links, the eight agents (A1–A8, including the Curriculum Agent and E.D.I.T.H.), the current AI chain (Groq main, second Groq key, Gemini backup, built-in tutor), the current hosting (Vercel, one AWS EC2 server that updates itself after all six CI checks pass, Supabase) and the current test counts; the backend package description and the server Compose comment say eight agents. **Documented business rules:** every public function in `backend/app/core` (418 functions in 45 files) now has a docstring saying what it does, what it returns and the rule it enforces; the change adds comments only, and a check confirmed each file's code is otherwise identical. **AI wording corrected:** the Stage 2/Stage 3 table, the failure-handling list, the integration layer and the Stage 3 secrets now name the real chain (Groq main, second Groq key, Gemini backup, built-in tutor) instead of the earlier Grok-first plan, and the design-decision table notes the eighth agent. |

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

This document provides a comprehensive architectural overview of the **TalentPath** platform, an agentic AI-powered smart learning and skill recommendation system **built exclusively for Virtusa**. It serves Virtusa's managers and associates, and the mentors and students of Virtusa's partner colleges. Only Virtusa grants access: Virtusa administrators invite people in any role (manager, associate, mentor, student or administrator), managers invite associates and mentors for the colleges they are responsible for, and mentors invite their own students (Section 5.3). There is no public sign-up. It uses several architectural views (logical, use case, implementation, process and deployment) to describe different aspects of the system. It captures and explains the significant architectural decisions made for the system.

The intended readers are the Virtusa Jatayu evaluators, the Team Inspira developers and any engineer who later extends the platform.

This document is prepared by Team Inspira (PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, RAJA GANAPATHI M) for Virtusa Jatayu Season 6 and is kept in the same repository as the source code. Every component named here is linked to its implementation and tests in `docs/architecture/traceability.yaml`, and `scripts/check_sync.py` fails the build when the two drift apart.

## 1.2 Scope

TalentPath is one learning engine shared by four learning roles: **Manager**, **Associate**, **Mentor** and **Student**. A fifth role, **Administrator**, is held by Virtusa staff who manage access (colleges, invites, accounts) and answer users' queries; administrators do not use the learning screens. During development a sixth role, **Tester**, checks every screen: a tester switches between the Student, Associate, Mentor and Manager views on test accounts and reports issues with a screenshot (UC18). A user starts learning in one of three ways: by choosing a career role, by choosing a technology stack, or by accepting an AI recommendation. From there the platform:

- assesses what the user already knows with its own diagnostic assessment;
- finds technology-level and concept-level gaps;
- generates a personalized, time-aware roadmap;
- teaches through the three-section Interactive AI Learning Studio (AI Tutor, Learning and Practical Tasks, Live Coding Environment);
- detects concept-level weaknesses from observed evidence and adapts teaching and the roadmap;
- verifies competency through an independent coding assessment and a code-specific voice viva;
- maintains a verified skill profile;
- gives managers academic analysis, associate analysis and project talent selection, and gives mentors college-scoped monitoring of their students;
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

Synthetic demo records exist only in development and tests (`TALENTPATH_SEED_DEMO`), where their names are marked "synthetic". The live Stage 2 system holds real invited users only, so it shows no synthetic-data notice.

> **Stage 2 POC:** everything in scope above is built and runs in the POC. Coding tasks, the diagnostic's coding items and the viva's trace questions run for **Python, JavaScript and Java** (Judge0 language 62, OpenJDK, class `Main`). The live POC is a **pilot with real, invited users**, so it holds no synthetic records; synthetic demo data is used only in development and automated tests. See Section 1.5.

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

| Reference No | Title | Identifier / Version | Source | Verification (2026-12-15) |
|---|---|---|---|---|
| R1 | TalentPath — Finalized Project Idea | Team Inspira, Jatayu S6 | Project repository `docs/idea.md` | Present in the repository |
| R2 | Architecture Document Template | TMP-AD-AD-5-002 | Virtusa Corporation | Layout of this document follows it |
| R3 | Agent2Agent (A2A) Protocol Specification | 0.3.0 as implemented (`protocolVersion` in the Agent Cards) | a2a-protocol.org | Version 1.0 is now published; moving to it is Stage 3 work |
| R4 | Model Context Protocol Specification | 2025-06-18 as implemented (`initialize` reply) | modelcontextprotocol.io | 2025-11-25 is the current release; 2025-06-18 remains a valid earlier revision |
| R5 | Experience API (xAPI) Specification | 1.0.3 | github.com/adlnet/xAPI-Spec | Statements follow 1.0.3 verbs and structure |
| R6 | ESCO Classification | v1.2 | esco.ec.europa.eu | v1.2 (minor update v1.2.1 available); used to inform the authored catalog, not imported |
| R7 | O*NET Database | 29.x | onetcenter.org | Current release is 31.0; used to inform the authored catalog, not imported |
| R8 | Judge0 CE Documentation | 1.13.1 | judge0.com | The version running in the Stage 2 deployment |
| R9 | FastAPI Documentation | 0.165 or later (0.168.1 in the Stage 2 deployment) | fastapi.tiangolo.com | Checked in the running container |
| R10 | Implementation traceability matrix | living | `docs/architecture/traceability.yaml` | Checked by `scripts/check_sync.py` on every change |

## 1.5 Delivery Stages

This document describes two stages side by side:

- **Stage 3 – Full product** is the target architecture. It is the main text of every section.
- **Stage 2 – Proof of concept (POC)** is what Team Inspira is building and running now. Where Stage 2 differs from Stage 3, the section has a **Stage 2 POC** note or a side-by-side table. Where a section has no such note, Stage 2 already works as described.

Both stages run the **same code**: the same learning loop, the same eight agents, the same access rules and the same tests. They differ in hosting, scale and which external services are switched on. Every Stage 3 service already sits behind an interface with a working Stage 2 implementation (Section 2.4), so moving from Stage 2 to Stage 3 changes configuration and hosting, not the learning logic.

| Area | Stage 2 – POC (now) | Stage 3 – Full product |
|---|---|---|
| Purpose | Prove the full learning and verification loop with a pilot group of real users | Run TalentPath for Virtusa associates and partner colleges at scale |
| Users and access | Invite-only: a Virtusa administrator invites any role; managers invite associates and mentors; mentors invite their students (Section 5.3) | Same access model, for all users |
| Learning features | The whole loop is built: entry options, diagnostic, roadmap, Learning Studio, checkpoints, weakness detection, assessment, viva, verification, analytics | Same |
| Languages that run code | Python, JavaScript and Java | More languages through Judge0 (for example C#, Go) |
| Web client hosting | Vercel (static build; forwards `/api` to the backend) | Amazon CloudFront + S3 |
| Backend | One AWS EC2 t3.small (eu-west-1) running Docker Compose: one API instance with the eight agents in the same process | Amazon ECS on Fargate: 2+ API tasks and separate agent workers |
| Event bus | In-memory bus inside the API process | Redis Streams with consumer groups (Amazon ElastiCache) |
| Database | Supabase PostgreSQL (eu-west-1, session pooler); tables are created at start-up | Amazon RDS for PostgreSQL, Multi-AZ, pgvector, Alembic migrations, point-in-time recovery |
| Code execution | Judge0 1.13.1 on the same EC2 instance, one worker, token-protected, no public port | Judge0 on an ECS EC2 Auto Scaling group |
| AI model | Groq (`openai/gpt-oss-120b`) as the main model, a second Groq key when the first reaches its limit, Google Gemini as the backup, and the built-in curated tutor as the final fallback | Same chain (Groq main, Gemini backup); model names are settings, so either can change without code changes |
| Speech | Browser speech synthesis and speech recognition | Whisper speech-to-text service; browser speech synthesis |
| Content retrieval (RAG) | Keyword ranking plus a built-in hashing embedder | BGE-M3 embedding service and pgvector |
| Activity records (xAPI) | Kept in the `Evidence` table | Also forwarded to a SQL LRS |
| Email | Gmail (SMTP with an app password) for invites, password resets and query replies; if a send fails, the link is shown to hand over | Email for invites, password resets and query replies through the organisation's mail service |
| HTTPS and addresses | Caddy with Let's Encrypt certificates on `*.sslip.io`; `talentpath-rose.vercel.app` | AWS Certificate Manager; an organisation domain |
| Deployment | Self-updating: a timer on the server checks GitHub every 2 minutes and deploys a new `main` commit only after every CI check on it has passed (`deploy/aws/auto-update.sh`); `/health` reports the deployed commit; no inbound SSH is needed | CI/CD pipeline (GitHub Actions to Amazon ECR and ECS) with blue/green deploys |
| Secrets | `.env` file on the server, never in Git | AWS Secrets Manager |
| Logs and monitoring | Container logs on the server | Amazon CloudWatch logs and metrics |
| Backups | None scheduled yet | Automated RDS backups and point-in-time recovery |
| Capacity | A pilot group; one code run at a time; single-user timings measured (Appendix 2), not load-tested | About 5,000 active learners (Section 2.2) |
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

One learning engine serves all four learning roles. Roles differ **only** in the extra monitoring and management screens and in the data scope that the access policy allows. The Administrator role uses only the access management and help desk screens. The eight agents are common to all roles; there is no agent specific to one role.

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
- The LLM chain: if Groq (main) fails or returns nothing, the same request goes to the second Groq key, then to Gemini (backup). If all are unavailable, the tutor degrades to curated content and fixed hint ladders. Learning Mode keeps working.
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

> **Stage 2 POC:** these targets are for Stage 3. The POC was measured on 2026-12-15 (Appendix 2): every target except manager candidate ranking with 1,000 associates is met on the single t3.small server. With one Judge0 worker, code runs queue when several learners run code at the same moment.

## 2.10 Any Other Critical Goals Applicable

- **Data isolation between colleges:** a mentor sees only students from their own college. A manager sees only colleges they are explicitly authorized for. This is enforced on the server by a single access policy (`backend/app/core/access.py`), never only in the UI.
- **Evidence-backed decisions:** every mastery value, weakness, verification result and candidate recommendation can be traced to the logged evidence behind it and shown to the user.
- **Separating claims from verification:** self-reported skills, certificates and experience never produce a *verified* competency. Each user records their own claims (any catalog technology, with a level and whether it comes from self-assessment, a certificate or work experience); claims only decide what the diagnostic checks first.
- **Integrity of assessment:** Assessment Mode turns off the Studio tutor, hints and AI code suggestions on the server, not just in the UI. Each assessment has its own chatbot instead, so a learner who is stuck can still ask; every question asked is recorded, and an attempt that used the chatbot is practice that completes nothing (see the topic check and verification flows in 4.5). The independent assessment, its viva, and every topic check and checkpoint run proctored in the browser: full screen, copy, cut, paste, drag-and-drop and the right-click menu are blocked, and leaving full screen, the tab or the window is recorded on the server. A browser cannot stop someone switching tabs, so this is detected and recorded rather than prevented; three or more departures flag the verification result for human review without changing the score. A topic check or checkpoint records its events on the check (`POST /api/checks/{id}/integrity`) and shows them with its result. The code-specific viva provides further evidence of understanding.
- **Fair viva:** answers are judged on technical reasoning in the transcript, never on accent, voice identity or speaking style. A text-based alternative is always available.
- **Human authority:** managers make the final selection. The system only ranks and explains.
- **Branded loading screen:** while the app downloads and while it checks the session, a loading screen shows the TalentPath hummingbird flying an oval path around the wordmark (in front of the word one way, smaller and behind it on the way back) with the message "Preparing your learning path". It is plain CSS (`frontend/public/loader.css`), so it appears before the app's JavaScript arrives (`index.html`) and is reused by `BrandLoader`; with reduced motion turned on the bird rests beside the word. When the site is opened it stays for at least 2 seconds, counted from the start of the page load; moving between screens afterwards is not delayed.
- **Usable on any device and accessible:** the web client works on phones, tablets and desktops (the navigation becomes a drawer below 1024 px wide). Every control has a label that a screen reader can read and can be reached with the keyboard, and colour never carries meaning alone. Charts share one colour-blind-safe palette with text labels or a table beside them. Light and dark themes are both designed (dark is its own set of colour steps, not an inverted light theme). Light is the default; a moon button switches to dark (a sun button switches back), and the choice is remembered in the browser.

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
| Groq API (`openai/gpt-oss-120b`, an open-weight model) | Commercial service | Groq API terms | LLM (main) |
| xAI Grok API | Commercial service | xAI API terms | LLM (optional, supported but not configured) |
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
2. **Business Services:** the FastAPI application layer, the core domain modules and the eight agents, which communicate through the event bus and A2A.
3. **Data Services:** PostgreSQL with pgvector, Redis, the xAPI Learning Record Store, and external AI and execution services (Groq, Gemini, Judge0, Whisper).

> **Stage 2 POC:** the data services are Supabase PostgreSQL and Judge0, with Groq as the optional AI service. Redis, the Learning Record Store, Whisper and the embedding service are not used; each has a working built-in alternative (Section 1.5).

Each layer handles one well-defined area of the application.

**The learning loop**, from start to finish:

1. **Entry:** Role / Technology / Recommendation → **Skill profiling:** claimed skills decide what to assess.
2. **Diagnostic assessment:** questions start at the level the learner rated themselves (new to it and beginner start easy, intermediate in the middle, advanced at the hardest) and move up after a correct answer and down after a wrong one; "I haven't learned this yet" records the topic as not known instead of a guess. A learner new to a technology gets a coding task only after a correct answer, and the coding task (with a full description, input and output format, rules, examples and a code editor) is chosen at their current level. The measured results decide what to teach → **Gap analysis** at technology and concept level.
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
| Application / API | C02 REST API, C03 Authentication & RBAC, C24 Real-time channel | HTTP endpoints, JWT, role and college-scope policy, invites, password reset, sign-in limits, help desk, messages, chats and follow-up, email, WebSocket notifications |
| Agents | C21 Eight agents, C18 Event bus, C19 A2A layer, C20 MCP tool registry | Autonomous reactions to events, adaptive teaching, re-planning, escalation |
| Domain (core) | C04 Catalog & knowledge graph, C05 Recommendation, C06 Skill profile & mastery, C07 Assessment engine, C08 Gap analysis, C09 Roadmap scheduler, C10 Studio context, C12 Weakness detection, C13 Viva engine, C14 Verification, C15 Talent selection, C16 Analytics, C23 Activity log (xAPI), C25 Content retrieval (RAG) | All business rules, testable against a real database |
| Integration | C11 Code runner, C17 LLM provider, C26 Speech services | Adapters to Judge0, Groq (main LLM), Gemini (backup LLM; Grok is also supported), Whisper and browser speech |
| Data | C22 Persistence | SQLAlchemy models, PostgreSQL/pgvector (SQLite in development) |

**The eight agents (C21):**

| # | Agent | Subscribes to | Emits / acts |
|---|---|---|---|
| A1 | Skill Profiling Agent | `profile.updated`, `diagnostic.completed`, `competency.verified`, `competency.not_met` | Updates claimed, assessed and verified skills; keeps verification history → `profile.assessed` |
| A2 | Role and Gap Analysis Agent | `goal.selected`, `profile.assessed`, `project.created` | Required competencies, technology and concept gaps, recommendations, candidate matching → `gap.analyzed`, `candidates.ranked` |
| A3 | Learning Path Agent | `gap.analyzed`, `weakness.detected`, `schedule.slipped`, `competency.not_met`, `curriculum.ready` | Builds and changes roadmaps, targeted retraining → `roadmap.created`, `roadmap.modified` |
| A4 | Content Curation and Tutor Agent | `tutor.asked`, `intervention.requested` | Context-aware teaching, progressive hints, targeted exercises → `exercise.generated` |
| A5 | Assessment Agent | `goal.selected`, `assessment.submitted`, `viva.answered` | Diagnostics, grading, viva questions and follow-ups, final verification → `diagnostic.ready`, `viva.completed`, `competency.verified`/`competency.not_met` |
| A6 | Coach Agent | `code.executed`, `quiz.answered`, `hint.requested`, `tutor.asked`, `roadmap.tick`, `check.finished` | Weakness detection, hint-dependence and delay detection, interventions, reassessment requests, mentor escalation → `weakness.detected`, `intervention.requested`, `mentor.escalated` |
| A7 | Analytics Agent | all events | Progress, mastery, college and workforce aggregates |
| A8 | Curriculum Agent | `goal.selected`, `roadmap.created`, `roadmap.modified` | Builds each technology's four-stage curriculum (Foundations, Intermediate, Advanced, Master class) and writes the next topics' lessons in the background; an AI writer drafts, rule checks and an AI reviewer pass every topic, quiz and lesson before it is shown → `curriculum.ready` |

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
| UC10 | Analyze associate competencies | Manager | Workforce aggregates, A7; demand counts only the manager's own projects, the same ones listed in Projects & candidates |
| UC11 | Create project requirement and select talent | Manager | Transparent matching on verified skills only, human decision, A2 |
| UC12 | Raise a query and follow the reply | All learning roles | Help desk (`core/queries.py`); only the owner and administrators see a query; email on each reply |
| UC13 | Invite people, add colleges, manage access, open a person's profile | Administrator (any role); Manager (associates, and mentors of granted or newly added colleges); Mentor (own students) | Invite-only access, one-time hashed links, college scoping of invites, bulk invites of up to 100 emails pasted or read from a CSV file with the same role and college (`POST /api/invites/bulk`; addresses that already have an account are skipped and listed; emails are sent after the reply), removing access refused at sign-in and on every request; selecting a person (their name, the row, or View profile) opens that person's profile, and everyone opens their own from their name in the sidebar (`/profile`) and changes their own details with Edit profile (`PUT /api/me/profile`: name, locations, career goal, interests and certifications for everyone, plus department and year for students, department for mentors, experience, skill cluster and project for associates; email, role and college stay with the administrator); an administrator's profile adds an administration summary (people by role, colleges, invites not yet accepted, open queries); last activity counts learning, queries and invites sent; an administrator chooses a manager's colleges from a drop-down like Role, each shown as a removable chip, both when inviting and when editing (Save / Cancel); (account, about, learning progress, verified skills, role duties) under the same scope rule (`GET /api/people/{id}`, `core/people_profile.py`) (C03) |
| UC14 | Answer and resolve queries | Administrator | Status flow open → answered → resolved; email to the user |
| UC15 | Create a technology stack or career role that is not listed | All learning roles; Administrator reviews | `POST /api/catalog/requests`: a listed item (by name) is reused without the AI; otherwise the AI model writes it as JSON, which is checked (4–12 topics, 4 distinct options and one right answer per quiz question, levels 1–3) and saved as ordinary catalog rows plus why-texts and quiz questions (`core/catalog_ai.py`, table `catalog_requests`); the asker (and anyone who asks for the same thing) can start at once, everyone else after an administrator approves it (`GET /api/catalog/requests`, `POST /api/catalog/requests/{id}/review`); approving a role approves the technologies created for it; at most 5 creations per learner a day; without an AI model nothing is created (C04) |
| UC16 | Send a reminder or announcement to the people you manage | Administrator, Manager, Mentor | `POST /api/messages` (`core/messages.py`): to everyone in scope or chosen people, the same scope as managing accounts; at most 20 messages a day and 500 people each; shown in the recipient's Messages (unread badge in the sidebar) and, if chosen, emailed naming the sender's role only |
| UC17 | Follow up on learners who have stalled | Administrator, Manager, Mentor | `GET /api/messages/follow-up`: learners in scope with no activity for 7 days (or not started), whose last topic check or checkpoint failed in the last 30 days, or with two failed vivas in a row; **Send reminder** writes a message from those reasons, at most once a day per person |
| UC18 | Test every view and report an issue with a marked-up screenshot | Tester (development) | `POST /api/testing/view-as` (`core/testing.py`) switches to the tester's own test account for Student, Associate, Mentor or Manager, in a test college with sample people and progress; test accounts and real people never see or manage each other, and the Administrator view is not offered because it acts on real accounts. The floating **Report issue** button captures the screen in the browser (no permission prompt), the tester marks it up with boxes, arrows or free lines and describes the problem; `POST /api/testing/reports` checks the image is a real PNG, JPEG or WebP of at most 4 MB and files it in the Help desk as an "Issue report" with the page, view and device, where the administrator answers it |
| UC19 | Chat with the people directly above or below you | Everyone except testers | `/api/chat` (`core/chat.py`, `ChatMessage`): two-way chats laid out like a phone chat app on the Messages screen, beside the announcements. A student writes to their college's mentors, an associate to the managers, a mentor to their students and the managers granted their college, a manager to their associates and mentors and to the administrators; administrators to everyone; never sideways, and anyone who received a message can reply. Opening a chat marks it read (read ticks); the open chat refreshes every 4 seconds; the recipient gets a notification naming the sender only; at most 300 chat messages a day; unread chats count in the Messages badge |

## 4.4 Implementation/System View

The implementation model is one repository with a Python backend and a TypeScript frontend. The table lists the architecturally significant parts; `traceability.yaml` maps each component ID to its code and tests.

![Figure 4: Implementation view](diagrams/implementation.png)

| Path | Contents |
|---|---|
| `backend/app/core/` | Domain modules (C04–C16, C23, C25) and `policy.py` (thresholds and weights) |
| `backend/app/agents/` | `bus.py`, `a2a.py`, `mcp_tools.py`, `runtime.py`, and one module per agent (A1–A8) |
| `backend/app/ai/` | LLM provider interface, Groq, Grok and Gemini backends behind one fallback chain, deterministic fake provider; speech adapters |
| `backend/app/api/` | FastAPI routers, JWT authentication, dependencies, WebSocket, sign-in attempt limits (`ratelimit.py`), access management (`routes/admin.py`) and help desk (`routes/queries.py`) |
| `backend/app/db/` | SQLAlchemy models and session; `backend/alembic/` holds migrations |
| `backend/app/seed.py` | Synthetic catalog, colleges, users and projects (labelled synthetic); used only when `TALENTPATH_SEED_DEMO` is on (development and tests) |
| `backend/app/core/accounts.py`, `queries.py`, `mailer.py` | Invites, password reset, removing access, consent; help desk; email (SMTP or Resend) |
| `backend/app/admin_cli.py` | Server commands: invite the first administrator, empty the database |
| `deploy/aws/`, `frontend/vercel.json` | Stage 2 deployment: Docker Compose for the EC2 server, setup and update scripts, Vercel rewrites |
| `backend/tests/` | Pytest: domain tests against a real database, agent-chain tests, API tests |
| `frontend/src/` | `pages/` per role and mode, `features/studio/` (Learn & practise on the left, the editor in the centre, the AI tutor on the right; on theory-only topics with no editor, such as AWS, the Code panel starts as a thin strip that can be opened, the tutor takes its width, and the lesson shows theory without code examples; a Notes button downloads a PDF built on the server (`core/notes_export.py`, ReportLab): *This topic*, or *Whole subject* with every topic of the technology in learning order, each with its lesson and the learner's own questions to the tutor; resizable panels on wide screens, where the sidebar folds to an icon rail to give the workspace full width, and an "All progress" button returns to the Studio home, one panel per tab on narrow screens; safe Markdown rendering of tutor replies), `features/viva/`, `components/ui/` (shadcn primitives with loading, empty and error states), `components/Layout.tsx` (responsive shell with no top bar on wide screens: the sidebar holds the mode switcher for mentors and managers, search, the current goal, theme and agent notifications; phones keep a slim top bar with the menu button), `components/SearchPalette.tsx` (Ctrl+K search over screens, roles, technologies and topics), `lib/theme.ts` (light by default, or dark), `lib/dates.ts` (every date and time in Indian style and India Standard Time, for example 18 Dec 2026, 7:10 pm), `components/toast.tsx`, `components/charts.tsx` (shared chart style), `lib/api.ts`, `lib/speech.ts` (browser speech input for the tutor and the viva), `types/` (TypeScript types for every API response the website reads, by domain, written from the backend's response code). Screens other than sign-in are loaded when first opened, so the code editor and charts are not part of the first download. Code quality gates: TypeScript strict, ESLint (TypeScript, React hooks and fast-refresh rules; no errors allowed) and Vitest unit tests for shared helpers (`src/lib/*.test.ts`) run in CI before the build; the Studio page is split into one file per panel (`TutorPanel`, `LearningPanel`, `CodePanel`). |
| `docs/architecture/` | This document, diagrams, traceability matrix, Word export tooling |
| `scripts/check_sync.py` | Document ↔ code consistency check (run in CI) |

## 4.5 Process/Thread View

**Processes:**

- **api:** a Uvicorn process with an async event loop. It handles HTTP and WebSocket traffic and publishes events.
- **agents:** the agent worker (`python -m app.agents.worker`, same image as the API) runs one consumer thread per agent, each reading its own Redis Streams consumer group under a per-process consumer name (`<agent>@<host>:<pid>`). More worker replicas can be added for load: they share each agent's events, and a replica takes over events that a crashed one read but did not acknowledge. In development and tests, all agents run in-process on the in-memory bus, which delivers events in a fixed, predictable order.
- **judge0-server and judge0-workers:** run the code in a sandbox.
- **whisper:** the STT service.
- **postgres, redis, lrs:** data services.

> **Stage 2 POC:** there is no separate agents process: the eight agents run inside the single `api` process on the in-memory bus. Email is sent from the `api` process after the response (FastAPI background tasks) for query notifications, and during the request for invites, so the administrator sees whether the email went out.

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

1. A learn, remediation or checkpoint item on a roadmap is not marked done by hand (`POST /api/roadmap/items/{id}/complete` returns 403 `check_required` for these). The learner starts a topic check instead (`POST /api/checks`). A topic check asks four questions on the topic itself and, for an executable technology, a short coding task; only if too few can be found does it borrow questions from the topic's direct prerequisites. A checkpoint covers the topics of its roadmap section (sections hold 3 to 6 topics, at most about 8 hours); it asks about 6 questions spread over those topics plus up to 2 coding tasks, and the next section's checks stay locked (403 `section_locked`) until it is passed. Learning is not locked: a learner can read ahead in the Studio, and the roadmap and its Up next list say so ("checks unlock after the checkpoint before it; you can read ahead"). Every check gets new multiple-choice questions written by the AI model for that learner (`core/question_bank.py`, table `bank_questions`): the model is told the topic, its notes and every question this learner has already been asked on it, and writes questions on that topic only, with four options all about the same topic and exactly one right. They are validated (four distinct options, no "all/none of the above", no repeat of an earlier question), the right option is moved to an evenly spread position, and they are stored for the result review. Coding tasks come from the reviewed problem bank, unseen ones first, because their test cases must be correct. Without a model, the hand-written questions are used, unseen ones first.
2. The check opens proctored in full screen with three panels: the check's chatbot on the left, the answer choices or a code editor in the centre, and the question or problem on the right. For a coding task, **Run code** (`POST /api/checks/{id}/run`) runs the code on the visible examples and shows each input, expected and actual output; nothing is saved or scored. **Submit and next** saves the answer (marked on the hidden tests too) and moves on. Every answer can be changed until the check is finished, and the editor stays editable. While a check is open, the Studio tutor and hint endpoints return 403 `topic_check_active` (same server-side lock as Assessment Mode), so every doubt goes through the check's own chatbot (`POST /api/checks/{id}/help`). The chatbot teaches the idea (Why we use it, Explanation, an unrelated Example) without giving the answer. Asking is allowed, but each doubt is recorded and the attempt becomes practice. An abandoned check stops locking the tutor after 60 minutes.
3. The final answers are recorded as evidence when the check is finished (source `topic_check`; an answer given after asking the chatbot counts only as a quiz answer) with no feedback until the end. On finish (`POST /api/checks/{id}/finish`) the score is the share of correct answers. The roadmap item is marked done only when the score is 70% or more **and** the chatbot was not used.
4. The result (`core/help_review.py`, shared with the independent assessment) labels each topic from its answers and doubts (correct +1, correct after a doubt +0.5, wrong 0, each doubt -0.25 up to -0.5): strong (0.8 or more), needs practice (0.5 or more) or weak, with the reasons. Every topic that is not strong is re-taught, one at a time. Each weak concept is taught again (LLM worked example built from the doubts; curated content when no model is configured), and the LLM writes a short analysis with a next step. The learner then retakes the check on their own.

**Verification flow (UC6):**

1. The learner submits an independent assessment in Assessment Mode. Studio tutor and hint endpoints return 403 while an assessment session is open; the assessment has its own chatbot (`POST /api/assessments/{id}/help`, which also sees the learner's current code). If the chatbot was used, finishing the assessment does not start the viva: the result is marked `counted: false`, the doubts and test results are analysed and the weak concepts re-taught (as in the topic check flow), and the learner retakes the assessment. A viva cannot be started for an attempt that is not counted.
2. The **Assessment Agent (A5)** grades the submission against hidden test cases and quality checks.
3. A5 parses the submitted code (Python AST) to find functions, data structures, loops, recursion and error handling, runs it on two inputs, and plans 15 questions in 6 rounds (`core/viva_plan.py`): understanding 3, code-specific 4, trace the output 2, complexity 2, edge cases and bugs 2, change and concept 2. With a model configured, the model writes them as JSON and the server validates them (rounds, real line numbers, 2 to 4 key ideas, no duplicates or repeats); templates that quote the code fill any gap.
4. Viva turns: TTS reads the question → microphone → Whisper STT (or typed text, always editable before sending) → answer evaluation (trace answers against the program's real output; others by meaning with a model, otherwise by rubric) → a simpler probe or a deeper follow-up (at most 5), so 15 to 20 questions. The learner can end the viva early; unanswered questions then score zero, so ending early never raises the result.
5. The viva score is the weighted average of the round scores (15/25/20/15/15/10). It passes at 50% or more with no round below 40%; below that the weak rounds are re-taught and the viva can be retaken with new questions (`POST /api/viva/{id}/retake`) up to 3 times, then a mentor review is raised. A5 computes the verification result, with the proctoring summary attached (not scored). A1 updates the verified profile, or A3 creates a retraining plan.

Proctoring events are posted to `POST /api/assessments/{id}/integrity` while the assessment or its viva is open; `POST /api/viva/{id}/end` ends the viva early.

![Figure 6: Viva sequence](diagrams/viva_sequence.png)

## 4.6 Deployment View

**Local production-like deployment (Docker Compose, one host):**

| Node / container | Software | Talks to |
|---|---|---|
| Browser | React SPA, Monaco, Web Speech API (TTS), MediaRecorder | `web` over HTTPS, WSS |
| `web` | Nginx serving the Vite build; reverse proxy for `/api` and `/ws` | `api` |
| `api` | FastAPI + Uvicorn (2+ replicas) | `postgres`, `redis`, `judge0`, `whisper`, Groq API, Gemini API |
| `agents` | Agent workers (same image as `api`, different command) | `redis` (streams), `postgres`, `lrs`, Groq API, Gemini API |
| `postgres` | PostgreSQL 16 + pgvector | — |
| `redis` | Redis 7 (cache + streams) | — |
| `judge0` | Judge0 CE server + workers (+ own Postgres/Redis) | — (no outbound network for submissions) |
| `whisper` | Whisper STT service | — |
| `lrs` | SQL LRS | `postgres` |
| `embeddings` | Text Embeddings Inference serving BAAI/bge-m3 | — |
| External | Groq API (main LLM), Google Gemini API (backup LLM) | HTTPS |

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
| Secrets | AWS Secrets Manager | JWT secret, MCP token, LRS secret, `GROQ_API_KEY`, `GEMINI_API_KEY`, injected into ECS tasks |
| Logs and metrics | Amazon CloudWatch Logs and metrics | Structured JSON logs (Section 5.5) |
| Outbound to Groq and Gemini | NAT gateway from the private subnets | Security groups allow only the needed ports between services |

The infrastructure-as-code for AWS is not written yet (see C27 in Section 6). Compose is the tested reference for the AWS layout.

**Stage 2 POC deployment (live now):** the web client is at `https://talentpath-rose.vercel.app` and the backend at `https://52-50-216-240.sslip.io`. Setup scripts are in `deploy/aws/` and the steps are in `docs/deploy.md`.

| Node / container | Software | Talks to |
|---|---|---|
| Browser | React SPA, Monaco, browser speech synthesis and speech recognition | Vercel over HTTPS; the backend directly over WSS for `/ws` (Vercel does not forward WebSockets) |
| Vercel | Static Vite build; rewrites `/api`, `/a2a`, `/mcp` and `/health` to the backend | `caddy` |
| `caddy` (EC2) | Caddy reverse proxy, automatic Let's Encrypt certificate for `52-50-216-240.sslip.io` | `api` |
| `api` (EC2) | FastAPI + Uvicorn, one instance, the eight agents on the in-memory bus | Supabase, `judge0`, Groq API |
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
| Groq API (two keys) and Gemini API (backup) | Same providers; keys in AWS Secrets Manager |

**Development deployment:** one process (`uvicorn`) running the API and the in-process agents, SQLite, the fake LLM, and a local code runner limited to Python with a timeout. The local runner is **only for development and is refused when `TALENTPATH_ENV=production`**. The frontend runs on the Vite dev server.

![Figure 7: Deployment view (Stage 3 full product)](diagrams/deployment.png)

![Figure 8: Stage 2 POC deployment (live)](diagrams/deployment_poc.png)

# 5 General Architecture for Core Technical Services

## 5.1 Persistence

**Strategy:** PostgreSQL is the single system of record, accessed through SQLAlchemy 2. Schema changes go through Alembic migrations. pgvector stores content embeddings for RAG. Evidence is **append-only**: mastery and verification values are derived from it and can always be recomputed.

**Main entities:**

- Identity and organisation: `User` (role, college, employee fields), `College`, `ManagerCollegeGrant`, and for access management `Invite`, `PasswordReset`, `AccountStatus` and `ConsentRecord`; `UserActivity` (last sign-in and last visit) and `UserAvatar` (profile picture), each in its own table so no column is added to `users`; the professional profile in `Passport`, private documents in `ProfileFile`, profile audit and sign-in sessions in `ProfileEvent`, notification read position in `NotificationState`, and `SkillCertificate`, which links a skill claimed from a certificate to an uploaded certificate.
- Help desk: `SupportQuery`, `SupportMessage`, `SupportAttachment` (a report's screenshot).
- Messages: `Message` and `MessageRecipient` (announcements and reminders), `ChatMessage` (two-way chats).
- Testing (development): `TesterPersona` links each test account and sample person to its tester.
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
- **Server → browser:** WebSocket pushes for interventions, escalations and roadmap changes. Notifications are read from the `EventLog` table with a cursor, not from process memory, so events produced by the separate agent worker reach the browser exactly like events produced inside the API. `GET /api/notifications?after=` is the polling fallback. **Signing the connection in:** the browser opens `/ws` with no address parameters and sends its sign-in token as the first message (at most 4,096 characters, within 5 seconds); an address that carries a query, a late, empty or invalid token, or removed access closes the connection with code 4401, and the browser does not retry after 4401. The token is checked again about every 60 seconds, and any further message from the browser closes the connection (the channel only sends). This keeps tokens out of server and proxy access logs, which record addresses. On connecting, the server replays the last two minutes of notifications and then follows a cursor from the last item it sent; the browser ignores notifications it has already shown (it remembers the last 4,096), and the page is rebuilt when the signed-in account changes. **Limits:** delivery after an outage longer than two minutes, a reload after that window, or more than 4,096 notifications is not guaranteed (the notification list and `GET /api/notifications` still show them); a stored per-user read position would be needed for that. **Rollout:** this is a protocol change, so the server and website must be updated together: a website from before the change sends the token in the address and is refused (its notifications stop until the page is reloaded), and a server rolled back to before the change refuses the new website. Tokens sent in addresses before this change may be in old access logs until those logs are removed; each token stops working when it expires.
- **Agent ↔ agent:** platform events on an **event bus** with one interface, `publish(topic, payload)` and `subscribe(topic, handler)`. There are two implementations: `InMemoryBus` (development and tests; delivery order is fixed) and `RedisStreamsBus` (production; consumer groups, at-least-once delivery, idempotent handlers keyed by event ID).
- **A2A:** each agent publishes an **Agent Card** (name, description, skills, events handled) at `/a2a/agents`. It accepts JSON-RPC `message/send` requests at `/a2a/{agent}`, so agents or external A2A clients can address an agent directly.
- **MCP:** agents reach data and side effects only through registered **MCP tools**, such as `get_concept_mastery`, `run_code`, `insert_roadmap_step`, `create_escalation` and `search_content`. Each tool has a JSON input schema, and each agent has an explicit grant list. The registry checks every call. The same registry is served over the MCP wire protocol (JSON-RPC 2.0, protocol version 2025-06-18) at `POST /mcp?agent=<name>`. The endpoint supports `initialize`, `ping`, `tools/list` and `tools/call`. A caller authenticates with a service token (`TALENTPATH_MCP_TOKEN`), and acts as one named agent, so it sees and can call only the tools granted to that agent. A tool that is refused or given invalid input returns an MCP error result and changes nothing in the database.

> **Stage 2 POC:** the agents run on `InMemoryBus` inside the single API process, and the WebSocket connects straight to the backend address (`VITE_WS_URL`) because Vercel does not forward WebSockets. REST calls go through Vercel's rewrites, so the browser sees one address for the app and the API.

**Alternatives:** Kafka, rejected as too much to operate at this scale; direct function calls between agents, rejected because they couple the agents and give up autonomy.

## 5.3 Authentication and Authorization

**Authentication:** email and password, with passwords hashed using bcrypt. On login the server issues a **JWT** access token (HS256, short expiry) containing `sub`, `role` and `college_id`, plus a fingerprint of the password hash: resetting a password ends every existing session, and an open real-time connection re-checks its token about every minute and closes when access is removed. Email addresses are matched without regard to letter case, and sign-in and password reset take the same time whether or not an account exists.

**Authorization** works in two layers, both in `core/access.py`:

1. **Role capability matrix:** the table in Section 16 of R1, plus three capabilities added for real use: `admin.manage` (Administrator only), `people.invite` (Manager: associates, and mentors of granted colleges) and `students.invite` (Mentor), and `test.report` for the Tester role, which has no other capability of its own. For example, `project.create` is for managers only.
2. **Data scope:** these rules are enforced in every query.
   - Mentors see students where `student.college_id == mentor.college_id`.
   - Managers see students only from colleges in their `ManagerCollegeGrant` list. Managers see all associates.
   - Students and associates see only their own data.

**Access is given, not taken (invite-only):** on a real deployment (`TALENTPATH_OPEN_SIGNUP=false`, `TALENTPATH_SEED_DEMO=false`) nobody signs up openly. A Virtusa **administrator** (role `admin`, capability `admin.manage`, no learning screens) adds colleges and invites people in any role: managers (with their college grants), associates, mentors and students (each with their college) and other administrators. A **manager** chooses the role when inviting: associates (no college) or mentors, only for the colleges granted to them (capability `people.invite`). A manager can also add a new college while inviting a mentor; it is saved and granted to that manager (`POST /api/colleges`). Managers create reset links for, remove and give back access to associates and the mentors of their colleges. A **mentor** invites the students of their own college (capability `students.invite`). An invite is a one-time link valid for 7 days; the person sets their name and password and must accept the privacy notice (a `ConsentRecord` stores the notice version). The first administrator is created on the server with `python -m app.admin_cli invite-admin EMAIL`. Code: `core/accounts.py`, `api/routes/admin.py`.

**Account recovery and removal:** "Forgot password" emails a one-time reset link (60 minutes) when email is configured. An address with no account is told "No TalentPath account uses this email. Enter the email address you registered with." (a product decision, see Section on validation), and a removed account is told to contact its mentor or administrator. An administrator (any account) or a mentor (their students) can also create a reset link to hand over. They can remove and give back access (`AccountStatus`); a removed account is refused at sign-in and on every request. **Re-invite and role change (administrators):** an email whose account is active cannot be invited again (the administrator is pointed to Change role); an email whose account was removed can be invited again by an administrator only, with any role. Accepting that invite restores the same account (same id and learning history) with the invite's role and college, the new name and password (which ends old sessions), and access given back. `PUT /api/people/{id}/role` lets an administrator change anyone's role but their own; a student or mentor needs a college and a manager at least one college; details that belong to the old role (college, year of study, department, employee id, manager colleges) are cleared. A tester's test accounts cannot be re-invited or given another role. Only SHA-256 hashes of invite and reset tokens are stored.

**Profile, activity and progress:** each role's home is one rule (`lib/home.ts`): administrators People, testers Testing, everyone else Overview; the TalentPath logo in the sidebar and in the phone header opens it. Everyone can set a profile picture from Edit profile (`PUT`/`DELETE /api/me/avatar`): the website crops the chosen PNG, JPEG or WebP to a 256-pixel square before upload; the server accepts only those three types, checks the file really is that type and that its size can be read (at most 4096 pixels a side) and at most 512 KB, and stores it in `UserAvatar`; it is sent back as a data URL with `/api/me` and the profile. A session issued at sign-in, sign-up, invite acceptance or password reset records the last sign-in (`core/activity.py`); signed-in requests record the last visit, at most once every five minutes. On the profile of a student or associate, the people who manage them (the same rule as opening the profile) see, from recorded data only (`core/learner_progress.py`): last sign-in and visit, last practice (code runs, exercises, quizzes and topic checks; not the chatbot or hints), the topic last practised, and the current roadmap step; the learning stage (not started, diagnostic, learning, re-learning, independent assessment, viva, roadmap complete, verified); the five topics with the most scored answers or code runs below 50%, with the most common kind of mistake (the error the code raised, wrong output or wrong answers) and whether the topic is now mastered; and weekly accuracy over the last eight weeks with the change from the first to the latest week. Each part shows a plain note when there is not enough data (improvement needs scored practice in two different weeks). Sign-ins before this change were not recorded, so existing accounts show "not recorded yet" until they next sign in. The last sign-in also appears in the People list and in the mentor's students table.

**Certificates on claimed skills:** when a learner sets a self-rated skill's source to Certificate, the skill row offers *Choose certificate*: pick one of the certificates already in their private documents, or upload a new one (PDF, JPG or PNG, at most 5 MB) with its name, issuer and issue date. `POST /api/passport/certificates` checks the details with the Credentials rules, stores the file with the same checks as other documents, and adds the entry to the profile's Credentials in the same request. Saving the skills (`PUT /api/me/claims` with `certificate_id`) links the certificate in `SkillCertificate`; the server accepts only the learner's own Certificate documents, and only for a skill whose source is Certificate. The learner and the people who manage them see the certificate on the skill and can open it (`GET /api/passport/person/{id}/certificates/{file}`, linked files only). Deleting the document removes the link. A certificate still counts as self-reported: it decides what to assess first and never verifies the skill.

**Help desk:** every signed-in user except administrators can raise a query (account, learning, assessment, technical or other) on the Help & queries screen and follow the conversation there. Administrators see all queries on a separate Queries screen, filter them by status (open, answered, resolved), reply and resolve them. A reply from an administrator sets the query to *answered*; a reply from the user re-opens it; the user can mark it resolved. Administrators are emailed about new queries and the user about each reply. Code: `core/queries.py`, `api/routes/queries.py`, tables `SupportQuery` and `SupportMessage`.

**Email:** invites, password reset links and help-desk replies are sent through an SMTP server (in Stage 2, Gmail with an app password, port 587 with STARTTLS) or through Resend. Every email describes TalentPath and the next step in detail (for an invite: what the role can do, how to join, the link's validity and how to keep it private) and names no person: neither the inviter, an administrator nor the recipient appears in it, only the role (`core/emails.py`). A failed send never blocks the action: the invite or reset link is still shown to the administrator, manager or mentor to hand over (`core/mailer.py`).

**Sign-in attempt limits:** failed sign-ins are limited to 5 a minute per email and 20 a minute per client address; forgot-password, reset and invite links are limited per address too (`api/ratelimit.py`, in-process, enough for one instance).

**Assessment Mode lock:** while a user has an open assessment session or topic check, the tutor, hint and exercise-generation endpoints refuse requests. This is checked on the server. The assessment's own chatbot is the only AI help available, and using it makes the attempt practice.

**Decision:** *Build* the policy (it is domain-specific); *reuse* PyJWT and bcrypt.

## 5.4 Error Handling

- Domain functions raise typed errors: `NotFound`, `Forbidden`, `Conflict`, `Invalid` and `ExternalServiceError`, plus `Unauthorized` (401) and `TooManyRequests` (429, Section 5.3). One FastAPI exception handler maps them to HTTP 404/403/409/422/503 (and 401/429) with a JSON body `{error, message, request_id}`. Pydantic validates every request.
- **Agent handlers** catch their own exceptions, log them with the event ID and do **not** acknowledge the event. The worker reclaims unacknowledged events after an idle time (`XAUTOCLAIM`) and delivers them again. After 3 deliveries the event goes to a dead-letter stream for inspection. Handlers are idempotent per event ID, so a redelivered event that was already handled changes nothing.
- **External services** (Groq, Gemini, Judge0, Whisper, embeddings) are wrapped with timeouts and one retry, then a graceful fallback. Examples: the second Groq key, then Gemini, when the main Groq key fails, and curated hints when all fail; "execution service busy" instead of a false fail, including when Judge0 reports its own internal error; keyword-only retrieval when the embedding service is down.
- **Web client:** every screen shows a placeholder while it loads, a message with a Retry button when a request fails, and a guiding message when there is nothing to show yet. Actions (save, mark done, send feedback, select candidates) show progress on their button and report success or failure in a short notice. An expired session returns the user to sign-in and then back to the page they were on. A screen that crashes shows a recoverable error instead of blanking the whole app. The notification channel reconnects automatically if the connection drops.

## 5.5 Logging

- **Application logs:** structured JSON logs with `request_id`, `user_id` and `event_id`.
- **Learning activity:** every learning interaction is logged as an **xAPI statement** (actor, verb, object, result, context). Examples: *answered* a quiz, *executed* code, *requested* a hint, *passed* an assessment. These statements are stored in the `Evidence` table. The agent worker forwards them in batches to SQL LRS. A cursor records the last forwarded statement, so a failed batch is retried, and no statement is sent twice. Each statement has a stable ID, and its actor is a pseudonymous account (`user-<id>`), so no name or email address leaves the platform. A learner can read their own statements at `GET /api/me/statements`. Evidence is the basis for mastery, weakness detection and analytics.
- **Agent decisions:** every event published by an agent is stored in `EventLog`, with the IDs of the evidence it relied on. This gives an audit trail that explains every decision.

> **Stage 2 POC:** application logs are the container logs on the server (`docker compose logs`). xAPI statements stay in the `Evidence` table; no Learning Record Store is connected. The agent audit trail (`EventLog`) works as described and is shown on the Agent activity screen, which only administrators see: the agents' events for every user, newest first (`GET /api/agent-activity`); learners no longer see it in their menu or on their dashboard.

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
- **Validation framework:** Pydantic models on every API boundary and on every MCP tool input. Shared input rules (`backend/app/core/validation.py`) tidy and check what people type: names use letters in any language plus `. ' -`; college names, cities, locations and other short text need real words and refuse `< >`; employee IDs use letters, digits and hyphens; free text can't be only spaces; new passwords need a letter and a number, fit bcrypt's 72-byte limit and can't be the email address; lists have size limits. A name saved before a rule existed is kept and only checked when changed. The website checks the same rules as you type (`frontend/src/lib/validate.ts`) and shows the message under the field; the server answers a refused form with the first problem in plain words (for example "Subject is too short (at least 3 characters)") instead of a generic "validation failed". The forgot-password page tells the user when an email has no account ("Enter the email address you registered with") or when its access has been removed. This was a deliberate product decision: it is clearer for users, but it lets anyone check whether an email is registered; the limit of 5 requests per minute from one address slows that down.
- **Internationalization:** UI text is kept in one module, ready for translation. The content language is English for this version.
- **Initialization:** at startup the app creates any missing tables (`create_all`; Alembic migrations are planned for Stage 3, Section 5.1), seeds the demo data only when `TALENTPATH_SEED_DEMO` is on, loads the catalog into the knowledge graph, registers the agents on the bus and publishes their Agent Cards.

# 6 Risks/Limitation

| # | Risk / limitation | Impact | Mitigation |
|---|---|---|---|
| R1 | The LLM explains something wrongly or invents content | Learner is misled | Tutor is grounded in curated content (RAG); decisions that change records use rules, not LLM output; learners can flag answers |
| R2 | External AI help (for example a phone or another tab) during Assessment Mode | Verification is inflated | Code-specific viva; viva carries a large weight and acts as a gate (see `policy.py`); in-browser proctoring blocks copy and paste and records leaving the tab, window or full screen, and flags the result for review |
| R3 | STT errors with accents or noise | Unfair viva | Evaluate the meaning of the transcript, not wording; learner can review and edit the transcript before it is evaluated; text alternative |
| R4 | LLM cost and rate limits (Groq, Gemini) | Higher cost, slower tutor | A second Groq key, then Gemini, answers when the main key is rate-limited or down; cache per concept, use a cheaper model for hints, fall back to curated hints |
| R5 | Running learner code | Security breach | Judge0 sandbox only in production; local runner turned off in production |
| R6 | Mastery thresholds are heuristic | Wrong mastery labels | Thresholds are in configuration; every label shows its evidence; to be calibrated on pilot data |
| R7 | Synthetic data | Analytics and talent matching not validated on real data | Data clearly labelled; the Stage 2 pilot with real invited Virtusa users is the first real-world validation |
| R8 | Event redelivery | Duplicate interventions | Handlers are idempotent, keyed by event ID |
| R9 | Mistakes in college scoping | Privacy breach between colleges | One access-policy module with dedicated tests for every scope rule |
| R10 | Stage 2 POC runs on one server | The app is down while that server is down; no scheduled backups | Containers restart automatically; the pilot is small; Stage 3 moves to Multi-AZ RDS with backups and several API tasks |
| R11 | Stage 2 free tiers end or limit use | The AWS free plan credits last up to 6 months; Vercel's Hobby plan is for non-commercial use | Track the AWS credit balance; move the web client to Vercel Pro or CloudFront before wider company use |
| R12 | Real personal data in the Stage 2 pilot | Privacy breach | Invite-only access, privacy notice with recorded consent, college scoping, removing access, limited sign-in attempts, hashed passwords and link tokens |

**Current implementation limitations** (kept in step with the code by `scripts/check_sync.py`). Every status below was checked on 2026-12-15 against the code, the automated tests (146 backend, 12 browser) and the live Stage 2 deployment:

<!-- BEGIN:STATUS -->
| ID | Component | Status | Limitation / note |
|---|---|---|---|
| C01 | Web client | implemented | — |
| C02 | REST API | implemented | — |
| C03 | Authentication & RBAC (college scope, Assessment Mode lock) | implemented | — |
| C04 | Catalog & knowledge graph | partial | Catalog is authored seed data informed by ESCO/O*NET; automated ESCO/O*NET import is planned. |
| C05 | Recommendation (entry option 3) | implemented | — |
| C06 | Skill profile & concept mastery | implemented | — |
| C07 | Assessment engine (adaptive diagnostic, independent assessment) | partial | Coding items (in the diagnostic, at three levels, and in practical verification) run for the executable technologies, Python, JavaScript and Java; other technologies are assessed with option items only. |
| C08 | Gap analysis | implemented | — |
| C09 | Roadmap scheduler | implemented | — |
| C10 | Learning Studio shared context | implemented | — |
| C11 | Code runner | partial | The automated tests use a stand-in Judge0; the real Judge0 1.13.1 runs in the Stage 2 deployment and was measured there on 2026-12-15 (scripts/perf_check.py, Appendix 2), but no CI test runs against it; one Judge0 worker, so code runs queue under load. |
| C12 | Weakness detection | implemented | — |
| C13 | Viva engine | implemented | — |
| C14 | Verification | implemented | — |
| C15 | Talent selection | implemented | — |
| C16 | Analytics | implemented | — |
| C17 | LLM provider | partial | Groq, then Grok, then Gemini, then curated content is tested with stand-in HTTP responses. Groq (openai/gpt-oss-120b) runs live in the Stage 2 deployment (checked by hand); Grok and Gemini have not run against their live APIs. |
| C18 | Event bus | partial | The Redis Streams bus (delivery, retry, dead letter, replica takeover, API + separate worker) is tested against an in-memory Redis (fakeredis); it has not yet run against a real Redis server. |
| C19 | A2A layer (Agent Cards, JSON-RPC message/send) | implemented | — |
| C20 | MCP tool registry | implemented | — |
| C21 | Eight agents and runtime | implemented | — |
| C22 | Persistence | partial | Development uses SQLite; CI runs the backend tests on PostgreSQL 16 too; Stage 2 runs on Supabase PostgreSQL with tables created at start-up (Alembic migrations not up to date); pgvector is not used yet. |
| C23 | Activity log (xAPI) | partial | Forwarding to SQL LRS is built and tested against a stand-in LRS; it has not yet run against a real SQL LRS container. |
| C24 | Real-time channel (WebSocket) | implemented | — |
| C25 | Content retrieval (RAG) | partial | Hybrid retrieval is tested with the hashing embedder and a stand-in embedding service; it has not yet run against the BGE-M3 service. Similarity is computed in the application over the curated corpus; a pgvector index is planned for when content grows beyond it. |
| C26 | Speech services | partial | Browser TTS and browser speech recognition work; the Whisper adapter (retry, limits, errors) is tested against a stand-in service, not yet a real Whisper server. |
| C27 | Cloud deployment (AWS) | partial | Stage 2 runs live on one AWS EC2 instance with Docker Compose (deploy/aws) and the web client on Vercel. The Stage 3 AWS layout (ECS, RDS, ElastiCache, CloudFront, Secrets Manager) is designed; its infrastructure-as-code is not written. |
| A1 | Skill Profiling Agent | implemented | — |
| A2 | Role and Gap Analysis Agent | implemented | — |
| A3 | Learning Path Agent | implemented | — |
| A4 | Content Curation and Tutor Agent | implemented | — |
| A5 | Assessment Agent | implemented | — |
| A6 | Coach Agent | implemented | — |
| A7 | Analytics Agent | implemented | — |
| A8 | Curriculum Agent | implemented | — |

*25 of 35 elements fully implemented; the rest are built and tested for the development configuration with the noted limitation. Generated from `traceability.yaml`.*
<!-- END:STATUS -->

# 7 Alternative Solutions Considered

| Alternative | Decision | Rationale |
|---|---|---|
| Bayesian evidence fusion for proficiency; Monte Carlo time-to-competency; CP-SAT workforce optimization; automated staff/reskill/hire engine (earlier TalentPath concept) | **Rejected** | Section 22 of R1 narrows the scope to learning, weakness detection, adaptive teaching and verification. Opaque optimizers conflict with *transparent skill matching and human decision-making*. Transparent evidence-weighted mastery and explainable matching replace them. |
| Microservice per agent | Rejected for v1 | Too much operating work for the timeline. The modular monolith keeps agent boundaries (events, A2A, MCP) so agents can be split out later. |
| LLM-only agents (the LLM decides every action) | Rejected | Results are not repeatable, hard to test and costly. Rules decide; the LLM teaches and phrases questions. |
| Separate agents per user role | Rejected | The brief requires seven common agents; our eighth, the Curriculum Agent, is also common to all roles. Role differences are handled by the access policy. |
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
| A mentor opens an associate's profile, or a manager opens a student's | HTTP 403 `out_of_scope`; profiles open only for the people the viewer manages (an administrator for anyone) |
| A manager invites a mentor for a college not granted to them | HTTP 403 `college_out_of_scope`; a manager invites associates, and mentors only for granted colleges (or a college they add, which is then granted to them) |
| Five wrong passwords for one email within a minute | The sixth attempt gets HTTP 429 `too_many_requests` |
| An administrator removes a user's access | The user's next request returns 401 and sign-in is refused until access is given back |
| A student raises a query | Administrators see it as *waiting* and are emailed; the reply sets it to *answered* and emails the student |

## 2. Performance Bounds

The targets are in Section 2.9. Stage 3 verification will be a Locust load test against the Stage 3 deployment with 500 simulated learners. The Stage 2 POC has been measured for single-user response times as follows.

**Stage 2 measurement**

| Item | Value |
|---|---|
| Date and time | 2026-12-15, 09:21:17 to 09:21:44 UTC (server run, **27.1 s**); 09:21:52 to 09:22:46 UTC (network run, **54 s**) |
| Server | The live AWS EC2 t3.small (2 vCPU, 2 GB memory, 4 GB swap), eu-west-1, inside the running API container (Python 3.12, FastAPI 0.168.1) |
| Code execution and AI | The live Judge0 1.13.1 (one worker) and Groq `openai/gpt-oss-120b` |
| Data | A throwaway SQLite database with synthetic demo data and 1,000 synthetic associates, deleted afterwards; the live Supabase data was not touched |
| Method | `scripts/perf_check.py`: each operation repeated *n* times one after another (one user, no concurrent load); network times measured with `curl` from a client in India |

| Operation | Target (Section 2.9) | n | p50 | p95 | Result |
|---|---|---|---|---|---|
| Non-AI API request (`GET /api/me`), in the server | p95 < 300 ms | 100 | 8 ms | 9 ms | Met |
| Non-AI API request (`GET /api/catalog`), in the server | p95 < 300 ms | 100 | 12 ms | 18 ms | Met |
| Non-AI API request through Vercel from India (`/api/public-config`) | p95 < 300 ms | 30 | 244 ms | 278 ms | Met (mostly network distance to eu-west-1) |
| AI Tutor reply (full reply, not streamed) | p95 < 4 s | 5 | 0.84 s | 1.15 s | Met |
| Code execution with test cases (Judge0, 2 tests) | p95 < 5 s | 10 | 0.39 s | 1.97 s | Met |
| Roadmap generation after the diagnostic | < 2 s | 10 | 25 ms | 34 ms | Met |
| Viva turn, server part (model marks the answer; speech-to-text runs in the browser) | p95 < 5 s | 5 | 0.34 s | 0.38 s | Met |
| Manager candidate ranking (1,000 associates) | < 1 s | 5 | 1.54 s | 1.86 s | **Not met** on the POC server |

**Findings:** response times are well within the targets for one user. Candidate ranking reads each associate's skills one by one; on the 2-vCPU POC server this takes 1.5 to 1.9 s for 1,000 associates. The fix is to load the verified skills and claims for all associates in one query each (Stage 3, or earlier if the pilot grows). Concurrent load has not been tested on the POC: with one Judge0 worker, code runs from several learners wait in a queue.

## 3. Identification of Critical Components

These components need particular attention during testing:

1. **C03 Access policy** — college scoping and the Assessment Mode lock.
2. **C11 Code runner** — sandbox isolation and hidden test cases.
3. **C14 Verification** — weights, gates and the claim/verification separation.
4. **C12 Weakness detection and the A6 intervention chain** — autonomy and idempotency.
5. **C15 Talent selection** — uses only verified skills and gives explainable output.
6. **C13 Viva engine** — questions match the submitted code.

## 4. Review Comments on Architectural POC

The Stage 2 proof of concept is live at `https://talentpath-rose.vercel.app` as an invite-only pilot for Virtusa (Section 1.5 and the Stage 2 part of Section 4.6). The comments below come from building, deploying and running the POC itself: what the POC showed about the architecture, and what was done about it.

| No | Area | What the POC showed | Action taken | Status |
|---|---|---|---|---|
| 1 | Code execution (C11) | Judge0's image did not fit on a 20 GB server disk, and Judge0 1.13 needs cgroup v1 on Ubuntu 22.04 | Disk raised to 40 GB; cgroup v1 set in the server setup script (`deploy/aws`) | Resolved |
| 2 | Code execution (C11) | Judge0 images are built for x86 only, so a free ARM server (Oracle Always Free) cannot run them | Backend and Judge0 placed together on one x86 AWS t3.small | Resolved |
| 3 | Code execution (C11) | A 2 GB server can run only one Judge0 worker; code runs queue under load | One worker with memory limits and 4 GB swap; Stage 3 moves Judge0 to an Auto Scaling group | Accepted for the pilot |
| 4 | Persistence (C22) | Supabase's transaction pooler (port 6543) hangs with the application's connection handling | The session pooler (port 5432) is used | Resolved |
| 5 | Persistence (C22) | Tables are created at start-up; there are no scheduled backups | Recorded as risk R10; Stage 3 uses Alembic migrations and RDS backups | Open (Stage 3) |
| 6 | Build and CI | The backend package failed to install on the hosting platform because the package folder was ambiguous; tests had only run on SQLite | Package limited to `app` and its data files; CI also runs every backend test on PostgreSQL 16 | Resolved |
| 7 | AI model (C17) | The planned Groq model was not offered by Groq | Models available to the key were tried; `openai/gpt-oss-120b` gave the best answer in about one second and is the default | Resolved |
| 8 | Web hosting | Static hosts (Netlify, Vercel) forward HTTP but not WebSockets | The web client opens the WebSocket directly to the backend (`VITE_WS_URL`) | Resolved |
| 9 | Agents (C21) | An audit of every event against every agent found repeated retraining items after failed viva retakes, an outdated "not verified" result after a passed retake, and topic checks that did not reach the agents | Retraining added once and closed on verification; latest verification shown; `check.finished` event added | Resolved |
| 10 | Viva (C13) | Five planned questions were too few to tell understanding from a copied solution | 15 planned questions in 6 rounds plus up to 5 follow-ups, trace answers checked against the real program output, 85% pass mark | Resolved |
| 11 | Diagnostic (C07) | Coding items showed only a one-line task and a plain text box, and the same questions were asked whatever the learner's level | Full problem description, input and output format, rules and examples, a code editor, level-based difficulty, an Advanced coding task, and "I haven't learned this yet" | Resolved |
| 12 | Access and data (C03) | Demo accounts and open sign-up were not acceptable once real people used the POC | Invite-only access by Virtusa, privacy consent, sign-in limits, demo data removed from the live database | Resolved |
| 13 | Email | Emails must describe TalentPath, not the people who sent them | Detailed, role-based email texts that name no person | Resolved |
| 14 | Performance | Single-user timings meet the targets except candidate ranking over 1,000 associates (Appendix 2) | Batch loading of skills is planned | Open |
| 15 | Hosting cost | The AWS free plan credits last up to 6 months, and Vercel's Hobby plan is for non-commercial use | Recorded as risk R11 | Open (decision before wider use) |
| 16 | Web client (C01) | Typing every API response in the website showed that diagnostic coding questions arrive without the problem layout (`spec`) the page reads, so such a question would stop the page | The page builds the problem from the fields that are sent and leaves out the parts a diagnostic question does not have; the server should send `spec` for diagnostic items too (`assessment.public_item`) | Partly resolved (server change open) |
| 17 | Profiles (C03) | The server accepts longer profile text than the database columns hold (career goal 300 characters for a 200-character column; location, skill cluster and department 200 for 100), so a long value fails on PostgreSQL with a server error | The website limits these fields to the column sizes and says so while typing; the server limits should match the columns | Partly resolved (server change open) |

## 5. Justification of Changes to Existing Architecture (Optional)

Compared with the earlier TalentPath concept (workforce-optimization focus), this version:

- adds the Student and Mentor roles and the academic ecosystem;
- adds the three learning entry options and the diagnostic assessment;
- renames the agents to *Role and Gap Analysis*, *Learning Path* and *Content Curation and Tutor*;
- replaces Bayesian, Monte Carlo and CP-SAT decision making with evidence-weighted mastery and transparent, human-decided talent selection, as required by Section 22 of R1.
