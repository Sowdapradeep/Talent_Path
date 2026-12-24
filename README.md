# TalentPath

Agentic AI learning and competency-verification platform, built for Virtusa — **Team Inspira, Virtusa Jatayu Season 6**
(PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, RAJA GANAPATHI M).

| | |
|---|---|
| Live app (invite-only pilot) | https://talentpath-rose.vercel.app |
| Source code | https://github.com/Sowdapradeep/Talent_Path |
| Architecture Document | [docs/architecture/ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md) (source of truth) · Word copy: `docs/architecture/TalentPath_Architecture_Document.docx` |
| Project brief | [docs/idea.md](docs/idea.md) |
| Doc ↔ code map | [docs/architecture/traceability.yaml](docs/architecture/traceability.yaml), checked by `scripts/check_sync.py` |
| Deployment | [docs/deploy.md](docs/deploy.md) |

## What it does

One learning engine for four roles (Student, Mentor, Associate, Manager) plus an administrator:

1. Pick a career role, a technology stack, or an AI recommendation.
2. Diagnostic assessment, then a technology- and concept-level gap analysis on a prerequisite skill graph (root gaps first).
3. A time-aware roadmap and a four-stage curriculum (Foundations → Intermediate → Advanced → Master class).
4. The Learning Studio: lessons, tasks and a live code editor (Monaco), with **E.D.I.T.H.**, the AI tutor, beside the editor.
5. Concept-level weakness detection and automatic re-teaching; topic checks and checkpoints with a mandatory coding question.
6. A proctored assessment (AI off) with three never-seen-before Exercism problems.
7. An AI voice viva on the learner's own code: 15 questions in 6 rounds, pass at 50% overall with every round at least 40%.
8. A verified skill profile that managers use to staff projects.

**Eight agents** cooperate over an event bus — no agent calls another directly. Each publishes an A2A Agent Card and uses
MCP-style tools:

| | Agent | | Agent |
|---|---|---|---|
| A1 | Skill Profiling | A5 | Assessment |
| A2 | Role & Gap Analysis | A6 | Coach |
| A3 | Learning Path | A7 | Analytics |
| A4 | Content Curation & Tutor (E.D.I.T.H.) | A8 | Curriculum |

## Technology

- **Website:** React 19, Vite, TypeScript, Tailwind CSS 4, Monaco Editor.
- **Server:** Python 3.12, FastAPI, Pydantic, SQLAlchemy + Alembic, NetworkX (skill graph), Judge0 (sandboxed code runs for
  Python, JavaScript and Java), Web Speech API (voice viva), REST + WebSocket.
- **AI:** Groq `openai/gpt-oss-120b` (main) → a second Groq key → Google Gemini (backup) → a built-in curated tutor if all fail.
- **Data and hosting:** PostgreSQL on Supabase; website on Vercel; API, agents and Judge0 on one AWS EC2 server (Docker,
  Caddy for HTTPS).

## Run it locally (no Docker needed)

Requirements: Python 3.12+, Node 22+.

```bash
# backend — SQLite, predictable stand-in AI, local code runner, in-process agents
cd backend
python -m venv .venv
.venv/Scripts/pip install -e ".[dev]"        # macOS/Linux: .venv/bin/pip
.venv/Scripts/python -m uvicorn app.main:create_app --factory --port 8000

# frontend (second terminal)
cd frontend
npm install
npm run dev                                   # http://localhost:5173
```

Demo accounts (password `talentpath123`, all records are **synthetic**):

| Role | Email |
|---|---|
| Student | `student@demo.talentpath.dev` |
| Mentor (college 1 only) | `mentor@demo.talentpath.dev` |
| Associate (20 bench days) | `associate@demo.talentpath.dev` |
| Manager (colleges 1–2, associates, projects) | `manager@demo.talentpath.dev` |

To use real AI instead of the stand-in, set `TALENTPATH_LLM=live` and `GROQ_API_KEY` (optionally `GROQ_API_KEY_2` and
`GEMINI_API_KEY` for the backups) before starting the backend. Keys go in environment variables only, never in Git.

## Tests

```bash
cd backend && .venv/Scripts/python -m pytest -q       # 438 tests: business rules, agents, API, access policy (real database)
cd frontend && npx playwright install chromium && npm run test:e2e   # 54 browser journeys, every role (ports 8001/5174)
cd frontend && npm run typecheck && npm run lint && npm test           # TypeScript, ESLint, 51 unit tests (Vitest)
python scripts/check_sync.py                            # architecture document ↔ code consistency
```

Also done: Chrome, Firefox and Safari engines plus Android (Pixel 7) and iPhone 13 screens; a load test with 200 users at
once on a test copy; and an OWASP ZAP scan of the student, mentor, manager and administrator areas with no confirmed issue.

Website code conventions and quality measurements: [frontend/FRONTEND_CODE_QUALITY_REPORT.md](frontend/FRONTEND_CODE_QUALITY_REPORT.md).

## Deployment

- **Website:** Vercel (`frontend/vercel.json` forwards `/api`, `/a2a`, `/mcp` and `/health` to the server).
- **Server:** one AWS EC2 t3.small (`deploy/aws/`). It updates itself: a timer installs each new `main` commit only after all
  six GitHub Actions checks pass — `frontend`, `docker-image`, `backend`, `backend-postgres`, `doc-sync` and `e2e`.
  The deployed commit is shown by `/health`.
- **Database:** PostgreSQL on Supabase.

Details, including the earlier Netlify/Render option and the full Docker Compose stack: [docs/deploy.md](docs/deploy.md).

## Code documentation

- Every backend module starts with a docstring saying what it does and, where it applies, which component (C01–C27) or agent (A1–A8) it implements.
- Every public function, method and class in `backend/app` has a docstring: business rules in `app/core`, the eight agents in `app/agents`, the AI chain in `app/ai`, the API routes in `app/api`, and the database tables in `app/db`.
- API route docstrings also appear in the interactive API docs at `/docs` when the backend runs in development.
- The architecture document (`docs/architecture/`) explains the design; `traceability.yaml` links each component to its code and tests.

## Keeping the document and the code in step

- Every component (C01–C27) and agent (A1–A8) in the document has an entry in `traceability.yaml` with its code and tests.
- `python scripts/check_sync.py --write` regenerates the status table in Section 6; CI fails if the doc and code drift.
- Diagrams: `python docs/architecture/diagrams/build_diagrams.py` (writes `.svg` + `.png`).
- Word export: `node docs/architecture/export/export_docx.mjs`; on Windows with Word,
  `powershell -File docs/architecture/export/finalize_with_word.ps1` fills in the table of contents and writes a PDF.
