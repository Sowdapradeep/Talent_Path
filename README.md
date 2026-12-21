# TalentPath

Agentic AI-powered smart learning and skill recommendation platform — **Team Inspira, Virtusa Jatayu Season 6**
(PRADEEP SA, CHIDAMBARAM N, SIRANJEEVI E, NIVETHIKA P, RAJA GANAPATHI M).

One learning engine for four roles (Student, Mentor, Associate, Manager): pick a career role, a technology stack or an AI
recommendation → diagnostic assessment → technology- and concept-level gap analysis → time-aware roadmap → three-pane
AI Learning Studio (Tutor · Tasks · Live coding) → concept-level weakness detection and adaptive teaching →
independent assessment (AI off) → code-specific voice viva → verified skill profile. Seven common agents cooperate over
an event bus, publish A2A Agent Cards and use MCP-style tools.

| | |
|---|---|
| Architecture Document | [docs/architecture/ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md) (source of truth) · Word export: `docs/architecture/TalentPath_Architecture_Document.docx` |
| Project brief | [docs/idea.md](docs/idea.md) |
| Doc ↔ code map | [docs/architecture/traceability.yaml](docs/architecture/traceability.yaml), checked by `scripts/check_sync.py` |

## Run it locally (no Docker needed)

Requirements: Python 3.12+, Node 22+.

```bash
# backend — SQLite, deterministic fake LLM, local code runner, in-process agents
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

Use real models instead of the fake LLM: set `TALENTPATH_LLM=live`, `XAI_API_KEY=...` (Grok, the main model) and `GEMINI_API_KEY=...` (Gemini, the backup) before starting the backend. If Grok fails, Gemini answers; if both fail, the tutor uses curated content.

## Tests

```bash
cd backend && .venv/Scripts/python -m pytest -q       # domain, agents, API, access policy (real SQLite DB)
cd frontend && npx playwright install chromium && npm run test:e2e   # 4 browser journeys, isolated ports 8001/5174
cd frontend && npm run typecheck && npm run lint && npm test           # TypeScript, ESLint (no errors allowed), unit tests (Vitest)
python scripts/check_sync.py                            # architecture document ↔ code consistency
```

Website code conventions (API response types in `frontend/src/types/`, React hook rules, formatting) and the latest quality measurements: [frontend/FRONTEND_CODE_QUALITY_REPORT.md](frontend/FRONTEND_CODE_QUALITY_REPORT.md).

## Hosted deployment (Netlify + Render + Supabase)

See [docs/deploy.md](docs/deploy.md): the frontend on Netlify (`netlify.toml`), the backend on Render (`render.yaml`), PostgreSQL on Supabase and Judge0 on a small VM.

## Production-like deployment (Docker Compose)

```bash
cp .env.example .env      # set every secret
docker compose up --build # http://localhost:8080
```

Services: web (Nginx), api, agents (Redis Streams worker), PostgreSQL + pgvector, Redis, Judge0 CE (sandboxed code
execution), Whisper (speech-to-text), SQL LRS (xAPI). The Compose stack has **not yet been run end to end**; Judge0 needs
a host where privileged containers work (cgroup v1 or a Judge0 build that supports cgroup v2).

## Keeping the document and the code in step

- Every component (C01–C26) and agent (A1–A7) in the document has an entry in `traceability.yaml` with its code and tests.
- `python scripts/check_sync.py --write` regenerates the status table in Section 6; CI fails if the doc and code drift.
- Diagrams: `python docs/architecture/diagrams/build_diagrams.py` (writes `.svg` + `.png`).
- Word export: `cd docs/architecture/export && npm install && npm run export`; on Windows with Word,
  `powershell -File docs/architecture/export/finalize_with_word.ps1` fills in the table of contents and writes a PDF.
