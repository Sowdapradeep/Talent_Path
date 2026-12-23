"""The chatbot inside an assessment. Asking it is allowed, but an attempt that used it is practice: it does not
complete anything. The doubts asked, together with the answers given, show where the learner is strong and weak;
each weak concept is taught again before the learner retakes the assessment without help."""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.core import catalog, xapi
from app.db.locks import lock_row
from app.db.models import AssessmentSession, Concept, User, utcnow

MAX_DOUBTS = 50


def ask(db: Session, user: User, s: AssessmentSession, *, item_id: str, concept_id: str, question: dict,
        message: str, llm, code: str | None = None) -> dict:
    """Answer a doubt during an assessment without giving the answer away, and record it."""
    concept = db.get(Concept, concept_id)
    ctx = {"concept": {"id": concept.id, "name": concept.name, "notes": concept.notes} if concept else {},
           "question": question, "code": code}
    reply = llm.check_help(ctx, message)
    lock_row(db, s)  # keep answers, submissions or events saved while the model was answering
    doubts = list(s.state.get("doubts", []))
    if len(doubts) < MAX_DOUBTS:
        doubts.append({"item_id": item_id, "concept_id": concept_id, "message": message[:1000], "reply": reply,
                       "at": utcnow().isoformat()})
    s.state = {**s.state, "doubts": doubts}
    xapi.record(db, user_id=user.id, verb="requested-hint", source="hint", concept_id=concept_id, score=0.0,
                mode="assessment", detail={"session_id": s.id, "kind": s.kind, "item_id": item_id})
    db.flush()
    return {"reply": reply, "doubts": len(doubts), "counted": False,
            "note": "You asked the chatbot, so this attempt is practice and will not complete the item. "
                    "When you finish you get a re-teach of what you asked about, then retake it on your own."}


def doubts(s: AssessmentSession) -> list[dict]:
    """Return the questions the learner asked the assessment chatbot during this session."""
    return list(s.state.get("doubts", []))


# Topic strength from the quiz answers AND the doubts asked (agreed rules):
#   correct, no doubt +1 · correct after a doubt +0.5 · wrong 0 · each doubt on the topic -0.25 (at most -0.5);
#   score = points / questions on the topic. Strong >= 0.8, needs practice >= 0.5, weak below.
DOUBT_PENALTY, MAX_DOUBT_PENALTY = 0.25, 0.5
STRONG, NEEDS_PRACTICE = 0.8, 0.5


def topic_strength(results: list[dict], doubt_list: list[dict]) -> dict[str, dict]:
    """results: [{"concept_id", "score" 0..1, "helped" bool}] per question or task."""
    asked: dict[str, list[str]] = {}
    for d in doubt_list:
        asked.setdefault(d["concept_id"], []).append(d["message"])
    out: dict[str, dict] = {}
    for r in results:
        t = out.setdefault(r["concept_id"], {"points": 0.0, "questions": 0, "right": 0, "wrong": 0, "helped_right": 0})
        t["questions"] += 1
        if r["score"] >= 1.0:
            t["right"] += 1
            if r.get("helped"):
                t["helped_right"] += 1
                t["points"] += 0.5
            else:
                t["points"] += 1.0
        else:
            t["wrong"] += 1
            t["points"] += max(0.0, r["score"]) * (0.5 if r.get("helped") else 1.0)  # part credit on a coding task
    for cid, t in out.items():
        msgs = asked.get(cid, [])
        penalty = min(MAX_DOUBT_PENALTY, DOUBT_PENALTY * len(msgs))
        score = max(0.0, (t["points"] - penalty) / t["questions"])
        label = "strong" if score >= STRONG else "needs_practice" if score >= NEEDS_PRACTICE else "weak"
        reasons = []
        if t["wrong"]:
            reasons.append(f"{t['wrong']} of {t['questions']} answered wrong")
        if t["helped_right"]:
            reasons.append(f"{t['helped_right']} right only after asking the chatbot")
        if msgs:
            reasons.append(f"you asked \"{msgs[0][:120]}\"" + (f" and {len(msgs) - 1} more" if len(msgs) > 1 else ""))
        if not reasons:
            reasons.append("all answered correctly on your own")
        t.update(score=round(score, 3), label=label, reasons=reasons, doubts=msgs)
    return out


LABELS = {"strong": "Strong", "needs_practice": "Needs practice", "weak": "Weak"}


def review(db: Session, llm, *, title: str, results: list[dict], doubt_list: list[dict], score: float,
           pass_mark: float) -> dict:
    """Summary of strong and weak areas (quiz answers and doubts together), a re-teach of every topic that is
    not strong, and an AI analysis. results: [{"concept_id", "score" 0..1, "helped"}] for each question or task."""
    topics = topic_strength(results, doubt_list)
    ids = set(topics) | {d["concept_id"] for d in doubt_list}
    names = {c.id: c for c in db.query(Concept).filter(Concept.id.in_(ids))}
    name = lambda cid: names[cid].name if cid in names else cid  # noqa: E731
    order = sorted(topics, key=lambda cid: topics[cid]["score"])  # weakest first

    strengths = [f"{name(c)}: {'; '.join(topics[c]['reasons'])}" for c in order if topics[c]["label"] == "strong"]
    needs = [f"{name(c)}: {'; '.join(topics[c]['reasons'])}" for c in order if topics[c]["label"] == "needs_practice"]
    weak = [f"{name(c)}: {'; '.join(topics[c]['reasons'])}" for c in order if topics[c]["label"] == "weak"]

    reteach = []
    for cid in [c for c in order if topics[c]["label"] != "strong"]:
        c = names.get(cid)
        if c is None:
            continue
        ctx = {"concept": {"id": c.id, "name": c.name, "notes": c.notes, "why": catalog.why(c.id)},
               "doubts": topics[cid]["doubts"], "label": topics[cid]["label"], "reasons": topics[cid]["reasons"],
               "lesson": catalog.lesson_content(c.id) or {}}
        reteach.append({"concept_id": c.id, "name": c.name, "label": topics[cid]["label"],
                        "doubts": topics[cid]["doubts"], "lesson": llm.reteach(ctx)})

    report = {"title": title, "score": score, "pass_mark": pass_mark, "help_used": len(doubt_list),
              "strengths": strengths, "needs_practice": needs, "weaknesses": weak,
              "doubts": [{"concept": name(d["concept_id"]), "message": d["message"]} for d in doubt_list],
              "topics": [{"concept_id": cid, "name": name(cid), "score": topics[cid]["score"],
                          "label": topics[cid]["label"], "reasons": topics[cid]["reasons"]} for cid in order],
              "by_concept": [{"concept_id": cid, "name": name(cid), "score": topics[cid]["score"]} for cid in order]}
    report["passed"] = score >= pass_mark and not doubt_list
    report["analysis"] = llm.analyze_check(report)
    report["reteach"] = reteach
    return report
