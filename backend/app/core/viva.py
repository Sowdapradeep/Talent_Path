"""C13 Code-specific viva engine.

1. Parse the learner's own submission (Python AST; JavaScript by pattern).
2. Plan questions about the constructs actually used (dictionary, recursion, loops,
   sorting, error handling, classes, comprehensions) plus walkthrough, complexity
   and edge cases.
3. Score each answer against a rubric of key ideas (meaning, not accent or
   wording style); ask a simpler probe on a weak answer and a deeper follow-up on
   a strong one."""
from __future__ import annotations

import ast
import re

from sqlalchemy.orm import Session

from sqlalchemy import select

from app.core import catalog, mastery, policy, viva_plan, xapi
from app.core.errors import Conflict, Forbidden, Invalid
from app.db.models import AssessmentSession, Concept, Escalation, Submission, User, VivaSession

MAX_TURNS = viva_plan.PLANNED + 5  # 15 planned questions and at most 5 follow-ups
MAX_FOLLOWUPS = 5
MAX_RETAKES = 3  # then a mentor reviews

TEMPLATES: dict[str, dict] = {
    "dict": {
        "concept": "dicts",
        "ask": "In {where} you used a dictionary. Why did you choose a dictionary instead of a list?",
        "rubric": [["key"], ["lookup", "look up", "access", "find", "search", "retrieve"], ["o(1)", "constant", "fast", "quick", "hash"]],
        "probe": ("What happens if your code reads a key that is not in the dictionary, and how does your solution avoid that?",
                  [["keyerror", "error", "exception", "crash"], ["get", " in ", "default", "check", "exists", "setdefault"]]),
        "deeper": ("Could you solve this without a dictionary? What would the time complexity become?",
                   [["list", "array", "sort", "pairs"], ["o(n^2)", "n squared", "n^2", "quadratic", "slower", "n log n", "nlogn"]]),
    },
    "recursion": {
        "concept": "recursion",
        "ask": "{where} calls itself. What is its base case, and why is the base case needed?",
        "rubric": [["base case", "base", "stop", "terminat", "end"], ["empty", "zero", "0", "1", "single", "smallest", "no more", "not a list", "integer"]],
        "probe": ("What would happen if the base case were missing?",
                  [["infinite", "forever", "never stop", "recursionerror", "stack overflow", "maximum recursion", "crash"]]),
        "deeper": ("How deep can recursion go in Python, and how could you rewrite this iteratively?",
                   [["1000", "limit", "recursion limit", "stack"], ["loop", "iterative", "explicit stack", "while", "queue"]]),
    },
    "nested_loops": {
        "concept": "control-flow",
        "ask": "Your solution has a loop inside another loop. What is the time complexity of that part?",
        "rubric": [["o(n^2)", "n squared", "n^2", "quadratic", "n*m", "n times m", "o(n*m)"]],
        "probe": ("If the input doubles in size, roughly how much longer does the nested part take?",
                  [["four", "4", "quadruple", "squared"]]),
        "deeper": ("How could you remove the inner loop?",
                   [["dict", "set", "hash", "map", "sort", "precompute"]]),
    },
    "sorting": {
        "concept": "lists",
        "ask": "Your code sorts data. Why is sorting needed here, and what does it cost?",
        "rubric": [["order", "sorted", "alphabetical", "output", "required", "ascending"], ["n log n", "nlogn", "o(n log n)", "log"]],
        "probe": ("What order does your output need to be in, according to the problem?",
                  [["order", "alphabetical", "sorted", "name", "first appearance", "ascending"]]),
        "deeper": ("Is the sort stable, and does that matter for your output?",
                   [["stable", "same order", "equal", "ties", "preserve"]]),
    },
    "error_handling": {
        "concept": "errors",
        "ask": "Which exceptions can occur in your code, and how does your try/except handle them?",
        "rubric": [["valueerror", "keyerror", "zerodivision", "typeerror", "exception", "error"], ["except", "catch", "handle", "print", "return"]],
        "probe": ("Why is it better to catch a specific exception rather than using a bare except?",
                  [["hide", "mask", "other errors", "bugs", "specific", "unexpected", "keyboardinterrupt"]]),
        "deeper": None,
    },
    "class": {
        "concept": "oop",
        "ask": "Why did you model this with a class? What state does an instance hold?",
        "rubric": [["state", "attribute", "data", "balance", "self", "field"], ["method", "behaviour", "behavior", "encapsulat", "together", "group"]],
        "probe": ("What does self refer to inside your methods?",
                  [["instance", "object", "itself", "current"]]),
        "deeper": None,
    },
    "comprehension": {
        "concept": "comprehensions",
        "ask": "Explain what the comprehension in your code produces.",
        "rubric": [["list", "dict", "set", "new", "creat", "build"], ["each", "every", "for", "iterat", "loop", "element", "item"]],
        "probe": ("How would you write the same thing as a regular for loop?",
                  [["for", "loop"], ["append", "add", "assign", "result"]]),
        "deeper": None,
    },
    "walkthrough": {
        "concept": None,
        "ask": "Walk me through how your solution processes the input, step by step.",
        "rubric": [["read", "input", "parse", "split"], ["loop", "iterat", "each", "for", "go through", "recurs"], ["print", "output", "return", "result"]],
        "probe": ("Start from the first line of input: what does your code do with it?",
                  [["read", "input", "split", "parse", "convert", "int"]]),
        "deeper": None,
    },
    "complexity": {
        "concept": None,
        "ask": "What is the overall time complexity of your solution in terms of the input size n?",
        "rubric": [["o(n", "linear", "n log n", "nlogn", "o(1)", "quadratic", "o(n^2)", "o(n²)"]],
        "probe": ("Roughly how many operations does your code perform per input element?",
                  [["one", "constant", "each", "once", "per", "log"]]),
        "deeper": None,
    },
    "edge_cases": {
        "concept": None,
        "ask": "What does your solution do with an empty or unusual input?",
        "rubric": [["empty", "nothing", "zero", "0", "no input", "edge", "none", "negative"], ["handle", "check", "if", "return", "print", "works", "default"]],
        "probe": ("Which specific input would you test first to try to break your solution?",
                  [["empty", "zero", "negative", "large", "duplicate", "single", "missing"]]),
        "deeper": None,
    },
}


def analyze_code(language: str, code: str) -> dict:
    """Read the structure of the learner's code (functions, loops, conditions, data structures) to plan viva questions.
    """
    features: dict[str, str] = {}
    if language == "python":
        try:
            tree = ast.parse(code)
        except SyntaxError:
            return {"features": {}, "functions": [], "parse_error": True}
        funcs = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
        for f in funcs:
            for n in ast.walk(f):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == f.name:
                    features.setdefault("recursion", f"`{f.name}`")
        for n in ast.walk(tree):
            if isinstance(n, (ast.Dict, ast.DictComp)) or (
                    isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("dict", "defaultdict", "Counter")):
                features.setdefault("dict", f"line {n.lineno}")
            if isinstance(n, (ast.For, ast.While)):
                for inner in ast.walk(n):
                    if inner is not n and isinstance(inner, (ast.For, ast.While)):
                        features.setdefault("nested_loops", f"line {n.lineno}")
            if isinstance(n, ast.Call) and (
                    (isinstance(n.func, ast.Name) and n.func.id == "sorted") or
                    (isinstance(n.func, ast.Attribute) and n.func.attr == "sort")):
                features.setdefault("sorting", f"line {n.lineno}")
            if isinstance(n, ast.Try):
                features.setdefault("error_handling", f"line {n.lineno}")
            if isinstance(n, ast.ClassDef):
                features.setdefault("class", f"`{n.name}`")
            if isinstance(n, (ast.ListComp, ast.SetComp, ast.GeneratorExp)):
                features.setdefault("comprehension", f"line {n.lineno}")
        return {"features": features, "functions": [f.name for f in funcs]}
    if language == "java":
        return _analyze_java(code, features)
    # JavaScript: structural patterns
    funcs = re.findall(r"function\s+(\w+)|const\s+(\w+)\s*=\s*\(?[\w\s,]*\)?\s*=>", code)
    names = [a or b for a, b in funcs]
    for name in names:
        if len(re.findall(rf"\b{name}\s*\(", code)) > 1 and re.search(rf"function\s+{name}|const\s+{name}", code):
            body_calls = re.findall(rf"\b{name}\s*\(", code)
            if len(body_calls) >= 2 and re.search(rf"return[^;]*\b{name}\s*\(", code):
                features.setdefault("recursion", f"`{name}`")
    if re.search(r"new Map\(|\{\s*\}|\[\s*\w+\s*\]\s*=", code):
        features["dict"] = "your object/Map"
    if re.search(r"\.sort\(", code):
        features["sorting"] = "your sort call"
    if re.search(r"(for|while)\s*\([^)]*\)\s*\{[^}]*(for|while)\s*\(", code, re.S):
        features["nested_loops"] = "your loops"
    if re.search(r"\btry\s*\{", code):
        features["error_handling"] = "your try/catch"
    if re.search(r"\bclass\s+\w+", code):
        features["class"] = "your class"
    return {"features": features, "functions": names}


def _analyze_java(code: str, features: dict[str, str]) -> dict:
    """Java: the same features as for Python, found by structural patterns (no compiler needed)."""
    def line_of(m: re.Match) -> str:
        return f"line {code.count(chr(10), 0, m.start()) + 1}"
    names = [n for n in re.findall(r"(?:public|private|protected|static|\s)+[\w<>\[\], ]+\s+(\w+)\s*\([^)]*\)\s*\{", code)
             if n not in ("if", "for", "while", "switch", "catch")]
    for name in names:
        body = code.split(name, 1)[1] if name in code else ""
        if name != "main" and len(re.findall(rf"\b{name}\s*\(", body)) >= 1 and re.search(rf"return[^;]*\b{name}\s*\(", code):
            features.setdefault("recursion", f"`{name}`")
    checks = [("dict", r"\b(?:Hash|Tree|LinkedHash)?Map\s*<"), ("sorting", r"\.sort\(|Collections\.sort\(|Arrays\.sort\("),
              ("nested_loops", r"(?:for|while)\s*\([^)]*\)\s*\{[^}]*(?:for|while)\s*\("), ("error_handling", r"\btry\s*\{"),
              ("comprehension", r"\.stream\(\)")]
    for key, pattern in checks:
        m = re.search(pattern, code, re.S)
        if m:
            features.setdefault(key, line_of(m))
    classes = [c for c in re.findall(r"\bclass\s+(\w+)", code) if c != "Main"]
    if classes:
        features.setdefault("class", f"`{classes[0]}`")
    return {"features": features, "functions": [n for n in names if n != "main"]}


def _problem(db: Session, sub) -> dict:
    from app.core.assessment import problem_for_submission
    return problem_for_submission(db, sub)


def _exercism_runs(code: str, problem: dict, runner, attempt: int) -> list[dict]:
    """Function-call problems: what the candidate's own function returned for two example calls."""
    from app.core import exercism
    tests = [t for t in problem["tests"] if len(t["output"]) <= 60] or problem["tests"]
    k = (attempt * 2) % len(tests)
    tests = (tests[k:] + tests[:k])[:2]
    outputs = {}
    if runner is not None:
        try:
            res = exercism.run_cases(runner, problem, code, tests)
            outputs = {i: o.actual for i, o in enumerate(res.tests) if o.actual is not None}
        except Exception:  # noqa: BLE001 - no runner available: fall back to the expected values
            outputs = {}
    return [{"input": t["input"], "output": outputs.get(i, t["output"])} for i, t in enumerate(tests)]


def _project_runs(code: str, problem: dict, runner, attempt: int) -> list[dict]:
    """A project: two of its visible tests and what the candidate's own app did in them (or what it should do)."""
    from app.core import projects
    tests = [t for t in problem["tests"] if not t.get("hidden")] or problem["tests"]
    k = (attempt * 2) % len(tests)
    picked = (tests[k:] + tests[:k])[:2]
    actual: dict[int, str] = {}
    if runner is not None:
        try:
            res = projects.run_tests(runner, {**problem, "tests": picked}, code)
            actual = {i: o.actual for i, o in enumerate(res.tests) if o.passed and o.actual}
        except Exception:  # noqa: BLE001 - no runner available: fall back to the expected results
            actual = {}
    return [{"input": t["input"][:300], "output": (actual.get(i) or t["output"])[:300]} for i, t in enumerate(picked)]


def real_runs(language: str, code: str, problem: dict, runner, attempt: int = 0) -> list[dict]:
    """Run the candidate's own code on the problem's inputs (short outputs, so they can be said aloud).
    These are the trace questions' answers: always the real output, never a model's guess."""
    if problem.get("source") == "exercism":
        return _exercism_runs(code, problem, runner, attempt)
    if problem.get("source") == "project":
        return _project_runs(code, problem, runner, attempt)
    tests = [t for t in problem.get("tests", []) if len(t["output"]) <= 60] or problem.get("tests", [])
    if tests:
        k = (attempt * 2) % len(tests)
        tests = tests[k:] + tests[:k]
    runs = []
    for t in tests:
        if len(runs) == 2:
            break
        output = None
        if runner is not None:
            try:
                out, _err, code_, timed_out = runner.run(language, code, t["input"])
                if code_ == 0 and not timed_out:
                    output = out.strip()
            except Exception:  # noqa: BLE001 - no runner available: fall back to the test's expected output
                output = None
        runs.append({"input": t["input"], "output": output if output is not None else t["output"].strip()})
    return runs


def plan_questions(language: str, code: str, problem: dict, runner=None, llm=None, previous: list[str] | None = None,
                   attempt: int = 0) -> list[dict]:
    """15 questions in 6 rounds for THIS submission (see core/viva_plan.py)."""
    previous = previous or []
    runs = real_runs(language, code, problem, runner, attempt)
    if problem.get("source") == "project":  # the files without their marker lines, read as one program
        from app.core.projects import FILE_MARKER
        code = FILE_MARKER.sub("", code)
    a = analyze_code(language, code)
    concept_for = lambda c: _concept_for(c, problem)  # noqa: E731
    templates = viva_plan.template_plan(language=language, code=code, problem=problem, features=a["features"],
                                        functions=a.get("functions", []), runs=runs, templates=TEMPLATES,
                                        concept_for=concept_for, attempt=attempt)
    raw = None
    if llm is not None and getattr(llm, "viva_questions", None):
        raw = llm.viva_questions(viva_plan.SYSTEM, viva_plan.model_prompt(
            statement=problem.get("statement", ""), language=language, code=code, features=a["features"],
            runs=runs, previous=previous))
    model = viva_plan.parse_model(raw, code=code, runs=runs, previous=previous)
    plan = viva_plan.merge(model, templates, previous)
    for p in plan:
        p["concept_id"] = p["concept_id"] or (problem["concepts"][0] if problem.get("concepts") else None)
    return plan


def _concept_for(short: str | None, problem: dict) -> str | None:
    if not short:
        return None
    cid = f"{problem['tech']}.{short}"
    return cid if cid in problem["concepts"] or _concept_exists(cid) else None


def _planned(focus: str, where: str, problem: dict) -> dict:
    t = TEMPLATES[focus]
    concept = None
    if t["concept"]:
        cid = f"{problem['tech']}.{t['concept']}"
        concept = cid if cid in problem["concepts"] or _concept_exists(cid) else None
    return {"focus": focus, "question": t["ask"].format(where=where or "your code"), "rubric": t["rubric"],
            "concept_id": concept, "followup_used": False}


def _concept_exists(cid: str) -> bool:
    return any(c["id"] == cid for c in catalog._load("catalog.json")["concepts"])


def evaluate(answer: str, rubric: list[list[str]]) -> dict:
    """Score a spoken answer against the rubric's key ideas; a bare 'I don't know' scores 0."""
    text = f" {answer.lower().strip()} "
    words = len(answer.split())
    # only an answer that is nothing but "I don't know" / "skip" is a non-answer: "we skip empty lines" is content
    if words == 0 or re.fullmatch(r"\W*(?:sorry\W*)?(?:i don'?t know|no idea|not sure|skip|pass)\W*", text):
        return {"score": 0.0, "matched": [], "missing": [g[0] for g in rubric], "note": "No explanation given"}
    matched, missing = [], []
    for group in rubric:
        (matched if any(k in text for k in group) else missing).append(group[0])
    score = len(matched) / len(rubric)
    if words < 4:
        score = min(score, 0.3)
    return {"score": round(score, 3), "matched": matched, "missing": missing,
            "note": "Evaluated on technical content only (not accent, voice or style)."}


# ---------- session flow ----------

def _previous_questions(db: Session, user_id: int, problem_id: str) -> tuple[list[str], int]:
    """Questions asked in this candidate's earlier vivas on the same problem, and how many vivas that was."""
    texts, n = [], 0
    for v in db.scalars(select(VivaSession).where(VivaSession.user_id == user_id)):
        sub = db.get(Submission, v.submission_id)
        if sub and sub.problem_id == problem_id:
            n += 1
            texts += [t["text"] for t in v.transcript if t["role"] == "examiner"]
    return texts, n


def start(db: Session, user: User, assessment: AssessmentSession, runner=None, llm=None) -> VivaSession:
    """Start the voice viva for a completed, counted assessment: plan 15 questions in 6 rounds from the learner's code.
    """
    if assessment.user_id != user.id:
        raise Forbidden("Not your assessment")
    if assessment.status != "completed":
        raise Conflict("Finish the independent assessment first")
    if assessment.result.get("counted") is False:
        raise Conflict("This attempt used the chatbot, so it is practice: retake the assessment on your own",
                       code="assessment_not_counted")
    sub = db.get(Submission, assessment.result["viva_submission_id"])
    problem = _problem(db, sub)
    previous, attempt = _previous_questions(db, user.id, sub.problem_id)
    if runner is None:
        try:
            from app.core.code_runner import default_runner
            runner = default_runner()
        except Exception:  # noqa: BLE001 - trace answers then come from the problem's tests
            runner = None
    plan = plan_questions(sub.language, sub.code, problem, runner=runner, llm=llm, previous=previous, attempt=attempt)
    v = VivaSession(user_id=user.id, assessment_id=assessment.id, submission_id=sub.id, plan=plan,
                    transcript=[{"role": "examiner", "text": plan[0]["question"], "plan_index": 0,
                                 "kind": "question", "round": plan[0]["round"]}])
    db.add(v)
    db.flush()
    return v


def retake(db: Session, user: User, v: VivaSession, runner=None, llm=None) -> VivaSession:
    """A viva below the pass mark can be taken again with new questions on the same code, up to MAX_RETAKES times;
    after that a mentor reviews (an escalation is raised)."""
    if v.user_id != user.id:
        raise Forbidden("Not your viva")
    if v.status != "completed":
        raise Conflict("Finish this viva first")
    taken = db.scalars(select(VivaSession).where(VivaSession.assessment_id == v.assessment_id)
                       .order_by(VivaSession.id)).all()
    latest = taken[-1]
    if latest.id != v.id:  # a retake was already started from this viva (a repeated request) or a newer one exists
        if latest.status == "open":
            return latest
        raise Conflict("Retake from your latest viva", code="viva_not_latest")
    if summary(v)["passed"]:
        raise Conflict("This viva is already passed", code="viva_passed")
    if len(taken) - 1 >= MAX_RETAKES:
        sub = db.get(Submission, v.submission_id)
        problem = _problem(db, sub)
        reason = f"Viva on {problem['title']} not passed after {MAX_RETAKES} retakes: mentor review needed"
        # mentors are college mentors: an associate (no college) has none, and an escalation needs a college
        if problem.get("concepts") and user.college_id and db.scalar(select(Escalation.id).where(  # asking again raises no second one
                Escalation.student_id == user.id, Escalation.reason == reason, Escalation.status == "open")) is None:
            db.add(Escalation(student_id=user.id, college_id=user.college_id, concept_id=problem["concepts"][0],
                              reason=reason, evidence_ids=[]))
            db.flush()
        raise Conflict(f"You have used all {MAX_RETAKES} retakes. A mentor will review your viva with you.",
                       code="viva_retakes_used")
    return start(db, user, db.get(AssessmentSession, v.assessment_id), runner=runner, llm=llm)


def current_question(v: VivaSession) -> dict | None:
    """Return the examiner's latest question, follow-up or deeper question, or None."""
    for t in reversed(v.transcript):
        if t["role"] == "examiner" and t.get("kind") in ("question", "probe", "deeper"):
            return t
    return None


def answer(db: Session, user: User, v: VivaSession, text: str, rephrase=None, mark=None) -> dict:
    """Mark the answer, then: a simpler probe after a weak answer or a deeper follow-up after a strong one (each
    planned question at most once, at most MAX_FOLLOWUPS in all), else the next planned question.
    mark(question, rubric, answer) -> score or None: marking by meaning when a model is configured."""
    if v.user_id != user.id:
        raise Forbidden("Not your viva")
    if v.status != "open":
        raise Conflict("Viva already completed")
    if not text or not text.strip():
        raise Invalid("Answer is empty")
    q = current_question(v)
    plan = [dict(p) for p in v.plan]
    idx = q["plan_index"]
    planned = plan[idx]
    if q.get("kind") == "question" and planned.get("round") == "trace" and planned.get("expected") is not None:
        result = viva_plan.evaluate_trace(text, planned["expected"])  # exact: the real output of their program
    else:
        rubric = q.get("rubric") or planned["rubric"]
        result = evaluate(text, rubric)
        if mark is not None and rubric:
            ai = mark(q["text"], rubric, text)
            if isinstance(ai, (int, float)) and 0 <= ai <= 1:
                result = {**result, "score": round(float(ai), 3), "note": "Marked by meaning against the key ideas "
                          "(technical content only, never accent, voice or style)."}
    transcript = [*v.transcript, {"role": "candidate", "text": text.strip(), "plan_index": idx,
                                  "evaluation": result, "scored_for": q.get("kind")}]
    next_q = None
    examiner_turns = sum(1 for t in transcript if t["role"] == "examiner")
    followups = sum(1 for p in plan if p.get("followup_used"))
    if q.get("kind") == "question" and not planned.get("followup_used") and followups < MAX_FOLLOWUPS \
            and examiner_turns < MAX_TURNS:
        probe, deeper = _followups(planned)
        if result["score"] < 0.5 and probe:
            next_q = {"role": "examiner", "text": probe[0], "rubric": probe[1], "plan_index": idx, "kind": "probe",
                      "round": planned.get("round")}
        elif result["score"] >= 0.8 and deeper:
            next_q = {"role": "examiner", "text": deeper[0], "rubric": deeper[1], "plan_index": idx, "kind": "deeper",
                      "round": planned.get("round")}
        if next_q:
            plan[idx]["followup_used"] = True
    if next_q is None and idx + 1 < len(plan) and examiner_turns < MAX_TURNS:
        nq = plan[idx + 1]
        reword = rephrase if (rephrase and nq.get("source") == "template" and nq.get("round") != "trace") else None
        next_q = {"role": "examiner", "text": reword(nq["question"]) if reword else nq["question"],
                  "plan_index": idx + 1, "kind": "question", "round": nq.get("round")}
    if next_q:
        transcript.append(next_q)
    v.plan, v.transcript = plan, transcript
    if next_q is None:
        _complete(db, v)
    db.flush()
    return {"evaluation": result, "next": next_q and {"text": next_q["text"], "kind": next_q["kind"], "round": next_q.get("round")},
            "done": next_q is None, "score": v.score, "progress": progress(v)}


def _followups(planned: dict) -> tuple[list | None, list | None]:
    """A plan item's probe and deeper follow-up; plans made before rounds existed use the focus templates."""
    if "probe" in planned or "deeper" in planned:
        return planned.get("probe"), planned.get("deeper")
    t = TEMPLATES.get(planned.get("focus"), {})
    return t.get("probe"), t.get("deeper")


def progress(v: VivaSession) -> dict:
    """Return viva progress: question number, round and what the round checks."""
    q = current_question(v)
    idx = q["plan_index"] if q else len(v.plan) - 1
    rnd = v.plan[idx].get("round") if v.plan else None
    rounds = [r for r, _, _ in viva_plan.ROUNDS]
    return {"question": idx + 1, "planned": len(v.plan), "round": rnd, "round_name": viva_plan.ROUND_NAMES.get(rnd, ""),
            "round_about": viva_plan.ROUND_ABOUT.get(rnd, ""),
            "round_number": rounds.index(rnd) + 1 if rnd in rounds else None, "rounds": len(rounds),
            "followups_used": sum(1 for p in v.plan if p.get("followup_used")), "followups_max": MAX_FOLLOWUPS}


def end_early(db: Session, user: User, v: VivaSession) -> None:
    """The candidate stops the viva. Unanswered focuses score zero, so ending early never helps the score."""
    if v.user_id != user.id:
        raise Forbidden("Not your viva")
    if v.status != "open":
        raise Conflict("Viva already completed")
    v.transcript = [*v.transcript, {"role": "system", "text": "The candidate ended the viva. Unanswered questions score zero.",
                                    "kind": "ended"}]
    _complete(db, v)
    db.flush()


def _focus_scores(v: VivaSession) -> dict[int, float]:
    per_focus: dict[int, list[float]] = {}
    for t in v.transcript:
        if t["role"] == "candidate":
            per_focus.setdefault(t["plan_index"], []).append(t["evaluation"]["score"])
    # a deeper follow-up can only raise a question; a probe answered well recovers half the lost credit
    return {i: max(s[0], (s[0] + s[-1]) / 2) if len(s) > 1 else s[0] for i, s in per_focus.items()}


def summary(v: VivaSession) -> dict:
    """Round scores, the weighted viva score and the pass decision: 50% or more overall and no round below 40%.
    Unanswered questions score zero."""
    focus = _focus_scores(v)
    if not any(p.get("round") for p in v.plan):  # a viva planned before rounds existed: plain average
        score = round(sum(focus.values()) / len(v.plan), 3) if v.plan else 0.0
        return {"rounds": [], "score": score, "passed": score >= policy.VIVA_PASS_SCORE,
                "pass_mark": policy.VIVA_PASS_SCORE, "round_min": policy.VIVA_ROUND_MIN}
    rounds = viva_plan.round_scores(v.plan, focus)
    total_w = sum(r["weight"] for r in rounds)
    score = round(sum(r["weight"] * r["score"] for r in rounds) / total_w, 3) if total_w else 0.0
    for r in rounds:
        r["passed"] = r["score"] >= policy.VIVA_ROUND_MIN
    return {"rounds": rounds, "score": score,
            "passed": score >= policy.VIVA_PASS_SCORE and all(r["passed"] for r in rounds),
            "pass_mark": policy.VIVA_PASS_SCORE, "round_min": policy.VIVA_ROUND_MIN}


def _complete(db: Session, v: VivaSession) -> None:
    focus_scores = _focus_scores(v)
    v.score = summary(v)["score"]
    v.status = "completed"
    sub = db.get(Submission, v.submission_id)
    problem = _problem(db, sub)
    for i, s in focus_scores.items():
        concept = v.plan[i]["concept_id"]
        targets = [concept] if concept else problem["concepts"][:1]
        for c in targets:
            xapi.record(db, user_id=v.user_id, verb="responded", source="viva", concept_id=c,
                        technology_id=problem["tech"], score=s, mode="assessment",
                        detail={"viva_id": v.id, "focus": v.plan[i]["focus"], "round": v.plan[i].get("round")})
            mastery.recompute(db, v.user_id, c)


def weak_focuses(v: VivaSession) -> list[dict]:
    """Return the viva questions scored below the per-round minimum, to re-teach their concepts."""
    focus = _focus_scores(v)
    out = []
    for i, p in enumerate(v.plan):
        score = focus.get(i, 0.0)
        if score < policy.VIVA_ROUND_MIN:
            out.append({"focus": p["focus"], "round": p.get("round"), "concept_id": p["concept_id"], "score": round(score, 3),
                        "question": p.get("question")})
    return out


def review(db: Session, v: VivaSession, llm) -> list[dict]:
    """After a viva below the pass mark: re-teach each weak round's topic, starting from the questions the candidate
    missed. Generated once and kept in the transcript, so reloading the page shows the same lessons."""
    if v.status != "completed" or summary(v)["passed"]:
        return []
    for t in v.transcript:
        if t.get("kind") == "review":
            return t["items"]
    by_round: dict[str, dict] = {}
    for f in weak_focuses(v):
        r = by_round.setdefault(f.get("round") or f["focus"], {"concept_id": f["concept_id"], "questions": [], "scores": []})
        r["questions"].append(f.get("question") or f["focus"])
        r["scores"].append(f["score"])
    items = []
    for rnd, info in by_round.items():
        c = db.get(Concept, info["concept_id"]) if info["concept_id"] else None
        name = viva_plan.ROUND_NAMES.get(rnd, rnd)
        reasons = [f"Viva round '{name}': {round(100 * sum(info['scores']) / len(info['scores']))}%"]
        ctx = {"concept": {"id": c.id if c else "", "name": c.name if c else name, "notes": c.notes if c else "",
                           "why": catalog.why(c.id) if c else ""},
               "doubts": info["questions"][:3], "label": "weak", "reasons": reasons,
               "lesson": (catalog.lesson_content(c.id) or {}) if c else {}}
        items.append({"round": rnd, "name": name, "concept_id": c.id if c else None, "label": "weak",
                      "doubts": info["questions"][:3], "lesson": llm.reteach(ctx)})
    v.transcript = [*v.transcript, {"role": "system", "kind": "review", "items": items}]
    db.flush()
    return items
