"""Topic checks: a roadmap topic (or a technology checkpoint) is done only when the learner clears a short
check on their own. The check has its own chatbot (the Studio tutor is paused meanwhile, so every doubt is
seen). Asking is allowed, but an attempt that used the chatbot is practice and completes nothing: the result
analyses the doubts and answers, re-teaches the weak concepts, and the learner retakes the check."""
from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import assessment, catalog, exercism, help_review, mastery, policy, question_bank, question_format, xapi
from app.core import knowledge_graph as kg
from app.core import roadmap as roadmaps
from app.core.code_runner import CodeRunner
from app.core.errors import Conflict, Forbidden, Invalid, NotFound
from app.db.locks import lock_row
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


def _used(db: Session, user_id: int) -> set[str]:
    """Every question this learner has already been asked, in any topic check, checkpoint or the diagnostic:
    a new check asks new ones."""
    used: set[str] = set()
    for s in db.scalars(select(AssessmentSession).where(AssessmentSession.user_id == user_id,
                                                        AssessmentSession.kind.in_((KIND, "diagnostic")))):
        used |= set(s.state.get("questions", [])) | set(s.state.get("asked_items", []))
    return used


def _candidates(db: Session, concept_id: str) -> list[str]:
    """Fallback question ids for a topic when the AI model is not available, best first: hand-written, then the
    two built from short texts ("why do we use it", the true statement)."""
    out = [q["id"] for q in catalog.questions_for(concept_id)]
    if catalog.why(concept_id):
        out.append(f"why.{concept_id}")
    return out + [f"gen.{concept_id}"]


def _asked_prompts(db: Session, used: set[str]) -> dict[str, list[str]]:
    """The questions this learner has already been asked, per topic, so the AI does not write them again."""
    out: dict[str, list[str]] = {}
    for qid in used:
        if qid.startswith(assessment.CODE_PREFIX):
            continue
        try:
            q = _get(db, qid)
        except Exception:  # noqa: BLE001 - an old id that no longer resolves is simply skipped
            continue
        out.setdefault(q["concept"], []).append(q["prompt"])
    return out


def _ai_questions(db: Session, llm, user_id: int, wanted: dict[str, int], used: set[str]) -> dict[str, list[str]]:
    """New questions written by the AI for this check (none without a model)."""
    return question_bank.write(db, llm, wanted, user_id, _asked_prompts(db, used))


def _pick(db: Session, concept_id: str, used: set[str], taken: list[str]) -> str | None:
    pool = [q for q in _candidates(db, concept_id) if q not in taken]
    fresh = [q for q in pool if q not in used]
    return (fresh or pool or [None])[0]


def _code_tasks(concepts: list[str], used: set[str], limit: int, within: bool = False) -> list[str]:
    """Practice problems on these topics. `within`: only problems whose every topic is among them."""
    fits = (lambda p: set(p["concepts"]) <= set(concepts)) if within else (lambda p: set(p["concepts"]) & set(concepts))
    tasks = [f"{assessment.CODE_PREFIX}{p['id']}" for p in catalog.problems()
             if p["pool"] == "practice" and fits(p) and question_format.passes(p)]
    fresh = [t for t in tasks if t not in used]
    return (fresh + [t for t in tasks if t in used])[:limit]


def _seen_exercism(db: Session, user_id: int) -> list[str]:
    """Exercism problems this learner already had in a checkpoint, oldest first."""
    out: list[str] = []
    for s in db.scalars(select(AssessmentSession).where(AssessmentSession.user_id == user_id, AssessmentSession.kind == KIND)
                        .order_by(AssessmentSession.id)):
        for p in (s.state or {}).get("exercism", {}).values():
            if p.get("slug") in out:
                out.remove(p["slug"])
            out.append(p["slug"])
    return out


def _learned(db: Session, item: RoadmapItem, concepts: list[str]) -> list[str]:
    """What the learner has learned by this checkpoint: the section's topics, everything they build on, and the
    topics of the technology already cleared on the roadmap."""
    g = kg.graph(db)
    out, todo = set(concepts), list(concepts)
    while todo:
        for u, _, d in g.in_edges(f"concept:{todo.pop()}", data=True):
            pre = u.split(":", 1)[1]
            if d["kind"] == "prereq_of" and pre not in out:
                out.add(pre)
                todo.append(pre)
    for r in roadmaps.items(db, db.get(Roadmap, item.roadmap_id)):
        if r.technology_id == item.technology_id and r.concept_id and r.status == "done":
            out.add(r.concept_id)
    return sorted(out)


def _checkpoint_code(db: Session, item: RoadmapItem, concepts: list[str], used: set[str], runner: CodeRunner | None,
                     user_id: int | None) -> tuple[list[str], dict]:
    """The checkpoint's coding question, mandatory to clear it: an Exercism problem in the LeetCode function
    format, verified like the independent assessment's, that needs only topics learned in this section. When none
    fits (or Exercism can't be reached), one of our practice problems on those topics; none for a stack without
    a code runner."""
    tech = item.technology_id
    if runner is not None and user_id is not None and exercism.available(tech):
        p = exercism.choose_within(runner, tech, _learned(db, item, concepts), _seen_exercism(db, user_id), focus=concepts)
        if p:
            return [assessment.CODE_PREFIX + p["id"]], {p["id"]: {k: v for k, v in p.items() if k != "reference"}}
    return _code_tasks(concepts, used, policy.CHECKPOINT_CODE_TASKS, within=True), {}


def _questions(db: Session, item: RoadmapItem, used: set[str] = frozenset(), llm=None,
               user_id: int | None = None, runner: CodeRunner | None = None) -> tuple[list[str], list[str], dict]:
    """(concepts, question ids, Exercism problems kept with the check). Every check gets new multiple-choice
    questions written by the AI model for this learner, told what they have already been asked. A section
    checkpoint: about six spread over the section's topics, plus a coding question on them when the stack runs
    code. A topic: four on the topic itself, plus a coding task. Without a model, the hand-written questions are
    used, unseen ones first."""
    if item.kind == "checkpoint":
        concepts = section_concepts(db, item)
        if not concepts:  # old roadmap, or the topics were covered by the diagnostic
            rows = roadmaps.items(db, db.get(Roadmap, item.roadmap_id))
            concepts = list(dict.fromkeys(r.concept_id for r in rows if r.concept_id and r.technology_id == item.technology_id))
            concepts = concepts or [c.id for c in catalog.concepts_of(db, item.technology_id)]
        asked = concepts[:question_bank.MAX_TOPICS_PER_CALL]
        per = {c: 0 for c in asked}
        for n in range(policy.CHECK_MAX_QUESTIONS):  # spread the questions evenly over the topics
            per[asked[n % len(asked)]] += 1
        fresh = _ai_questions(db, llm, user_id, per, used)
        qids: list[str] = []
        for _round in range(policy.CHECK_MAX_QUESTIONS):
            for c in asked:
                if _round < len(fresh.get(c, [])) and len(qids) < policy.CHECK_MAX_QUESTIONS:
                    qids.append(fresh[c][_round])
        # no model, or it wrote too few: hand-written ones, unseen first, then seen, spread over the topics
        for allow_seen in (False, True):
            for _round in range(3):
                for c in concepts:
                    if len(qids) >= policy.CHECK_MAX_QUESTIONS:
                        break
                    q = _pick(db, c, used, qids)
                    if q and (allow_seen or q not in used):
                        qids.append(q)
        code, kept = _checkpoint_code(db, item, concepts, used, runner, user_id)
        return concepts, qids + code, kept
    c = item.concept_id
    concepts = [c]
    qids = _ai_questions(db, llm, user_id, {c: policy.CHECK_OWN_QUESTIONS}, used).get(c, [])
    own = _candidates(db, c)
    qids += ([q for q in own if q not in used] + [q for q in own if q in used])[:policy.CHECK_OWN_QUESTIONS - len(qids)]
    # still too few on this topic: add what it builds on, so the check is never a coin toss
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
    return concepts, qids + _code_tasks([c], used, 1), {}


def _problem(s: AssessmentSession | None, pid: str) -> dict:
    kept = (s.state or {}).get("exercism", {}) if s is not None else {}
    return kept[pid] if pid in kept else catalog.problem(pid)


def _get(db: Session, qid: str, s: AssessmentSession | None = None) -> dict:
    if qid.startswith(assessment.CODE_PREFIX):  # practice-pool tasks are allowed here, unlike the diagnostic
        return assessment.coding_item(_problem(s, qid[len(assessment.CODE_PREFIX):]))
    return assessment.get_item(db, qid)


def _public(db: Session, qid: str, s: AssessmentSession | None = None) -> dict:
    q = _get(db, qid, s)
    out = assessment.public_item(q)
    if q["type"] == "coding":  # the coding workspace's problem: description, visible tests, starter
        p = q["problem"]
        out["problem"] = {**catalog.public_problem({k: v for k, v in p.items() if k != "reference"}),
                          "id": qid, "spec": question_format.spec(p)}
    return out


def start(db: Session, user: User, item_id: int | None = None, concept_id: str | None = None,
          llm=None, runner: CodeRunner | None = None) -> AssessmentSession:
    """Start a topic check or section checkpoint for a roadmap item; refused while an independent assessment is open."""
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
    concepts, qids, kept = _questions(db, item, _used(db, user.id), llm, user.id, runner)
    s = AssessmentSession(user_id=user.id, technology_id=item.technology_id, kind=KIND,
                          state={"item_id": item.id, "title": item.title, "concepts": concepts, "questions": qids,
                                 "answers": {}, "doubts": [], "checkpoint": item.kind == "checkpoint",
                                 "exercism": kept})
    db.add(s)
    db.flush()
    return s


def access_assessment_open(db: Session, user: User) -> bool:
    """Return True if the user has an independent assessment open."""
    from app.core.access import open_assessment
    return open_assessment(db, user.id) is not None


def _own_open(s: AssessmentSession, user: User) -> None:
    if s.user_id != user.id:
        raise Forbidden("Not your check")
    if s.status != "open":
        raise Conflict("This check is finished")


def _coding(db: Session, s: AssessmentSession, qid: str) -> dict:
    if qid not in s.state["questions"]:
        raise Invalid("Question is not part of this check")
    q = _get(db, qid, s)
    if q["type"] != "coding":
        raise Invalid("Only coding tasks can be run")
    return q


def try_code(db: Session, user: User, s: AssessmentSession, qid: str, code: str, runner: CodeRunner,
             inputs: list[str] | None = None) -> dict:
    """Run the code against the visible examples only, or on the learner's own test inputs, to see the output.
    Nothing is saved or scored."""
    _own_open(s, user)
    q = _coding(db, s, qid)
    return assessment.run_problem(runner, q["problem"], code, inputs)


def answer(db: Session, user: User, s: AssessmentSession, qid: str, choice: int | None, code: str | None,
           runner: CodeRunner | None) -> dict:
    """Save (or change) the answer to one question. It can be changed until the check is finished; the score is
    kept on the server and shown only in the result."""
    return _save(db, user, s, qid, choice, code, runner)[0]


def submit_code(db: Session, user: User, s: AssessmentSession, qid: str, code: str, runner: CodeRunner) -> dict:
    """Submit the coding question from the workspace: every test runs, the hidden ones showing only passed or
    failed, and the answer is saved (it can be submitted again until the check is finished)."""
    _coding(db, s, qid)
    _, result = _save(db, user, s, qid, None, code, runner)
    return {"submission_id": None, "run": result.public(), "quality": None,
            "score": round(result.passed / result.total, 3) if result.total else 0.0}


def _save(db: Session, user: User, s: AssessmentSession, qid: str, choice: int | None, code: str | None,
          runner: CodeRunner | None):
    _own_open(s, user)
    if qid not in s.state["questions"]:
        raise Invalid("Question is not part of this check")
    q = _get(db, qid, s)
    result = None
    if q["type"] == "coding":
        if code is None or runner is None:
            raise Invalid("Submit code for a coding task")
        result = assessment._run(runner, q["problem"], code, include_hidden=True)
        score = result.passed / result.total if result.total else 0.0
        given = {"code": code, "passed": result.passed, "total": result.total}
    else:
        if choice is None:
            raise Invalid("Choose an option")
        if not 0 <= int(choice) < len(q["options"]):
            raise Invalid("Choose one of the options")
        score = 1.0 if int(choice) == int(q["answer"]) else 0.0
        given = {"choice": int(choice)}
    lock_row(db, s)  # a chatbot doubt or proctoring event saved meanwhile is kept
    _own_open(s, user)
    helped = any(d["item_id"] == qid for d in help_review.doubts(s))
    s.state = {**s.state, "answers": {**s.state["answers"], qid: {**given, "score": round(score, 3), "helped": helped}}}
    db.flush()
    # no correctness feedback until the end for multiple choice: this is a check, not practice
    return {"answered": len(s.state["answers"]), "total": len(s.state["questions"])}, result


def _record(db: Session, user: User, s: AssessmentSession) -> None:
    """Evidence for every final answer, once, when the check is finished."""
    concepts = set()
    for qid, a in s.state["answers"].items():
        q = _get(db, qid, s)
        # an answer given after asking the chatbot is not evidence of mastery
        xapi.record(db, user_id=user.id, verb="answered", source="quiz" if a["helped"] else KIND,
                    concept_id=q["concept"], score=a["score"], mode="check",
                    detail={"check_id": s.id, "item_id": qid, "helped": a["helped"]})
        concepts.add(q["concept"])
    for c in sorted(concepts):
        mastery.recompute(db, user.id, c)


def help_request(db: Session, user: User, s: AssessmentSession, qid: str, message: str, llm,
                 code: str | None = None) -> dict:
    """Answer a learner's doubt about a question during a check, and record that help was asked."""
    _own_open(s, user)
    if qid not in s.state["questions"]:
        raise Invalid("Question is not part of this check")
    q = {k: v for k, v in _public(db, qid, s).items() if k != "problem"}
    return help_review.ask(db, user, s, item_id=qid, concept_id=q["concept"], question=q, message=message, llm=llm,
                           code=code)


def coding_required(db: Session, s: AssessmentSession) -> bool:
    """A section checkpoint with a coding question: it is cleared only when that code passes every test."""
    return bool(s.state.get("checkpoint")) and any(q.startswith(assessment.CODE_PREFIX) for q in s.state["questions"])


def end_for_leaving(db: Session, user: User, s: AssessmentSession, llm) -> None:
    """The learner left the checkpoint LEAVE_LIMIT times: it ends here and does not count. The answers so far are
    shown with the result, but recorded as no evidence."""
    finish(db, user, s, llm, record=False)
    s.result = {**s.result, "passed": False, "counted": False, "ended": "left_limit"}
    db.flush()


def finish(db: Session, user: User, s: AssessmentSession, llm, record: bool = True) -> dict:
    """Finish a check: score the answers, record the evidence and return the result with feedback per question."""
    lock_row(db, s)  # an answer still being saved finishes first
    _own_open(s, user)
    if record:
        _record(db, user, s)
    asked = {d["item_id"] for d in help_review.doubts(s)}
    rows = []
    for qid in s.state["questions"]:
        q = _get(db, qid, s)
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
    if coding_required(db, s):  # the coding question is mandatory: every test, the hidden ones too, must pass
        cleared = all(r["answered"] and r["total"] and r["passed"] == r["total"] for r in rows if r["type"] == "coding")
        report |= {"coding_required": True, "coding_cleared": cleared, "passed": report["passed"] and cleared}
    s.status, s.completed_at, s.result = "completed", utcnow(), report
    item = db.get(RoadmapItem, s.state["item_id"])
    if report["passed"] and item is not None and item.status != "done":
        roadmaps.complete_item(db, user, item.id)
    db.flush()
    return report


def get(db: Session, user: User, sid: int) -> AssessmentSession:
    """Return the user's own check by id."""
    s = db.get(AssessmentSession, sid)
    if s is None or s.kind != KIND:
        raise NotFound("Check not found")
    if s.user_id != user.id:
        raise Forbidden("Not your check")
    return s


def to_dict(db: Session, s: AssessmentSession) -> dict:
    """Return a check for the API: status, pass mark, time limit, integrity and the questions."""
    out = {"id": s.id, "status": s.status, "title": s.state["title"], "item_id": s.state["item_id"],
           "pass_mark": policy.CHECK_PASS_SCORE,
           "expires_in_minutes": policy.CHECK_EXPIRY_MINUTES,
           "integrity": assessment.integrity_summary(s), "technology_id": s.technology_id,
           "checkpoint": bool(s.state.get("checkpoint")), "coding_required": coding_required(db, s),
           "leave_limit": assessment.LEAVE_LIMIT if s.state.get("checkpoint") else None}
    if s.status == "open":
        shown = ("passed", "total") if s.state.get("checkpoint") else ()
        out |= {"questions": [_public(db, q, s) for q in s.state["questions"]],
                "answered": list(s.state["answers"].keys()), "doubts": help_review.doubts(s),
                # your own saved answers, so you can review and change them; for code, the tests it passed
                # (the workspace shows its Submit result)
                "given": {k: {f: v[f] for f in ("choice", "code", *shown) if f in v} for k, v in s.state["answers"].items()}}
    else:
        out |= {"result": s.result}
    return out
