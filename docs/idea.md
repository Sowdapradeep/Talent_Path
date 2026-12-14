<!-- Reference R1 of the architecture document: the finalized project brief, kept verbatim as supplied by Team Inspira. -->

# TalentPath — Agentic AI-Powered Smart Learning and Skill Recommendation Platform

**Project:** Virtusa Jatayu Season 6  
**Team:** Inspira  
**Use Case:** Smart Learning Management and Skill Recommendation Platform

## 1. Project Overview

Develop a full-stack Agentic AI-powered personalized learning and competency verification platform called TalentPath, designed for both academic institutions and Virtusa.

TalentPath enables users to select their desired career role, choose a specific technology stack or receive intelligent AI-based recommendations based on their existing technical knowledge, interests, learning goals and available learning time.

The platform assesses users' existing knowledge, identifies actual skill gaps, generates personalized learning roadmaps, provides interactive practical learning, identifies conceptual weaknesses and dynamically adapts learning methodologies.

Unlike traditional Learning Management Systems that focus on course completion, TalentPath focuses on genuine technical understanding and practical competency verification through independent coding assessments and AI-powered code-specific voice viva.

The application also enables college mentors to monitor their students and Virtusa managers to analyze college competency, monitor associates and select suitable employees for upcoming projects.

## 2. Problem Statement

Traditional learning platforms provide generic courses without understanding individual learning requirements, existing knowledge and conceptual weaknesses.

Major problems include:

- Generic learning roadmaps for different learners.
- Limited understanding of users' existing technical knowledge.
- Lack of personalized technology and career recommendations.
- Separation between learning platforms and practical coding environments.
- Inability to identify individual conceptual weaknesses.
- Excessive dependency on AI-generated code without understanding.
- Course completion without practical competency verification.
- Limited visibility into college student competency.
- Difficulty in identifying suitable Virtusa associates for upcoming projects.
- Lack of continuous learning adaptation based on individual performance.

TalentPath addresses these problems using seven cooperating autonomous AI agents and a unified learning and competency verification engine.

## 3. User Roles

The platform contains four distinct user roles:

1. Student
2. Mentor
3. Associate
4. Manager

All four roles have complete access to the common learning platform. Additional monitoring and management functionalities are provided according to their responsibilities.

### Student

Students are college students who use the platform to develop technical skills and become industry-ready.

Student functionalities:

- Register using college information.
- Maintain personal and technical profiles.
- Select a desired career role.
- Select a specific technology stack.
- Receive AI-based role and technology recommendations.
- Attend initial skill assessments.
- Receive personalized learning roadmaps.
- Access the interactive AI learning workspace.
- Practice coding and solve technical problems.
- Receive adaptive teaching based on individual weaknesses.
- Attend independent coding assessments.
- Attend AI-powered technical voice viva.
- View personal learning analytics.
- Maintain a verified technical competency profile.

### Mentor

Mentors are faculty members or technical mentors associated with a specific college.

Every mentor has access to two modes.

**Personal Learning Mode:**

Mentors can access all learning functionalities available to students, including role selection, technology selection, AI recommendations, personalized roadmaps, AI tutoring, coding practice, independent assessments and voice viva.

**College Monitoring Mode:**

- Monitor students belonging to their specific college.
- View individual student profiles.
- Analyze student learning progress.
- View student competency reports.
- Identify technical strengths and weaknesses.
- Monitor assessment and coding performance.
- Monitor learning roadmap progress.
- Identify students requiring additional guidance.
- Receive AI-generated escalation alerts.
- Provide technical feedback.
- Analyze department-wise and college-level competency.
- Monitor student career readiness.

Mentors must not access students belonging to other colleges.

### Associate

Associates are Virtusa employees who use TalentPath for professional development, upskilling and reskilling.

Associate profiles may include:

- Employee ID.
- Existing technical skills.
- Professional experience.
- Skill cluster.
- Current project allocation.
- Project starting and ending dates.
- Available bench days.
- Permanent and current location.
- Certifications.
- Learning interests and career goals.

Associates can access all common learning functionalities, including role selection, technology recommendations, initial assessments, personalized learning, practical coding, adaptive teaching and competency verification.

The platform considers available bench days, project requirements and learning time when creating personalized learning roadmaps.

The objective is to help Virtusa associates acquire new technical competencies and prepare for future projects.

### Manager

Managers are authorized Virtusa personnel who use the platform for personal learning, academic analysis, workforce analysis and project talent selection.

The Manager dashboard contains four major modes.

**1. Personal Learning Mode**

Managers can access the complete learning platform and develop their own technical skills using the same learning methodology as students, mentors and associates.

**2. Academic Analysis Mode**

- Monitor students from authorized participating colleges.
- Analyze individual student competencies.
- View college-level competency reports.
- Compare technical competency across colleges.
- Analyze department-wise student performance.
- Identify technical skill gaps.
- Monitor campus-to-corporate readiness.
- Identify technically strong students.
- Analyze student learning and assessment trends.

**3. Associate Analysis Mode**

- Monitor Virtusa associates.
- View employee skill profiles.
- Analyze verified technical competencies.
- Monitor upskilling and reskilling progress.
- Identify workforce skill gaps.
- Analyze skill distribution across employees.
- View assessment and competency verification reports.
- Recommend suitable learning opportunities.

**4. Project Talent Selection Mode**

Managers can create upcoming project requirements containing:

- Project name.
- Required role.
- Required technology stack.
- Required competency levels.
- Number of required associates.
- Project starting date.
- Project duration.
- Location requirements.

The system compares project requirements with associates' verified competency profiles and recommends suitable candidates.

Managers can compare associates, review their technical strengths and weaknesses, identify missing competencies and select the right person for an upcoming project.

The manager retains authority over final employee selection.

## 4. Three Learning Entry Options

After completing their profile, all four users can begin learning through one of three options.

### Option 1 — Select a Career Role

Users directly select their desired career role.

Examples:

- Full Stack Developer.
- Frontend Developer.
- Backend Developer.
- AI Engineer.
- Data Scientist.
- Data Analyst.
- Cloud Engineer.
- DevOps Engineer.
- Software Test Engineer.
- Cybersecurity Engineer.

The AI analyzes the selected role, identifies required technologies, technical concepts, prerequisites and competency requirements.

The system conducts an initial assessment to determine which required skills the user already possesses.

Based on the assessment results, the AI generates a personalized role-based learning roadmap.

### Option 2 — Select a Technology Stack

Users directly select a specific technology or combination of technologies.

Examples:

- Python.
- React.
- Angular.
- Java.
- Spring Boot.
- FastAPI.
- MERN Stack.
- PostgreSQL.
- AWS.
- Docker.

The AI identifies the prerequisites, fundamental concepts, intermediate concepts and advanced topics required for the selected technology.

An initial assessment evaluates existing knowledge, after which the system generates a personalized technology-based roadmap.

### Option 3 — AI-Based Recommendations

If users are unsure what to learn, the AI analyzes their existing technical knowledge, interests, previous learning performance, career goals and available learning time.

The recommendation engine identifies suitable career roles and related technologies.

For example:

- React developers can explore Angular, Vue.js or Next.js.
- JavaScript developers can explore TypeScript or Node.js.
- Python developers can explore FastAPI, Django or AI development.
- Java developers can explore Spring Boot.
- AWS users can explore Azure or Google Cloud.

Recommendations must explain why a particular technology or role is suitable.

Users can accept or reject recommendations and select their preferred learning direction.

## 5. Skill Profiling and Initial Assessment

The Skill Profiling Agent understands the user's existing knowledge, self-reported skills, experience, learning history and previous platform assessment results.

These inputs are used to determine what should be assessed.

The Assessment Agent conducts our own personalized diagnostic assessment before generating the final learning roadmap.

The assessment includes:

- Conceptual questions.
- Technical MCQs.
- Coding problems.
- Debugging tasks.
- Scenario-based questions.
- Practical implementation tasks.

Question difficulty adapts according to the user's existing knowledge and responses.

The objective is to identify:

- Concepts the user already understands.
- Concepts the user partially understands.
- Concepts the user does not understand.
- Missing prerequisites.
- Technical strengths.
- Conceptual weaknesses.

The user's existing skill claims determine what needs to be evaluated, while our assessment determines what needs to be taught.

Do not assign final verified competency based solely on self-reported skills, certificates or previous experience.

## 6. Intelligent Skill Gap Analysis

The system compares the user's assessed knowledge with the competency requirements of the selected role or technology.

For example, a user selects Full Stack Developer and already understands HTML, CSS, JavaScript and React.

The AI identifies that the user needs additional knowledge in backend development, REST APIs, authentication, databases and deployment.

The personalized learning roadmap should focus on missing concepts rather than forcing the user to repeat already-mastered technologies.

Perform gap analysis at both levels:

- Technology-level skill gaps.
- Individual concept-level knowledge gaps.

## 7. Skill Relationship and Technology Recommendation

Maintain a skill knowledge graph connecting technologies, roles, concepts, prerequisites and transferable knowledge.

Examples:

- React → Angular, Vue.js, Next.js.
- JavaScript → TypeScript, Node.js.
- Java → Spring Boot.
- Python → FastAPI, Django.
- MySQL → PostgreSQL.
- AWS → Azure, Google Cloud.

Use these relationships to recommend related technologies that users may find easier to learn based on their existing knowledge.

Existing related knowledge should help personalize the roadmap, but it must not automatically be treated as verified competency in another technology.

## 8. Personalized Learning Roadmap

The Learning Path Agent generates an individualized learning roadmap using:

- Selected career role or technology.
- Initial assessment results.
- Existing technical knowledge.
- Identified conceptual weaknesses.
- Missing prerequisites.
- User learning goals.
- Available learning hours.
- Available bench days for associates.
- Relevant project requirements.
- Previous learning performance.

The roadmap contains:

- Learning phases.
- Daily or weekly milestones.
- Topics and subtopics.
- Learning objectives.
- Technical explanations.
- Learning resources.
- Practical exercises.
- Coding problems.
- Quizzes.
- Mini-projects.
- Independent assessments.
- Final technical viva.

The roadmap is dynamic and continuously changes according to user performance.

Users should not be required to repeat concepts they have already demonstrated sufficient competency in.

## 9. Interactive AI Learning Studio

This is the primary innovation of TalentPath.

Develop an integrated three-section learning workspace where all three sections communicate and share the same learning context.

### Section 1 — AI Tutor

The AI Tutor provides personalized technical teaching through interactive conversations.

Functionalities:

- Explain technical concepts from the basics.
- Provide simple examples.
- Clarify user doubts.
- Explain code.
- Identify conceptual misunderstandings.
- Provide progressive hints.
- Adapt explanations based on user understanding.
- Understand the current learning topic.
- Understand the current coding exercise.
- Understand the user's submitted code.
- Understand compilation errors, runtime errors and failed test cases.
- Remember relevant previous learning interactions.

The tutor should encourage independent thinking instead of immediately generating complete solutions.

### Section 2 — Learning and Practical Tasks

This section displays:

- Current learning topic.
- Technical explanations.
- Learning objectives.
- Notes and examples.
- Practical coding exercises.
- Technical quizzes.
- Mini-projects.
- Real-world implementation tasks.
- Problem statements.
- Expected output.
- Test cases.
- Learning progress.
- Difficulty level.

The AI dynamically generates practical exercises according to the user's current competency and identified weaknesses.

### Section 3 — Live Coding Environment

Integrate Monaco Editor to provide a professional coding workspace.

Functionalities:

- Write and edit code.
- Syntax highlighting.
- Execute code.
- View program output.
- View compilation and runtime errors.
- Run automated test cases.
- Compare expected and actual outputs.
- Submit solutions.
- Debug code.
- Preview supported web applications.

Execute user code through an isolated code execution environment rather than directly on the main backend server.

### Shared Context Between Three Sections

The AI Tutor, Learning and Practice section and Live Coding Editor must communicate with each other.

Example:

A user is learning Python dictionaries.

The user receives a practical problem and writes code in the integrated editor.

The code repeatedly fails because the user does not understand dictionary key-value relationships.

The AI Tutor receives the current learning concept, problem statement, submitted code, execution errors and previous learning interactions.

The AI identifies the conceptual weakness, explains dictionaries using a simpler example and generates a targeted practice problem.

The user attempts the new problem and the system reassesses understanding.

This creates a continuous intelligent learning feedback loop.

## 10. Concept-Level Weakness Detection

The platform continuously analyzes learning interactions, including:

- Repeated technical doubts.
- Incorrect quiz answers.
- Coding mistakes.
- Failed test cases.
- Compilation errors.
- Runtime errors.
- Repeated incorrect approaches.
- Time spent on exercises.
- Hint usage.
- Assessment performance.
- Learning delays.

The AI identifies specific concepts the user struggles with.

For example, a user learning Python may understand loops and conditions but struggle with dictionaries, recursion and object-oriented programming.

Instead of recommending the entire Python course again, the system generates targeted learning content and exercises only for the weak concepts.

The platform maintains an individual concept mastery profile that continuously updates based on learning performance.

Weakness estimates must be supported by observed learning evidence rather than arbitrary AI judgments.

## 11. Adaptive Teaching and Autonomous Re-planning

When a user struggles with a concept, the AI automatically:

1. Identifies the possible underlying conceptual weakness.
2. Changes the teaching methodology.
3. Provides simpler explanations.
4. Generates alternative examples.
5. Generates targeted practical exercises.
6. Reassesses conceptual understanding.
7. Updates the user's learning progress.
8. Modifies the learning roadmap when necessary.

If the user demonstrates sufficient understanding, the system proceeds to the next concept.

If the user continues struggling, the system repeats targeted learning using a different approach.

For college students requiring additional human support, the system can generate an escalation notification for their college mentor.

The roadmap should also be adjusted when the learner falls behind planned milestones or available learning time changes.

## 12. Independent Competency Assessment

The platform contains two separate learning environments.

### Learning Mode

- AI tutor enabled.
- Hints enabled.
- Technical explanations.
- Assisted debugging.
- Practical coding.
- Interactive learning.

### Assessment Mode

- Integrated AI tutor disabled.
- AI-generated code suggestions disabled.
- Hints disabled.
- Independent practical coding.
- Technical assessment questions.
- Automated test case evaluation.

After completing the learning roadmap, the user enters Assessment Mode and independently solves practical problems related to the learned technology.

Evaluate:

- Functional correctness.
- Technical implementation.
- Problem-solving approach.
- Edge-case handling.
- Code quality.
- Conceptual application.

Disabling the integrated AI tutor does not guarantee that external AI assistance is impossible. Therefore, additional competency verification is performed through a code-specific technical viva.

## 13. AI-Powered Code-Specific Voice Viva

After completing the independent coding assessment, the user attends an AI-powered technical voice viva.

The AI analyzes the user's actual submitted code and generates personalized questions based on:

- Functions.
- Classes.
- Algorithms.
- Data structures.
- Framework usage.
- Technical decisions.
- Implementation logic.
- Error handling.
- Possible alternative approaches.

Example:

A user submits a Python solution using a dictionary.

The AI examiner asks:

- Why did you use a dictionary in this solution?
- How does your solution work internally?
- What is the time complexity of your approach?
- What happens when the input contains duplicate values?
- Can you solve the same problem using another data structure?

The AI generates follow-up questions based on the user's previous answers.

The viva must support:

- Microphone input.
- Speech-to-text.
- AI-generated technical questions.
- Text-to-speech.
- Interactive voice conversation.
- Dynamic follow-up questions.
- Answer evaluation.
- Interview transcripts.
- Technical competency reports.
- Text-based alternatives.

Evaluate technical understanding and reasoning rather than accent, voice identity or speaking style.

The purpose of the viva is to provide additional evidence that users genuinely understand their submitted code.

## 14. Final Competency Verification

After the independent assessment and voice viva, the system evaluates the user's technical competency based on:

- Initial assessment performance.
- Conceptual understanding.
- Independent coding results.
- Automated test case results.
- Practical implementation.
- Technical viva performance.
- Learning progress.
- Concept-level mastery.

If the user demonstrates sufficient competency, update the user's verified skill profile and generate a competency report.

The verified skill profile contains:

- Technology name.
- Achieved competency level.
- Verified concepts.
- Practical assessment results.
- Technical viva results.
- Remaining weaknesses.
- Learning history.
- Last verified date.

If competency requirements are not satisfied, the AI identifies the remaining weaknesses, generates targeted retraining and conducts reassessment.

The entire learning process forms a continuous competency improvement loop.

## 15. Seven Autonomous AI Agents

Implement seven common AI agents that support all four user roles: Student, Mentor, Associate and Manager.

Do not create separate AI agents for each user role.

### Agent 1 — Skill Profiling Agent

Responsibilities:

- Understand existing technical knowledge.
- Analyze user profiles and learning history.
- Maintain skill profiles.
- Identify claimed and assessed competencies.
- Update skill profiles after assessments.
- Maintain verified competency history.

### Agent 2 — Role and Gap Analysis Agent

Responsibilities:

- Analyze selected career roles.
- Analyze selected technology stacks.
- Identify required technical competencies.
- Identify missing skills.
- Analyze technology relationships.
- Recommend suitable roles and technologies.
- Compare upcoming project requirements with associate competencies.

### Agent 3 — Learning Path Agent

Responsibilities:

- Generate personalized learning roadmaps.
- Organize learning prerequisites.
- Consider available learning time.
- Schedule learning milestones.
- Modify learning roadmaps based on performance.
- Generate targeted retraining plans.

### Agent 4 — Content Curation and Tutor Agent

Responsibilities:

- Provide personalized technical teaching.
- Explain technical concepts.
- Clarify user doubts.
- Curate relevant learning resources.
- Generate code examples.
- Generate practical exercises.
- Generate technical quizzes.
- Understand coding workspace context.
- Adapt teaching methods according to learner understanding.

### Agent 5 — Assessment Agent

Responsibilities:

- Conduct initial competency assessments.
- Generate personalized assessment questions.
- Evaluate coding submissions.
- Analyze automated test case results.
- Conduct independent practical assessments.
- Generate code-specific technical viva questions.
- Evaluate viva responses.
- Generate final competency verification reports.

### Agent 6 — Coach Agent

Responsibilities:

- Monitor learning progress.
- Identify conceptual weaknesses.
- Detect learning delays.
- Analyze repeated coding mistakes.
- Identify excessive dependence on hints.
- Initiate adaptive learning interventions.
- Communicate with the Tutor and Learning Path Agents.
- Request reassessments.
- Escalate student learning difficulties to college mentors when necessary.

### Agent 7 — Analytics Agent

Responsibilities:

- Track individual learning progress.
- Analyze competency improvement.
- Generate concept mastery reports.
- Analyze student performance.
- Generate college competency analytics.
- Compare authorized college-level competency.
- Analyze Virtusa associate skills.
- Identify workforce skill gaps.
- Support manager candidate comparisons.
- Generate technical competency reports.

All seven agents must communicate through the Agent-to-Agent (A2A) protocol, use shared learning context and respond to relevant system events.

Use Model Context Protocol (MCP) for controlled access to system tools and resources.

The agents must demonstrate autonomous behavior, including adaptive teaching, reassessment, learning roadmap modification and mentor escalation.

## 16. Role-Based Access Control

| Functionality | Student | Mentor | Associate | Manager |
|---|---|---|---|---|
| Select career role | Yes | Yes | Yes | Yes |
| Select technology stack | Yes | Yes | Yes | Yes |
| AI recommendations | Yes | Yes | Yes | Yes |
| Initial skill assessment | Yes | Yes | Yes | Yes |
| Personalized roadmap | Yes | Yes | Yes | Yes |
| AI tutor | Yes | Yes | Yes | Yes |
| Coding workspace | Yes | Yes | Yes | Yes |
| Weakness detection | Yes | Yes | Yes | Yes |
| Adaptive learning | Yes | Yes | Yes | Yes |
| Independent assessment | Yes | Yes | Yes | Yes |
| AI voice viva | Yes | Yes | Yes | Yes |
| Personal analytics | Yes | Yes | Yes | Yes |
| Monitor college students | No | Own college | No | Authorized colleges |
| College competency analytics | No | Own college | No | Authorized colleges |
| Compare college competency | No | No | No | Yes |
| Monitor Virtusa associates | No | No | No | Yes |
| Workforce competency analysis | No | No | No | Yes |
| Upcoming project requirements | No | No | No | Yes |
| Associate candidate comparison | No | No | No | Yes |
| Project talent selection | No | No | No | Yes |

## 17. Complete User Workflow

User Registration and Login

→ Role-Based Profile Creation

→ Select Career Role / Select Technology Stack / AI Recommendation

→ Skill Profiling

→ Initial Competency Assessment

→ Skill and Concept-Level Gap Analysis

→ Personalized Learning Roadmap

→ Interactive AI Learning Studio

→ AI Tutor + Learning and Practical Tasks + Live Coding Editor

→ Continuous Concept-Level Weakness Detection

→ Adaptive Teaching and Targeted Practice

→ Dynamic Roadmap Modification

→ Independent Coding Assessment

→ Code-Specific AI Voice Viva

→ Final Competency Evaluation

→ If competency is achieved: Update Verified Skill Profile

→ If competency is insufficient: Targeted Retraining and Reassessment

→ Role-Based Analytics and Reporting

## 18. Manager Project Selection Workflow

Manager Login

→ Create Upcoming Project Requirement

→ Specify Required Role and Technology Stack

→ Specify Required Competency

→ Analyze Available Virtusa Associates

→ Compare Verified Technical Competencies

→ Identify Suitable Candidates and Remaining Skill Gaps

→ Display Explainable Candidate Recommendations

→ Manager Reviews Candidate Profiles

→ Manager Selects Suitable Associates

Candidate recommendations must be based on actual assessed competencies, employee availability and relevant project requirements rather than arbitrary AI-generated scores.

## 19. Academic Ecosystem Workflow

Student completes personalized learning and competency verification.

Student competency and learning progress become available to the authorized college mentor.

The mentor monitors student performance and provides guidance whenever required.

Authorized Virtusa managers can analyze college-level competency and individual student performance according to granted permissions.

The academic ecosystem helps improve campus-to-corporate readiness.

## 20. Technology Stack

| Component | Technology |
|---|---|
| Frontend | React.js, TypeScript, Vite |
| UI Styling | Tailwind CSS, Shadcn UI |
| Backend | Python, FastAPI |
| API Validation | Pydantic |
| Database | PostgreSQL |
| ORM | SQLAlchemy |
| Database Migrations | Alembic |
| Vector Storage | pgvector |
| Caching | Redis |
| Authentication | JWT, Role-Based Access Control |
| AI Model | Gemini API |
| AI Agent Architecture | Python-based autonomous agents |
| Agent Communication | A2A Protocol |
| Agent Tool Integration | Model Context Protocol (MCP) |
| Event-Driven Communication | Redis Streams |
| AI Context Management | Retrieval-Augmented Generation (RAG) |
| Embeddings | BGE-M3 or compatible embedding model |
| Skill Knowledge Graph | NetworkX |
| Skill and Role Taxonomy | ESCO, O*NET |
| Learning Path Generation | LLM and prerequisite graph |
| Live Coding Editor | Monaco Editor |
| Code Execution | Judge0 / Isolated Docker Sandbox |
| Speech-to-Text | Whisper |
| Text-to-Speech | Browser Speech Synthesis / TTS API |
| Real-Time Communication | WebSockets |
| Learning Activity Tracking | xAPI |
| Learning Record Store | SQL LRS |
| Analytics and Visualization | Recharts |
| Containerization | Docker, Docker Compose |
| API Testing | Pytest |
| Frontend Testing | Playwright |
| Version Control | Git, GitHub |
| CI/CD | GitHub Actions |

## 21. Core Innovation

TalentPath combines four major capabilities:

**Intelligent Recommendation:** Understands users' interests, existing technical knowledge and career goals to recommend suitable roles and technologies.

**Intelligent Learning:** Provides a context-aware three-section workspace combining AI tutoring, personalized practical tasks and live coding.

**Intelligent Adaptation:** Continuously identifies conceptual weaknesses and changes teaching methodologies according to individual understanding.

**Intelligent Verification:** Uses independent coding assessments and code-specific AI voice viva to evaluate genuine technical understanding.

The same intelligent learning engine supports students, college mentors, Virtusa associates and managers.

College mentors receive institution-specific monitoring capabilities, while Virtusa managers receive academic analytics, workforce competency analysis and project talent selection functionalities.

## 22. Project Scope

Retain the original TalentPath learning methodology.

Do not implement Bayesian evidence fusion, Monte Carlo time-to-competency forecasting, CP-SAT workforce optimization or automated reskill-versus-hire decision engines.

Manager-based project talent selection should use verified competency profiles, transparent skill matching and human decision-making.

The main focus must remain personalized technical learning, conceptual weakness detection, adaptive teaching and genuine competency verification.

## 23. Final Project Vision

TalentPath is not simply a course recommendation platform, an AI chatbot or a traditional Learning Management System.

It is a unified Agentic AI learning ecosystem that understands what users already know, recommends what they should learn, teaches them through interactive practical learning, identifies where they struggle, adapts teaching accordingly and verifies whether they can independently demonstrate the acquired competency.

The platform connects academic skill development with enterprise workforce development through a common intelligent learning engine.

**One learning engine. Four user roles. Seven autonomous AI agents. Three learning entry options. One continuous competency verification system.**

The ultimate objective is to transform learning into measurable, practical and verified technical competency.
