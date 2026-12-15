"""Topic checks: a roadmap topic (or a technology checkpoint) is done only when the learner clears a short
check on their own. The check has its own chatbot (the Studio tutor is paused meanwhile, so every doubt is
seen). Asking is allowed, but an attempt that used the chatbot is practice and completes nothing: the result
analyses the doubts and answers, re-teaches the weak concepts, and the learner retakes the check."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import assessment, catalog, help_review, mastery, policy, xapi
from app.core import knowledge_graph as kg
from app.core import roadmap as roadmaps
from app.core.code_runner import CodeRunner, run_tests
from app.core.errors import Conflict, Forbidden, Invalid, NotFound
from app.db.models import AssessmentSession, Concept, Roadmap, RoadmapItem, User, utcnow

KIND = "topic_check"
CHECKABLE = ("learn", "remediation", "checkpoint")


def open_check(db: Session, user_id: int) -> AssessmentSession | None:
    """The learner's open check, if it has not expired (an abandoned check must not lock the tutor forever)."""
    s = db.scalar(select(AssessmentSession).where(AssessmentSession.user_id == user_id, AssessmentSession.kind == KIND,
                                                  AssessmentSession.status == "open")
                  .order_by(AssessmentSession.id.desc()))
    if s and utcnow() - s.started_at > timedelta(minutes=policy.CHECK_EXPIRY_MINUTES):
        return None
    return s


def _item_for(db: Session, user: User, item_id: int | None, concept_id: str | None) -> RoadmapItem:
    if item_id is not None:
        it = db.get(RoadmapItem, item_id)
        if it is None or db.get(Roadmap, it.roadmap_id).user_id != user.id:
            raise NotFound("Roadmap item not found")
        return it
    if concept_id:
        try:
            r = roadmaps.roadmap_for(db, user.id, concept_id=concept_id)
        except NotFound:
            r = None
        for it in roadmaps.items(db, r) if r else []:
            if it.concept_id == concept_id and it.kind in CHECKABLE and it.status != "done":
                return it
    raise NotFound("This topic is not a pending item on your roadmaps", code="not_on_roadmap")


def section_concepts(db: Session, item: RoadmapItem) -> list[str]:
    """The topics a checkpoint covers: the learn items of its technology since the previous checkpoint
    (one section). A roadmap made before sections existed: every topic of the technology on the roadmap."""
    rows = roadmaps.items(db, db.get(Roadmap, item.roadmap_id))
    section: list[str] = []
    for r in rows:
        if r.id == item.id:
            break
        if r.technology_id != item.technology_id:
            continue
        if r.kind == "checkpoint":
            section = []
        elif r.concept_id and r.kind in ("learn", "remediation"):
            section.append(r.concept_id)
    return list(dict.fromkeys(section))


def _used(db: Session, user_id: int, item_id: int) -> set[str]:
    """Questions this learner already saw in earlier attempts at the same item: a retake asks new ones."""
    used: set[str] = set()
    for s in db.scalars(select(AssessmentSession).where(AssessmentSession.user_id == user_id,
                                                        AssessmentSession.kind == KIND)):
        if s.state.get("item_id") == item_id:
            used |= set(s.state.get("questions", []))
    return used


def _candidates(db: Session, concept_id: str) -> list[str]:
    """Question ids for a topic, best first: authored, then "why do we use it", then the generated statement."""
    out = [q["id"] for q in catalog.questions_for(concept_id)]
    if catalog.why(concept_id):
        out.append(f"why.{concept_id}")
    return out + [f"gen.{concept_id}"]


def _pick(db: Session, concept_id: str, used: set[str], taken: list[str]) -> str | None:
    pool = [q for q in _candidates(db, concept_id) if q not in taken]
    fresh = [q for q in pool if q not in used]
    return (fresh or pool or [None])[0]


def _code_tasks(concepts: list[str], used: set[str], limit: int) -> list[str]:
    tasks = [f"{assessment.CODE_PREFIX}{p['id']}" for p in catalog.problems()
             if p["pool"] == "practice" and set(p["concepts"]) & set(concepts)]
    fresh = [t for t in tasks if t not in used]
    return (fresh + [t for t in tasks if t in used])[:limit]


def _questions(db: Session, item: RoadmapItem, used: set[str] = frozenset()) -> tuple[list[str], list[str]]:
    """(concepts, question ids). A section checkpoint: questions spread over the section's topics (about six),
    plus one or two coding tasks when the stack runs in the browser. A topic: its own questions, padded with what
    it builds on, plus a coding task. A retake prefers questions not seen before."""
    if item.kind == "checkpoint":
        concepts = section_concepts(db, item)
        if not concepts:  # old roadmap, or the topics were covered by the diagnostic
            rows = roadmaps.items(db, db.get(Roadmap, item.roadmap_id))
            concepts = list(dict.fromkeys(r.concept_id for r in rows if r.concept_id and r.technology_id == item.technology_id))
            concepts = concepts or [c.id for c in catalog.concepts_of(db, item.technology_id)]
        qids: list[str] = []
        for _round in range(3):  # one per topic, then a second, until the check is full
            for c in concepts:
                if len(qids) >= policy.CHECK_MAX_QUESTIONS:
                    break
                q = _pick(db, c, used, qids)
                if q and (_round == 0 or q not in used):
                    qids.append(q)
        return concepts, qids + _code_tasks(concepts, used, policy.CHECKPOINT_CODE_TASKS)
    c = item.concept_id
    concepts = [c]
    # the topic's own questions, unseen ones first; a retake stays full-size by reusing seen ones last
    own = _candidates(db, c)
    qids = ([q for q in own if q not in used] + [q for q in own if q in used])[:policy.CHECK_OWN_QUESTIONS]
    # few questions on this topic: add what it builds on, so the check is never a coin toss
    g = kg.graph(db)
    for u, _, d in g.in_edges(f"concept:{c}", data=True):
        if len(qids) >= policy.CHECK_MIN_QUESTIONS:
            break
        if d["kind"] == "prereq_of":
            pre = u.split(":", 1)[1]
            q = _pick(db, pre, used, qids)
            if q:
                qids.append(q)
                concepts.append(pre)
    return concepts, qids + _code_tasks([c], used, 1)


def _get(db: Session, qid: str) -> dict:
    if qid.startswith(assessment.CODE_PREFIX):  # practice-pool tasks are allowed here, unlike the diagnostic
        return assessment.coding_item(catalog.problem(qid[len(assessment.CODE_PREFIX):]))
    return assessment.get_item(db, qid)


def _public(db: Session, qid: str) -> dict:
    return assessment.public_item(_get(db, qid))


def start(db: Session, user: User, item_id: int | None = None, concept_id: str | None = None) -> AssessmentSession:
    if access_assessment_open(db, user):
        raise Forbidden("Finish your independent assessment first", code="assessment_mode_active")
    item = _item_for(db, user, item_id, concept_id)
    if item.kind not in CHECKABLE:
        raise Invalid("Assessments and vivas have their own flow", code="not_checkable")
    if item.id in roadmaps.locked_item_ids(roadmaps.items(db, db.get(Roadmap, item.roadmap_id))):
        raise Forbidden("Pass the checkpoint of the section before this one first", code="section_locked")
    current = open_check(db, user.id)
    if current is not None:
        if current.state["item_id"] == item.id:
            return current
        raise Conflict("Finish your open topic check first", code="check_open")
    concepts, qids = _questions(db, item, _used(db, user.id, item.id))
    s = AssessmentSession(user_id=user.id, technology_id=item.technology_id, kind=KIND,
                          state={"item_id": item.id, "title": item.title, "concepts": concepts, "questions": qids,
                                 "answers": {}, "doubts": []})
    db.add(s)
    db.flush()
    return s


def access_assessment_open(db: Session, user: User) -> bool:
    from app.core.access import open_assessment
    return open_assessment(db, user.id) is not None


def _own_open(s: AssessmentSession, user: User) -> None:
    if s.user_id != user.id:
        raise Forbidden("Not your check")
    if s.status != "open":
        raise Conflict("This check is finished")


def answer(db: Session, user: User, s: AssessmentSession, qid: str, choice: int | None, code: str | None,
           runner: CodeRunner | None) -> dict:
    _own_open(s, user)
    if qid not in s.state["questions"]:
        raise Invalid("Question is not part of this check")
    if qid in s.state["answers"]:
        raise Conflict("Already answered")
    q = _get(db, qid)
    if q["type"] == "coding":
        if code is None or runner is None:
            raise Invalid("Submit code for a coding task")
        result = run_tests(runner, q["problem"], code, include_hidden=True)
        score = result.passed / result.total if result.total else 0.0
        given = {"code": code, "passed": result.passed, "total": result.total}
    else:
        if choice is None:
            raise Invalid("Choose an option")
        score = 1.0 if int(choice) == int(q["answer"]) else 0.0
        given = {"choice": int(choice)}
    helped = any(d["item_id"] == qid for d in help_review.doubts(s))
    s.state = {**s.state, "answers": {**s.state["answers"], qid: {**given, "score": round(score, 3), "helped": helped}}}
    # an answer given after asking the chatbot is not evidence of mastery
    xapi.record(db, user_id=user.id, verb="answered", source="quiz" if helped else KIND, concept_id=q["concept"],
                score=score,
                mode="check", detail={"check_id": s.id, "item_id": qid, "helped": helped})
    mastery.recompute(db, user.id, q["concept"])
    db.flush()
    # no correctness feedback until the end: this is a check, not practice
    return {"answered": len(s.state["answers"]), "total": len(s.state["questions"])}


def help_request(db: Session, user: User, s: AssessmentSession, qid: str, message: str, llm) -> dict:
    _own_open(s, user)
    if qid not in s.state["questions"]:
        raise Invalid("Question is not part of this check")
    q = _public(db, qid)
    return help_review.ask(db, user, s, item_id=qid, concept_id=q["concept"], question=q, message=message, llm=llm)


def finish(db: Session, user: User, s: AssessmentSession, llm) -> dict:
    _own_open(s, user)
    asked = {d["item_id"] for d in help_review.doubts(s)}
    rows = []
    for qid in s.state["questions"]:
        q = _get(db, qid)
        a = s.state["answers"].get(qid)
        row = {"id": qid, "concept": q["concept"], "type": q["type"], "answered": a is not None,
               "score": a["score"] if a else 0.0, "helped": qid in asked}
        if q["type"] == "coding":
            row |= {"prompt": q["title"], "passed": a and a["passed"], "total": a and a["total"]}
        else:
            row |= {"prompt": q["prompt"], "options": q["options"], "your_choice": a and a.get("choice"),
                    "correct_choice": q["answer"], "explanation": q.get("explanation", "")}
        rows.append(row)
    score = round(sum(r["score"] for r in rows) / len(rows), 3) if rows else 0.0
    report = help_review.review(db, llm, title=s.state["title"], score=score, pass_mark=policy.CHECK_PASS_SCORE,
                                doubt_list=help_review.doubts(s),
                                results=[{"concept_id": r["concept"], "score": r["score"], "helped": r["helped"]} for r in rows])
    names = {c["concept_id"]: c["name"] for c in report["by_concept"]}
    for r in rows:
        r["concept_name"] = names.get(r["concept"], r["concept"])
    report |= {"counted": not report["help_used"], "unaided_correct": sum(1 for r in rows if r["score"] >= 1 and not r["helped"]),
               "review": rows}
    s.status, s.completed_at, s.result = "completed", utcnow(), report
    item = db.get(RoadmapItem, s.state["item_id"])
    if report["passed"] and item is not None and item.status != "done":
        roadmaps.complete_item(db, user, item.id)
    db.flush()
    return report


def get(db: Session, user: User, sid: int) -> AssessmentSession:
    s = db.get(AssessmentSession, sid)
    if s is None or s.kind != KIND:
        raise NotFound("Check not found")
    if s.user_id != user.id:
        raise Forbidden("Not your check")
    return s


def to_dict(db: Session, s: AssessmentSession) -> dict:
    out = {"id": s.id, "status": s.status, "title": s.state["title"], "item_id": s.state["item_id"],
           "pass_mark": policy.CHECK_PASS_SCORE,
           "expires_in_minutes": policy.CHECK_EXPIRY_MINUTES,
           "integrity": assessment.integrity_summary(s)}
    if s.status == "open":
        out |= {"questions": [_public(db, q) for q in s.state["questions"]],
                "answered": list(s.state["answers"].keys()), "doubts": help_review.doubts(s)}
    else:
        out |= {"result": s.result}
    return out
