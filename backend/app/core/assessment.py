"""C07 Assessment engine.

Diagnostic assessment (adaptive): claims choose the starting difficulty per
technology; a correct answer moves up a difficulty level, a wrong answer moves
down to test prerequisites. Correct answers also mark untested prerequisites as
known (`diagnostic_inferred`). Results become evidence → concept mastery.
For an executable technology one diagnostic item is a short coding problem
(pool `diagnostic`), run against all its tests including hidden ones.

Independent assessment (Assessment Mode): hidden-test coding problems; AI aids
are locked server-side while the session is open (core/access.py)."""
from __future__ import annotations

import ast
import hashlib
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import catalog, help_review, mastery, policy, question_format, xapi
from app.core import knowledge_graph as kg
from app.core.code_runner import CodeRunner, run_tests
from app.core.errors import Conflict, Forbidden, Invalid, NotFound
from app.core.profiling import claimed_levels, goal_requirements
from app.db.locks import lock_row
from app.db.models import AssessmentSession, Concept, Evidence, LearningGoal, Submission, Technology, User, utcnow


# ---------- item bank ----------

def generate_item(db: Session, concept: Concept) -> dict:
    """Generated conceptual item for concepts without authored questions: pick the
    statement that is true about this concept among statements about sibling concepts."""
    def first_sentence(text: str) -> str:
        return text.split(". ")[0].rstrip(".") + "."

    siblings = [c for c in catalog.concepts_of(db, concept.technology_id) if c.id != concept.id]
    if len(siblings) < 3:
        siblings += list(db.scalars(select(Concept).where(Concept.technology_id != concept.technology_id)
                                    .order_by(Concept.id).limit(3 - len(siblings) + 2)))
    distractors = [first_sentence(c.notes) for c in siblings[:3]]
    options = [first_sentence(concept.notes), *distractors]
    seed = int(hashlib.sha256(concept.id.encode()).hexdigest(), 16)
    rotation = seed % len(options)
    rotated = options[rotation:] + options[:rotation]
    return {"id": f"gen.{concept.id}", "concept": concept.id, "type": "conceptual", "difficulty": concept.difficulty,
            "generated": True, "prompt": f"Which statement correctly describes '{concept.name}'?",
            "options": rotated, "answer": rotated.index(options[0]),
            "explanation": concept.notes}


def why_item(db: Session, concept: Concept) -> dict | None:
    """A second generated question per topic, for retakes: "Why do we use X?", built from the reviewed why.json
    (the right reason, and the reasons for sibling topics as distractors)."""
    right = catalog.why(concept.id)
    if not right:
        return None
    siblings = [c for c in catalog.concepts_of(db, concept.technology_id) if c.id != concept.id and catalog.why(c.id)]
    if len(siblings) < 3:
        siblings += [c for c in db.scalars(select(Concept).where(Concept.technology_id != concept.technology_id)
                                           .order_by(Concept.id).limit(6)) if catalog.why(c.id)]
    options = [right, *[catalog.why(c.id) for c in siblings[:3]]]
    seed = int(hashlib.sha256(("why" + concept.id).encode()).hexdigest(), 16)
    rotation = seed % len(options)
    rotated = options[rotation:] + options[:rotation]
    return {"id": f"why.{concept.id}", "concept": concept.id, "type": "conceptual", "difficulty": concept.difficulty,
            "generated": True, "prompt": f"Why do we use '{concept.name}'?",
            "options": rotated, "answer": rotated.index(right), "explanation": right}


def _near_misses(out: str) -> list[str]:
    """Plausible wrong outputs: a number off by one, True/False swapped, lines in the wrong order, the last line
    missing. Each differs from the real output, which is fixed, so only one option is right."""
    lines = out.split("\n")
    found: list[str] = []
    m = re.search(r"-?\d+", out)
    if m:
        n = int(m.group())
        found.append(out[:m.start()] + str(n + 1) + out[m.end():])
    if re.search(r"\b(True|False|true|false)\b", out):
        swap = {"True": "False", "False": "True", "true": "false", "false": "true"}
        found.append(re.sub(r"\b(True|False|true|false)\b", lambda x: swap[x.group()], out, count=1))
    if len(lines) >= 2 and lines[0] != lines[-1]:
        found.append("\n".join([lines[-1], *lines[1:-1], lines[0]]))
    if len(lines) >= 2:
        found.append("\n".join(lines[:-1]))
    nums = list(re.finditer(r"-?\d+", out))
    if len(nums) >= 2:
        k = nums[-1]
        found.append(out[:k.start()] + str(int(k.group()) - 1) + out[k.end():])
    return found


def output_items(concept_id: str) -> list[dict]:
    """"What does this code print?" questions from the topic's lesson examples. The right answer is the example's
    recorded output (each was run when the lesson was written); the wrong ones are outputs of the other examples."""
    content = catalog.lesson_content(concept_id)
    if not content:
        return []
    examples = [(i, s) for i, s in enumerate(content["sections"]) if s.get("code") and s.get("output")]
    outputs = {i: "\n".join(s["output"]) if isinstance(s["output"], list) else str(s["output"]) for i, s in examples}
    lang = content.get("language", "")
    items = []
    for i, sec in examples:
        right = outputs[i]
        wrong = [o for o in _near_misses(right) if o != right]
        wrong += [o for j, o in outputs.items() if j != i and o != right]  # other examples only if needed
        wrong = list(dict.fromkeys(wrong))[:3]
        if len(wrong) < 2:
            continue
        options = [right, *wrong]
        seed = int(hashlib.sha256(f"out{concept_id}{i}".encode()).hexdigest(), 16)
        rotation = seed % len(options)
        rotated = options[rotation:] + options[:rotation]
        code = "\n".join(sec["code"]) if isinstance(sec["code"], list) else str(sec["code"])
        items.append({"id": f"out.{concept_id}.{i}", "concept": concept_id, "type": "output", "difficulty": 1,
                      "generated": True, "prompt": f"What does this code print?\n\n```{lang}\n{code}\n```",
                      "options": rotated, "answer": rotated.index(right),
                      "explanation": f"It prints:\n{right}\n(from the lesson step \"{sec.get('heading', '')}\")"})
    return items


def quiz_pool(db: Session, concept: Concept) -> list[dict]:
    """Every practice-quiz question for a topic: authored ones, "why do we use it", and "what does this code
    print" from the lesson. The generated description question is added only when there would be fewer than 3."""
    pool = list(catalog.questions_for(concept.id))
    w = why_item(db, concept)
    if w:
        pool.append(w)
    pool += output_items(concept.id)
    if len(pool) < 3:
        pool.append(generate_item(db, concept))
    return pool


def item_for(db: Session, concept_id: str, exclude: set[str] = frozenset(), target: int | None = None) -> dict:
    """An unused item for the concept; with a target difficulty, the authored item closest to it."""
    pool = [q for q in catalog.questions_for(concept_id) if q["id"] not in exclude]
    if pool:
        if target is None:
            return pool[0]
        return min(pool, key=lambda q: (abs(int(q.get("difficulty", 2)) - target), pool.index(q)))
    gen = generate_item(db, catalog.get_concept(db, concept_id))
    if gen["id"] in exclude:
        raise NotFound("No more items for this concept")
    return gen


CODE_PREFIX = "code."


def diagnostic_problems(tech_id: str) -> list[dict]:
    return [p for p in catalog.problems() if p["tech"] == tech_id and p["pool"] == "diagnostic"
            and question_format.passes(p)]


def coding_item(problem: dict) -> dict:
    return {"id": CODE_PREFIX + problem["id"], "concept": problem["concepts"][0], "type": "coding",
            "difficulty": problem["difficulty"], "prompt": problem["statement"], "options": [],
            "title": problem["title"], "language": problem["language"], "starter": problem["starter"],
            "examples": [{"input": t["input"], "output": t["output"]} for t in problem["tests"] if not t.get("hidden")],
            "input_format": problem.get("input_format", ""), "output_format": problem.get("output_format", ""),
            "constraints": problem.get("constraints", []),
            "spec": question_format.spec(problem),
            "hidden_tests": sum(1 for t in problem["tests"] if t.get("hidden")),
            "problem": problem}


def get_item(db: Session, qid: str) -> dict:
    if qid.startswith(CODE_PREFIX):
        p = catalog.problem(qid[len(CODE_PREFIX):])
        if p["pool"] != "diagnostic":
            raise NotFound(f"Unknown diagnostic item {qid}")
        return coding_item(p)
    if qid.startswith("bank."):
        from app.core import question_bank
        return question_bank.get(db, qid)
    if qid.startswith("gen."):
        return generate_item(db, catalog.get_concept(db, qid[4:]))
    if qid.startswith("out."):
        for item in output_items(qid[4:qid.rindex(".")]):
            if item["id"] == qid:
                return item
        raise NotFound(f"Unknown item {qid}")
    if qid.startswith("why."):
        item = why_item(db, catalog.get_concept(db, qid[4:]))
        if item is None:
            raise NotFound(f"Unknown item {qid}")
        return item
    return catalog.question(qid)


def public_item(q: dict) -> dict:
    out = {k: q[k] for k in ("id", "concept", "type", "difficulty", "prompt", "options")} | {
        "generated": bool(q.get("generated"))}
    if q["type"] == "coding":  # hidden tests stay on the server (only their number is shown)
        out |= {k: q[k] for k in ("title", "language", "starter", "examples", "input_format", "output_format",
                                  "constraints", "hidden_tests")}
    return out


LEVEL_NAMES = {1: "Beginner", 2: "Intermediate", 3: "Advanced"}
CLAIM_NAMES = {0: "New to it", 1: "Beginner", 2: "Intermediate", 3: "Advanced"}


# ---------- diagnostic ----------

def start_diagnostic(db: Session, user: User, goal: LearningGoal) -> AssessmentSession:
    levels, concepts = goal_requirements(db, goal)
    claims = claimed_levels(db, user.id)
    g = kg.graph(db)
    by_tech: dict[str, list[str]] = {}
    for c in concepts:
        by_tech.setdefault(g.nodes[f"concept:{c}"]["tech"], []).append(c)
    queue = {}
    for tech, cs in sorted(by_tech.items()):
        claim = claims.get(tech, 0)
        start = 3 if claim >= 3 else 2 if claim == 2 else 1
        queue[tech] = {"concepts": sorted(cs, key=lambda c: (g.nodes[f"concept:{c}"]["difficulty"], c)),
                       "difficulty": start, "asked": 0, "done": False, "claimed_level": claim}
    s = AssessmentSession(user_id=user.id, goal_id=goal.id, kind="diagnostic",
                          state={"queue": queue, "asked_items": [], "asked_concepts": [], "pending": None,
                                 "order": sorted(queue), "turn": 0, "answers": [], "coded": []})
    db.add(s)
    db.flush()
    _advance(db, s)
    return s


def _advance(db: Session, s: AssessmentSession) -> None:
    """Choose the next diagnostic item (round robin across technologies)."""
    st = dict(s.state)
    g = kg.graph(db)
    order = st["order"]
    for _ in range(len(order)):
        tech = order[st["turn"] % len(order)]
        st["turn"] += 1
        q = st["queue"][tech]
        if q["done"]:
            continue
        candidates = [c for c in q["concepts"] if c not in st["asked_concepts"] and not _has_direct_evidence(st, c)]
        if q["asked"] >= policy.DIAGNOSTIC_MAX_ITEMS_PER_TECH or not candidates:
            q["done"] = True
            continue
        target = q["difficulty"]
        problem = _coding_problem(st, tech, q, candidates)
        if problem is not None:
            st["coded"] = [*st.get("coded", []), tech]
            st["pending"] = {"item_id": CODE_PREFIX + problem["id"], "tech": tech, "concept": problem["concepts"][0]}
            s.state = st
            return
        concept = min(candidates, key=lambda c: (abs(g.nodes[f"concept:{c}"]["difficulty"] - target), c))
        item = item_for(db, concept, set(st["asked_items"]), target)
        st["pending"] = {"item_id": item["id"], "tech": tech, "concept": concept}
        s.state = st
        return
    st["pending"] = None
    s.state = st


def _coding_problem(st: dict, tech: str, q: dict, candidates: list[str]) -> dict | None:
    """The coding item for this technology, once, at the policy position, aimed at the current difficulty."""
    if q["asked"] < policy.DIAGNOSTIC_CODING_ITEM_AT or tech in st.get("coded", []):
        return None
    if q.get("claimed_level", 0) == 0 and not any(a["correct"] for a in st["answers"] if a.get("tech") == tech):
        return None  # someone new to the technology writes code only after showing they know some of it
    options = [p for p in diagnostic_problems(tech) if p["concepts"][0] in candidates]
    if not options:
        return None
    return min(options, key=lambda p: (abs(p["difficulty"] - q["difficulty"]), p["id"]))


def _has_direct_evidence(st: dict, concept: str) -> bool:
    return any(a["concept"] == concept for a in st["answers"])


def current_item(db: Session, s: AssessmentSession) -> dict | None:
    p = s.state.get("pending")
    if not p:
        return None
    q = s.state["queue"][p["tech"]]
    tech = db.get(Technology, p["tech"])
    concept = db.get(Concept, p["concept"])
    return public_item(get_item(db, p["item_id"])) | {
        "tech": p["tech"], "tech_name": tech.name if tech else p["tech"],
        "concept_name": concept.name if concept else p["concept"],
        "level": LEVEL_NAMES.get(q["difficulty"], "Beginner"),
        "claimed": CLAIM_NAMES.get(q.get("claimed_level", 0), "New to it")}


def answer_diagnostic(db: Session, user: User, s: AssessmentSession, item_id: str, choice: int | None = None,
                      code: str | None = None, runner: CodeRunner | None = None, skip: bool = False) -> dict:
    """Answer the current item. skip=True means "I haven't learned this yet": no guessing, it counts as not known."""
    if s.user_id != user.id:
        raise Forbidden("Not your assessment")
    if s.kind != "diagnostic" or s.status != "open":
        raise Conflict("This diagnostic is not open")
    st = dict(s.state)
    p = st.get("pending")
    if not p or p["item_id"] != item_id:
        raise Invalid("Answer the current question")
    item = get_item(db, item_id)
    run = None
    if skip:
        concepts = [p["concept"]]
        correct = False
        ev = xapi.record(db, user_id=user.id, verb="answered", source="diagnostic", concept_id=p["concept"],
                         technology_id=p["tech"], score=0.0,
                         detail={"item_id": item_id, "type": item["type"], "skipped": True})
    elif item["type"] == "coding":
        if code is None or runner is None:
            raise Invalid("Submit code for this question")
        result = run_tests(runner, item["problem"], code, include_hidden=True)
        score = result.passed / result.total if result.total else 0.0
        correct = result.total > 0 and result.passed == result.total
        run = result.public()
        concepts = item["problem"]["concepts"]
        ev = None
        for c in concepts:  # the problem's main concept first: inferred prerequisites point at its evidence
            e = xapi.record(db, user_id=user.id, verb="submitted", source="diagnostic", concept_id=c,
                            technology_id=p["tech"], score=score,
                            detail={"item_id": item_id, "type": "coding", "passed": result.passed,
                                    "total": result.total})
            ev = ev or e
    else:
        if choice is None:
            raise Invalid("Choose an option")
        concepts = [p["concept"]]
        correct = int(choice) == int(item["answer"])
        ev = xapi.record(db, user_id=user.id, verb="answered", source="diagnostic", concept_id=p["concept"],
                         technology_id=p["tech"], score=1.0 if correct else 0.0,
                         detail={"item_id": item_id, "choice": choice, "type": item["type"],
                                 "generated": bool(item.get("generated"))})
    touched = set(concepts)
    if correct:
        g = kg.graph(db)
        for pre in kg.all_prereqs(g, p["concept"]):
            has = db.scalar(select(Evidence.id).where(Evidence.user_id == user.id, Evidence.concept_id == pre).limit(1))
            if has is None:
                xapi.record(db, user_id=user.id, verb="answered", source="diagnostic_inferred", concept_id=pre,
                            score=1.0, detail={"inferred_from": p["concept"], "evidence_id": ev.id})
                touched.add(pre)
    for c in touched:
        mastery.recompute(db, user.id, c)
    q = st["queue"][p["tech"]]
    q["asked"] += 1
    q["difficulty"] = min(3, q["difficulty"] + 1) if correct else max(1, q["difficulty"] - 1)
    st["asked_items"] = [*st["asked_items"], item_id]
    st["asked_concepts"] = [*st["asked_concepts"], *[c for c in concepts if c not in st["asked_concepts"]]]
    st["answers"] = [*st["answers"], *({"item_id": item_id, "concept": c, "correct": correct, "tech": p["tech"],
                                         "skipped": skip} for c in concepts[:1])]
    s.state = st
    _advance(db, s)
    feedback = {"correct": correct, "skipped": skip, "explanation": item.get("explanation", "")}
    if skip:
        feedback["explanation"] = "No problem. This topic goes on your roadmap, and the next question is a little easier."
    if run is not None:
        feedback |= {"run": run, "explanation": f"{run['passed']} of {run['total']} tests passed"
                     + (" (including hidden tests)." if correct else ". Hidden tests are not shown.")}
    if s.state["pending"] is None:
        s.status = "completed"
        s.completed_at = utcnow()
        s.result = diagnostic_summary(db, s)
        db.flush()
        return {"feedback": feedback, "done": True, "result": s.result}
    db.flush()
    return {"feedback": feedback, "done": False, "next": current_item(db, s), "progress": progress(s)}


def progress(s: AssessmentSession) -> dict:
    q = s.state["queue"]
    total = sum(min(policy.DIAGNOSTIC_MAX_ITEMS_PER_TECH, len(v["concepts"])) for v in q.values())
    return {"answered": len(s.state["answers"]), "max_items": total}


def diagnostic_summary(db: Session, s: AssessmentSession) -> dict:
    answers = s.state["answers"]
    m = mastery.mastery_map(db, s.user_id)
    _, concepts = goal_requirements(db, db.get(LearningGoal, s.goal_id))
    buckets = {"mastered": [], "partial": [], "not_understood": [], "not_assessed": []}
    for c in sorted(concepts):
        row = m.get(c)
        buckets["not_assessed" if row is None or row.state == "unknown" else row.state].append(c)
    return {"answered": len(answers), "correct": sum(a["correct"] for a in answers),
            "score": round(sum(a["correct"] for a in answers) / len(answers), 3) if answers else 0.0,
            "concepts": buckets,
            "names": {c: (db.get(Concept, c).name if db.get(Concept, c) else c) for c in concepts}}


# ---------- code quality ----------

def quality_checks(language: str, code: str) -> dict:
    checks: dict[str, bool] = {}
    lines = code.splitlines()
    checks["reasonable_line_length"] = all(len(line) <= 120 for line in lines)
    if language == "python":
        try:
            tree = ast.parse(code)
        except SyntaxError:
            return {"score": 0.0, "checks": {"parses": False}}
        checks["parses"] = True
        checks["uses_functions"] = any(isinstance(n, ast.FunctionDef) for n in ast.walk(tree))
        checks["no_bare_except"] = not any(isinstance(n, ast.ExceptHandler) and n.type is None for n in ast.walk(tree))
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        checks["descriptive_names"] = sum(len(x) == 1 and x not in "ijknx_" for x in names) <= 1
    elif language == "java":
        # Methods other than main, real class structure, no swallowed exceptions, readable names.
        methods = re.findall(r"(?:public|private|protected|static|\s)+[\w<>\[\], ]+\s+(\w+)\s*\([^)]*\)\s*\{", code)
        checks["uses_methods"] = any(m != "main" for m in methods)
        checks["no_empty_catch"] = not re.search(r"catch\s*\([^)]*\)\s*\{\s*\}", code)
        names = re.findall(r"\b(?:int|long|double|float|boolean|char|String|var)\s+(\w+)\s*[=;:]", code)
        checks["descriptive_names"] = sum(len(x) == 1 and x not in "ijknx" for x in names) <= 1
    else:
        checks["uses_functions"] = bool(re.search(r"\bfunction\b|=>", code))
        checks["no_var"] = not re.search(r"\bvar\s", code)
        checks["uses_strict_equality"] = not re.search(r"[^=!]==[^=]", code)
    return {"score": round(sum(checks.values()) / len(checks), 3), "checks": checks}


# ---------- independent assessment ----------

def assessment_problems(tech_id: str) -> list[dict]:
    return [p for p in catalog.problems() if p["tech"] == tech_id and p["pool"] == "assessment"
            and question_format.passes(p)]


def start_independent(db: Session, user: User, tech_id: str) -> AssessmentSession:
    tech = catalog.get_technology(db, tech_id)
    problems = assessment_problems(tech_id)
    if not tech.executable_language or not problems:
        raise Invalid(f"Practical verification for {tech.name} is not available yet", code="not_verifiable_yet")
    existing = db.scalar(select(AssessmentSession).where(AssessmentSession.user_id == user.id,
                                                         AssessmentSession.kind == "independent",
                                                         AssessmentSession.status == "open"))
    if existing:
        return existing
    s = AssessmentSession(user_id=user.id, technology_id=tech_id, kind="independent",
                          state={"problems": [p["id"] for p in problems], "submissions": {}})
    db.add(s)
    db.flush()
    return s


def submit_independent(db: Session, user: User, s: AssessmentSession, problem_id: str, code: str,
                       runner: CodeRunner) -> dict:
    if s.user_id != user.id:
        raise Forbidden("Not your assessment")
    if s.kind != "independent" or s.status != "open":
        raise Conflict("This assessment is not open")
    if problem_id not in s.state["problems"]:
        raise Invalid("Problem is not part of this assessment")
    p = catalog.problem(problem_id)
    result = run_tests(runner, p, code, include_hidden=True)
    quality = quality_checks(p["language"], code)
    pass_ratio = result.passed / result.total if result.total else 0.0
    sub = Submission(user_id=user.id, session_id=s.id, problem_id=problem_id, language=p["language"], code=code,
                     passed=result.passed, total=result.total, mode="assessment",
                     result={"run": result.public(), "quality": quality,
                             "score": round(0.85 * pass_ratio + 0.15 * quality["score"], 3)})
    db.add(sub)
    db.flush()
    lock_row(db, s)  # a proctoring event or chatbot doubt saved meanwhile is kept, and this submission too
    if s.status != "open":
        raise Conflict("This assessment is not open")
    for c in p["concepts"]:
        xapi.record(db, user_id=user.id, verb="submitted", source="assessment", concept_id=c,
                    technology_id=p["tech"], score=pass_ratio, mode="assessment",
                    detail={"submission_id": sub.id, "problem_id": problem_id})
        mastery.recompute(db, user.id, c)
    st = dict(s.state)
    st["submissions"] = {**st["submissions"], problem_id: sub.id}
    s.state = st
    db.flush()
    return {"submission_id": sub.id, "run": result.public(), "quality": quality, "score": sub.result["score"]}


def run_independent(user: User, s: AssessmentSession, problem_id: str, code: str, runner: CodeRunner) -> dict:
    """Run the code against the visible examples only: compile errors, output and pass or fail per example.
    Nothing is saved or graded; Submit runs the hidden tests too."""
    if s.user_id != user.id:
        raise Forbidden("Not your assessment")
    if s.kind != "independent" or s.status != "open":
        raise Conflict("This assessment is not open")
    if problem_id not in s.state["problems"]:
        raise Invalid("Problem is not part of this assessment")
    return run_tests(runner, catalog.problem(problem_id), code, include_hidden=False).public()


def help_independent(db: Session, user: User, s: AssessmentSession, problem_id: str, message: str,
                     code: str | None, llm) -> dict:
    """The assessment's own chatbot. Allowed, but the attempt then becomes practice (see core/help_review.py)."""
    if s.user_id != user.id:
        raise Forbidden("Not your assessment")
    if s.status != "open":
        raise Conflict("This assessment is not open")
    if problem_id not in s.state["problems"]:
        raise Invalid("Problem is not part of this assessment")
    p = catalog.problem(problem_id)
    return help_review.ask(db, user, s, item_id=problem_id, concept_id=p["concepts"][0],
                           question={"prompt": p["statement"], "title": p["title"]}, message=message, llm=llm,
                           code=code)


def finish_independent(db: Session, user: User, s: AssessmentSession, llm=None) -> dict:
    if s.user_id != user.id:
        raise Forbidden("Not your assessment")
    lock_row(db, s)  # a submission still being saved finishes first
    if s.status != "open":
        raise Conflict("Assessment already finished")
    subs = {pid: db.get(Submission, sid) for pid, sid in s.state["submissions"].items()}
    if not subs:
        raise Invalid("Submit at least one solution before finishing")
    scores = [subs[pid].result["score"] if pid in subs else 0.0 for pid in s.state["problems"]]
    best = max(subs.values(), key=lambda x: (x.result["score"], len(x.code)))
    s.status = "completed"
    s.completed_at = utcnow()
    score = round(sum(scores) / len(scores), 3)
    s.result = {"score": score, "per_problem": dict(zip(s.state["problems"], scores)),
                "viva_submission_id": best.id, "counted": not help_review.doubts(s)}
    if not s.result["counted"]:
        # the chatbot was used: no viva and no verification; analyse the doubts and re-teach before a retake
        tech = catalog.get_technology(db, s.technology_id)
        asked = {d["item_id"] for d in help_review.doubts(s)}
        results = [{"concept_id": c, "score": sc, "helped": pid in asked} for pid, sc in zip(s.state["problems"], scores)
                   for c in catalog.problem(pid)["concepts"]]
        s.result = {**s.result, **help_review.review(db, llm, title=f"Independent assessment: {tech.name}",
                                                     results=results, doubt_list=help_review.doubts(s),
                                                     score=score, pass_mark=policy.LEVEL_THRESHOLDS[-1][0])}
    db.flush()
    return s.result


# ---------- proctoring (integrity log) ----------

INTEGRITY_KINDS = ("fullscreen_exit", "tab_hidden", "window_blur", "copy_blocked", "paste_blocked", "cut_blocked",
                   "context_menu_blocked", "drop_blocked", "fullscreen_unavailable")
INTEGRITY_LIMIT = 500


def record_integrity(db: Session, user: User, s: AssessmentSession, kind: str, phase: str) -> dict:
    """Log a proctoring event. Browsers cannot stop someone switching tabs, so the client detects it and the
    server keeps the record; the count is shown with the verification result for reviewers to judge."""
    if s.user_id != user.id:
        raise Forbidden("Not your assessment")
    if kind not in INTEGRITY_KINDS:
        raise Invalid(f"Unknown integrity event: {kind}")
    lock_row(db, s)
    log = list(s.state.get("integrity", []))
    if len(log) < INTEGRITY_LIMIT:
        log.append({"kind": kind, "phase": phase, "at": utcnow().isoformat()})
    s.state = {**s.state, "integrity": log}
    db.flush()
    return integrity_summary(s)


def integrity_summary(s: AssessmentSession) -> dict:
    log = s.state.get("integrity", [])
    counts: dict[str, int] = {}
    for e in log:
        counts[e["kind"]] = counts.get(e["kind"], 0) + 1
    left = counts.get("fullscreen_exit", 0) + counts.get("tab_hidden", 0) + counts.get("window_blur", 0)
    return {"total": len(log), "counts": counts, "left_assessment": left, "flagged": left >= 3}
