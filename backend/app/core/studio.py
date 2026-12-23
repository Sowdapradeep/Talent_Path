"""C10 Interactive AI Learning Studio: one shared context for the three sections
(AI Tutor, Learning & Practical Tasks, Live Coding Editor). Every interaction is
logged as evidence so the Coach Agent can detect weaknesses."""
from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import reply_format, teaching
from app.ai.llm import LLMProvider
from app.core import access, assessment, catalog, mastery, profiling, rag, section_pack, xapi
from app.core import knowledge_graph as kg
from app.core import roadmap as roadmaps
from app.core.code_runner import CodeRunner, classify_error, run_tests
from app.core.errors import Forbidden, Invalid, NotFound
from app.db.models import (AssessmentSession, CareerRole, Concept, ConceptMastery, Evidence, Intervention, LearningGoal, Roadmap,
                           Submission, Technology, TutorMessage, User)


def practice_problems(concept_id: str) -> list[dict]:
    """Return the practice problems for a concept, without their hidden tests."""
    return [catalog.public_problem(p) for p in catalog.problems()
            if p["pool"] == "practice" and concept_id in p["concepts"]]


_TITLES = {"prof", "dr", "mr", "mrs", "ms", "miss", "sir"}


def first_name(user: User) -> str:
    """How the tutor greets someone: the first word of their name, skipping a title ("Ravi (synthetic associate)" ->
    "Ravi", "Prof. Kumar" -> "Kumar")."""
    words = (user.name or "").split("(")[0].split()
    while len(words) > 1 and words[0].rstrip(".").lower() in _TITLES:
        words = words[1:]
    return words[0] if words else "there"


def _sentences(text: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"(?<=\.)\s+", text or "") if p.strip()]
    return [p if p.endswith((".", "?", "!")) else p + "." for p in parts]


def _norm(sentence: str) -> str:
    """A sentence reduced to its words, so the same point written with other punctuation or case still matches."""
    return " ".join(re.findall(r"[a-z0-9]+", sentence.lower()))


def _try_line(code: str | None) -> str | None:
    for line in (code or "").splitlines():
        t = line.strip().lstrip("#/ ").strip()
        if t.lower().startswith("try:"):
            return t[4:].strip()
    return None


def lesson(db: Session, user: User, concept: Concept, language: str | None, problem_id: str | None = None) -> dict:
    """The Learn tab: theory first, then exactly what to do in the editor."""
    authored = catalog.questions_for(concept.id)
    curated = catalog.lesson_content(concept.id)
    example =teaching.EXAMPLES.get(concept.id) or catalog.starter(concept.id)
    # key points: what the concept questions teach, minus anything the theory already says (so the two never
    # repeat each other); watch out: what the debugging questions teach
    lesson_parts = [(curated or {}).get("intro") or ""] + [sec.get("body") or "" for sec in (curated or {}).get("sections", [])]
    theory_text = " ".join([concept.notes or "", *lesson_parts])
    said = {_norm(x) for x in _sentences(theory_text)}
    key_points: list[str] = []
    watch_out: list[str] = []
    for q in authored:
        target = watch_out if q["type"] in ("debugging", "scenario") else key_points
        for s in _sentences(q.get("explanation", "")):
            if _norm(s) not in said and s not in key_points and s not in watch_out:
                target.append(s)

    practice = practice_problems(concept.id)
    solved = {s.problem_id for s in db.scalars(select(Submission).where(
        Submission.user_id == user.id, Submission.mode == "learning", Submission.total > 0,
        Submission.passed == Submission.total))}
    chosen = (next((p for p in practice if p["id"] == problem_id), None)
              or next((p for p in practice if p["id"] not in solved), None)
              or (practice[0] if practice else None))
    if chosen:
        task = {"kind": "exercise", "problem_id": chosen["id"], "title": chosen["title"], "statement": chosen["statement"],
                "solved": chosen["id"] in solved,
                "steps": ["Open the exercise: it loads into the editor with starter code.",
                          "Read the example input and the expected output.",
                          f"Write the code using {concept.name.lower()}, then press Submit to run the tests.",
                          "Fix what fails until every test passes. Ask the tutor if you are stuck; it gives hints, not the answer."]}
    elif language:
        idea = _try_line(catalog.starter(concept.id)) or _try_line(example)
        task = {"kind": "scratch", "title": f"Try {concept.name.lower()} in the editor",
                "statement": idea or f"Change the example so it does something new with {concept.name.lower()}, "
                                     f"and predict the output before you run it.",
                "steps": ["The editor already has a runnable example. Press Run code and read the output.",
                          "Change one thing as the task says, predict the new output, then Run again.",
                          "Take the quick check when you can explain why the output changed."]}
    elif curated and curated.get("try"):
        t = curated["try"]
        lang = curated.get("language", "code")
        task = {"kind": "write", "title": t["title"], "statement": t["statement"], "expected": t["expected"],
                "language": lang,
                "steps": ["Work through the sections above in order; type each example yourself rather than copying it.",
                          f"Write this program in a {lang.title()} setup on your machine (for Java: install a JDK 17+, "
                          f"save it as Main.java and run `java Main.java`).",
                          "Compare your output with the expected output below, line by line.",
                          "Stuck? Ask the tutor: it explains and hints, but you write the code. Then take the quick check."]}
    else:
        task = {"kind": "quiz", "title": "Check your understanding",
                "statement": f"{concept.name} is practised with its own tools, not in the browser. Read the theory, "
                             f"then answer the quick check and ask the tutor about anything unclear.",
                "steps": ["Read the theory and the key points.", "Answer the quick check.",
                          "Ask the tutor for a real-world example."]}
    objective = (f"Learn {concept.name} and apply the idea in working code." if language
                 else f"Understand {concept.name}: what it is, why it is used and how the parts fit together.")
    return {"objective": objective, "why": catalog.why(concept.id),
            "theory": concept.notes, "analogy": teaching.ANALOGIES.get(concept.id),
            "key_points": key_points[:6],
            # theory-only topics (no editor, e.g. AWS): no code example, only the theory
            "example": {"code": example, "language": language} if example and language else None,
            "trace": teaching.TRACES.get(concept.id) if language else None, "watch_out": watch_out[:3], "task": task,
            "intro": curated["intro"] if curated else None, "sections": curated["sections"] if curated else [],
            "code_language": (curated or {}).get("language") or language}


def lesson_steps(lesson: dict) -> list[dict]:
    """The tutor teaches a topic in short steps, one message each: the idea first, then each lesson step (or one small
    example), the common mistakes, and last the task. Never everything in one long message."""
    steps: list[dict] = [{"kind": "idea"}]
    sections = lesson.get("sections") or []
    for s in sections:
        steps.append({"kind": "section", "heading": s.get("heading", ""), "body": s.get("body", ""),
                      "code": s.get("code"), "output": s.get("output")})
    example = (lesson.get("example") or {}).get("code")
    if not sections and example:
        steps.append({"kind": "example", "code": example, "language": (lesson.get("example") or {}).get("language")})
    if lesson.get("watch_out"):
        steps.append({"kind": "watch_out", "points": lesson["watch_out"]})
    steps.append({"kind": "task", "task": lesson.get("task") or {}})
    return steps


def _steps_shown(db: Session, user_id: int, concept_id: str, total: int) -> int:
    """How many lesson steps the tutor has given. A lesson opened before steps existed came in one message: done."""
    metas = [m.meta or {} for m in db.scalars(select(TutorMessage).where(
        TutorMessage.user_id == user_id, TutorMessage.concept_id == concept_id, TutorMessage.author == "tutor"))]
    if any(m.get("kind") == "lesson_intro" for m in metas):
        return total
    return sum(1 for m in metas if m.get("kind") == "lesson_step")


def _give_step(db: Session, user: User, concept_id: str, llm: LLMProvider, ctx: dict, number: int) -> dict:
    steps = lesson_steps(ctx["lesson"])
    text = llm.lesson_step(ctx, steps[number - 1], number, len(steps))
    db.add(TutorMessage(user_id=user.id, concept_id=concept_id, author="tutor", content=text,
                        meta={"kind": "lesson_step", "step": number, "of": len(steps),
                              "provider": getattr(llm, "name", "unknown")}))
    db.flush()
    return {"step": number, "of": len(steps), "done": number >= len(steps)}


def start_lesson(db: Session, user: User, concept_id: str, llm: LLMProvider) -> dict:
    """The tutor opens a topic the learner has not discussed yet with its first short step: greeting by name, why the
    topic matters and the core idea. The learner asks for each next step (next_lesson_step)."""
    access.require_learning_mode(db, user)
    catalog.get_concept(db, concept_id)
    if db.scalar(select(TutorMessage.id).where(TutorMessage.user_id == user.id, TutorMessage.concept_id == concept_id)):
        return {"started": False}
    _give_step(db, user, concept_id, llm, build_context(db, user, concept_id), 1)
    return {"started": True}


def next_lesson_step(db: Session, user: User, concept_id: str, llm: LLMProvider) -> dict:
    """The next short step of the lesson, or {"done": True} once the task has been given."""
    access.require_learning_mode(db, user)
    ctx = build_context(db, user, concept_id)
    total = len(lesson_steps(ctx["lesson"]))
    shown = _steps_shown(db, user.id, concept_id, total)
    if shown >= total:
        return {"step": total, "of": total, "done": True}
    return _give_step(db, user, concept_id, llm, ctx, shown + 1)


def _problem_for_learning(problem_id: str) -> dict:
    p = catalog.problem(problem_id)
    if p["pool"] != "practice":
        raise Forbidden("Assessment problems are only available in Assessment Mode", code="assessment_problem")
    return p


def last_submission(db: Session, user_id: int, problem_id: str | None) -> Submission | None:
    """Return the learner's latest practice submission for a problem, or None."""
    if not problem_id:
        return None
    return db.scalar(select(Submission).where(Submission.user_id == user_id, Submission.problem_id == problem_id,
                                              Submission.mode == "learning").order_by(Submission.id.desc()))


def hint_level(db: Session, user_id: int, problem_id: str) -> int:
    """Return how many hints the learner has already asked for on this problem."""
    rows = db.scalars(select(Evidence).where(Evidence.user_id == user_id, Evidence.source == "hint"))
    return sum(1 for e in rows if e.detail.get("problem_id") == problem_id)


def topic_sequence(db: Session, user: User, concept: Concept) -> dict:
    """Where this topic sits in the learner's path: the active roadmap's concept order when the
    concept is on it, otherwise the technology's concepts in difficulty order."""
    order: list[str] = []
    progress = None
    rows: list = []
    try:
        r = roadmaps.roadmap_for(db, user.id, concept_id=concept.id)
        rows = roadmaps.items(db, r)
        for it in rows:
            if it.concept_id and it.concept_id not in order:
                order.append(it.concept_id)
        progress = round(sum(it.status == "done" for it in rows) / len(rows), 3) if rows else None
    except NotFound:
        pass
    source = "roadmap"
    if concept.id not in order:
        g = kg.graph(db)
        order = kg.topological_order(g, set(kg.concepts_for_technology(g, concept.technology_id)))
        source = "technology"
    i = order.index(concept.id)
    names = {c.id: c.name for c in db.scalars(select(Concept).where(Concept.id.in_(order)))}

    def ref(j: int) -> dict | None:
        return {"id": order[j], "name": names.get(order[j], order[j])} if 0 <= j < len(order) else None
    # on a roadmap the next topic opens only after this topic's check is passed (its item is done) and, when it starts
    # a new section, after that section's checkpoint: the same rule as the roadmap's locks
    next_locked, why = False, None
    if source == "roadmap" and i + 1 < len(order):
        learn = [it for it in rows if it.kind in ("learn", "remediation")]
        here = [it for it in learn if it.concept_id == concept.id]
        nxt = [it for it in learn if it.concept_id == order[i + 1]]
        locked = roadmaps.locked_item_ids(rows)
        if here and not all(it.status == "done" for it in here):
            next_locked, why = True, "Pass this topic's check to open the next topic."
        elif nxt and all(it.id in locked for it in nxt):
            next_locked, why = True, "Pass this section's checkpoint on your roadmap to open the next topic."
    return {"source": source, "position": i + 1, "total": len(order), "previous": ref(i - 1), "next": ref(i + 1),
            "next_locked": next_locked, "next_locked_reason": why, "roadmap_progress": progress}


def _scope(db: Session, concept: Concept) -> set[str]:
    """What a topic may be grounded in: its own technology and everything it builds on."""
    g = kg.graph(db)
    return set(kg.concepts_for_technology(g, concept.technology_id)) | kg.all_prereqs(g, concept.id) | {concept.id}


def resources(db: Session, concept: Concept) -> dict:
    """Readable study material for the Resources tab: key points for this topic, what it builds on,
    what it leads to, and related reading from the same technology."""
    g = kg.graph(db)
    techs = {t.id: t.name for t in db.scalars(select(Technology))}
    node = lambda cid: g.nodes[f"concept:{cid}"]  # noqa: E731

    def ref(cid: str, why: str = "") -> dict:
        n = node(cid)
        c = db.get(Concept, cid)
        return {"concept_id": cid, "name": n["name"], "technology": techs.get(n["tech"]),
                "summary": (c.notes if c else "") or "", "why": why}
    direct_prereqs = [u.split(":", 1)[1] for u, _, d in g.in_edges(f"concept:{concept.id}", data=True)
                      if d["kind"] == "prereq_of"]
    leads_to = [v.split(":", 1)[1] for _, v, d in g.out_edges(f"concept:{concept.id}", data=True)
                if d["kind"] == "prereq_of"]
    key_points = [q["explanation"] for q in catalog.questions() if q["concept"] == concept.id and q.get("explanation")]
    shown = {concept.id, *direct_prereqs, *leads_to}
    related = [r for r in rag.retrieve(db, concept.name, concept.id, k=6, within=_scope(db, concept))
               if r["concept_id"] not in shown and r["source"].startswith("concept:")][:3]
    return {
        "key_points": key_points,
        "builds_on": [ref(c, "Learn this first") for c in direct_prereqs],
        "leads_to": [ref(c, "Uses this topic") for c in leads_to],
        "related": [ref(r["concept_id"]) for r in related],
    }


def build_context(db: Session, user: User, concept_id: str, problem_id: str | None = None,
                  query: str = "") -> dict:
    """Collect what E.D.I.T.H. needs to answer: the concept, the latest code and result, mastery, recent messages and
    matching lesson text.
    """
    concept = catalog.get_concept(db, concept_id)
    sub = last_submission(db, user.id, problem_id)
    m = db.get(ConceptMastery, (user.id, concept_id))
    history = list(db.scalars(select(TutorMessage).where(TutorMessage.user_id == user.id,
                                                         TutorMessage.concept_id == concept_id)
                              .order_by(TutorMessage.id.desc()).limit(8)))
    interventions = list(db.scalars(select(Intervention).where(Intervention.user_id == user.id,
                                                               Intervention.concept_id == concept_id)
                                    .order_by(Intervention.id.desc())))
    problem = catalog.public_problem(_problem_for_learning(problem_id)) if problem_id else None
    tech = catalog.get_technology(db, concept.technology_id)
    language, practice = catalog.studio_language(tech)
    out = section_pack.build(db, user, concept_id) | {
        "learner": {"name": first_name(user)},
        "lesson": lesson(db, user, concept, language, problem_id),
        "mode": "assessment" if access.open_assessment(db, user.id) else "learning",
        "concept": {"id": concept.id, "name": concept.name, "notes": concept.notes, "technology_id": concept.technology_id,
                    "difficulty": concept.difficulty, "technology_name": tech.name,
                    "language": language, "practice_language": practice, "starter": catalog.starter(concept.id),
                    "why": catalog.why(concept.id)},
        "sequence": topic_sequence(db, user, concept),
        "problem": problem,
        "last_submission": {"id": sub.id, "code": sub.code, "result": sub.result.get("run"), "passed": sub.passed,
                            "total": sub.total} if sub else None,
        "mastery": {"score": m.score, "state": m.state, "evidence_count": len(m.evidence_ids)} if m else
                   {"score": 0.0, "state": "unknown", "evidence_count": 0},
        "history": [{"author": h.author, "content": h.content} for h in reversed(history)],
        "interventions": [{"id": i.id, "strategy": i.strategy, "explanation": i.explanation,
                           "exercise_id": i.exercise_id, "reasons": i.reasons, "status": i.status,
                           "created_at": i.created_at.isoformat()} for i in interventions],
        "practice": practice_problems(concept_id),
        "quiz": [assessment.public_item(q) for q in assessment.quiz_pool(db, concept)],
        "retrieved": rag.retrieve(db, f"{concept.name} {query}", concept_id, within=_scope(db, concept)),
        "resources": resources(db, concept),
        "hints_used": hint_level(db, user.id, problem_id) if problem_id else 0,
    }
    total = len(lesson_steps(out["lesson"]))  # how far the tutor's step-by-step lesson has gone
    out["lesson_progress"] = {"shown": _steps_shown(db, user.id, concept_id, total), "of": total}
    return out


def run_practice(db: Session, user: User, problem_id: str, code: str, runner: CodeRunner) -> dict:
    """Run the learner's practice code, record the result as evidence and return it (learning mode only)."""
    access.require_learning_mode(db, user)
    p = _problem_for_learning(problem_id)
    result = run_tests(runner, p, code, include_hidden=True)
    ratio = result.passed / result.total if result.total else 0.0
    sub = Submission(user_id=user.id, problem_id=problem_id, language=p["language"], code=code, passed=result.passed,
                     total=result.total, mode="learning", result={"run": result.public()})
    db.add(sub)
    db.flush()
    for c in p["concepts"]:
        xapi.record(db, user_id=user.id, verb="executed", source="exercise" if ratio == 1.0 else "code_run",
                    concept_id=c, technology_id=p["tech"], score=ratio,
                    detail={"submission_id": sub.id, "problem_id": problem_id, "status": result.status,
                            "error_type": result.error_type})
        mastery.recompute(db, user.id, c)
        if ratio == 1.0:
            for i in db.scalars(select(Intervention).where(Intervention.user_id == user.id, Intervention.concept_id == c,
                                                           Intervention.status == "open")):
                i.status = "resolved"
    db.flush()
    return {"submission_id": sub.id, "run": result.public(), "concepts": p["concepts"]}


SCRATCH_STDIN_LIMIT = 10_000
_SERVER_PATH = re.compile(r'"[^"\n]*[\\/](?P<name>main\.(?:py|js))"')


def run_scratch(db: Session, user: User, concept_id: str, code: str, stdin: str, runner: CodeRunner) -> dict:
    """Free run in the editor's terminal: the learner's own code and input, not graded and not
    recorded as evidence (only graded exercises move mastery)."""
    access.require_learning_mode(db, user)
    concept = catalog.get_concept(db, concept_id)
    language, _ = catalog.studio_language(catalog.get_technology(db, concept.technology_id))
    if not language:
        raise Invalid(f"{concept.technology_id} code cannot be run in the Studio yet", code="not_executable")
    if len(stdin) > SCRATCH_STDIN_LIMIT:
        raise Invalid("Input is too long")
    stdout, stderr, exit_code, timed_out = runner.run(language, code, stdin)
    stderr = _SERVER_PATH.sub(r'"\g<name>"', stderr)  # learners see "main.py", not the server's temp folder
    return {"language": language, "stdout": stdout[-20_000:], "stderr": stderr[-20_000:], "exit_code": exit_code,
            "timed_out": timed_out, "error_type": "Timeout" if timed_out else classify_error(stderr)}


def request_hint(db: Session, user: User, concept_id: str, problem_id: str, llm: LLMProvider) -> dict:
    """Give the next hint for a problem (each hint goes one level deeper, up to 3) and record that a hint was used."""
    access.require_learning_mode(db, user)
    _problem_for_learning(problem_id)
    level = hint_level(db, user.id, problem_id) + 1
    ctx = build_context(db, user, concept_id, problem_id)
    text = llm.hint(ctx, min(level, 3))
    xapi.record(db, user_id=user.id, verb="requested-hint", source="hint", concept_id=concept_id, score=0.0,
                detail={"problem_id": problem_id, "level": level})
    db.add(TutorMessage(user_id=user.id, concept_id=concept_id, author="tutor", content=text,
                        meta={"kind": "hint", "level": level}))
    db.flush()
    return {"level": min(level, 3), "hint": text}


def ask_tutor(db: Session, user: User, concept_id: str, problem_id: str | None, message: str,
              llm: LLMProvider) -> dict:
    """Answer a learner's question with E.D.I.T.H. using the studio context, and save the conversation."""
    access.require_learning_mode(db, user)
    if not message.strip():
        raise Invalid("Message is empty")
    ctx = build_context(db, user, concept_id, problem_id, query=message)
    reply = reply_format.tidy(llm.tutor_reply(ctx, message), detailed=reply_format.wants_more(message))
    db.add(TutorMessage(user_id=user.id, concept_id=concept_id, author="user", content=message))
    db.add(TutorMessage(user_id=user.id, concept_id=concept_id, author="tutor", content=reply,
                        meta={"provider": getattr(llm, "name", "unknown"),
                              "grounding": [r["source"] for r in ctx["retrieved"]]}))
    xapi.record(db, user_id=user.id, verb="asked", source="tutor", concept_id=concept_id,
                detail={"message": message[:500], "problem_id": problem_id})
    db.flush()
    return {"reply": reply, "grounding": ctx["retrieved"]}


def answer_quiz(db: Session, user: User, item_id: str, choice: int) -> dict:
    """Score a quiz answer, record it as evidence and return whether it was right, the explanation and the updated
    mastery.
    """
    item = assessment.get_item(db, item_id)
    if item["type"] == "coding":  # a coding task has no option to choose; it is answered with code elsewhere
        raise Invalid("This question is answered with code, not an option")
    correct = int(choice) == int(item["answer"])
    xapi.record(db, user_id=user.id, verb="answered", source="quiz", concept_id=item["concept"],
                score=1.0 if correct else 0.0, mode="assessment" if access.open_assessment(db, user.id) else "learning",
                detail={"item_id": item_id, "choice": choice})
    m = mastery.recompute(db, user.id, item["concept"])
    db.flush()
    return {"correct": correct, "explanation": item.get("explanation", ""), "mastery": m.__dict__}


# ---------- Studio home: what is in progress ----------

def _goal_out(db: Session, goal: LearningGoal) -> dict:
    role = db.get(CareerRole, goal.role_id) if goal.role_id else None
    return {"id": goal.id, "label": profiling.goal_label(db, goal), "entry_option": goal.entry_option,
            "role": {"id": role.id, "name": role.name} if role else None,
            "technology_ids": list(goal.technology_ids or []), "started_at": goal.created_at.isoformat()}


def _tracks(db: Session, rows: list, m: dict) -> list[dict]:
    """One entry per technology stack on a roadmap: progress, mastery and the next topic to open."""
    techs = {t.id: t for t in db.scalars(select(Technology))}
    names = {c.id: c.name for c in db.scalars(select(Concept))}
    by_tech: dict[str, list] = {}
    for r in rows:
        if r.technology_id and r.kind in ("learn", "remediation"):
            by_tech.setdefault(r.technology_id, []).append(r)
    out = []
    for tid, its in by_tech.items():
        done = sum(i.status == "done" for i in its)
        concepts = {i.concept_id for i in its if i.concept_id}
        scored = [m[c].score for c in concepts if c in m and m[c].state != "unknown"]
        nxt = next((i for i in its if i.status != "done" and i.concept_id), None)
        last = next((i for i in reversed(its) if i.concept_id), None)
        target = nxt or last
        out.append({
            "technology_id": tid, "name": techs[tid].name if tid in techs else tid,
            "category": techs[tid].category if tid in techs else None,
            "done": done, "total": len(its), "ratio": round(done / len(its), 3) if its else 0.0,
            "mastery": round(sum(scored) / len(scored), 3) if scored else None,
            "status": "done" if nxt is None else "in_progress" if done or scored else "not_started",
            "next": {"concept_id": target.concept_id, "name": names.get(target.concept_id, target.title)} if target else None,
        })
    return out


def _roadmap_block(db: Session, road: Roadmap, m: dict, names: dict, techs: dict) -> dict:
    rows = roadmaps.items(db, road)
    done = sum(r.status == "done" for r in rows)
    nxt = next((r for r in rows if r.status != "done" and r.concept_id), None)
    return {"id": road.id, "daily_hours": road.daily_hours,
            "progress": {"done": done, "total": len(rows), "ratio": round(done / len(rows), 3) if rows else 0.0},
            "next": {"concept_id": nxt.concept_id, "name": names.get(nxt.concept_id, (nxt.title,))[0],
                     "technology": techs.get(nxt.technology_id)} if nxt else None,
            "tracks": _tracks(db, rows, m)}


def overview(db: Session, user: User) -> dict:
    """Every goal in progress with its own roadmap, so the Studio offers "Continue" per goal instead of
    guessing a topic; plus recently studied topics and stopped goals that can be resumed."""
    m = mastery.mastery_map(db, user.id)
    names = {c.id: (c.name, c.technology_id) for c in db.scalars(select(Concept))}
    techs = {t.id: t.name for t in db.scalars(select(Technology))}
    roads = {r.goal_id: r for r in roadmaps.active_roadmaps(db, user.id)}
    goals = []
    for g in profiling.active_goals(db, user.id):
        diag = db.scalar(select(AssessmentSession).where(AssessmentSession.goal_id == g.id,
                                                         AssessmentSession.kind == "diagnostic")
                         .order_by(AssessmentSession.id.desc()))
        goals.append({**_goal_out(db, g),
                      "diagnostic": {"session_id": diag.id, "status": diag.status} if diag else None,
                      "roadmap": _roadmap_block(db, roads[g.id], m, names, techs) if g.id in roads else None})
    # recently studied topics, newest first (learning mode only; assessments are not "in progress")
    recent, seen = [], set()
    for e in db.scalars(select(Evidence).where(Evidence.user_id == user.id, Evidence.mode == "learning",
                                               Evidence.concept_id.is_not(None),
                                               Evidence.source.not_in(("diagnostic", "diagnostic_inferred")))
                        .order_by(Evidence.id.desc()).limit(300)):
        if e.concept_id in seen or e.concept_id not in names:
            continue
        seen.add(e.concept_id)
        cm = m.get(e.concept_id)
        recent.append({"concept_id": e.concept_id, "name": names[e.concept_id][0],
                       "technology": techs.get(names[e.concept_id][1]), "last_at": e.created_at.isoformat(),
                       "state": cm.state if cm else "unknown", "score": round(cm.score, 3) if cm else None})
        if len(recent) == 6:
            break
    shown = {g["label"] for g in goals}
    earlier = []
    for g in db.scalars(select(LearningGoal).where(LearningGoal.user_id == user.id, LearningGoal.status != "active")
                        .order_by(LearningGoal.id.desc()).limit(20)):
        label = profiling.goal_label(db, g)
        if label in shown:
            continue
        shown.add(label)
        earlier.append(_goal_out(db, g))
        if len(earlier) == 4:
            break
    return {"goals": goals, "daily_hours": user.daily_learning_hours or 2.0, "recent": recent, "earlier": earlier}


def resume_goal(db: Session, user: User, goal_id: int) -> LearningGoal:
    """Put a stopped goal back in progress, next to the others, and rebuild its roadmap from today's
    mastery (no new diagnostic)."""
    goal = db.get(LearningGoal, goal_id)
    if goal is None:
        raise NotFound("Goal not found")
    if goal.user_id != user.id:
        raise Forbidden("Not your goal")
    if goal.status != "active":
        if len(profiling.active_goals(db, user.id)) >= profiling.MAX_ACTIVE_GOALS:
            raise Invalid(f"You already have {profiling.MAX_ACTIVE_GOALS} goals in progress. Stop one first.",
                          code="too_many_goals")
        goal.status = "active"
        db.flush()
        roadmaps.generate(db, user, goal)
    db.flush()
    return goal
