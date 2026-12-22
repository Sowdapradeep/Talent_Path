"""C09 Roadmap scheduler.

Order: technologies in dependency order, concepts in prerequisite (topological) order.
Mastered concepts are skipped. Each practical technology ends with an independent
assessment and a viva; others end with a checkpoint quiz. Items are laid out on
days using the learner's daily hours; for associates the bench days set a deadline."""
from __future__ import annotations

from datetime import date, timedelta

import networkx as nx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import catalog, policy
from app.core import knowledge_graph as kg
from app.core.errors import NotFound
from app.core.gap_analysis import analyze
from app.db.models import LearningGoal, Roadmap, RoadmapItem, Technology, User

ASSESSMENT_HOURS, VIVA_HOURS, CHECKPOINT_HOURS = 1.5, 0.5, 0.5


def split_sections(topics: list[tuple[str, float]]) -> list[list[str]]:
    """Split a technology's topics (in teaching order) into sections: 3-6 topics and at most about 8 study hours.
    A section closes when the next topic would pass 6 topics or 8 hours; a short tail joins the section before."""
    out: list[list[str]] = []
    cur: list[str] = []
    hours = 0.0
    for cid, h in topics:
        if cur and (len(cur) >= policy.SECTION_MAX_TOPICS
                    or (hours + h > policy.SECTION_MAX_HOURS and len(cur) >= policy.SECTION_MIN_TOPICS)):
            out.append(cur)
            cur, hours = [], 0.0
        cur.append(cid)
        hours += h
    if cur:
        if out and len(cur) < policy.SECTION_MIN_TOPICS:
            out[-1].extend(cur)
        else:
            out.append(cur)
    return out


def sections(rows: list[RoadmapItem]) -> list[dict]:
    """The roadmap as sections: per technology, the topics up to and including each checkpoint."""
    out: list[dict] = []
    open_by_tech: dict[str, dict] = {}
    for r in rows:
        tech = r.technology_id
        if r.kind in ("learn", "remediation") and r.concept_id:
            sec = open_by_tech.get(tech)
            if sec is None:
                sec = {"number": len(out) + 1, "technology_id": tech, "phase": r.phase, "item_ids": [], "concepts": [],
                       "checkpoint_id": None, "done": False}
                out.append(sec)
                open_by_tech[tech] = sec
            sec["item_ids"].append(r.id)
            sec["concepts"].append(r.concept_id)
        elif r.kind == "checkpoint":
            sec = open_by_tech.pop(tech, None)
            if sec is None:  # a checkpoint over topics the diagnostic already covered
                sec = {"number": len(out) + 1, "technology_id": tech, "phase": r.phase, "item_ids": [], "concepts": [],
                       "checkpoint_id": None, "done": False}
                out.append(sec)
            sec["item_ids"].append(r.id)
            sec["checkpoint_id"] = r.id
            sec["done"] = r.status == "done"
    return out


def locked_item_ids(rows: list[RoadmapItem]) -> set[int]:
    """Items in a section after one whose checkpoint is not passed yet: the next section unlocks after its checkpoint."""
    locked: set[int] = set()
    blocked = False
    for sec in sections(rows):
        if blocked:
            locked |= set(sec["item_ids"])
        elif sec["checkpoint_id"] and not sec["done"]:
            blocked = True
    return locked


def _tech_order(g: nx.DiGraph, concepts: list[str]) -> list[str]:
    techs = []
    for c in concepts:
        t = g.nodes[f"concept:{c}"]["tech"]
        if t not in techs:
            techs.append(t)
    tg = nx.DiGraph()
    tg.add_nodes_from(techs)
    cs = set(concepts)
    for c in concepts:
        for pre in kg.all_prereqs(g, c) & cs:
            a, b = g.nodes[f"concept:{pre}"]["tech"], g.nodes[f"concept:{c}"]["tech"]
            if a != b:
                tg.add_edge(a, b)
    try:
        return list(nx.lexicographical_topological_sort(tg, key=lambda t: techs.index(t)))
    except nx.NetworkXUnfeasible:
        return techs


def _layout(items: list[RoadmapItem], daily_hours: float, start_day: int = 0) -> int:
    used = 0.0
    for it in items:
        day = start_day + int(used // daily_hours)
        it.day_index = day
        used += it.est_hours
    return start_day + int(max(0.0, used - 1e-9) // daily_hours) + (1 if items else 0)


def active_roadmaps(db: Session, user_id: int) -> list[Roadmap]:
    """One active roadmap per goal in progress, newest first."""
    return list(db.scalars(select(Roadmap).join(LearningGoal, LearningGoal.id == Roadmap.goal_id)
                           .where(Roadmap.user_id == user_id, Roadmap.status == "active",
                                  LearningGoal.status == "active")
                           .order_by(Roadmap.id.desc())))


def active_roadmap(db: Session, user_id: int, goal_id: int | None = None) -> Roadmap:
    """The active roadmap of a goal, or the newest one when no goal is named."""
    rs = [r for r in active_roadmaps(db, user_id) if goal_id is None or r.goal_id == goal_id]
    if not rs:
        raise NotFound("No active roadmap", code="no_roadmap")
    return rs[0]


def roadmap_for(db: Session, user_id: int, concept_id: str | None = None,
                technology_id: str | None = None) -> Roadmap:
    """The roadmap an adaptation belongs to: the one with this topic (or technology) still pending,
    then any that contains it, then the newest."""
    rs = active_roadmaps(db, user_id)
    if not rs:
        raise NotFound("No active roadmap", code="no_roadmap")

    def has(r: Roadmap, pending: bool) -> bool:
        for it in items(db, r):
            hit = (concept_id and it.concept_id == concept_id) or (technology_id and it.technology_id == technology_id)
            if hit and (not pending or it.status != "done"):
                return True
        return False
    return next((r for r in rs if has(r, True)), None) or next((r for r in rs if has(r, False)), None) or rs[0]


def share_of_day(db: Session, user: User, extra: int = 0) -> float:
    """Daily learning time is shared between the roadmaps in progress."""
    n = len(active_roadmaps(db, user.id)) + extra
    return round(max(0.5, (user.daily_learning_hours or 2.0) / max(n, 1)), 2)


def rebalance(db: Session, user: User) -> None:
    """Re-split the learner's daily hours across their roadmaps and re-plan the remaining items."""
    daily = share_of_day(db, user)
    for r in active_roadmaps(db, user.id):
        if abs(r.daily_hours - daily) > 1e-6:
            r.daily_hours = daily
            reschedule(db, r)
    db.flush()


def items(db: Session, roadmap: Roadmap) -> list[RoadmapItem]:
    return list(db.scalars(select(RoadmapItem).where(RoadmapItem.roadmap_id == roadmap.id)
                           .order_by(RoadmapItem.position)))


def generate(db: Session, user: User, goal: LearningGoal, today: date | None = None) -> Roadmap:
    today = today or date.today()
    g = kg.graph(db)
    gaps = analyze(db, user.id, goal)
    gap_ids = [c["concept_id"] for c in gaps["concept_gaps"]]
    techs = {t.id: t for t in db.scalars(select(Technology))}
    prev = db.scalar(select(Roadmap).where(Roadmap.user_id == user.id, Roadmap.goal_id == goal.id)
                     .order_by(Roadmap.version.desc()))
    done_concepts: set[str] = set()
    # a new version replaces this goal's roadmap only; other goals keep theirs
    for r in db.scalars(select(Roadmap).where(Roadmap.user_id == user.id, Roadmap.goal_id == goal.id,
                                              Roadmap.status == "active")):
        r.status = "superseded"
        done_concepts |= {i.concept_id for i in items(db, r) if i.status == "done" and i.concept_id}
    db.flush()

    others = len(active_roadmaps(db, user.id))
    daily = share_of_day(db, user, extra=1)
    deadline = today + timedelta(days=user.bench_days) if user.role == "associate" and user.bench_days else None
    roadmap = Roadmap(user_id=user.id, goal_id=goal.id, version=(prev.version + 1) if prev else 1,
                      start_date=today, daily_hours=daily, deadline=deadline, notes=[])
    db.add(roadmap)
    db.flush()

    rows: list[RoadmapItem] = []
    pending = [c for c in gap_ids if c not in done_concepts]
    goal_techs = [gaps_t["technology_id"] for gaps_t in gaps["technologies"]]
    order = _tech_order(g, pending)
    # technologies already covered by the diagnostic skip teaching but still need verification
    order += [t for t in goal_techs if t not in order]
    for tech in order:
        phase = techs[tech].name
        tech_topics = [c for c in pending if g.nodes[f"concept:{c}"]["tech"] == tech]
        parts = split_sections([(c, g.nodes[f"concept:{c}"]["hours"]) for c in tech_topics])
        for k, part in enumerate(parts, 1):
            for c in part:
                node = g.nodes[f"concept:{c}"]
                gap = next(x for x in gaps["concept_gaps"] if x["concept_id"] == c)
                rows.append(RoadmapItem(roadmap_id=roadmap.id, phase=phase, kind="learn", concept_id=c,
                                        technology_id=tech, title=node["name"], est_hours=node["hours"],
                                        day_index=0, position=0, reason=gap["reason"]))
            # every section ends with its checkpoint; the next section unlocks once it is passed
            label = f"Checkpoint {k}: {phase}" if len(parts) > 1 else f"Checkpoint: {phase}"
            rows.append(RoadmapItem(roadmap_id=roadmap.id, phase=phase, kind="checkpoint", technology_id=tech,
                                    title=label, est_hours=CHECKPOINT_HOURS, day_index=0, position=0,
                                    reason="Section check: " + ", ".join(g.nodes[f"concept:{c}"]["name"] for c in part)))
        if tech not in goal_techs:
            continue
        if techs[tech].executable_language:
            rows.append(RoadmapItem(roadmap_id=roadmap.id, phase=phase, kind="assessment", technology_id=tech,
                                    title=f"Independent assessment: {phase}", est_hours=ASSESSMENT_HOURS,
                                    day_index=0, position=0, reason="Verify practical competency without AI help"))
            rows.append(RoadmapItem(roadmap_id=roadmap.id, phase=phase, kind="viva", technology_id=tech,
                                    title=f"Technical viva on your {phase} code", est_hours=VIVA_HOURS,
                                    day_index=0, position=0, reason="Explain your own submitted code"))
        elif not parts:  # nothing left to teach here: one checkpoint confirms what the diagnostic found
            rows.append(RoadmapItem(roadmap_id=roadmap.id, phase=phase, kind="checkpoint", technology_id=tech,
                                    title=f"Checkpoint: {phase}", est_hours=CHECKPOINT_HOURS,
                                    day_index=0, position=0, reason="Confirm concept understanding"))
    for i, r in enumerate(rows):
        r.position = i
    total_days = _layout(rows, daily)
    db.add_all(rows)
    notes: list[str] = []
    if deadline:
        available = (deadline - today).days
        if total_days > available:
            needed = sum(r.est_hours for r in rows) / max(available, 1)
            notes.append(f"Plan needs {total_days} days but you have {available} bench days. Increase daily learning "
                         f"to about {needed:.1f} h/day or prioritise the technologies your next project requires.")
        else:
            notes.append(f"Plan fits within your {available} bench days ({total_days} days needed).")
    if others:
        notes.append(f"Your {user.daily_learning_hours or 2.0:g} h/day is shared with {others} other goal"
                     f"{'s' if others > 1 else ''} in progress: this roadmap plans {daily:g} h/day.")
    roadmap.notes = notes
    db.flush()
    rebalance(db, user)
    return roadmap


def _first_pending_index(rows: list[RoadmapItem]) -> int:
    for i, r in enumerate(rows):
        if r.status != "done":
            return i
    return len(rows)


def reschedule(db: Session, roadmap: Roadmap, today: date | None = None) -> None:
    today = today or date.today()
    rows = items(db, roadmap)
    current_day = max(0, (today - roadmap.start_date).days)
    pending = [r for r in rows if r.status != "done"]
    _layout(pending, roadmap.daily_hours, start_day=current_day)
    db.flush()


def insert_remediation(db: Session, roadmap: Roadmap, concept_id: str, reason: str,
                       strategy: str = "targeted_practice") -> RoadmapItem:
    concept = catalog.get_concept(db, concept_id)
    rows = items(db, roadmap)
    at = _first_pending_index(rows)
    for r in rows[at:]:
        r.position += 1
    item = RoadmapItem(roadmap_id=roadmap.id, position=at,
                       phase=catalog.get_technology(db, concept.technology_id).name, kind="remediation", concept_id=concept_id, technology_id=concept.technology_id,
                       title=f"Targeted practice: {concept.name} ({strategy.replace('_', ' ')})",
                       est_hours=max(1.0, concept.est_hours / 2), day_index=0, reason=reason)
    db.add(item)
    db.flush()
    reschedule(db, roadmap)
    roadmap.version += 1
    roadmap.notes = [*roadmap.notes, f"Added targeted practice for {concept.name}: {reason}"]
    db.flush()
    return item


def add_retraining(db: Session, roadmap: Roadmap, tech_id: str, weak_concepts: list[str], reason: str) -> list[RoadmapItem]:
    """Targeted practice for each weak concept and one reassessment and viva. Idempotent: a concept that already has
    open practice, or a technology that already has an open reassessment and viva, gets nothing new."""
    open_rows = [r for r in items(db, roadmap) if r.status != "done"]
    have = {r.concept_id for r in open_rows if r.kind == "remediation"}
    added = [insert_remediation(db, roadmap, c, reason, strategy="retraining")
             for c in dict.fromkeys(weak_concepts) if c not in have]
    if any(r.technology_id == tech_id and r.kind in ("assessment", "viva") for r in open_rows):
        return added
    rows = items(db, roadmap)
    phase = catalog.get_technology(db, tech_id).name
    n = len(rows)
    db.add_all([
        RoadmapItem(roadmap_id=roadmap.id, position=n, phase=phase, kind="assessment", technology_id=tech_id,
                    title=f"Reassessment: {phase}", est_hours=ASSESSMENT_HOURS, day_index=0, reason=reason),
        RoadmapItem(roadmap_id=roadmap.id, position=n + 1, phase=phase, kind="viva", technology_id=tech_id,
                    title=f"Viva (retake): {phase}", est_hours=VIVA_HOURS, day_index=0, reason=reason),
    ])
    db.flush()
    reschedule(db, roadmap)
    return added


def complete_item(db: Session, user: User, item_id: int) -> RoadmapItem:
    item = db.get(RoadmapItem, item_id)
    if item is None or db.get(Roadmap, item.roadmap_id).user_id != user.id:
        raise NotFound("Roadmap item not found")
    item.status = "done"
    # a topic shared by several goals is learned once
    if item.concept_id and item.kind in ("learn", "remediation"):
        for r in active_roadmaps(db, user.id):
            for it in items(db, r):
                if it.concept_id == item.concept_id and it.kind == item.kind and it.status != "done":
                    it.status = "done"
    db.flush()
    return item


def close_after_verification(db: Session, user_id: int, tech_id: str) -> int:
    """The skill is verified: every open assessment, viva and retraining item for it is no longer needed."""
    n = 0
    for r in active_roadmaps(db, user_id):
        for it in items(db, r):
            if it.technology_id == tech_id and it.status != "done" and (
                    it.kind in ("assessment", "viva") or (it.kind == "remediation" and it.title.endswith("(retraining)"))):
                it.status = "done"
                n += 1
    db.flush()
    return n


def complete_kind_for_tech(db: Session, user_id: int, tech_id: str, kind: str) -> None:
    """A verification counts for every goal that needs that technology."""
    for r in active_roadmaps(db, user_id):
        for it in items(db, r):
            if it.technology_id == tech_id and it.kind == kind and it.status != "done":
                it.status = "done"
                break
    db.flush()


def slip_days(roadmap: Roadmap, rows: list[RoadmapItem], today: date | None = None) -> int:
    today = today or date.today()
    current_day = (today - roadmap.start_date).days
    pending = [r for r in rows if r.status != "done"]
    if not pending:
        return 0
    return max(0, current_day - pending[0].day_index)


def is_slipped(roadmap: Roadmap, rows: list[RoadmapItem], today: date | None = None) -> bool:
    return slip_days(roadmap, rows, today) > policy.SLIP_TOLERANCE_DAYS


def to_dict(db: Session, roadmap: Roadmap) -> dict:
    rows = items(db, roadmap)
    done = sum(r.status == "done" for r in rows)
    goal = db.get(LearningGoal, roadmap.goal_id)
    secs = sections(rows)
    section_of = {i: sec["number"] for sec in secs for i in sec["item_ids"]}
    locked = locked_item_ids(rows)
    from app.core.profiling import goal_label  # local: profiling imports nothing from here, keep it that way
    return {
        "id": roadmap.id, "goal_id": roadmap.goal_id, "version": roadmap.version,
        "goal": {"id": goal.id, "label": goal_label(db, goal), "entry_option": goal.entry_option,
                 "role_id": goal.role_id, "technology_ids": goal.technology_ids},
        "start_date": roadmap.start_date.isoformat(), "daily_hours": roadmap.daily_hours,
        "deadline": roadmap.deadline.isoformat() if roadmap.deadline else None, "notes": [n for n in roadmap.notes if not _old_skip_note(n)],
        "progress": {"done": done, "total": len(rows), "ratio": round(done / len(rows), 3) if rows else 1.0},
        "slip_days": slip_days(roadmap, rows),
        "sections": [{k: sec[k] for k in ("number", "technology_id", "phase", "concepts", "checkpoint_id", "done")}
                     for sec in secs],
        "items": [{"id": r.id, "position": r.position, "phase": r.phase, "kind": r.kind, "concept_id": r.concept_id,
                   "section": section_of.get(r.id), "locked": r.id in locked,
                   "technology_id": r.technology_id, "title": r.title, "est_hours": r.est_hours,
                   "day_index": r.day_index,
                   "date": (roadmap.start_date + timedelta(days=r.day_index)).isoformat(),
                   "week": r.day_index // 7 + 1, "status": r.status, "reason": r.reason} for r in rows],
    }


def _old_skip_note(note: str) -> bool:
    """The "Skipped N fully covered technologies" line older roadmaps stored; it is no longer shown."""
    return note.startswith("Skipped ") and "fully covered technologies" in note
