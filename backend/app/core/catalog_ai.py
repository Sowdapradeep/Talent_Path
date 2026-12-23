"""AI-created technology stacks and career roles (learners' wishes that were not listed).

Flow: the learner names what they want -> if it is already listed (or already created for someone else) that
item is used -> otherwise the AI model writes it as JSON -> the reply is checked and trimmed here -> it is saved
as ordinary catalog rows (technology + topics in learning order, or role + required technologies) plus the
why-texts and quiz questions. The creator can start at once; everyone else sees it after an administrator
approves it. Without an AI model nothing is created: no template content is invented.
"""
from __future__ import annotations

import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.llm import get_llm
from app.core import catalog
from app.core import knowledge_graph as kg
from app.core.errors import Conflict, Forbidden, Invalid, NotFound
from app.db.models import (CareerRole, CatalogRequest, Concept, ConceptPrereq, RoleTechnology, Technology, User,
                           utcnow)

KINDS = ("technology", "role")
MIN_TOPICS, MAX_TOPICS = 4, 12
MAX_NEW_TECHS_PER_ROLE = 3
MAX_PER_DAY = 5

SYSTEM = ("You design learning paths for TalentPath, Virtusa's learning platform for students and software "
          "associates. You write accurate, beginner-friendly content in plain English. Reply with JSON only.")


# ---------- visibility ----------

def hidden_ids(db: Session, user: User | None) -> tuple[set[str], set[str]]:
    """(technology ids, role ids) this user must not see: AI-created, not approved, not asked for by them."""
    rows = list(db.scalars(select(CatalogRequest)))
    approved = {r.ref_id for r in rows if r.status == "approved"}
    mine = {r.ref_id for r in rows if user is not None and r.created_by == user.id}
    hidden = {(r.kind, r.ref_id) for r in rows if r.ref_id not in approved and r.ref_id not in mine}
    return ({i for k, i in hidden if k == "technology"}, {i for k, i in hidden if k == "role"})


def ai_labels(db: Session) -> dict[str, str]:
    """ref id -> status, for every AI-created item (the catalog marks them 'AI-created')."""
    out: dict[str, str] = {}
    for r in db.scalars(select(CatalogRequest)):
        if r.status == "approved" or r.ref_id not in out:
            out[r.ref_id] = r.status
    return out


def require_visible(db: Session, user: User, technology_ids: list[str], role_id: str | None) -> None:
    """Raise NotFound if the user asks for an AI-created technology or role that is still waiting for review and was not
    created for them.
    """
    techs, roles = hidden_ids(db, user)
    if role_id in roles or any(t in techs for t in technology_ids):
        raise NotFound("That item is waiting for review and is not available to you yet.")


# ---------- in-process copy of why-texts and quiz questions ----------

def refresh(db: Session) -> None:
    """Load the why-texts and quiz questions of every AI-created technology into the catalog's memory."""
    why: dict[str, str] = {}
    questions: dict[str, list[dict]] = {}
    for r in db.scalars(select(CatalogRequest).where(CatalogRequest.kind == "technology",
                                                     CatalogRequest.content.is_not(None))):
        for t in (r.content or {}).get("topics", []):
            if t.get("why"):
                why[t["id"]] = t["why"]
            questions[t["id"]] = t.get("quiz", [])
    catalog.set_ai_content(why, questions)


# ---------- matching what already exists ----------

def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9+#]+", " ", text.lower()).strip()


def _slug(text: str, limit: int) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (s[:limit].rstrip("-")) or "item"


def find_existing(db: Session, kind: str, wish: str) -> Technology | CareerRole | None:
    """Return a listed technology or role whose name or id matches the wish (ignoring case and punctuation), or None."""
    w = _norm(wish)
    model = Technology if kind == "technology" else CareerRole
    for item in db.scalars(select(model)):
        if w in (_norm(item.name), _norm(item.id)):
            return item
    return None


# ---------- checking the model's reply ----------

def _parse(raw: str | None) -> dict:
    if not raw:
        raise Invalid("The AI model is not available right now, so nothing was created. Try again later.")
    try:
        data = json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
    except ValueError:
        raise Invalid("The AI reply could not be read. Please try again.") from None
    if not isinstance(data, dict):
        raise Invalid("The AI reply could not be read. Please try again.")
    if data.get("reject"):
        raise Invalid(f"Not created: {str(data['reject'])[:200]}")
    return data


def _text(v, limit: int) -> str:
    return re.sub(r"\s+", " ", str(v or "")).strip()[:limit]


def _clean_quiz(raw, cid: str) -> list[dict]:
    out = []
    for i, q in enumerate(raw if isinstance(raw, list) else []):
        if not isinstance(q, dict):
            continue
        prompt = _text(q.get("prompt") or q.get("question"), 300)
        options = [_text(o, 200) for o in (q.get("options") or []) if _text(o, 200)]
        try:
            answer = int(q.get("answer"))
        except (TypeError, ValueError):
            continue
        if not prompt or len(options) != 4 or len({o.lower() for o in options}) != 4 or not 0 <= answer < 4:
            continue
        out.append({"id": f"ai.{cid}.{len(out) + 1}", "concept": cid, "type": "mcq", "generated": True,
                    "difficulty": 1, "prompt": prompt, "options": options, "answer": answer,
                    "explanation": _text(q.get("explanation"), 300)})
        if len(out) == 4:
            break
    return out


def _clean_technology(data: dict, tech_id: str) -> dict:
    name = _text(data.get("name"), 100)
    topics_in = data.get("topics") if isinstance(data.get("topics"), list) else []
    topics, seen = [], set()
    for t in topics_in:
        if not isinstance(t, dict):
            continue
        tname = _text(t.get("name"), 150)
        notes = _text(t.get("notes"), 800)
        if not tname or not notes or tname.lower() in seen:
            continue
        seen.add(tname.lower())
        cid = f"{tech_id}.{_slug(tname, 76 - len(tech_id))}"
        n = 2
        while any(t["id"] == cid for t in topics):  # "Arrays & Lists" and "Arrays / Lists" share a slug
            cid, n = f"{tech_id}.{_slug(tname, 73 - len(tech_id))}-{n}", n + 1
        try:
            difficulty = min(3, max(1, int(t.get("difficulty", 1))))
            hours = min(10.0, max(0.5, float(t.get("hours", 2))))
        except (TypeError, ValueError):
            difficulty, hours = 1, 2.0
        topics.append({"id": cid, "name": tname, "notes": notes, "why": _text(t.get("why"), 400),
                       "difficulty": difficulty, "hours": hours, "quiz": _clean_quiz(t.get("quiz"), cid)})
        if len(topics) == MAX_TOPICS:
            break
    if not name or len(topics) < MIN_TOPICS:
        raise Invalid("The AI reply did not contain a usable learning path. Please try again.")
    return {"name": name, "category": _text(data.get("category"), 50) or "AI-created",
            "description": _text(data.get("description"), 400), "topics": topics}


# ---------- prompts ----------

def _technology_prompt(wish: str, existing: list[str]) -> str:
    return (f'A learner wants to learn: "{wish}".\n'
            f"Already listed technologies (do not recreate these): {', '.join(existing)}.\n"
            "If the wish is one of the listed technologies under another name, reply {\"existing\": \"<listed name>\"}.\n"
            "If it is not a real software technology, framework, language or tool, or is inappropriate, reply "
            "{\"reject\": \"<short reason>\"}.\n"
            "Otherwise reply with this JSON:\n"
            '{"name": "<official name>", "category": "<Language | Framework | Database | Cloud | DevOps | Tool | '
            'Concept>", "description": "<one sentence>", "topics": [{"name": "<topic>", "notes": "<the key idea in '
            '2-3 accurate sentences>", "why": "<1-2 sentences: the problem it solves and what goes wrong without '
            'it>", "difficulty": 1, "hours": 2, "quiz": [{"prompt": "<question>", "options": ["a", "b", "c", "d"], '
            '"answer": 0, "explanation": "<why that option is right>"}]}]}\n'
            f"Rules: {MIN_TOPICS + 2}-10 topics in the order they should be learned, from fundamentals "
            "(difficulty 1) to job-ready (difficulty 3); hours 1-6 each; exactly 3 quiz questions per topic, each with "
            "4 distinct options and exactly one correct answer (answer = its 0-based index), testing understanding "
            "rather than trivia. Do not ask about exact commands, version numbers or install steps, which change "
            "over time. Be factually correct; if unsure about a detail, leave it out.")


def _role_prompt(wish: str, existing: list[str]) -> str:
    return (f'A learner wants to become: "{wish}".\n'
            f"Technologies already listed (use these exact names where they fit): {', '.join(existing)}.\n"
            "If it is not a real job in software or IT, or is inappropriate, reply {\"reject\": \"<short reason>\"}.\n"
            "Otherwise reply with this JSON:\n"
            '{"name": "<job title>", "description": "<one sentence: what this person does>", '
            '"technologies": [{"name": "<technology>", "level": 2}]}\n'
            "Rules: 4-8 technologies the job really needs, most important first; level 1 = basics, 2 = working "
            f"knowledge, 3 = strong. Prefer listed technologies; at most {MAX_NEW_TECHS_PER_ROLE} that are not listed.")


# ---------- creating ----------

def _unique_id(db: Session, model, base: str) -> str:
    rid, n = base, 2
    while db.get(model, rid) is not None:
        rid = f"{base[:56]}-{n}"
        n += 1
    return rid


def _attach(db: Session, user: User, kind: str, ref_id: str, name: str, wish: str) -> CatalogRequest:
    """A second learner asking for an item created for someone else gets it too (before review)."""
    mine = db.scalar(select(CatalogRequest).where(CatalogRequest.ref_id == ref_id,
                                                  CatalogRequest.created_by == user.id))
    if mine:
        return mine
    first = db.scalar(select(CatalogRequest).where(CatalogRequest.ref_id == ref_id).order_by(CatalogRequest.id))
    row = CatalogRequest(kind=kind, ref_id=ref_id, name=name, wish=wish, created_by=user.id,
                         status=first.status if first else "pending")
    db.add(row)
    db.flush()
    return row


def _create_technology(db: Session, user: User, wish: str, llm) -> tuple[Technology, bool]:
    existing = find_existing(db, "technology", wish)
    if existing:
        return existing, False
    data = _parse(llm.catalog_json(SYSTEM, _technology_prompt(wish, [t.name for t in db.scalars(select(Technology))])))
    if data.get("existing"):
        match = find_existing(db, "technology", str(data["existing"]))
        if match:
            return match, False
    tech_id = _unique_id(db, Technology, "ai-" + _slug(str(data.get("name") or wish), 40))
    content = _clean_technology(data, tech_id)
    again = find_existing(db, "technology", content["name"])  # the model gave the official name of a listed one
    if again:
        return again, False
    db.add(Technology(id=tech_id, name=content["name"], category=content["category"], executable_language=None))
    db.flush()
    prev = None
    for t in content["topics"]:
        db.add(Concept(id=t["id"], technology_id=tech_id, name=t["name"], difficulty=t["difficulty"],
                       est_hours=t["hours"], notes=t["notes"]))
        db.flush()
        if prev:  # learning order: each topic builds on the one before
            db.add(ConceptPrereq(concept_id=t["id"], prereq_id=prev))
        prev = t["id"]
    db.add(CatalogRequest(kind="technology", ref_id=tech_id, name=content["name"], wish=wish[:300],
                          created_by=user.id, content=content))
    db.flush()
    return db.get(Technology, tech_id), True


def create(db: Session, user: User, kind: str, wish: str) -> dict:
    """Use the listed item if there is one, otherwise have the AI create it. Returns what the learner gets."""
    if kind not in KINDS:
        raise Invalid("Choose a technology stack or a career role.")
    wish = _text(wish, 120)
    if len(wish) < 2:
        raise Invalid("Type the technology or role you want.")
    today = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    made_today = len(list(db.scalars(select(CatalogRequest.id).where(
        CatalogRequest.created_by == user.id, CatalogRequest.content.is_not(None), CatalogRequest.created_at >= today))))
    if made_today >= MAX_PER_DAY:
        raise Conflict(f"You can create up to {MAX_PER_DAY} new items a day. Try again tomorrow.")
    llm = get_llm()
    if kind == "technology":
        tech, created = _create_technology(db, user, wish, llm)
        req = db.scalar(select(CatalogRequest).where(CatalogRequest.ref_id == tech.id))
        if req is not None:
            _attach(db, user, "technology", tech.id, tech.name, wish)
        db.commit()
        refresh(db)
        kg.reset_cache()  # the cached skill graph must know the new technology and its topics
        return {"kind": kind, "id": tech.id, "name": tech.name, "created": created,
                "status": _status(db, tech.id), "topics": len(catalog.concepts_of(db, tech.id))}

    role = find_existing(db, "role", wish)
    if role:
        if db.scalar(select(CatalogRequest).where(CatalogRequest.ref_id == role.id)):
            _attach(db, user, "role", role.id, role.name, wish)
        db.commit()
        return {"kind": kind, "id": role.id, "name": role.name, "created": False, "status": _status(db, role.id),
                "technologies": catalog.role_requirements(db, role.id)}
    data = _parse(llm.catalog_json(SYSTEM, _role_prompt(wish, [t.name for t in db.scalars(select(Technology))])))
    name = _text(data.get("name"), 100) or wish
    match = find_existing(db, "role", name)
    if match:
        db.commit()
        return {"kind": kind, "id": match.id, "name": match.name, "created": False,
                "status": _status(db, match.id), "technologies": catalog.role_requirements(db, match.id)}
    reqs: dict[str, int] = {}
    new_techs: list[str] = []
    for t in (data.get("technologies") if isinstance(data.get("technologies"), list) else [])[:8]:
        if not isinstance(t, dict) or not _text(t.get("name"), 100):
            continue
        try:
            level = min(3, max(1, int(t.get("level", 2))))
        except (TypeError, ValueError):
            level = 2
        tech = find_existing(db, "technology", _text(t["name"], 100))
        if tech is None:
            if len(new_techs) >= MAX_NEW_TECHS_PER_ROLE:
                continue
            try:
                tech, created = _create_technology(db, user, _text(t["name"], 100), llm)
            except Invalid:
                continue  # skip a technology the model could not describe well; the role keeps the rest
            if created:
                new_techs.append(tech.id)
        reqs[tech.id] = max(level, reqs.get(tech.id, 0))
    if len(reqs) < 3:
        raise Invalid("The AI reply did not list enough technologies for this role. Please try again.")
    role_id = _unique_id(db, CareerRole, "ai-" + _slug(name, 40))
    db.add(CareerRole(id=role_id, name=name, description=_text(data.get("description"), 400)))
    db.flush()
    for tid, level in reqs.items():
        db.add(RoleTechnology(role_id=role_id, technology_id=tid, required_level=level))
    db.add(CatalogRequest(kind="role", ref_id=role_id, name=name, wish=wish[:300], created_by=user.id,
                          content={"description": _text(data.get("description"), 400), "technologies": reqs,
                                   "new_technologies": new_techs}))
    db.commit()
    refresh(db)
    kg.reset_cache()
    return {"kind": kind, "id": role_id, "name": name, "created": True, "status": "pending",
            "technologies": reqs, "new_technologies": new_techs}


def _status(db: Session, ref_id: str) -> str:
    """'listed' for curated items, otherwise the review status of the AI-created one."""
    statuses = {r.status for r in db.scalars(select(CatalogRequest).where(CatalogRequest.ref_id == ref_id))}
    if not statuses:
        return "listed"
    return "approved" if "approved" in statuses else ("rejected" if statuses == {"rejected"} else "pending")


# ---------- review (administrators) ----------

def _creator_row(db: Session, ref_id: str) -> CatalogRequest:
    row = db.scalar(select(CatalogRequest).where(CatalogRequest.ref_id == ref_id,
                                                 CatalogRequest.content.is_not(None)).order_by(CatalogRequest.id))
    if row is None:
        raise NotFound("Unknown AI-created item")
    return row


def review_list(db: Session, status: str | None = None) -> list[dict]:
    """List AI-created items for the administrator's review page, optionally filtered by status, with who asked for
    them.
    """
    rows = list(db.scalars(select(CatalogRequest).order_by(CatalogRequest.created_at.desc())))
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_({r.created_by for r in rows})))} if rows else {}
    out = []
    for r in rows:
        if r.content is None:
            continue
        st = _status(db, r.ref_id)
        if status and st != status:
            continue
        requesters = [x for x in rows if x.ref_id == r.ref_id]
        c = r.content or {}
        out.append({
            "id": r.id, "kind": r.kind, "ref_id": r.ref_id, "name": r.name, "wish": r.wish, "status": st,
            "created_at": r.created_at.isoformat(), "review_note": r.review_note,
            "requested_by": [{"id": x.created_by, "name": users[x.created_by].name if x.created_by in users else "",
                              "role": users[x.created_by].role if x.created_by in users else ""} for x in requesters],
            "category": c.get("category"), "description": c.get("description"),
            "topics": [{"id": t["id"], "name": t["name"], "notes": t["notes"], "why": t.get("why"),
                        "difficulty": t["difficulty"], "hours": t["hours"], "quiz": t.get("quiz", [])}
                       for t in c.get("topics", [])],
            "technologies": c.get("technologies"), "new_technologies": c.get("new_technologies", []),
        })
    return out


def review(db: Session, admin: User, ref_id: str, approve: bool, note: str = "") -> dict:
    """Approve or reject an AI-created item (approving a role also approves the technologies created for it) and refresh
    the catalog.
    """
    first = _creator_row(db, ref_id)
    refs = [ref_id]
    if first.kind == "role" and approve:  # the role's new technologies go live with it
        refs += list((first.content or {}).get("new_technologies", []))
    when = utcnow()
    for r in db.scalars(select(CatalogRequest).where(CatalogRequest.ref_id.in_(refs))):
        if r.status != "pending" and r.ref_id != ref_id:
            continue
        r.status = "approved" if approve else "rejected"
        r.review_note = _text(note, 300)
        r.reviewed_by, r.reviewed_at = admin.id, when
    db.commit()
    refresh(db)
    return {"ref_id": ref_id, "status": "approved" if approve else "rejected"}


def require_reviewer(user: User) -> None:
    """Raise Forbidden unless the user is an administrator."""
    if user.role != "admin":
        raise Forbidden("Only administrators review AI-created items")
