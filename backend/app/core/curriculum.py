"""Curriculum: every technology is taught in four stages, from the basics to a master class.

    1 Foundations -> 2 Intermediate -> 3 Advanced -> 4 Master class

The Curriculum Agent (agents/curriculum.py) builds a technology's ladder once and writes topic lessons ahead of the
learner. Nothing it writes is shown before it passes two checks:

- writer: the AI model drafts the topics a stage is missing (the listed topics keep their stage: difficulty 1-3);
- checks here: shape, names, stage, prerequisites that exist and come earlier (so the order has no cycles), quiz
  questions with 4 distinct options, one valid answer and an explanation, no version or install-command trivia;
- reviewer: a second AI pass reads the draft and lists factual or teaching problems. Flagged topics are rewritten
  once and checked again; whatever is still flagged is dropped.

Without an AI model nothing is invented: the listed topics are used, staged by their difficulty."""
from __future__ import annotations

import json
import re
import threading

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import catalog
from app.core import knowledge_graph as kg
from app.db.models import Concept, ConceptPrereq, TechLadder, Technology, TopicContent, utcnow

STAGES = {1: "Foundations", 2: "Intermediate", 3: "Advanced", 4: "Master class"}
STAGE_MIN, STAGE_MAX = 4, 6          # topics a stage aims for (existing topics count)
QUIZ_MIN = 2                         # a new topic needs at least this many sound questions
RETRY_AFTER_HOURS = 24               # a failed build is tried again after this long

TRIVIA = re.compile(r"\b(version \d|v\d+\.\d|released in|install(ed|ing)? (with|via|using)|pip install|npm install|"
                    r"apt-get|brew install|which command|keyboard shortcut)\b", re.I)

WRITER = ("You design curricula for TalentPath, Virtusa's learning platform for students and software associates. "
          "You write accurate, clear content in plain English and reply with JSON only.")
REVIEWER = ("You are a strict senior reviewer of teaching content for TalentPath. You check facts, stage fit and "
            "whether quiz answers are right. You reply with JSON only.")


def stage_name(stage: int) -> str:
    """Return the name of a curriculum stage (Foundations, Intermediate, Advanced or Master class)."""
    return STAGES.get(stage, STAGES[1])


def stage_of(difficulty: int) -> int:
    """Map a concept's difficulty (1-4) to its curriculum stage."""
    return min(4, max(1, int(difficulty or 1)))


# ---------- in-process copy of reviewed content (read by catalog.why / questions_for / lesson_content) ----------

def refresh(db: Session) -> None:
    """Load the why-texts, quizzes and ready lessons written by the Curriculum Agent into the catalog's memory."""
    why: dict[str, str] = {}
    quiz: dict[str, list[dict]] = {}
    lessons: dict[str, dict] = {}
    for row in db.scalars(select(TopicContent)):
        if row.why:
            why[row.concept_id] = row.why
        if row.quiz:
            quiz[row.concept_id] = list(row.quiz)
        if row.lesson and row.lesson_status == "ready":
            lessons[row.concept_id] = row.lesson
    catalog.set_curriculum_content(why, quiz, lessons)


# ---------- reading the model's replies ----------

def _json(raw: str | None) -> dict | None:
    if not raw:
        return None
    try:
        data = json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _text(v, limit: int) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()[:limit]


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9+#]+", " ", str(text).lower()).strip()


def _slug(text: str, limit: int) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:limit].rstrip("-") or "topic"


def check_quiz(raw, cid: str) -> tuple[list[dict], list[str]]:
    """Sound questions only: a prompt, 4 distinct options, a valid answer index, an explanation, no trivia."""
    out, issues = [], []
    for q in raw if isinstance(raw, list) else []:
        if not isinstance(q, dict):
            continue
        prompt = _text(q.get("prompt") or q.get("question"), 300)
        options = [_text(o, 200) for o in (q.get("options") or []) if _text(o, 200)]
        explanation = _text(q.get("explanation"), 300)
        try:
            answer = int(q.get("answer"))
        except (TypeError, ValueError):
            answer = -1
        problem = None
        if not prompt:
            problem = "a question has no prompt"
        elif len(options) != 4 or len({_norm(o) for o in options}) != 4:
            problem = f"'{prompt[:60]}' needs 4 distinct options"
        elif not 0 <= answer < 4:
            problem = f"'{prompt[:60]}' has no valid answer"
        elif not explanation:
            problem = f"'{prompt[:60]}' has no explanation"
        elif TRIVIA.search(prompt + " " + " ".join(options)):
            problem = f"'{prompt[:60]}' asks about versions or install steps"
        if problem:
            issues.append(problem)
            continue
        out.append({"id": f"cur.{cid}.{len(out) + 1}", "concept": cid, "type": "mcq", "generated": True,
                    "difficulty": 1, "prompt": prompt, "options": options, "answer": answer,
                    "explanation": explanation})
        if len(out) == 4:
            break
    return out, issues


def check_ladder(tech_id: str, existing: list[dict], raw_topics) -> tuple[list[dict], list[dict]]:
    """Validate the writer's new topics against the listed ones. Returns (accepted topics in teaching order,
    issues). Prerequisites must name a topic of the same or an earlier stage that comes before, so the result
    is always in a valid learning order and has no cycles."""
    issues: list[dict] = []
    by_name = {_norm(c["name"]): c for c in existing}
    taken_ids = {c["id"] for c in existing}
    drafts = []
    for t in raw_topics if isinstance(raw_topics, list) else []:
        if not isinstance(t, dict):
            continue
        name = _text(t.get("name"), 150)
        try:
            stage = int(t.get("stage"))
            hours = float(t.get("hours", 2))
        except (TypeError, ValueError):
            issues.append({"topic": name or "?", "problem": "stage or hours is not a number"})
            continue
        notes, why = _text(t.get("notes"), 900), _text(t.get("why"), 400)
        problem = None
        if not name:
            problem = "no name"
        elif _norm(name) in by_name or any(_norm(name) == _norm(d["name"]) for d in drafts):
            problem = "repeats a topic that is already in the ladder"
        elif stage not in STAGES:
            problem = "stage must be 1-4"
        elif len(notes) < 40:
            problem = "the key idea is missing or too short"
        elif not why:
            problem = "no 'why we use it'"
        if problem:
            issues.append({"topic": name or "?", "problem": problem})
            continue
        drafts.append({"name": name, "stage": stage, "notes": notes, "why": why,
                       "hours": min(8.0, max(0.5, hours)), "after": t.get("after") or [], "quiz": t.get("quiz")})

    # teaching order: by stage; inside a stage the listed topics first, then the writer's order
    drafts.sort(key=lambda d: d["stage"])
    order = sorted(existing, key=lambda c: (c["stage"], c["id"]))
    placed = {_norm(c["name"]): (c["id"], c["stage"]) for c in order}
    placed.update({c["id"]: (c["id"], c["stage"]) for c in order})
    accepted: list[dict] = []
    counts = {s: sum(1 for c in existing if c["stage"] == s) for s in STAGES}
    for d in drafts:
        if counts[d["stage"]] >= STAGE_MAX:
            issues.append({"topic": d["name"], "problem": f"{stage_name(d['stage'])} already has {STAGE_MAX} topics"})
            continue
        cid = f"{tech_id}.{_slug(d['name'], 76 - len(tech_id))}"
        n = 2
        while cid in taken_ids:
            cid, n = f"{tech_id}.{_slug(d['name'], 72 - len(tech_id))}-{n}", n + 1
        quiz, quiz_issues = check_quiz(d["quiz"], cid)
        if len(quiz) < QUIZ_MIN:
            issues.append({"topic": d["name"], "problem": "too few sound quiz questions"
                                                          + (f" ({quiz_issues[0]})" if quiz_issues else "")})
            continue
        prereqs = []
        for ref in d["after"] if isinstance(d["after"], list) else []:
            hit = placed.get(_norm(ref)) or placed.get(str(ref))
            if hit is None:
                issues.append({"topic": d["name"], "problem": f"builds on '{_text(ref, 60)}', which comes later or "
                                                              f"does not exist (link dropped)"})
            elif hit[1] > d["stage"]:
                issues.append({"topic": d["name"], "problem": "builds on a later-stage topic (link dropped)"})
            elif hit[0] not in prereqs:
                prereqs.append(hit[0])
        taken_ids.add(cid)
        counts[d["stage"]] += 1
        topic = {"id": cid, "name": d["name"], "stage": d["stage"], "notes": d["notes"], "why": d["why"],
                 "hours": d["hours"], "prereqs": prereqs, "quiz": quiz}
        accepted.append(topic)
        placed[_norm(d["name"])] = (cid, d["stage"])
        placed[cid] = (cid, d["stage"])
    return accepted, issues


# ---------- prompts ----------

def _ladder_prompt(tech: Technology, existing: list[dict]) -> str:
    listed = "\n".join(f"- [{stage_name(c['stage'])}] {c['name']}: {c['notes'][:160]}" for c in existing) or "- none"
    return (f"Technology: {tech.name} ({tech.category}).\n"
            f"Topics already taught, with their stage (keep them; do not repeat them):\n{listed}\n\n"
            "Complete the curriculum so a learner goes from zero to expert in four stages:\n"
            "1 Foundations: what it is, first working steps, core vocabulary.\n"
            "2 Intermediate: everyday use in real programs.\n"
            "3 Advanced: design, performance, testing and the parts that trip people up.\n"
            "4 Master class: expert practice, architecture and trade-offs used in industry.\n"
            f"Each stage should end up with {STAGE_MIN}-{STAGE_MAX} topics in total (count the existing ones). Add only "
            "the missing topics, in the order they should be learned.\n"
            "Reply with JSON only:\n"
            '{"topics": [{"name": "<topic>", "stage": 1, "notes": "<the key idea in 2-4 accurate sentences>", '
            '"why": "<1-2 sentences: the problem it solves>", "hours": 2, "after": ["<names of earlier topics it '
            'builds on>"], "quiz": [{"prompt": "<question>", "options": ["a", "b", "c", "d"], "answer": 0, '
            '"explanation": "<why that option is right>"}]}]}\n'
            "Rules: hours 1-6; exactly 3 quiz questions per topic testing understanding, each with 4 distinct options "
            "and one correct answer (0-based index); never ask about version numbers, release dates or install "
            "commands; be factually correct and leave out any detail you are unsure of.")


def _review_prompt(tech: Technology, topics: list[dict]) -> str:
    body = [{"name": t["name"], "stage": stage_name(t["stage"]), "notes": t["notes"], "why": t["why"],
             "quiz": [{"prompt": q["prompt"], "options": q["options"], "correct": q["options"][q["answer"]],
                       "explanation": q["explanation"]} for q in t.get("quiz", [])]} for t in topics]
    return (f"Review these new {tech.name} curriculum topics before learners see them.\n"
            f"{json.dumps(body, ensure_ascii=False)}\n\n"
            "Flag a topic only for a real problem: a factual error, a quiz answer that is wrong or ambiguous, a topic in "
            "the wrong stage (Foundations, Intermediate, Advanced, Master class), content that is not about "
            f"{tech.name}, or trivia about versions or install steps.\n"
            'Reply with JSON only: {"issues": [{"topic": "<exact name>", "problem": "<short reason>"}]} '
            '(an empty list when everything is right).')


def _rewrite_prompt(tech: Technology, flagged: list[dict], problems: dict[str, str]) -> str:
    body = [{"name": t["name"], "stage": t["stage"], "notes": t["notes"], "why": t["why"], "hours": t["hours"],
             "problem": problems.get(_norm(t["name"]), ""),
             "quiz": [{k: q[k] for k in ("prompt", "options", "answer", "explanation")} for q in t.get("quiz", [])]}
            for t in flagged]
    return (f"A reviewer flagged these {tech.name} topics. Fix each one so the problem is gone, keeping the name and "
            f"stage unless the problem says otherwise.\n{json.dumps(body, ensure_ascii=False)}\n"
            'Reply with JSON only: {"topics": [<the same fields: name, stage, notes, why, hours, after, quiz>]}')


def _review(llm, tech: Technology, topics: list[dict]) -> dict[str, str] | None:
    """{normalised topic name: problem}, or None when no reviewer answered (then nothing may be shown)."""
    if not topics:
        return {}
    data = _json(llm.catalog_json(REVIEWER, _review_prompt(tech, topics)))
    if data is None or not isinstance(data.get("issues"), list):
        return None
    names = {_norm(t["name"]) for t in topics}
    out = {}
    for i in data["issues"]:
        if isinstance(i, dict) and _norm(i.get("topic", "")) in names:
            out[_norm(i["topic"])] = _text(i.get("problem"), 200) or "flagged by the reviewer"
    return out


# ---------- building a technology's ladder ----------

def existing_topics(db: Session, tech_id: str) -> list[dict]:
    """List a technology's current topics with their stage and notes, as input for the curriculum writer."""
    return [{"id": c.id, "name": c.name, "stage": stage_of(c.difficulty), "notes": c.notes or ""}
            for c in catalog.concepts_of(db, tech_id)]


def needs_build(db: Session, tech_id: str) -> bool:
    """Return True if a technology's four-stage curriculum has not been built yet, or a failed build is old enough to
    retry.
    """
    row = db.get(TechLadder, tech_id)
    if row is None:
        return True
    if row.status == "failed":
        return (utcnow() - row.updated_at).total_seconds() > RETRY_AFTER_HOURS * 3600
    return False


def build_ladder(db: Session, llm, tech_id: str) -> dict:
    """Writer -> checks -> reviewer -> one rewrite of flagged topics -> checks -> reviewer -> save what passed.
    Returns {"technology_id", "status", "added", "issues"}. Without an AI model nothing is saved, so the ladder is
    built once a model is configured."""
    tech = catalog.get_technology(db, tech_id)
    existing = existing_topics(db, tech_id)
    draft = _json(llm.catalog_json(WRITER, _ladder_prompt(tech, existing)))
    if draft is None:
        return {"technology_id": tech_id, "status": "unavailable", "added": 0, "issues": []}
    topics, issues = check_ladder(tech_id, existing, draft.get("topics"))
    problems = _review(llm, tech, topics)
    if problems is None:
        return _save(db, tech_id, "failed", [], issues + [{"topic": "*", "problem": "no reviewer answered"}])
    if problems:
        flagged = [t for t in topics if _norm(t["name"]) in problems]
        kept = [t for t in topics if _norm(t["name"]) not in problems]
        fixed_raw = _json(llm.catalog_json(WRITER, _rewrite_prompt(tech, flagged, problems)))
        fixed, more = check_ladder(tech_id, existing + kept, (fixed_raw or {}).get("topics"))
        issues += more
        second = _review(llm, tech, fixed) if fixed else {}
        if second is None:
            second = {_norm(t["name"]): "no reviewer answered" for t in fixed}
        for t in flagged:
            if not any(_norm(f["name"]) == _norm(t["name"]) and _norm(f["name"]) not in second for f in fixed):
                issues.append({"topic": t["name"], "problem": second.get(_norm(t["name"])) or problems[_norm(t["name"])]})
        topics = kept + [f for f in fixed if _norm(f["name"]) not in second]
        topics = _drop_dangling(topics, {c["id"] for c in existing})
    return _save(db, tech_id, "ready", topics, issues)


def _drop_dangling(topics: list[dict], known: set[str]) -> list[dict]:
    """A dropped topic's id may still be named as a prerequisite: keep only links to topics that exist."""
    ids = known | {t["id"] for t in topics}
    for t in topics:
        t["prereqs"] = [p for p in t["prereqs"] if p in ids and p != t["id"]]
    return sorted(topics, key=lambda t: t["stage"])


def _save(db: Session, tech_id: str, status: str, topics: list[dict], issues: list[dict]) -> dict:
    last_by_stage: dict[int, str] = {}
    for c in existing_topics(db, tech_id):
        last_by_stage[c["stage"]] = c["id"]
    for t in topics:
        if db.get(Concept, t["id"]) is not None:
            continue
        db.add(Concept(id=t["id"], technology_id=tech_id, name=t["name"], difficulty=t["stage"],
                       est_hours=t["hours"], notes=t["notes"]))
        db.flush()
        prereqs = list(t["prereqs"])
        if not prereqs:  # a topic with no stated link still comes after the stage before it
            earlier = [last_by_stage[s] for s in sorted(last_by_stage) if s < t["stage"]]
            prereqs = earlier[-1:]
        for p in prereqs:
            db.add(ConceptPrereq(concept_id=t["id"], prereq_id=p))
        db.add(TopicContent(concept_id=t["id"], why=t["why"], quiz=t["quiz"], issues=[]))
        last_by_stage[t["stage"]] = t["id"]
    row = db.get(TechLadder, tech_id) or TechLadder(technology_id=tech_id)
    row.status, row.added, row.issues, row.updated_at = status, len(topics), issues[:40], utcnow()
    db.add(row)
    db.commit()
    kg.reset_cache()
    refresh(db)
    return {"technology_id": tech_id, "status": status, "added": len(topics), "issues": issues}


# ---------- lessons ----------

def check_lesson(raw: dict | None) -> tuple[dict | None, list[str]]:
    """Check an AI-written lesson against the rules (intro, non-empty sections, limits) and return the cleaned lesson
    and any issues found.
    """
    if not isinstance(raw, dict):
        return None, ["no lesson in the reply"]
    issues = []
    intro = _text(raw.get("intro"), 1200)
    sections = []
    for s in raw.get("sections") if isinstance(raw.get("sections"), list) else []:
        if not isinstance(s, dict):
            continue
        heading, body = _text(s.get("heading") or s.get("title"), 120), _text(s.get("body"), 1500)
        if not heading or len(body) < 30:
            issues.append(f"section '{heading or '?'}' is empty")
            continue
        code = s.get("code")
        code = "\n".join(map(str, code)) if isinstance(code, list) else (str(code) if code else None)
        if code and len(code.splitlines()) > 40:
            issues.append(f"section '{heading}' has more than 40 lines of code")
            continue
        notes = [_text(n, 300) for n in (s.get("notes") or []) if _text(n, 300)][:5]
        sections.append({"heading": heading, "body": body, "code": code,
                         "output": _text(s.get("output"), 600) or None, "notes": notes})
    if len(intro) < 40:
        issues.append("the introduction is missing or too short")
    if not 2 <= len(sections) <= 6:
        issues.append("a lesson needs 2-6 sections")
    if issues:
        return None, issues
    lesson = {"intro": intro, "sections": sections, "generated": True}
    t = raw.get("try")
    if isinstance(t, dict) and _text(t.get("title"), 120) and _text(t.get("statement"), 600):
        lesson["try"] = {"title": _text(t["title"], 120), "statement": _text(t["statement"], 600),
                         "expected": _text(t.get("expected"), 600)}
    return lesson, []


def _lesson_prompt(tech: Technology, concept: Concept, language: str | None) -> str:
    return (f"Write a step-by-step lesson for the {tech.name} topic \"{concept.name}\" "
            f"({stage_name(stage_of(concept.difficulty))} stage). Key idea: {concept.notes}\n"
            f"Code examples in {language or 'the language this technology uses'}. Start from what the learner "
            "already knows at this stage and build up; each section teaches one step with a short runnable example.\n"
            'Reply with JSON only: {"intro": "<2-4 sentences>", "sections": [{"heading": "1. <step>", "body": '
            '"<plain explanation>", "code": ["<line>", "..."], "output": "<what it prints, if anything>", "notes": '
            '["<one line about a part of the code>"]}], "try": {"title": "<small task>", "statement": "<what to '
            'build>", "expected": "<expected output>"}}\n'
            "Rules: 3-5 sections; at most 25 lines of code each; correct code only; no version numbers or install steps.")


def _lesson_review_prompt(tech: Technology, concept: Concept, lesson: dict) -> str:
    return (f"Review this {tech.name} lesson on \"{concept.name}\" before learners see it:\n"
            f"{json.dumps(lesson, ensure_ascii=False)}\n"
            "Flag only real problems: wrong facts, code that would not run or prints something else than stated, "
            "or content that is not about this topic.\n"
            'Reply with JSON only: {"issues": ["<short problem>"]} (an empty list when it is right).')


def _lesson_issues(llm, tech: Technology, concept: Concept, lesson: dict) -> list[str] | None:
    data = _json(llm.catalog_json(REVIEWER, _lesson_review_prompt(tech, concept, lesson)))
    if data is None or not isinstance(data.get("issues"), list):
        return None
    return [_text(i, 200) for i in data["issues"] if _text(i, 200)]


def write_lesson(db: Session, llm, concept_id: str) -> dict:
    """Writer -> checks -> reviewer; a flagged lesson is rewritten once and reviewed again. Only a lesson that
    passed is shown; otherwise the Learn tab keeps the topic's notes."""
    concept = catalog.get_concept(db, concept_id)
    tech = catalog.get_technology(db, concept.technology_id)
    language, _ = catalog.studio_language(tech)
    lesson, issues = check_lesson(_json(llm.catalog_json(WRITER, _lesson_prompt(tech, concept, language))))
    if lesson is None and issues == ["no lesson in the reply"]:
        return {"concept_id": concept_id, "status": "unavailable", "issues": []}
    problems = _lesson_issues(llm, tech, concept, lesson) if lesson else issues
    if problems:
        prompt = (_lesson_prompt(tech, concept, language)
                  + f"\nA reviewer found these problems in the last draft; avoid them: {'; '.join(problems)}")
        lesson, issues = check_lesson(_json(llm.catalog_json(WRITER, prompt)))
        problems = _lesson_issues(llm, tech, concept, lesson) if lesson else issues
    row = db.get(TopicContent, concept_id) or TopicContent(concept_id=concept_id, why="", quiz=[])
    if lesson is not None and problems == []:
        if language:
            lesson["language"] = language
        row.lesson, row.lesson_status, row.issues = lesson, "ready", []
    else:
        row.lesson_status, row.issues = "rejected", (problems or ["no reviewer answered"])[:10]
    row.updated_at = utcnow()
    db.add(row)
    db.commit()
    refresh(db)
    return {"concept_id": concept_id, "status": row.lesson_status, "issues": row.issues}


def needs_lesson(db: Session, concept_id: str) -> bool:
    """Return True if a concept has no ready or pending lesson yet."""
    if catalog.lesson_content(concept_id):
        return False
    row = db.get(TopicContent, concept_id)
    return row is None or row.lesson_status == "none"


def ladder_status(db: Session, tech_id: str) -> dict:
    """Return a technology's curriculum build status and its topics grouped by stage."""
    row = db.get(TechLadder, tech_id)
    stages = {s: [] for s in STAGES}
    for c in catalog.concepts_of(db, tech_id):
        stages[stage_of(c.difficulty)].append({"id": c.id, "name": c.name})
    return {"technology_id": tech_id, "status": row.status if row else "not_built",
            "added": row.added if row else 0, "issues": row.issues if row else [],
            "stages": [{"stage": s, "name": stage_name(s), "topics": stages[s]} for s in STAGES]}


# one build per technology at a time, also across the agent's background threads
_lock = threading.Lock()
_running: set[str] = set()


def claim(key: str) -> bool:
    """Mark a background curriculum job as running; returns False if the same job is already running."""
    with _lock:
        if key in _running:
            return False
        _running.add(key)
        return True


def release(key: str) -> None:
    """Mark a background curriculum job as finished."""
    with _lock:
        _running.discard(key)


__all__ = ["STAGES", "stage_name", "stage_of", "build_ladder", "write_lesson", "check_ladder", "check_lesson",
           "check_quiz", "refresh", "needs_build", "needs_lesson", "ladder_status", "claim", "release"]
