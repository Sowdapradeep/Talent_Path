"""Builds the architecture diagrams as .svg (template format) and .png (for the Word export).

Run:  python docs/architecture/diagrams/build_diagrams.py
Diagrams are code so they change in the same commit as the architecture they describe."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Ellipse, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle  # noqa: E402

OUT = Path(__file__).resolve().parent
INK = "#1f2937"
BLUE, BLUE_BG = "#2f4ac0", "#e8eeff"
TEAL, TEAL_BG = "#0f766e", "#e6f6f4"
AMBER, AMBER_BG = "#b45309", "#fff4e0"
VIOLET, VIOLET_BG = "#6d28d9", "#f1ebff"
GREY, GREY_BG = "#475569", "#f1f5f9"
RED, RED_BG = "#b91c1c", "#fdecec"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "svg.fonttype": "none"})


def canvas(w=16, h=10):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, w * 10)
    ax.set_ylim(0, h * 10)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, text, edge=BLUE, face=BLUE_BG, size=9, bold=False, rounded=True, dashed=False):
    style = "round,pad=0.02,rounding_size=1.5" if rounded else "square,pad=0"
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=style, linewidth=1.4, edgecolor=edge, facecolor=face,
                                linestyle="--" if dashed else "-"))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, color=INK,
            fontweight="bold" if bold else "normal", wrap=True)
    return (x, y, w, h)


def package(ax, x, y, w, h, title, body="", edge=BLUE, face=BLUE_BG):
    ax.add_patch(Rectangle((x, y + h), w * 0.32, 3, linewidth=1.3, edgecolor=edge, facecolor=face))
    ax.add_patch(Rectangle((x, y), w, h, linewidth=1.3, edgecolor=edge, facecolor=face))
    ax.text(x + 1.5, y + h - 2.5, title, ha="left", va="top", fontsize=10, fontweight="bold", color=INK)
    if body:
        ax.text(x + 1.5, y + h - 7, body, ha="left", va="top", fontsize=8.2, color=INK, linespacing=1.45)


def arrow(ax, p, q, text="", color=INK, dashed=False, rad=0.0, size=8, both=False, lw=1.3):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="<|-|>" if both else "-|>", mutation_scale=12, color=color,
                                 linewidth=lw, linestyle=(0, (4, 3)) if dashed else "-",
                                 connectionstyle=f"arc3,rad={rad}"))
    if text:
        mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        ax.text(mx, my + 1.2, text, ha="center", va="bottom", fontsize=size, color=color,
                bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))


def mid(b, side):
    x, y, w, h = b
    return {"t": (x + w / 2, y + h), "b": (x + w / 2, y), "l": (x, y + h / 2), "r": (x + w, y + h / 2)}[side]


def title(ax, text, sub=""):
    # The figure number and title are the caption below the image in the document (template style),
    # so only the explanatory note is drawn inside the image.
    if sub:
        ax.text(2, ax.get_ylim()[1] - 2, sub, fontsize=9.5, va="top", color=GREY)


def save(fig, name):
    fig.savefig(OUT / f"{name}.svg", bbox_inches="tight")
    fig.savefig(OUT / f"{name}.png", dpi=170, bbox_inches="tight")
    plt.close(fig)
    print("wrote", name)


# ---------------------------------------------------------------- 1 learning loop
def learning_loop():
    fig, ax = canvas(16, 9)
    title(ax, "Figure 1 — TalentPath learning and verification loop",
          "One engine for Student, Mentor, Associate and Manager. Arrows labelled with the agent that acts.")
    e = box(ax, 4, 62, 26, 12, "Learning entry\n① Career role  ② Technology\n③ AI recommendation", VIOLET, VIOLET_BG, bold=True)
    p = box(ax, 38, 64, 22, 9, "Skill profiling\nclaims → what to assess", BLUE, BLUE_BG)
    d = box(ax, 68, 64, 22, 9, "Diagnostic assessment\nanswers → what to teach", BLUE, BLUE_BG)
    g = box(ax, 98, 64, 22, 9, "Gap analysis\ntechnology + concept", BLUE, BLUE_BG)
    r = box(ax, 128, 64, 26, 9, "Personalised roadmap\nprerequisites + time budget", BLUE, BLUE_BG)
    s = box(ax, 118, 36, 36, 14, "Interactive AI Learning Studio\nAI Tutor · Learning & Tasks · Live Coding\n(shared context)", TEAL, TEAL_BG, bold=True)
    w = box(ax, 74, 38, 30, 10, "Concept-level weakness\ndetection (evidence)", AMBER, AMBER_BG)
    a = box(ax, 34, 38, 30, 10, "Adaptive teaching\nnew strategy + targeted exercise", AMBER, AMBER_BG)
    i = box(ax, 118, 10, 36, 10, "Independent assessment\n(Assessment Mode: AI off)", RED, RED_BG)
    v = box(ax, 74, 10, 30, 10, "Code-specific AI voice viva", RED, RED_BG)
    f = box(ax, 34, 10, 30, 10, "Final competency\nverification", RED, RED_BG, bold=True)
    ok = box(ax, 2, 22, 24, 9, "Verified skill profile\n→ analytics, talent selection", TEAL, TEAL_BG)
    rt = box(ax, 2, 4, 24, 9, "Targeted retraining\n→ back to roadmap (A3)", AMBER, AMBER_BG)
    arrow(ax, mid(e, "r"), mid(p, "l"), "A1")
    arrow(ax, mid(p, "r"), mid(d, "l"), "A5")
    arrow(ax, mid(d, "r"), mid(g, "l"), "A2")
    arrow(ax, mid(g, "r"), mid(r, "l"), "A3")
    arrow(ax, mid(r, "b"), (141, 50), "")
    arrow(ax, mid(s, "l"), mid(w, "r"), "events → A6")
    arrow(ax, mid(w, "l"), mid(a, "r"), "A6 → A4")
    arrow(ax, mid(a, "t"), (132, 64), "A3 inserts remediation step → reassess in Studio", AMBER, dashed=True, rad=-0.2)
    arrow(ax, mid(s, "b"), mid(i, "t"), "roadmap complete")
    arrow(ax, mid(i, "l"), mid(v, "r"), "A5")
    arrow(ax, mid(v, "l"), mid(f, "r"), "A5")
    arrow(ax, mid(f, "l"), mid(ok, "r"), "met · A1", TEAL)
    arrow(ax, mid(f, "l"), mid(rt, "r"), "not met · A3", AMBER)
    ax.text(2, 0, "Escalation: if a student still struggles after three strategies, A6 notifies their college mentor.",
            fontsize=8.5, color=GREY)
    save(fig, "learning_loop")


# ---------------------------------------------------------------- 2 logical layers
def logical_layers():
    fig, ax = canvas(16, 12)
    title(ax, "Figure 2 — Package and layering diagram (logical view)",
          "Dependencies point downward only. Agents reach the domain through MCP tools.")
    package(ax, 30, 90, 100, 10, "<<layer>> User Interface",
            "C01 React SPA · role dashboards · three entry options · Learning Studio (Tutor | Tasks | Monaco) · Assessment Mode · voice viva",
            VIOLET, VIOLET_BG)
    package(ax, 30, 70, 100, 12, "<<layer>> Application / API",
            "C02 REST API (FastAPI + Pydantic)     C03 Authentication (JWT) & RBAC with college scope\n"
            "C24 WebSocket notifications            Assessment Mode lock enforced on the server", BLUE, BLUE_BG)
    package(ax, 2, 40, 58, 22, "<<layer>> Agents",
            "C21 Eight agents (shared by all roles)\n A1 Skill Profiling    A2 Role & Gap Analysis\n A3 Learning Path     A4 Content Curation & Tutor (E.D.I.T.H.)\n"
            " A5 Assessment        A6 Coach\n A7 Analytics           A8 Curriculum\nC18 Event bus (Redis Streams / in-memory)\nC19 A2A (Agent Cards, JSON-RPC)   C20 MCP tools",
            AMBER, AMBER_BG)
    package(ax, 66, 40, 92, 22, "<<layer>> Domain (core business rules)",
            "C04 Catalog & knowledge graph     C05 Recommendation       C06 Skill profile & mastery\n"
            "C07 Assessment engine               C08 Gap analysis            C09 Roadmap scheduler\n"
            "C10 Studio context                   C12 Weakness detection   C13 Viva engine\n"
            "C14 Verification                       C15 Talent selection       C16 Analytics\n"
            "C23 Activity log (xAPI)               C25 Content retrieval (RAG)   policy.py (thresholds)",
            TEAL, TEAL_BG)
    package(ax, 2, 12, 70, 16, "<<layer>> Integration adapters",
            "C11 Code runner → Judge0 sandbox (local runner in dev)\nC17 LLM provider → Grok (main), Gemini (backup); fake in dev\nC26 Speech → Whisper STT, browser TTS",
            GREY, GREY_BG)
    package(ax, 80, 12, 78, 16, "<<layer>> Data",
            "C22 Persistence: SQLAlchemy + Alembic\nPostgreSQL + pgvector (SQLite in dev)\nRedis (cache + streams) · SQL LRS (xAPI)",
            GREY, GREY_BG)
    for p, q in [((80, 90), (80, 85)), ((60, 70), (35, 65)), ((100, 70), (112, 65)), ((60, 51), (66, 51)),
                 ((30, 40), (30, 31)), ((112, 40), (112, 31)), ((90, 40), (55, 31))]:
        arrow(ax, p, q, dashed=True, color=GREY)
    save(fig, "logical_layers")


# ---------------------------------------------------------------- 3 use cases
def actor(ax, x, y, label):
    ax.add_patch(Ellipse((x, y + 9), 3.2, 3.2, fill=False, lw=1.3, color=INK))
    ax.plot([x, x], [y + 7.4, y + 2.5], color=INK, lw=1.3)
    ax.plot([x - 3, x + 3], [y + 6, y + 6], color=INK, lw=1.3)
    ax.plot([x, x - 2.5], [y + 2.5, y - 1.5], color=INK, lw=1.3)
    ax.plot([x, x + 2.5], [y + 2.5, y - 1.5], color=INK, lw=1.3)
    ax.text(x, y - 4, label, ha="center", fontsize=9, fontweight="bold")


def usecase(ax, x, y, text, edge=BLUE, face=BLUE_BG):
    ax.add_patch(Ellipse((x, y), 34, 8, lw=1.3, edgecolor=edge, facecolor=face))
    ax.text(x, y, text, ha="center", va="center", fontsize=8.3)
    return (x, y)


def use_cases():
    fig, ax = canvas(16, 11)
    title(ax, "Figure 3 — Use case diagram",
          "Learners in every role share the learning use cases (arrows: generalisation; mentors and managers learn too). "
          "Administrators manage access and the help desk.")
    ax.add_patch(Rectangle((34, 1), 92, 94, fill=False, lw=1.4, color=GREY))
    ax.text(36, 93, "TalentPath (Virtusa)", fontsize=10, fontweight="bold", va="top")
    learn = [usecase(ax, 62, y, t) for y, t in [
        (84, "UC1 Start via role / technology / AI rec."), (75, "UC2 Take diagnostic assessment"),
        (66, "UC3 Follow personalised roadmap"), (57, "UC4 Learn in AI Learning Studio"),
        (48, "UC5 Receive adaptive intervention"), (39, "UC6 Independent assessment + voice viva"),
        (30, "UC7 Verified profile & personal analytics"), (21, "UC12 Raise a query; read replies")]]
    esc = usecase(ax, 102, 87, "Coach Agent escalates\n(system-initiated)", GREY, GREY_BG)
    m = usecase(ax, 102, 75, "UC8 Monitor own college;\nreceive escalations", AMBER, AMBER_BG)
    c = usecase(ax, 102, 62, "UC9 Analyse & compare\nauthorized colleges", TEAL, TEAL_BG)
    a = usecase(ax, 102, 50, "UC10 Analyse associate\ncompetencies", TEAL, TEAL_BG)
    p = usecase(ax, 102, 38, "UC11 Create project &\nselect talent", TEAL, TEAL_BG)
    inv = usecase(ax, 102, 22, "UC13 Invite people, add colleges,\nmanage access", VIOLET, VIOLET_BG)
    qd = usecase(ax, 102, 8, "UC14 Answer & resolve\nqueries", VIOLET, VIOLET_BG)
    actor(ax, 16, 56, "Learner\n(any role)")
    for (x, y) in learn:
        ax.plot([20, x - 17], [62, y], color=GREY, lw=0.9)
    actor(ax, 6, 24, "Student")
    actor(ax, 20, 24, "Associate")
    for x in (6, 20):
        arrow(ax, (x, 31), (16, 50), color=INK)
    actor(ax, 144, 70, "Mentor")
    actor(ax, 144, 42, "Manager")
    actor(ax, 144, 10, "Administrator")
    ax.plot([140, 119], [76, 75], color=GREY, lw=0.9)
    ax.plot([140, 119], [74, 23], color=GREY, lw=0.9)   # mentors invite their students
    ax.plot([140, 119], [46, 21], color=GREY, lw=0.9)   # managers invite mentors
    for (x, y) in (c, a, p):
        ax.plot([140, x + 17], [48, y], color=GREY, lw=0.9)
    for (x, y) in (inv, qd):
        ax.plot([140, x + 17], [16, y], color=GREY, lw=0.9)
    arrow(ax, (102, 83), (102, 79.2), "«extend»", AMBER, dashed=True, size=7.5)
    save(fig, "use_cases")


# ---------------------------------------------------------------- 4 implementation
def implementation():
    fig, ax = canvas(16, 8.5)
    title(ax, "Figure 4 — Implementation view (repository structure)")
    root = box(ax, 68, 68, 24, 7, "talentpath/", GREY, GREY_BG, bold=True, rounded=False)
    cols = [
        (2, "backend/app/core", "domain modules\nC04–C16, C23,\nC25\npolicy.py", TEAL, TEAL_BG),
        (24.5, "backend/app/agents", "bus · a2a\nmcp_tools · tools\nruntime\n7 agent modules", AMBER, AMBER_BG),
        (47, "backend/app/ai", "llm (Grok →\nGemini · fake)\nteaching\nspeech", GREY, GREY_BG),
        (69.5, "backend/app/api", "routes\nsecurity · deps\nws (WebSocket)", BLUE, BLUE_BG),
        (92, "backend/app/db\n+ backend/alembic", "models\nsession\nmigrations\nseed.py", GREY, GREY_BG),
        (114.5, "frontend/src", "pages\nfeatures/studio\nfeatures/viva\ncomponents/ui", VIOLET, VIOLET_BG),
        (137, "docs/ + scripts/", "ARCHITECTURE.md\ndiagrams/\ntraceability.yaml\ncheck_sync.py", RED, RED_BG),
    ]
    ax.plot([12, 147], [58, 58], color=INK, lw=1.2)
    ax.plot([80, 80], [68, 58], color=INK, lw=1.2)
    for x, name, body, e, f in cols:
        ax.plot([x + 10, x + 10], [58, 53], color=INK, lw=1.2)
        label = {"backend/app/db\n+ backend/alembic": "db + alembic", "docs/ + scripts/": "docs"}.get(name, name.split("/")[-1])
        package(ax, x, 26, 20, 24, label, body, e, f)
        ax.text(x + 10, 23, name, ha="center", va="top", fontsize=7.2, color=GREY)
    box(ax, 2, 6, 64, 9, "backend/tests — Pytest: domain vs real database, agent chains, API, access policy", TEAL, "white", size=8.5)
    box(ax, 70, 6, 40, 9, "frontend/e2e — Playwright journeys", VIOLET, "white", size=8.5)
    box(ax, 114, 6, 42, 9, ".github/workflows/ci.yml — tests + doc sync", RED, "white", size=8.5)
    save(fig, "implementation")


# ---------------------------------------------------------------- sequence helper
def sequence(name, heading, sub, lanes, messages, height=11):
    fig, ax = canvas(16, height)
    title(ax, heading, sub)
    top = height * 10 - 14
    xs = {}
    span = 156 / len(lanes)
    for i, (key, label, e, f) in enumerate(lanes):
        x = 4 + span * i + span / 2
        xs[key] = x
        box(ax, x - span / 2 + 1.5, top - 7, span - 3, 7, label, e, f, size=8.2, bold=True)
        ax.plot([x, x], [top - 7, 3], color=GREY, lw=0.9, linestyle=(0, (3, 3)))
    y = top - 12
    for m in messages:
        src, dst, text = m[0], m[1], m[2]
        style = m[3] if len(m) > 3 else {}
        if src == dst:
            ax.add_patch(FancyArrowPatch((xs[src], y), (xs[src], y - 3.5), connectionstyle="arc3,rad=-1.6",
                                         arrowstyle="-|>", mutation_scale=10, color=style.get("color", INK)))
            ax.text(xs[src] + 3, y - 1.5, text, fontsize=7.8, va="center", color=style.get("color", INK))
        else:
            arrow(ax, (xs[src], y), (xs[dst], y), text, color=style.get("color", INK), dashed=style.get("dashed", False),
                  size=7.8)
        y -= style.get("gap", 6.2)
    save(fig, name)


def agent_flow():
    sequence(
        "agent_flow", "Figure 5 — Agent event flow: adaptive intervention (UC5)",
        "Events go over the bus (Redis Streams in production); agents use only granted MCP tools.",
        [("L", "Learner\n(Studio)", VIOLET, VIOLET_BG), ("API", "API +\ncode runner", BLUE, BLUE_BG),
         ("BUS", "Event bus\n(A2A events)", GREY, GREY_BG), ("A6", "A6 Coach", AMBER, AMBER_BG),
         ("A4", "A4 Tutor", TEAL, TEAL_BG), ("A3", "A3 Learning\nPath", TEAL, TEAL_BG),
         ("M", "College\nmentor", RED, RED_BG)],
        [("L", "API", "Run code (Learning Mode)"),
         ("API", "API", "run tests · store xAPI evidence · update mastery"),
         ("API", "BUS", "code.executed  (after commit)"),
         ("BUS", "A6", "code.executed"),
         ("A6", "A6", "detect_weakness: 3 failed runs, KeyError"),
         ("A6", "A6", "choose_strategy → simpler_explanation"),
         ("A6", "BUS", "weakness.detected + intervention.requested", {"color": AMBER}),
         ("BUS", "A4", "intervention.requested"),
         ("A4", "A4", "create_intervention: analogy + targeted exercise"),
         ("BUS", "A3", "weakness.detected"),
         ("A3", "A3", "insert_roadmap_step (remediation) · reschedule"),
         ("A4", "L", "exercise.generated → WebSocket notification", {"dashed": True, "color": TEAL}),
         ("L", "API", "Solve targeted exercise → pass → intervention resolved (reassessment)"),
         ("A6", "M", "after 3 strategies: mentor.escalated (students only)", {"color": RED, "dashed": True}),
         ], height=11)


def viva_sequence():
    sequence(
        "viva_sequence", "Figure 6 — Independent assessment, code-specific viva and verification (UC6)",
        "Judged on technical reasoning only — not accent, voice or style. A text alternative is always available.",
        [("L", "Learner", VIOLET, VIOLET_BG), ("BR", "Browser\nTTS / mic", VIOLET, VIOLET_BG),
         ("API", "API", BLUE, BLUE_BG), ("J", "Judge0\nsandbox", GREY, GREY_BG),
         ("A5", "A5 Assessment\n+ viva engine", RED, RED_BG), ("W", "Whisper\nSTT", GREY, GREY_BG),
         ("A1", "A1 Profiling /\nA3 Path", TEAL, TEAL_BG)],
        [("L", "API", "Start assessment (tutor & hints locked: HTTP 403)"),
         ("L", "API", "Submit solution"),
         ("API", "J", "run visible + hidden tests"),
         ("J", "API", "results (hidden I/O never returned)", {"dashed": True}),
         ("L", "API", "Finish → assessment.finished"),
         ("API", "A5", "assessment.finished"),
         ("A5", "A5", "parse own code (AST): dict, recursion, loops… → plan questions"),
         ("A5", "BR", "question (spoken by TTS)", {"dashed": True}),
         ("L", "BR", "answers aloud / types"),
         ("BR", "W", "audio (or browser STT)"),
         ("W", "API", "transcript — learner can edit before sending", {"dashed": True}),
         ("API", "A5", "evaluate vs rubric → probe or deeper follow-up"),
         ("A5", "A5", "viva.completed → verify: weights + gates"),
         ("A5", "A1", "competency.verified → verified profile  |  not_met → retraining", {"color": TEAL}),
         ], height=11)


# ---------------------------------------------------------------- 7 deployment
def node(ax, x, y, w, h, label, body="", edge=BLUE, face=BLUE_BG):
    d = 2.5
    ax.add_patch(Polygon([(x, y + h), (x + d, y + h + d), (x + w + d, y + h + d), (x + w, y + h)], closed=True,
                         edgecolor=edge, facecolor=face, lw=1.2))
    ax.add_patch(Polygon([(x + w, y), (x + w + d, y + d), (x + w + d, y + h + d), (x + w, y + h)], closed=True,
                         edgecolor=edge, facecolor=edge, alpha=0.35, lw=1.2))
    ax.add_patch(Rectangle((x, y), w, h, edgecolor=edge, facecolor=face, lw=1.2))
    ax.text(x + w / 2, y + h - 2.2, label, ha="center", va="top", fontsize=9, fontweight="bold")
    if body:
        ax.text(x + w / 2, y + h / 2 - 2, body, ha="center", va="center", fontsize=7.8, color=INK)
    return (x, y, w, h)


def deployment():
    fig, ax = canvas(16, 11)
    title(ax, "Figure 7 — Deployment view (Docker Compose)",
          "Development: one Uvicorn process with in-process agents, SQLite, fake LLM and local runner.")
    ax.add_patch(Rectangle((30, 2), 128, 78, fill=False, lw=1.2, linestyle="--", color=GREY))
    ax.text(32, 78.5, "Docker host / VM (docker-compose.yml)", fontsize=9, va="top", color=GREY)
    gm = node(ax, 70, 86, 24, 10, "Grok API (main)", "Gemini API backup · HTTPS", TEAL, TEAL_BG)
    br = node(ax, 2, 56, 22, 16, "Browser", "React SPA · Monaco\nspeech synthesis\nmicrophone", VIOLET, VIOLET_BG)
    web = node(ax, 36, 56, 22, 16, "web", "Nginx · static build\n/api /ws proxy", BLUE, BLUE_BG)
    api = node(ax, 70, 56, 24, 16, "api (×2)", "FastAPI · Uvicorn\nJWT · RBAC", BLUE, BLUE_BG)
    pg = node(ax, 108, 56, 24, 16, "postgres", "PostgreSQL 16\n+ pgvector", GREY, GREY_BG)
    j0 = node(ax, 32, 30, 20, 16, "judge0", "server + workers\nno network\nfor user code", RED, RED_BG)
    rd = node(ax, 70, 30, 24, 16, "redis", "cache · streams\ndead-letter", GREY, GREY_BG)
    ag = node(ax, 108, 30, 24, 16, "agents", "7 agent workers\n(LLM calls via the\nsame provider)", AMBER, AMBER_BG)
    wh = node(ax, 40, 5, 22, 15, "whisper", "speech-to-text", GREY, GREY_BG)
    lrs = node(ax, 108, 5, 24, 15, "lrs", "SQL LRS (xAPI)", GREY, GREY_BG)
    emb = node(ax, 70, 5, 26, 15, "embeddings", "BGE-M3 (TEI)\nRAG for api + agents", GREY, GREY_BG)
    arrow(ax, mid(br, "r"), mid(web, "l"), "HTTPS / WSS", both=True)
    arrow(ax, mid(web, "r"), mid(api, "l"), "HTTP", both=True)
    arrow(ax, mid(api, "r"), mid(pg, "l"), "SQL")
    arrow(ax, mid(api, "t"), mid(gm, "b"), "LLM")
    arrow(ax, mid(api, "b"), mid(rd, "t"), "XADD events")
    arrow(ax, mid(rd, "r"), mid(ag, "l"), "XREADGROUP")
    arrow(ax, mid(ag, "t"), mid(pg, "b"), "SQL (MCP tools)")
    arrow(ax, (72, 56), (46, 46), "submissions", size=7.5)
    arrow(ax, (75, 56), (53, 20), "audio", size=7.5)
    arrow(ax, mid(ag, "b"), mid(lrs, "t"), "xAPI statements")
    arrow(ax, (112, 30), (92, 20), "embed", size=7.5)
    save(fig, "deployment")


def deployment_poc():
    fig, ax = canvas(16, 9)
    title(ax, "", "Stage 2 POC (live): Vercel + one AWS EC2 t3.small (eu-west-1) + Supabase PostgreSQL. One API instance runs the 7 agents in process.")
    br = node(ax, 2, 50, 20, 16, "Browser", "React SPA · Monaco\nspeech synthesis\nspeech recognition", VIOLET, VIOLET_BG)
    vc = node(ax, 32, 62, 26, 15, "Vercel", "static Vite build\nforwards /api /a2a\n/mcp /health", BLUE, BLUE_BG)
    ax.add_patch(Rectangle((66, 6), 70, 66, fill=False, lw=1.2, linestyle="--", color=GREY))
    ax.text(68, 70.5, "AWS EC2 t3.small · Docker Compose (deploy/aws)", fontsize=9, va="top", color=GREY)
    cd = node(ax, 70, 46, 18, 15, "caddy", "HTTPS (Let's\nEncrypt) · sslip.io", BLUE, BLUE_BG)
    api = node(ax, 96, 46, 34, 15, "api (1 instance)", "FastAPI · JWT · RBAC\n7 agents · in-memory bus", BLUE, BLUE_BG)
    j0 = node(ax, 96, 12, 34, 20, "judge0 (1 worker)", "server + worker · token\nno network for user code\n+ its own postgres, redis", RED, RED_BG)
    sb = node(ax, 140, 46, 18, 15, "Supabase", "PostgreSQL\n(session pooler)", GREY, GREY_BG)
    gq = node(ax, 140, 70, 18, 12, "Groq API", "LLM (optional)", TEAL, TEAL_BG)
    arrow(ax, mid(br, "r"), mid(vc, "l"), "HTTPS")
    arrow(ax, mid(vc, "b"), mid(cd, "t"), "HTTPS /api", size=7.5)
    arrow(ax, (22, 54), (70, 50), "WSS /ws (direct)", size=7.5)
    arrow(ax, mid(cd, "r"), mid(api, "l"), "HTTP")
    arrow(ax, mid(api, "b"), mid(j0, "t"), "submissions")
    arrow(ax, mid(api, "r"), mid(sb, "l"), "SQL · TLS")
    arrow(ax, (126, 61), mid(gq, "l"), "HTTPS", size=7.5)
    save(fig, "deployment_poc")


if __name__ == "__main__":
    learning_loop()
    logical_layers()
    use_cases()
    implementation()
    agent_flow()
    viva_sequence()
    deployment()
    deployment_poc()
