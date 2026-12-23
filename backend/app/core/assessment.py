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
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import catalog, help_review, mastery, policy, question_format, xapi
from app.core import knowledge_graph as kg
from app.core import exercism, projects
from app.core.code_runner import CodeRunner, run_tests
from app.core.errors import Conflict, Forbidden, Invalid, NotFound
from app.core.profiling import claimed_levels, goal_requirements
from app.db.locks import lock_row
from app.db.models import AssessmentSession, Concept, Evidence, LearningGoal, Submission, Technology, User, utcnow


# ---------- item bank ----------

def _sentences(text: str) -> list[str]:
    return [p.strip().rstrip(".") + "." for p in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if len(p.strip()) > 20]


def generate_item(db: Session, concept: Concept) -> dict | None:
    """Generated conceptual item for concepts without authored questions: pick the statement that is true about
    this concept among statements about the OTHER topics of the same technology (never another technology, which
    made the answer obvious: a Linux question offering Selenium facts). None when the technology doesn't have
    enough other material for at least two wrong options; that topic then gets no generated question."""
    right_sentences = _sentences(concept.notes)
    if not right_sentences:
        return None
    right = right_sentences[0]
    own = set(right_sentences) | set(_sentences(catalog.why(concept.id) or ""))  # all true about this topic
    siblings = [c for c in catalog.concepts_of(db, concept.technology_id) if c.id != concept.id]
    # statements about the other topics of the technology: their notes first, then their "why we use it" texts
    pools = [_sentences(c.notes) + _sentences(catalog.why(c.id) or "") for c in siblings]
    distractors: list[str] = []
    for depth in range(max((len(p) for p in pools), default=0)):
        for p in pools:
            if depth < len(p) and p[depth] not in own and p[depth] not in distractors:
                distractors.append(p[depth])
    if len(distractors) < 2:
        return None
    options = [right, *distractors[:3]]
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
    if len(pool) < 3 and (gen := generate_item(db, concept)) is not None:
        pool.append(gen)
    return pool


def item_for(db: Session, concept_id: str, exclude: set[str] = frozenset(), target: int | None = None) -> dict:
    """An unused item for the concept; with a target difficulty, the authored item closest to it."""
    pool = [q for q in catalog.questions_for(concept_id) if q["id"] not in exclude]
    if pool:
        if target is None:
            return pool[0]
        return min(pool, key=lambda q: (abs(int(q.get("difficulty", 2)) - target), pool.index(q)))
    gen = generate_item(db, catalog.get_concept(db, concept_id))
    if gen is None or gen["id"] in exclude:
        raise NotFound("No more items for this concept")
    return gen


CODE_PREFIX = "code."


def diagnostic_problems(tech_id: str) -> list[dict]:
    """Return the catalog coding problems used in the diagnostic for a technology (only ones that pass the
    question-format check).
    """
    return [p for p in catalog.problems() if p["tech"] == tech_id and p["pool"] == "diagnostic"
            and question_format.passes(p)]


def coding_item(problem: dict) -> dict:
    """Turn a catalog problem into a diagnostic coding item (visible examples, format, constraints, number of hidden
    tests).
    """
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
    """Load a diagnostic item by id: a coding problem, a question-bank question, a generated question or an authored
    question.
    """
    if qid.startswith(CODE_PREFIX):
        p = catalog.problem(qid[len(CODE_PREFIX):])
        if p["pool"] != "diagnostic":
            raise NotFound(f"Unknown diagnostic item {qid}")
        return coding_item(p)
    if qid.startswith("bank."):
        from app.core import question_bank
        return question_bank.get(db, qid)
    if qid.startswith("gen."):
        item = generate_item(db, catalog.get_concept(db, qid[4:]))
        if item is None:
            raise NotFound(f"Unknown item {qid}")
        return item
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
    """Return the parts of an item that may be sent to the learner; answers and hidden tests stay on the server."""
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
    """Start the adaptive diagnostic for a goal: one queue per technology, ordered by concept difficulty and starting at
    the learner's self-rated level.
    """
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
        # the topic nearest the target difficulty that has a question; a topic without one is skipped
        item = concept = None
        for c in sorted(candidates, key=lambda c: (abs(g.nodes[f"concept:{c}"]["difficulty"] - target), c)):
            try:
                item, concept = item_for(db, c, set(st["asked_items"]), target), c
                break
            except NotFound:
                continue
        if item is None:
            q["done"] = True
            continue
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
    """Return the item the learner should answer now, with technology, concept, current level and claimed level, or None
    when done.
    """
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
    """Return how many diagnostic items are answered out of the maximum for this session."""
    q = s.state["queue"]
    total = sum(min(policy.DIAGNOSTIC_MAX_ITEMS_PER_TECH, len(v["concepts"])) for v in q.values())
    return {"answered": len(s.state["answers"]), "max_items": total}


def diagnostic_summary(db: Session, s: AssessmentSession) -> dict:
    """Summarise a finished diagnostic: score and the goal's concepts grouped as mastered, partial, not understood or
    not assessed.
    """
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
    """Run simple code-quality checks (parses, uses functions, no bare except, sensible names and line lengths) and
    return a score with the individual checks.
    """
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

def session_problem(s: AssessmentSession, problem_id: str) -> dict:
    """A problem of this attempt: the Exercism problem or stack project kept with it, or (older attempts) one from
    problems.json."""
    st = s.state or {}
    kept = {**st.get("exercism", {}), **st.get("projects", {})}
    return kept[problem_id] if problem_id in kept else catalog.problem(problem_id)


def problem_for_submission(db: Session, sub: Submission) -> dict:
    """Return the problem a submission answered: the one kept with its assessment session, or the catalog problem."""
    s = db.get(AssessmentSession, sub.session_id) if sub.session_id else None
    return session_problem(s, sub.problem_id) if s is not None else catalog.problem(sub.problem_id)


def _run(runner: CodeRunner, problem: dict, code: str, include_hidden: bool):
    if problem.get("source") == "exercism":
        return exercism.run_tests(runner, problem, code, include_hidden=include_hidden)
    if problem.get("source") == "project":
        return projects.run_tests(runner, problem, code, include_hidden=include_hidden)
    return run_tests(runner, problem, code, include_hidden=include_hidden)


def _quality(problem: dict, code: str) -> dict:
    """Code quality for the score. A project's files are checked together, without their file marker lines;
    SQL and HTML have no code checks beyond every file being written and readable."""
    if problem.get("source") != "project":
        return quality_checks(problem["language"], code)
    files = projects.split_files(code, problem)
    own = {f["name"]: files.get(f["name"], "") for f in problem["files"] if not f.get("readonly")}
    if problem["language"] in ("python", "javascript"):
        return quality_checks(problem["language"], "\n\n".join(own.values()))
    starters = {f["name"]: f["starter"] for f in problem["files"]}
    checks = {"every_file_written": all(t.strip() and t.strip() != starters.get(n, "").strip() for n, t in own.items()),
              "reasonable_line_length": all(len(line) <= 160 for t in own.values() for line in t.splitlines())}
    return {"score": round(sum(checks.values()) / len(checks), 3), "checks": checks}


def _seen_slugs(db: Session, user: User, tech_id: str) -> list[str]:
    """Exercism problems and stack projects this learner already had for the technology, oldest first (never
    repeated if avoidable)."""
    out: list[str] = []
    for old in db.scalars(select(AssessmentSession).where(AssessmentSession.user_id == user.id,
                                                          AssessmentSession.kind == "independent",
                                                          AssessmentSession.technology_id == tech_id)
                          .order_by(AssessmentSession.id)):
        st = old.state or {}
        for p in [*st.get("exercism", {}).values(), *st.get("projects", {}).values()]:
            if p.get("slug") in out:
                out.remove(p["slug"])
            out.append(p["slug"])
    return out


def start_independent(db: Session, user: User, tech_id: str, runner: CodeRunner | None = None) -> AssessmentSession:
    """Three problems for this attempt (easy, medium, hard), none the learner had before, each verified by running
    its reference solution through our runner: Exercism problems for a language (core/exercism.py), or for a stack
    three projects that build an application until every test passes (core/projects)."""
    tech = catalog.get_technology(db, tech_id)
    stack = projects.available(tech_id)
    if not stack and (not tech.executable_language or not exercism.available(tech_id)):
        raise Invalid(f"Practical verification for {tech.name} is not available yet", code="not_verifiable_yet")
    existing = db.scalar(select(AssessmentSession).where(AssessmentSession.user_id == user.id,
                                                         AssessmentSession.kind == "independent",
                                                         AssessmentSession.status == "open"))
    if existing:
        return existing
    from app.core import roadmap as roadmaps
    roadmaps.require_assessment_ready(db, user, tech_id)  # learn first: the roadmap's topics and checkpoints
    if runner is None:
        from app.core.code_runner import default_runner
        runner = default_runner()
    chooser = projects.choose if stack else exercism.choose
    choice = chooser(runner, tech_id, _seen_slugs(db, user, tech_id))
    kept = {p["id"]: {k: v for k, v in p.items() if k != "reference"} for p in choice.problems}  # never sent out
    s = AssessmentSession(user_id=user.id, technology_id=tech_id, kind="independent",
                          state={"problems": list(kept), "projects" if stack else "exercism": kept, "submissions": {},
                                 "notes": choice.notes})
    db.add(s)
    db.flush()
    return s


def submit_independent(db: Session, user: User, s: AssessmentSession, problem_id: str, code: str,
                       runner: CodeRunner) -> dict:
    """Grade a solution in an open independent assessment against all tests (hidden ones too), score its quality and
    store the submission.
    """
    if s.user_id != user.id:
        raise Forbidden("Not your assessment")
    if s.kind != "independent" or s.status != "open":
        raise Conflict("This assessment is not open")
    if problem_id not in s.state["problems"]:
        raise Invalid("Problem is not part of this assessment")
    p = session_problem(s, problem_id)
    result = _run(runner, p, code, include_hidden=True)
    quality = _quality(p, code)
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


MAX_CUSTOM_INPUTS = 5
MAX_CUSTOM_INPUT_CHARS = 10_000


def run_independent(user: User, s: AssessmentSession, problem_id: str, code: str, runner: CodeRunner,
                    inputs: list[str] | None = None) -> dict:
    """Run the code against the visible examples only: compile errors, output and pass or fail per example.
    With `inputs`, run it on those inputs instead (the learner's own test cases): an input equal to an example's
    is checked against that example's output, any other input only shows what the program printed.
    Nothing is saved or graded; Submit runs the hidden tests too."""
    if s.user_id != user.id:
        raise Forbidden("Not your assessment")
    if s.kind != "independent" or s.status != "open":
        raise Conflict("This assessment is not open")
    if problem_id not in s.state["problems"]:
        raise Invalid("Problem is not part of this assessment")
    return run_problem(runner, session_problem(s, problem_id), code, inputs)


def run_problem(runner: CodeRunner, problem: dict, code: str, inputs: list[str] | None = None) -> dict:
    """Run on the visible examples, or on the learner's own inputs (see run_independent). Shared with the
    coding question of a section checkpoint."""
    if inputs and problem.get("source") != "project":  # a project runs its visible tests: it has no own inputs
        if len(inputs) > MAX_CUSTOM_INPUTS or any(len(i) > MAX_CUSTOM_INPUT_CHARS for i in inputs):
            raise Invalid(f"Run at most {MAX_CUSTOM_INPUTS} test cases of up to {MAX_CUSTOM_INPUT_CHARS} characters each")
        if problem.get("source") == "exercism":
            samples = {t["input"].strip(): t for t in problem["tests"] if not t.get("hidden")}
            cases = []
            for text in inputs:
                c = exercism.parse_input(problem, text)
                match = samples.get(c["input"].strip())
                cases.append({**c, "expected": match["expected"]} if match else c)  # own input: no expected value
            return exercism.run_cases(runner, problem, code, cases).public()
        examples = {t["input"].strip(): t["output"] for t in problem["tests"] if not t.get("hidden")}
        problem = {**problem, "tests": [{"input": i, "output": examples.get(i.strip())} for i in inputs]}
    return _run(runner, problem, code, include_hidden=False).public()


def help_independent(db: Session, user: User, s: AssessmentSession, problem_id: str, message: str,
                     code: str | None, llm) -> dict:
    """The assessment's own chatbot. Allowed, but the attempt then becomes practice (see core/help_review.py)."""
    if s.user_id != user.id:
        raise Forbidden("Not your assessment")
    if s.status != "open":
        raise Conflict("This assessment is not open")
    if problem_id not in s.state["problems"]:
        raise Invalid("Problem is not part of this assessment")
    p = session_problem(s, problem_id)
    return help_review.ask(db, user, s, item_id=problem_id, concept_id=p["concepts"][0],
                           question={"prompt": p["statement"], "title": p["title"]}, message=message, llm=llm,
                           code=code)


def finish_independent(db: Session, user: User, s: AssessmentSession, llm=None) -> dict:
    """Finish the learner's independent assessment: requires at least one submission, records the result and prepares
    the viva for the best solution.
    """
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
                   for c in session_problem(s, pid)["concepts"]]
        s.result = {**s.result, **help_review.review(db, llm, title=f"Independent assessment: {tech.name}",
                                                     results=results, doubt_list=help_review.doubts(s),
                                                     score=score, pass_mark=policy.LEVEL_THRESHOLDS[-1][0])}
    db.flush()
    return s.result


# ---------- proctoring (integrity log) ----------

INTEGRITY_KINDS = ("fullscreen_exit", "tab_hidden", "window_blur", "copy_blocked", "paste_blocked", "cut_blocked",
                   "context_menu_blocked", "drop_blocked", "fullscreen_unavailable")
INTEGRITY_LIMIT = 500
LEAVE_KINDS = ("fullscreen_exit", "tab_hidden", "window_blur")
LEAVE_LIMIT = 2  # leaving the independent assessment (or a section checkpoint) this many times ends it


def _leave_phase(s: AssessmentSession) -> str:
    """The phase whose leaving counts: the test itself (a topic check's events are all phase "check")."""
    return "check" if s.kind == "topic_check" else "assessment"


def record_integrity(db: Session, user: User, s: AssessmentSession, kind: str, phase: str,
                     on_limit: Callable[[], None] | None = None) -> dict:
    """Log a proctoring event. Browsers cannot stop someone switching tabs, so the client detects it and the
    server keeps the record; the count is shown with the verification result for reviewers to judge.
    Leaving LEAVE_LIMIT times ends an independent assessment here; for a section checkpoint the caller passes
    `on_limit`, which ends it."""
    if s.user_id != user.id:
        raise Forbidden("Not your assessment")
    if kind not in INTEGRITY_KINDS:
        raise Invalid(f"Unknown integrity event: {kind}")
    lock_row(db, s)
    log = list(s.state.get("integrity", []))
    if len(log) < INTEGRITY_LIMIT:
        log.append({"kind": kind, "phase": phase, "at": utcnow().isoformat()})
    s.state = {**s.state, "integrity": log}
    if s.status == "open" and phase == _leave_phase(s) and _left_in_assessment(s) >= LEAVE_LIMIT:
        if phase == "assessment":
            _end_for_leaving(db, s)
        elif on_limit is not None:
            on_limit()
    db.flush()
    return integrity_summary(s)


def _left_in_assessment(s: AssessmentSession) -> int:
    phase = _leave_phase(s)
    return sum(1 for e in s.state.get("integrity", []) if e["kind"] in LEAVE_KINDS and e.get("phase") == phase)


def _end_for_leaving(db: Session, s: AssessmentSession) -> None:
    """The learner left the test LEAVE_LIMIT times: the attempt ends here, does not count and gets no viva.
    Problems already submitted keep their score so the learner can see where they stood."""
    subs = {pid: db.get(Submission, sid) for pid, sid in s.state.get("submissions", {}).items()}
    scores = [float(subs[pid].result["score"]) if subs.get(pid) else 0.0 for pid in s.state["problems"]]
    s.status = "completed"
    s.completed_at = utcnow()
    s.result = {"score": round(sum(scores) / len(scores), 3) if scores else 0.0,
                "per_problem": dict(zip(s.state["problems"], scores)), "viva_submission_id": None,
                "counted": False, "ended": "left_limit"}


def integrity_summary(s: AssessmentSession) -> dict:
    """Summarise proctoring events for an assessment: counts per kind, times the learner left, whether it is flagged or
    was ended.
    """
    log = s.state.get("integrity", [])
    counts: dict[str, int] = {}
    for e in log:
        counts[e["kind"]] = counts.get(e["kind"], 0) + 1
    left = counts.get("fullscreen_exit", 0) + counts.get("tab_hidden", 0) + counts.get("window_blur", 0)
    return {"total": len(log), "counts": counts, "left_assessment": left, "flagged": left >= 3,
            "left_in_assessment": _left_in_assessment(s), "leave_limit": LEAVE_LIMIT,
            "ended": bool(s.result and s.result.get("ended"))}
