"""What the AI tutor is given, so it teaches the current section and nothing else (agreed design).

- section pack: the topics of the roadmap section the learner is in (name, why we use it, key idea), in order;
- progress note: about five lines built from DATA (mastery, check results, doubts, schedule), never from the
  chatbot's own memory, so it is always accurate. It carries what matters from earlier sections; the old
  conversations themselves are not sent (each topic keeps its own chat, which ends with its section);
- the rest of the roadmap, by section, so a question about another topic can be answered by the agreed rules
  (earlier topic: refresher, or re-teach if still weak; later topic: "comes in section N"; other stack: redirect)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import catalog
from app.core import roadmap as roadmaps
from app.core.errors import NotFound
from app.db.models import AssessmentSession, Concept, ConceptMastery, Technology, User

WEAK_STATES = ("not_understood", "partial")


def build(db: Session, user: User, concept_id: str) -> dict:
    """{"section", "roadmap_topics", "progress_note", "other_technologies"}; empty parts when the topic is not on a
    roadmap (the Studio can be opened on any topic)."""
    try:
        road = roadmaps.roadmap_for(db, user.id, concept_id=concept_id)
    except NotFound:
        road = None
    rows = roadmaps.items(db, road) if road else []
    secs = roadmaps.sections(rows)
    current = next((s for s in secs if concept_id in s["concepts"]), None)
    names = {c.id: c for c in db.scalars(select(Concept).where(
        Concept.id.in_({c for s in secs for c in s["concepts"]} | {concept_id})))}
    states = {m.concept_id: m.state for m in db.scalars(select(ConceptMastery).where(ConceptMastery.user_id == user.id))}

    section = None
    if current:
        section = {"number": current["number"], "of": len(secs), "phase": current["phase"],
                   "topics": [{"id": c, "name": names[c].name if c in names else c, "why": catalog.why(c),
                               "key_idea": names[c].notes if c in names else "", "mastery": states.get(c, "unknown")}
                              for c in current["concepts"]]}
    roadmap_topics = [{"id": c, "name": names[c].name if c in names else c, "section": s["number"],
                       "phase": s["phase"], "state": states.get(c, "unknown"),
                       "key_idea": names[c].notes if c in names else "", "why": catalog.why(c)}
                      for s in secs for c in s["concepts"]]
    on_road = {s["technology_id"] for s in secs}
    current_tech = names[concept_id].technology_id if concept_id in names else None
    others = [t.name for t in db.scalars(select(Technology)) if t.id not in on_road and t.id != current_tech]
    return {"section": section, "roadmap_topics": roadmap_topics, "other_technologies": others,
            "progress_note": progress_note(db, user, road, rows, states, names)}


def progress_note(db: Session, user: User, road, rows, states: dict, names: dict) -> list[str]:
    """About five lines, from data: mastered, weak, asked about, pace."""
    on_road = [r.concept_id for r in rows if r.concept_id]
    label = lambda c: names[c].name if c in names else c  # noqa: E731
    mastered = [label(c) for c in on_road if states.get(c) == "mastered"]
    weak = [c for c in on_road if states.get(c) in WEAK_STATES]
    asked: list[str] = []
    for s in db.scalars(select(AssessmentSession).where(AssessmentSession.user_id == user.id,
                                                        AssessmentSession.kind == "topic_check",
                                                        AssessmentSession.status == "completed")
                        .order_by(AssessmentSession.id.desc()).limit(5)):
        result = s.result or {}
        for t in result.get("topics", []):
            if t["label"] != "strong" and t["concept_id"] not in weak:
                weak.append(t["concept_id"])
        for d in result.get("doubts", []):
            line = f"{d['concept']}: \"{d['message'][:80]}\""
            if line not in asked:  # the same doubt asked in several checks is listed once
                asked.append(line)
    note = []
    if mastered:
        note.append("Mastered: " + ", ".join(mastered[:6]) + ".")
    if weak:
        note.append("Weak: " + ", ".join(label(c) for c in weak[:5]) + ".")
    if asked:
        note.append("Asked about before: " + "; ".join(asked[:3]) + ".")
    if road is not None:
        late = roadmaps.slip_days(road, rows)
        note.append("Pace: on schedule." if late == 0 else f"Pace: {late} day(s) behind the plan; keep explanations tight.")
    return note[:5]


def place(pack: dict, concept_id: str) -> str:
    """Where a topic sits for the learner: 'current', 'earlier', 'later' or 'off_roadmap'."""
    sec = pack.get("section")
    topic = next((t for t in pack.get("roadmap_topics", []) if t["id"] == concept_id), None)
    if topic is None:
        return "off_roadmap"
    if sec is None or topic["section"] == sec["number"]:
        return "current"
    return "earlier" if topic["section"] < sec["number"] else "later"
