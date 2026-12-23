"""What a mentor sees about one learner's activity and progress, built from recorded data only.

Activity: last sign-in and visit (UserActivity), last practice and the topic practised (Evidence), and the topic the
roadmap is on now. Progress: the learning stage (goal, roadmap, verification), the topics with the most mistakes
(scored practice below 50%), and weekly practice accuracy over the last eight weeks. Anything without data is None or
an empty list, and the screen shows a plain "not enough data" note instead."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import activity, profiling
from app.db.models import (Concept, ConceptMastery, Evidence, Roadmap, RoadmapItem, Technology, User,
                           VerifiedSkill, utcnow)

# answers and code that show understanding (the chatbot, hints and inferred diagnostic answers do not)
PRACTICE = ("code_run", "exercise", "quiz", "topic_check")
SCORED = ("code_run", "exercise", "quiz", "topic_check", "assessment", "viva", "diagnostic")
MISTAKE_BELOW = 0.5
WEEKS = 8
MIN_WEEKS = 2
STAGE_BY_KIND = {"learn": "Learning", "remediation": "Re-learning a weak topic",
                 "assessment": "Independent assessment", "viva": "Viva"}


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat(timespec="seconds") if dt else None


def _names(db: Session, concept_ids) -> dict[str, tuple[str, str]]:
    """concept id -> (topic name, technology name)."""
    ids = [c for c in set(concept_ids) if c]
    if not ids:
        return {}
    rows = db.execute(select(Concept.id, Concept.name, Technology.name)
                      .join(Technology, Technology.id == Concept.technology_id).where(Concept.id.in_(ids))).all()
    return {cid: (name, tech) for cid, name, tech in rows}


def _topic(db: Session, concept_id: str | None) -> dict | None:
    if not concept_id:
        return None
    name, tech = _names(db, [concept_id]).get(concept_id, (concept_id, None))
    return {"concept_id": concept_id, "name": name, "technology": tech}


def _current_item(db: Session, user_id: int) -> tuple[Roadmap | None, RoadmapItem | None, int, int]:
    from app.core.roadmap import active_roadmaps
    rms = active_roadmaps(db, user_id)
    if not rms:
        return None, None, 0, 0
    rm = rms[0]
    items = list(db.scalars(select(RoadmapItem).where(RoadmapItem.roadmap_id == rm.id).order_by(RoadmapItem.position)))
    done = sum(i.status == "done" for i in items)
    current = next((i for i in items if i.status not in ("done", "superseded")), None)
    return rm, current, done, len(items)


def activity_out(db: Session, user: User) -> dict:
    """Return a learner's recorded activity for their managers: last sign-in and visit, last practice and topic, and
    current roadmap step.
    """
    last_login, last_seen = activity.times(db, user.id)
    last = db.scalar(select(Evidence).where(Evidence.user_id == user.id, Evidence.source.in_(PRACTICE))
                     .order_by(Evidence.created_at.desc(), Evidence.id.desc()).limit(1))
    _, current, _, _ = _current_item(db, user.id)
    return {
        "last_login": _iso(last_login),
        "last_seen": _iso(last_seen),
        "last_practice": _iso(last.created_at) if last else None,
        "last_practised": _topic(db, last.concept_id) if last else None,
        "current_module": ({"title": current.title, "phase": current.phase, "kind": current.kind,
                            "topic": _topic(db, current.concept_id)} if current else None),
    }


def stage_out(db: Session, user: User) -> dict:
    """Return the learner's stage (not started, learning, assessment, verified and so on) for their current goal, with
    progress counts.
    """
    goals = profiling.active_goals(db, user.id)
    verified = list(db.scalars(select(VerifiedSkill).where(VerifiedSkill.user_id == user.id, VerifiedSkill.met.is_(True))
                               .order_by(VerifiedSkill.verified_at.desc())))
    if not goals:
        if verified:
            return {"stage": "Verified", "detail": "No goal in progress; skills already verified.", "goal": None,
                    "done": None, "total": None}
        return {"stage": "Not started", "detail": "Has not chosen a learning goal yet.", "goal": None,
                "done": None, "total": None}
    goal = goals[0]
    label = profiling.goal_label(db, goal)
    rm, current, done, total = _current_item(db, user.id)
    if rm is None or total == 0:
        return {"stage": "Diagnostic", "detail": f"Chose {label}; the diagnostic and roadmap are not finished yet.",
                "goal": label, "done": None, "total": None}
    if current is None:
        techs = set(goal.technology_ids or [])
        if any(v.technology_id in techs for v in verified):
            return {"stage": "Verified", "detail": f"Finished the {label} roadmap and passed verification.",
                    "goal": label, "done": done, "total": total}
        return {"stage": "Roadmap complete", "detail": f"Finished every topic of the {label} roadmap.",
                "goal": label, "done": done, "total": total}
    stage = STAGE_BY_KIND.get(current.kind, "Learning")
    return {"stage": stage, "detail": f"{current.phase}: {current.title}", "goal": label, "done": done, "total": total}


def _kind(e: Evidence) -> str:
    """The kind of mistake: the error the code raised (such as KeyError), a timeout, wrong output or wrong answers."""
    d = e.detail or {}
    if d.get("error_type"):
        return str(d["error_type"])
    if d.get("status") == "timeout":
        return "too slow (timed out)"
    return "wrong output" if e.source in ("code_run", "exercise", "assessment") else "wrong answers"


def mistakes_out(db: Session, user: User, limit: int = 5) -> list[dict]:
    """Return the topics the learner gets wrong most often (from scored answers), most frequent first."""
    rows = list(db.scalars(select(Evidence).where(Evidence.user_id == user.id, Evidence.source.in_(SCORED),
                                                  Evidence.score.is_not(None), Evidence.concept_id.is_not(None))))
    attempts: Counter = Counter()
    wrong: Counter = Counter()
    last: dict[str, datetime] = {}
    kinds: dict[str, Counter] = defaultdict(Counter)
    for e in rows:
        if (e.detail or {}).get("skipped"):
            continue
        attempts[e.concept_id] += 1
        if e.score < MISTAKE_BELOW:
            wrong[e.concept_id] += 1
            last[e.concept_id] = max(last.get(e.concept_id, e.created_at), e.created_at)
            kinds[e.concept_id][_kind(e)] += 1
    if not wrong:
        return []
    names = _names(db, wrong)
    states = dict(db.execute(select(ConceptMastery.concept_id, ConceptMastery.state).where(
        ConceptMastery.user_id == user.id, ConceptMastery.concept_id.in_(list(wrong)))).all())
    top = sorted(wrong, key=lambda c: (-wrong[c], -last[c].timestamp()))[:limit]
    return [{"concept_id": c, "topic": names.get(c, (c, None))[0], "technology": names.get(c, (c, None))[1],
             "mistakes": wrong[c], "attempts": attempts[c], "kind": kinds[c].most_common(1)[0][0],
             "last": _iso(last[c]), "now_mastered": states.get(c) == "mastered"} for c in top]


def improvement_out(db: Session, user: User, now: datetime | None = None) -> dict:
    """Return weekly answer accuracy over the last weeks and whether it is improving."""
    now = now or utcnow()
    week0 = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0) \
        - timedelta(weeks=WEEKS - 1)
    rows = db.execute(select(Evidence.created_at, Evidence.score).where(
        Evidence.user_id == user.id, Evidence.source.in_(SCORED), Evidence.score.is_not(None),
        Evidence.created_at >= week0)).all()
    buckets: dict[int, list[float]] = defaultdict(list)
    for at, score in rows:
        buckets[(at - week0).days // 7].append(score)
    weeks = [{"week_start": (week0 + timedelta(weeks=i)).date().isoformat(),
              "accuracy": round(sum(buckets[i]) / len(buckets[i]), 3) if buckets.get(i) else None,
              "answers": len(buckets.get(i, []))} for i in range(WEEKS)]
    filled = [w for w in weeks if w["accuracy"] is not None]
    if len(filled) < MIN_WEEKS:
        return {"weeks": weeks, "enough": False, "first": None, "latest": None, "change": None}
    first, latest = filled[0], filled[-1]
    return {"weeks": weeks, "enough": True, "first": first, "latest": latest,
            "change": round(latest["accuracy"] - first["accuracy"], 3)}


def for_mentor(db: Session, user: User) -> dict:
    """Return everything a manager or mentor sees about a learner's progress: activity, stage, major mistakes and weekly
    improvement.
    """
    return {"activity": activity_out(db, user), "stage": stage_out(db, user), "mistakes": mistakes_out(db, user),
            "improvement": improvement_out(db, user)}
