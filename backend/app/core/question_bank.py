"""AI-written multiple-choice questions: every topic check and checkpoint gets new ones, written for that learner.

The AI model writes questions about each topic only, with four options that are all about the same topic
(plausible mistakes, not sentences borrowed from other topics), told which questions this learner has already
been asked so it does not repeat them. They are validated, shuffled and stored in bank_questions (for the result
review), and asked by id "bank.<row id>". Offline (no model) nothing is written and the check falls back to the
hand-written questions.
"""
from __future__ import annotations

import hashlib
import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import catalog
from app.core.errors import NotFound
from app.db.models import BankQuestion, Concept

PREFIX = "bank."
PER_TOPIC = 4  # questions asked for per topic in one model call
MAX_TOPICS_PER_CALL = 8

SYSTEM = ("You write fair multiple-choice exam questions for a learning platform for software trainees. "
          "Reply with JSON only, no prose.")


def _prompt(topics: list[tuple[Concept, str, list[str]]], per_topic: int = PER_TOPIC) -> str:
    parts = []
    for c, tech, avoid in topics:
        block = f'- id "{c.id}": "{c.name}" ({tech}). Notes: {c.notes[:600]}'
        if avoid:
            block += "\n  Already asked, do not repeat or rephrase: " + " | ".join(a[:120] for a in avoid[:15])
        parts.append(block)
    return (
        f"Write {per_topic + 1} new questions for EACH topic below.\n" + "\n".join(parts) + "\n\n"
        "Rules for every question:\n"
        "- It tests understanding of that topic only (what code prints, which code is correct, what a concept "
        "means or when to use it). Mix the kinds of question.\n"
        "- Exactly 4 options. All 4 are about the same topic and look plausible to a learner; exactly one is "
        "correct. No 'all of the above' or 'none of the above'.\n"
        "- A short code snippet may go in the prompt, using \\n for new lines.\n"
        "- explanation: one sentence saying why the right option is right.\n"
        'Answer as {"questions": [{"topic": "<id>", "prompt": "...", "options": ["...", "...", "...", "..."], '
        '"answer": <index 0-3 of the correct option>, "explanation": "..."}]}'
    )


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _clean(q, valid: set[str]) -> dict | None:
    if not isinstance(q, dict) or q.get("topic") not in valid:
        return None
    prompt = str(q.get("prompt") or "").replace("\r", "").strip()[:900]
    options = [re.sub(r"[ \t]+", " ", str(o)).strip()[:300] for o in (q.get("options") or [])]
    try:
        answer = int(q.get("answer"))
    except (TypeError, ValueError):
        return None
    if (len(prompt) < 8 or len(options) != 4 or not all(options) or len({_norm(o) for o in options}) != 4
            or not 0 <= answer < 4
            or any(re.search(r"\b(all|none) of the above\b", o, re.I) for o in options)):
        return None
    return {"topic": q["topic"], "prompt": prompt, "options": options, "answer": answer,
            "explanation": str(q.get("explanation") or "").strip()[:400]}


def _shuffle(options: list[str], answer: int, key: str) -> tuple[list[str], int]:
    """Models put the right answer first too often: move it to a fixed, evenly spread position."""
    target = int(hashlib.sha256(key.encode()).hexdigest(), 16) % 4
    right = options[answer]
    rest = [o for i, o in enumerate(options) if i != answer]
    out = rest[:target] + [right] + rest[target:]
    return out, target


def _item(row: BankQuestion) -> dict:
    return {"id": f"{PREFIX}{row.id}", "concept": row.concept_id, "type": "mcq", "difficulty": row.difficulty,
            "generated": True, "prompt": row.prompt, "options": list(row.options), "answer": row.answer,
            "explanation": row.explanation}


def get(db: Session, qid: str) -> dict:
    """Return a stored bank question by its id, or raise NotFound."""
    try:
        row = db.get(BankQuestion, int(qid[len(PREFIX):]))
    except ValueError:
        row = None
    if row is None:
        raise NotFound(f"Unknown question {qid}")
    return _item(row)


def write(db: Session, llm, wanted: dict[str, int], user_id: int | None,
          avoid: dict[str, list[str]] | None = None) -> dict[str, list[str]]:
    """Ask the model for `wanted[topic]` new questions on each topic, for one learner, in one call (up to
    MAX_TOPICS_PER_CALL topics). `avoid` holds the prompts this learner has already been asked, per topic.
    Returns the new question ids per topic (empty if no model answered)."""
    out: dict[str, list[str]] = {}
    if llm is None or not hasattr(llm, "catalog_json"):
        return out
    todo = [cid for cid, n in wanted.items() if n > 0][:MAX_TOPICS_PER_CALL]
    if not todo:
        return out
    avoid = avoid or {}
    topics = []
    for cid in todo:
        c = catalog.get_concept(db, cid)
        tech = catalog.get_technology(db, c.technology_id).name
        topics.append((c, tech, list(dict.fromkeys(avoid.get(cid, [])))[-30:]))
    raw = llm.catalog_json(SYSTEM, _prompt(topics, max(wanted[c] for c in todo)))
    if not raw:
        return out
    try:
        data = json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
    except ValueError:
        return out
    seen = {_norm(p) for _, _, a in topics for p in a}
    for q in data.get("questions", []) if isinstance(data, dict) else []:
        clean = _clean(q, set(todo))
        if clean is None or _norm(clean["prompt"]) in seen or len(out.get(clean["topic"], [])) >= wanted[clean["topic"]]:
            continue
        seen.add(_norm(clean["prompt"]))
        options, answer = _shuffle(clean["options"], clean["answer"], clean["prompt"])
        c = catalog.get_concept(db, clean["topic"])
        row = BankQuestion(concept_id=clean["topic"], user_id=user_id, prompt=clean["prompt"], options=options,
                           answer=answer, explanation=clean["explanation"], difficulty=c.difficulty)
        db.add(row)
        db.flush()
        out.setdefault(clean["topic"], []).append(f"{PREFIX}{row.id}")
    return out
