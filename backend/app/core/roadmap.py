"""C09 Roadmap scheduler.

Order: technologies in dependency order, concepts in prerequisite (topological) order, and inside a technology the
four curriculum stages (Foundations, Intermediate, Advanced, Master class; core/curriculum.py), each its own phase.
Mastered concepts are skipped. Stages beyond the level a goal needs come last, as "go deeper" sections after every
assessment, so they never hold the goal up. Each practical technology ends with an independent
assessment and a viva; others end with a checkpoint quiz. Items are laid out on
days using the learner's daily hours; for associates the bench days set a deadline."""
from __future__ import annotations

from datetime import date, timedelta

import networkx as nx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import catalog, policy
from app.core import knowledge_graph as kg
from app.core.curriculum import STAGES, stage_name, stage_of
from app.core.errors import Forbidden, NotFound
from app.core.gap_analysis import analyze
from app.core.mastery import is_shown, mastery_map
from app.core.profiling import goal_requirements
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


def stage_groups(topics: list[tuple[str, int]]) -> list[tuple[list[int], list[str]]]:
    """Group a technology's topics (in teaching order, with their stage) into phases: one per stage, except that a
    stage with fewer topics than a section needs joins the next one (a listed technology has one topic per stage
    until the Curriculum Agent has built its ladder). Returns [(stages, topic ids)]."""
    by_stage: dict[int, list[str]] = {}
    for cid, st in topics:
        by_stage.setdefault(st, []).append(cid)
    out: list[tuple[list[int], list[str]]] = []
    cur_st: list[int] = []
    cur: list[str] = []
    for st in sorted(by_stage):
        cur_st.append(st)
        cur.extend(by_stage[st])
        if len(cur) >= policy.SECTION_MIN_TOPICS:
            out.append((cur_st, cur))
            cur_st, cur = [], []
    if cur:
        if out:
            out[-1][0].extend(cur_st)
            out[-1][1].extend(cur)
        else:
            out.append((cur_st, cur))
    return out


def phase_name(tech_name: str, stages: list[int]) -> str:
    """Name a roadmap phase from its technology and the curriculum stages it covers (for example 'Python · Foundations
    to Advanced').
    """
    if not stages:
        return tech_name
    first, last = stage_name(min(stages)), stage_name(max(stages))
    return f"{tech_name} · {first}" if first == last else f"{tech_name} · {first} to {last}"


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
    """Return a roadmap's items in order."""
    return list(db.scalars(select(RoadmapItem).where(RoadmapItem.roadmap_id == roadmap.id)
                           .order_by(RoadmapItem.position)))


def generate(db: Session, user: User, goal: LearningGoal, today: date | None = None) -> Roadmap:
    """Build the learner's roadmap for a goal: gap concepts in prerequisite order, laid out over days by their daily
    hours, with checks and checkpoints.
    """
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
    reasons = {x["concept_id"]: x["reason"] for x in gaps["concept_gaps"]}
    for tech in order:
        name = techs[tech].name
        phase = name
        tech_topics = [c for c in pending if g.nodes[f"concept:{c}"]["tech"] == tech]
        taught = _stage_rows(roadmap.id, g, tech, name, tech_topics, reasons, rows)
        if taught:
            phase = rows[-1].phase
        if tech not in goal_techs:
            continue
        if verifiable(techs[tech]):
            rows.append(RoadmapItem(roadmap_id=roadmap.id, phase=phase, kind="assessment", technology_id=tech,
                                    title=f"Independent assessment: {name}", est_hours=ASSESSMENT_HOURS,
                                    day_index=0, position=0, reason="Verify practical competency without AI help"))
            rows.append(RoadmapItem(roadmap_id=roadmap.id, phase=phase, kind="viva", technology_id=tech,
                                    title=f"Technical viva on your {name} code", est_hours=VIVA_HOURS,
                                    day_index=0, position=0, reason="Explain your own submitted code"))
        elif not taught:  # nothing left to teach here: one checkpoint confirms what the diagnostic found
            rows.append(RoadmapItem(roadmap_id=roadmap.id, phase=phase, kind="checkpoint", technology_id=tech,
                                    title=f"Checkpoint: {phase}", est_hours=CHECKPOINT_HOURS,
                                    day_index=0, position=0, reason="Confirm concept understanding"))
    # the stages past the level this goal needs: the full depth, after every assessment so they never hold it up
    deeper = _deeper_topics(db, g, user.id, goal, set(pending) | done_concepts)
    for tech in goal_techs:
        tech_topics = [c for c in deeper if g.nodes[f"concept:{c}"]["tech"] == tech]
        _stage_rows(roadmap.id, g, tech, techs[tech].name, tech_topics,
                    dict.fromkeys(tech_topics, "Go deeper: beyond the level this goal needs (optional)"), rows)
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


def verifiable(tech: Technology) -> bool:
    """A practical assessment exists: coding problems for a language, or projects for a stack (core/projects)."""
    from app.core import projects
    return bool(tech.executable_language) or projects.available(tech.id)


def _stage_rows(roadmap_id: int, g, tech: str, tech_name: str, topics: list[str], reasons: dict[str, str],
                rows: list[RoadmapItem]) -> int:
    """Learn items and checkpoints for a technology's topics, stage by stage (each stage its own phase, split into
    sections that end in a checkpoint). Appends to rows; returns the number of sections."""
    n = 0
    staged = [(c, stage_of(g.nodes[f"concept:{c}"]["difficulty"])) for c in topics]
    for stages, cids in stage_groups(staged):
        phase = phase_name(tech_name, stages)
        parts = split_sections([(c, g.nodes[f"concept:{c}"]["hours"]) for c in cids])
        for k, part in enumerate(parts, 1):
            for c in part:
                node = g.nodes[f"concept:{c}"]
                rows.append(RoadmapItem(roadmap_id=roadmap_id, phase=phase, kind="learn", concept_id=c,
                                        technology_id=tech, title=node["name"], est_hours=node["hours"],
                                        day_index=0, position=0, reason=reasons.get(c, "Not yet assessed")))
            # every section ends with its checkpoint; the next section unlocks once it is passed
            label = f"Checkpoint {k}: {phase}" if len(parts) > 1 else f"Checkpoint: {phase}"
            rows.append(RoadmapItem(roadmap_id=roadmap_id, phase=phase, kind="checkpoint", technology_id=tech,
                                    title=label, est_hours=CHECKPOINT_HOURS, day_index=0, position=0,
                                    reason="Section check: " + ", ".join(g.nodes[f"concept:{c}"]["name"] for c in part)))
        n += len(parts)
    return n


def _deeper_topics(db: Session, g, user_id: int, goal: LearningGoal, planned: set[str]) -> list[str]:
    """Topics of the goal's technologies in stages above the level the goal needs, not yet shown or planned."""
    levels, _ = goal_requirements(db, goal)
    m = mastery_map(db, user_id)
    out: set[str] = set()
    for tech, level in levels.items():
        for c in kg.concepts_for_technology(g, tech, max_difficulty=max(STAGES)):
            if g.nodes[f"concept:{c}"]["difficulty"] > max(1, level) and c not in planned and not is_shown(m.get(c)):
                out.add(c)
    return kg.topological_order(g, out) if out else []


def _first_pending_index(rows: list[RoadmapItem]) -> int:
    for i, r in enumerate(rows):
        if r.status != "done":
            return i
    return len(rows)


def reschedule(db: Session, roadmap: Roadmap, today: date | None = None) -> None:
    """Lay out the remaining items again from today, keeping finished items where they are."""
    today = today or date.today()
    rows = items(db, roadmap)
    current_day = max(0, (today - roadmap.start_date).days)
    pending = [r for r in rows if r.status != "done"]
    _layout(pending, roadmap.daily_hours, start_day=current_day)
    db.flush()


def insert_remediation(db: Session, roadmap: Roadmap, concept_id: str, reason: str,
                       strategy: str = "targeted_practice") -> RoadmapItem:
    """Insert a re-teaching item for a weak concept before the next pending item, and shift the rest down."""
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
    roadmap.version += 1  # no plan tip: the practice item shows on the roadmap with its reason
    db.flush()
    return item


def order_practice(db: Session, roadmap: Roadmap) -> bool:
    """Puts the open targeted-practice items in learning order, prerequisites and easier topics first, keeping the
    places they hold on the roadmap. Each practice item is inserted at the front, so without this several weak topics
    would come out hardest first. Returns True when anything moved."""
    rows = [r for r in items(db, roadmap) if r.kind == "remediation" and r.status != "done" and r.concept_id]
    if len(rows) < 2:
        return False
    order = kg.topological_order(kg.graph(db), {r.concept_id for r in rows})
    rank = {c: i for i, c in enumerate(order)}
    # every technology stays together (in the order it first appears), each one from its basics up
    first_seen: dict[str | None, int] = {}
    for r in sorted(rows, key=lambda r: r.position):
        first_seen.setdefault(r.technology_id, len(first_seen))
    wanted = sorted(rows, key=lambda r: (first_seen[r.technology_id], rank.get(r.concept_id, len(rank)), r.position))
    places = sorted(r.position for r in rows)
    if [r.id for r in wanted] == [r.id for r in sorted(rows, key=lambda r: r.position)]:
        return False
    for r, at in zip(wanted, places):
        r.position = at
    db.flush()
    reschedule(db, roadmap)
    return True


def order_all_practice(db: Session) -> int:
    """Runs order_practice on every active roadmap that has open targeted practice; returns how many changed."""
    ids = set(db.scalars(select(RoadmapItem.roadmap_id).join(Roadmap, Roadmap.id == RoadmapItem.roadmap_id)
                         .where(Roadmap.status == "active", RoadmapItem.kind == "remediation",
                                RoadmapItem.status != "done")))
    return sum(order_practice(db, db.get(Roadmap, i)) for i in sorted(ids))


def add_retraining(db: Session, roadmap: Roadmap, tech_id: str, weak_concepts: list[str], reason: str) -> list[RoadmapItem]:
    """Targeted practice for each weak concept and one reassessment and viva. Idempotent: a concept that already has
    open practice, or a technology that already has an open reassessment and viva, gets nothing new."""
    open_rows = [r for r in items(db, roadmap) if r.status != "done"]
    have = {r.concept_id for r in open_rows if r.kind == "remediation"}
    added = [insert_remediation(db, roadmap, c, reason, strategy="retraining")
             for c in dict.fromkeys(weak_concepts) if c not in have]
    order_practice(db, roadmap)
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


def assessment_readiness(db: Session, user_id: int) -> dict[str, dict]:
    """Per technology on an active roadmap with an open assessment: {"ready", "left"}. An assessment opens only when
    every topic, targeted practice and checkpoint of that technology before it on the roadmap is done."""
    out: dict[str, dict] = {}
    for r in active_roadmaps(db, user_id):
        rows = items(db, r)
        for i, it in enumerate(rows):
            if it.kind != "assessment" or it.status == "done":
                continue
            left = sum(1 for x in rows[:i] if x.technology_id == it.technology_id and x.status != "done"
                       and x.kind in ("learn", "remediation", "checkpoint"))
            prev = out.get(it.technology_id)
            if prev is None or left < prev["left"]:
                out[it.technology_id] = {"ready": left == 0, "left": left}
    return out


def require_assessment_ready(db: Session, user: User, tech_id: str) -> None:
    """Refuse to open a technology's assessment until its roadmap topics are learned; the message says how many are
    left.
    """
    state = assessment_readiness(db, user.id).get(tech_id)
    if state is None:
        raise Forbidden("This assessment opens on your roadmap: choose a goal with this technology and learn its "
                        "topics first.", code="assessment_locked")
    if not state["ready"]:
        n = state["left"]
        raise Forbidden(f"Finish your roadmap first: {n} topic{'s' if n != 1 else ''} and checkpoint"
                        f"{'s' if n != 1 else ''} of this technology are still open.", code="assessment_locked")


def complete_item(db: Session, user: User, item_id: int) -> RoadmapItem:
    """Mark the learner's roadmap item done; a topic shared by several goals is marked done in all of them."""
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
    """Return how many days the learner is behind schedule (0 if on time or finished)."""
    today = today or date.today()
    current_day = (today - roadmap.start_date).days
    pending = [r for r in rows if r.status != "done"]
    if not pending:
        return 0
    return max(0, current_day - pending[0].day_index)


def is_slipped(roadmap: Roadmap, rows: list[RoadmapItem], today: date | None = None) -> bool:
    """Return True if the learner is further behind than the allowed tolerance."""
    return slip_days(roadmap, rows, today) > policy.SLIP_TOLERANCE_DAYS


def to_dict(db: Session, roadmap: Roadmap) -> dict:
    """Return a roadmap for the API: items with sections, locked items, progress and the goal name."""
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
    """Lines older roadmaps stored that are no longer shown: "Skipped N fully covered technologies", and the
    "Added targeted practice for ..." line written for every practice item (the item itself shows its reason)."""
    return (note.startswith("Skipped ") and "fully covered technologies" in note) or note.startswith("Added targeted practice for ")
