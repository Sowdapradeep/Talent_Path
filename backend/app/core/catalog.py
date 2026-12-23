"""C04 Catalog: loads the skill catalog, question bank and problem bank.

The catalog is data (app/data/*.json) persisted to relational tables; questions and
problems are read-only content kept in memory."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFound
from app.db.models import CareerRole, Concept, ConceptPrereq, RoleTechnology, Technology, TechRelation

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@lru_cache
def _load(name: str) -> dict:
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def _sync_technologies(db: Session) -> None:
    """An existing database keeps up with catalog.json changes to its technologies (for example a language
    becoming runnable). AI-created technologies are not in the file and are left alone."""
    for t in _load("catalog.json")["technologies"]:
        row = db.get(Technology, t["id"])
        if row is None:
            continue
        lang = t.get("executable_language")
        if (row.name, row.category, row.executable_language) != (t["name"], t["category"], lang):
            row.name, row.category, row.executable_language = t["name"], t["category"], lang
    db.flush()


def load_catalog(db: Session) -> None:
    """Idempotently write catalog.json into the catalog tables."""
    if db.scalar(select(Technology).limit(1)) is not None:
        _sync_technologies(db)
        return
    data = _load("catalog.json")
    for t in data["technologies"]:
        db.add(Technology(id=t["id"], name=t["name"], category=t["category"],
                          executable_language=t.get("executable_language")))
    db.flush()
    for c in data["concepts"]:
        db.add(Concept(id=c["id"], technology_id=c["tech"], name=c["name"], difficulty=c["difficulty"],
                       est_hours=c["hours"], notes=c["notes"]))
    db.flush()
    for c in data["concepts"]:
        for p in c.get("prereqs", []):
            db.add(ConceptPrereq(concept_id=c["id"], prereq_id=p))
    for r in data["roles"]:
        db.add(CareerRole(id=r["id"], name=r["name"], description=r["description"]))
        db.flush()
        for tech, level in r["technologies"].items():
            db.add(RoleTechnology(role_id=r["id"], technology_id=tech, required_level=level))
    for rel in data["relations"]:
        db.add(TechRelation(from_tech=rel["from"], to_tech=rel["to"], reason=rel["reason"]))
    db.commit()


# ---------- read helpers ----------

def get_concept(db: Session, concept_id: str) -> Concept:
    """Return a concept by id or raise NotFound."""
    c = db.get(Concept, concept_id)
    if c is None:
        raise NotFound(f"Unknown concept {concept_id}")
    return c


def get_technology(db: Session, tech_id: str) -> Technology:
    """Return a technology by id or raise NotFound."""
    t = db.get(Technology, tech_id)
    if t is None:
        raise NotFound(f"Unknown technology {tech_id}")
    return t


def concepts_of(db: Session, tech_id: str) -> list[Concept]:
    """Return a technology's concepts, easiest first."""
    return list(db.scalars(select(Concept).where(Concept.technology_id == tech_id)
                           .order_by(Concept.difficulty, Concept.id)))


def role_requirements(db: Session, role_id: str) -> dict[str, int]:
    """Return the technologies a career role needs, with the required level of each."""
    if db.get(CareerRole, role_id) is None:
        raise NotFound(f"Unknown role {role_id}")
    rows = db.scalars(select(RoleTechnology).where(RoleTechnology.role_id == role_id))
    return {r.technology_id: r.required_level for r in rows}


# ---------- content banks ----------

def practice_language(tech_id: str) -> str | None:
    """Language a technology is practised in when it cannot run on its own (REST and auth in Python,
    SQL through Python's sqlite3, TypeScript and Node ideas in JavaScript)."""
    for t in _load("catalog.json")["technologies"]:
        if t["id"] == tech_id:
            return t.get("practice_language")
    return None


def studio_language(tech: Technology) -> tuple[str | None, bool]:
    """(language the Studio editor runs, True when it is a practice language rather than the technology's own)."""
    if tech.executable_language:
        return tech.executable_language, False
    lang = practice_language(tech.id)
    return lang, lang is not None


def starter(concept_id: str) -> str | None:
    """Return the starter code for a concept's exercise, if one is defined."""
    return _load("starters.json")["starters"].get(concept_id)


# AI-created topics (core/catalog_ai.py) keep their why-texts and quiz questions in the database; this
# in-process copy is refreshed at start-up and after every creation or review, so the readers below need no db.
_AI_WHY: dict[str, str] = {}
_AI_QUESTIONS: dict[str, list[dict]] = {}


def set_ai_content(why_texts: dict[str, str], questions_by_concept: dict[str, list[dict]]) -> None:
    """Replace the in-memory why-texts and quiz questions of AI-created technologies."""
    _AI_WHY.clear()
    _AI_WHY.update(why_texts)
    _AI_QUESTIONS.clear()
    _AI_QUESTIONS.update(questions_by_concept)


# Topics and lessons the Curriculum Agent wrote and its reviewer passed (core/curriculum.py), refreshed the same way.
_CUR_WHY: dict[str, str] = {}
_CUR_QUESTIONS: dict[str, list[dict]] = {}
_CUR_LESSONS: dict[str, dict] = {}


def set_curriculum_content(why_texts: dict[str, str], questions_by_concept: dict[str, list[dict]],
                           lessons: dict[str, dict]) -> None:
    """Replace the in-memory why-texts, quiz questions and lessons written by the Curriculum Agent."""
    for target, value in ((_CUR_WHY, why_texts), (_CUR_QUESTIONS, questions_by_concept), (_CUR_LESSONS, lessons)):
        target.clear()
        target.update(value)


def why(concept_id: str) -> str | None:
    """Why we use a topic: the problem it solves, in plain words (data/why.json, or the AI-created topic)."""
    return _load("why.json")["concepts"].get(concept_id) or _AI_WHY.get(concept_id) or _CUR_WHY.get(concept_id)


def why_term(term: str) -> str | None:
    """Return the 'why do we use it' text for a term, if the catalog has one."""
    return _load("why.json")["terms"].get(term)


def lesson_content(concept_id: str) -> dict | None:
    """Curated step-by-step beginner lesson (sections with code and output), when one is authored."""
    raw = _load("lessons.json")["lessons"].get(concept_id)
    if not raw:
        return _CUR_LESSONS.get(concept_id)  # written by the Curriculum Agent and passed by its reviewer
    sections = [{**sec, "code": "\n".join(sec["code"]) if sec.get("code") else None} for sec in raw["sections"]]
    return {**raw, "sections": sections}


def questions() -> list[dict]:
    """Return the authored quiz questions from the catalog file."""
    return _load("questions.json")["questions"]


def questions_for(concept_id: str) -> list[dict]:
    """Return every quiz question for a concept: authored, AI-created and curriculum-written."""
    return ([q for q in questions() if q["concept"] == concept_id] + list(_AI_QUESTIONS.get(concept_id, []))
            + list(_CUR_QUESTIONS.get(concept_id, [])))


def question(qid: str) -> dict:
    """Return a quiz question by id from any source, or raise NotFound."""
    for q in questions():
        if q["id"] == qid:
            return q
    for qs in [*_AI_QUESTIONS.values(), *_CUR_QUESTIONS.values()]:
        for q in qs:
            if q["id"] == qid:
                return q
    raise NotFound(f"Unknown question {qid}")


def problems() -> list[dict]:
    """Return all coding problems from the catalog file."""
    return _load("problems.json")["problems"]


def problem(pid: str) -> dict:
    """Return a coding problem by id or raise NotFound."""
    for p in problems():
        if p["id"] == pid:
            return p
    raise NotFound(f"Unknown problem {pid}")


def public_problem(p: dict) -> dict:
    """Problem as shown to the learner: hidden tests removed."""
    out = {k: v for k, v in p.items() if k != "tests"}
    out["tests"] = [t for t in p["tests"] if not t.get("hidden")]
    out["hidden_test_count"] = sum(1 for t in p["tests"] if t.get("hidden"))
    return out
