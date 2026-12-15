"""Stage 2 performance check (Appendix 2 of the architecture document).

Runs inside the deployed API container against a throwaway SQLite database seeded with synthetic data, so the
live Supabase data is never touched, while code runs go to the real Judge0 and AI calls to the real model:

  docker compose exec -T -e TALENTPATH_DATABASE_URL=sqlite:////tmp/perf.db api python /app/perf_check.py

Prints one JSON object: environment, start/end time, duration and p50/p95/max per operation (milliseconds)."""
from __future__ import annotations

import json
import os
import platform
import statistics
import time
from datetime import date, datetime, timezone

from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.db.session import create_schema, make_engine
from app.main import create_app
from app.seed import DEMO_PASSWORD

assert settings.database_url.startswith("sqlite"), "run against a throwaway SQLite database only"


def stats(samples: list[float]) -> dict:
    s = sorted(samples)
    p95 = s[min(len(s) - 1, int(round(0.95 * (len(s) - 1))))]
    return {"n": len(s), "p50_ms": round(statistics.median(s), 1), "p95_ms": round(p95, 1), "max_ms": round(s[-1], 1)}


def timed(fn, n: int) -> dict:
    out = []
    for _ in range(n):
        t = time.perf_counter()
        fn()
        out.append((time.perf_counter() - t) * 1000)
    return stats(out)


def main() -> None:
    started = datetime.now(timezone.utc)
    engine = make_engine(settings.database_url)
    create_schema(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    app = create_app(factory, seed_demo=True)
    c = TestClient(app)

    def login(email):
        r = c.post("/api/auth/login", json={"email": email, "password": DEMO_PASSWORD})
        r.raise_for_status()
        return {"Authorization": f"Bearer {r.json()['token']}"}

    student = login("student@demo.talentpath.dev")
    manager = login("manager@demo.talentpath.dev")
    results: dict[str, dict] = {}

    # 1. Non-AI API requests (handled in the API process; network not included)
    results["non_ai_api_request"] = timed(lambda: c.get("/api/me", headers=student).raise_for_status(), 100) | {
        "what": "GET /api/me"}
    results["non_ai_api_request_catalog"] = timed(lambda: c.get("/api/catalog", headers=student).raise_for_status(), 100) | {
        "what": "GET /api/catalog"}

    # 2. Code execution with test cases on the real Judge0
    from app.core import catalog
    prob = next(p for p in catalog.problems() if p["pool"] == "practice" and p["language"] == "python")
    code = prob["starter"] + "\n"
    results["code_execution_with_tests"] = timed(
        lambda: c.post("/api/studio/run", json={"problem_id": prob["id"], "code": code}, headers=student).raise_for_status(),
        10) | {"what": f"POST /api/studio/run ({prob['id']}, {len(prob['tests'])} tests, Judge0)"}

    # 3. AI tutor reply (full reply, not streamed) through the configured model
    concept = prob["concepts"][0]
    results["ai_tutor_reply"] = timed(
        lambda: c.post("/api/studio/tutor", json={"concept_id": concept, "message": "Why do we use this? Give a short example."},
                       headers=student).raise_for_status(), 5) | {"what": f"POST /api/studio/tutor, model {getattr(app.state.runtime.llm, 'name', '?')} ({settings.groq_model})"}

    # 4. Roadmap generation after the diagnostic
    from app.core import roadmap
    from app.db.models import LearningGoal, User
    from sqlalchemy import select
    goal_id = c.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["python"]},
                     headers=student).json()["id"]
    with factory() as db:
        u = db.scalar(select(User).where(User.email == "student@demo.talentpath.dev"))
        g = db.get(LearningGoal, goal_id)
        def gen():
            roadmap.generate(db, u, g)
            db.commit()
        results["roadmap_generation"] = timed(gen, 10) | {"what": "roadmap.generate for a Python goal"}

    # 5. Viva answer marking by the model (speech-to-text runs in the browser)
    llm = app.state.runtime.llm
    if hasattr(llm, "viva_mark"):
        results["viva_answer_marking"] = timed(
            lambda: llm.viva_mark("What is the time complexity of your loop over the list?",
                                  [["linear", "o(n)"], ["each", "element", "once"]],
                                  "It is O(n) because the loop visits each element once."), 5) | {
            "what": "model marks one viva answer (server part of a viva turn)"}

    # 6. Manager candidate ranking with 1,000 associates
    from app.db.models import VerifiedSkill
    with factory() as db:
        pw = db.scalar(select(User.password_hash).limit(1))
        for i in range(1000):
            u = User(email=f"perf{i}@synthetic.example", name=f"Synthetic {i}", role="associate",
                     password_hash=pw, is_synthetic=True)
            db.add(u)
            db.flush()
            db.add(VerifiedSkill(user_id=u.id, technology_id="python", met=i % 3 != 0, level=1 + i % 3, score=0.7))
        db.commit()
    pid = c.post("/api/manager/projects", json={"name": "Perf project", "start_date": str(date.today()),
                                                "duration_weeks": 8, "location": "Chennai", "headcount": 3,
                                                "requirements": [{"technology_id": "python", "required_level": 2}]},
                 headers=manager).json()["id"]
    results["candidate_ranking_1000"] = timed(
        lambda: c.get(f"/api/manager/projects/{pid}/candidates", headers=manager).raise_for_status(), 5) | {
        "what": "GET /api/manager/projects/{id}/candidates over 1,000+ associates"}

    ended = datetime.now(timezone.utc)
    print(json.dumps({"environment": {"host": platform.node(), "python": platform.python_version(),
                                      "cpus": os.cpu_count(), "code_runner": settings.code_runner,
                                      "llm": getattr(llm, "name", type(llm).__name__), "database": "SQLite (throwaway, synthetic data)"},
                      "started_utc": started.isoformat(timespec="seconds"), "ended_utc": ended.isoformat(timespec="seconds"),
                      "duration_s": round((ended - started).total_seconds(), 1), "results": results}, indent=1))


if __name__ == "__main__":
    main()
