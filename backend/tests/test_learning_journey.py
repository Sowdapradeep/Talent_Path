"""Entry option → diagnostic (agent-prepared) → gaps → roadmap (agent-generated)."""
from app.core import catalog

# Reference solutions for the diagnostic coding problems (kept in tests, never in the item bank).
DIAGNOSTIC_SOLUTIONS = {
    "code.py.diag.even-sum": "nums = [int(x) for x in input().split()]\nprint(sum(n for n in nums if n % 2 == 0))\n",
    "code.py.diag.initials": "def initials(name):\n    return ''.join(w[0].upper() for w in name.split())\n\n"
                             "print(initials(input()))\n",
    "code.js.diag.longest-word": "const words = require('fs').readFileSync(0, 'utf8').trim().split(/\\s+/);\n"
                                 "console.log(words.reduce((a, w) => (w.length > a.length ? w : a)));\n",
    "code.js.diag.clamp": "function clamp(x, lo, hi) { return Math.min(hi, Math.max(lo, x)); }\n"
                          "const [x, lo, hi] = require('fs').readFileSync(0, 'utf8').trim().split(/\\s+/).map(Number);\n"
                          "console.log(clamp(x, lo, hi));\n",
    "code.py.diag.word-count": 'from collections import Counter\ndef most_frequent(words):\n    c = Counter(words)\n    return min(c, key=lambda w: (-c[w], w))\nwords = input().lower().split()\nw = most_frequent(words)\nprint(w, words.count(w))\n',
    "code.js.diag.group-scores": 'function bestAverage(entries) {\n  const g = {};\n  for (const [n, s] of entries) (g[n] ??= []).push(Number(s));\n  let best = null;\n  for (const n of Object.keys(g).sort()) {\n    const avg = g[n].reduce((a, b) => a + b, 0) / g[n].length;\n    if (best === null || avg > best[1]) best = [n, avg];\n  }\n  return best;\n}\nconst line = require("fs").readFileSync(0, "utf8").trim();\nconst entries = line.split(" ").map((e) => e.split(":"));\nconst [n, a] = bestAverage(entries);\nconsole.log(n + " " + a.toFixed(1));\n',
}


def _answer_all(client, h, session_id, correct_for: set[str]):
    state = client.get(f"/api/diagnostic/{session_id}", headers=h).json()
    item = state["item"]
    out = None
    while item:
        tech = item["concept"].split(".")[0]
        if item["type"] == "coding":
            code = DIAGNOSTIC_SOLUTIONS[item["id"]] if tech in correct_for else item["starter"]
            out = client.post(f"/api/diagnostic/{session_id}/answer", json={"item_id": item["id"], "code": code},
                              headers=h).json()
            item = None if out["done"] else out["next"]
            continue
        if item["id"].startswith("gen."):
            answer = _generated_answer(item)
        else:
            answer = catalog.question(item["id"])["answer"]
        choice = answer if tech in correct_for else (answer + 1) % len(item["options"])
        out = client.post(f"/api/diagnostic/{session_id}/answer", json={"item_id": item["id"], "choice": choice},
                          headers=h).json()
        item = None if out["done"] else out["next"]
    return out


def _generated_answer(item):
    # the correct generated option is the concept's own first sentence
    notes = next(c["notes"] for c in catalog._load("catalog.json")["concepts"] if c["id"] == item["concept"])
    first = notes.split(". ")[0].rstrip(".") + "."
    return item["options"].index(first)


def test_role_entry_runs_full_agent_chain(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    goal = client.post("/api/goals", json={"entry_option": "role", "role_id": "full-stack-developer"}, headers=h).json()
    # A5 Assessment Agent prepared the diagnostic autonomously on goal.selected
    active = client.get("/api/goals/active", headers=h).json()
    assert active["diagnostic"]["status"] == "open"
    sid = active["diagnostic"]["session_id"]

    result = _answer_all(client, h, sid, correct_for={"html-css", "javascript", "react"})
    assert result["done"]

    # A1 → profile.assessed → A2 gap.analyzed → A3 roadmap.created
    rm = client.get("/api/roadmap", headers=h).json()
    concepts = [i["concept_id"] for i in rm["items"] if i["kind"] == "learn"]
    assert concepts, "roadmap must contain learning items"
    assert not any(c and c.startswith(("react.components", "html-css.structure")) for c in concepts), \
        "already-demonstrated concepts must not be repeated"
    assert any(c.startswith(("rest-api", "auth", "sql", "nodejs")) for c in concepts)
    # prerequisites come first
    pos = {c: i for i, c in enumerate(concepts)}
    if "auth.tokens" in pos and "auth.passwords" in pos:
        assert pos["auth.passwords"] < pos["auth.tokens"]
    kinds = {i["kind"] for i in rm["items"]}
    assert {"assessment", "viva"} & kinds

    from sqlalchemy import select as _select
    from app.db.models import EventLog
    with client.app.state.session_factory() as s:
        topics = [e.topic for e in s.scalars(_select(EventLog).where(EventLog.handled_by.is_(None)))]
    for t in ("goal.selected", "diagnostic.ready", "diagnostic.completed", "profile.assessed", "gap.analyzed",
              "roadmap.created"):
        assert t in topics, t
    gaps = client.get(f"/api/goals/{goal['id']}/gaps", headers=h).json()
    assert gaps["summary"]["gap_concepts"] > 0


def test_recommendations_are_explained_and_related_knowledge_is_not_verified(client, as_user):
    h = as_user("associate@demo.talentpath.dev")  # claims React/JS
    recs = client.get("/api/recommendations", headers=h).json()
    ids = [t["technology_id"] for t in recs["technologies"]]
    assert {"angular", "vue", "nextjs", "typescript"} & set(ids)
    assert all(t["reasons"] for t in recs["technologies"])
    profile = client.get("/api/me/skill-profile", headers=h).json()
    assert "angular" not in {v["technology_id"] for v in profile["verified"]}


def test_recommendations_follow_the_learners_interests(client, as_user):
    h = as_user("associate@demo.talentpath.dev")
    # no interests and no goal: nothing is recommended, the page asks for interests
    client.put("/api/me/profile", json={"interests": [], "career_goal": ""}, headers=h)
    empty = client.get("/api/recommendations", headers=h).json()
    assert empty["basis"]["needs_interests"] and empty["technologies"] == [] and empty["roles"] == []
    # interested in data: only data technologies and roles that use them
    client.put("/api/me/profile", json={"interests": ["data"]}, headers=h)
    recs = client.get("/api/recommendations", headers=h).json()
    assert not recs["basis"]["needs_interests"]
    assert recs["technologies"] and all("Matches your stated interests" in t["reasons"] for t in recs["technologies"])
    assert {t["category"] for t in recs["technologies"]} <= {"Data", "AI"}
    assert recs["roles"] and all("Matches your interests" in r["reasons"] for r in recs["roles"])
    # "AI" is a word, not letters inside another name
    from app.core.recommendation import _interest_terms, interest_match
    assert not interest_match(["Tailwind", "Frontend"], _interest_terms(["AI"]))
    assert interest_match(["Machine Learning Fundamentals", "AI"], _interest_terms(["AI"]))


def test_associate_roadmap_respects_bench_days(client, as_user):
    h = as_user("associate@demo.talentpath.dev")  # 20 bench days
    client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["angular"]}, headers=h)
    sid = client.get("/api/goals/active", headers=h).json()["diagnostic"]["session_id"]
    _answer_all(client, h, sid, correct_for=set())
    rm = client.get("/api/roadmap", headers=h).json()
    assert rm["deadline"] is not None
    assert any("bench days" in n for n in rm["notes"])
    assert not any("fully covered technologies" in n for n in rm["notes"])  # the "Skipped N ..." line is gone


def test_new_to_the_stack_skips_the_diagnostic_and_starts_from_the_fundamentals(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    goal = client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["django"],
                                           "knows_it": False}, headers=h).json()
    g = next(x for x in client.get("/api/goals", headers=h).json() if x["id"] == goal["id"])
    assert g["diagnostic"] is None                      # no diagnostic was started
    rm = client.get(f"/api/roadmap?goal_id={goal['id']}", headers=h)
    assert rm.status_code == 200, rm.text
    concepts = [i.get("concept_id") or "" for i in rm.json()["items"]]
    assert any(c.startswith("django.") for c in concepts)  # the roadmap exists at once, from the first topic


def test_knowing_the_stack_starts_the_diagnostic(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    goal = client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["fastapi"],
                                           "knows_it": True}, headers=h).json()
    g = next(x for x in client.get("/api/goals", headers=h).json() if x["id"] == goal["id"])
    assert g["diagnostic"] and g["diagnostic"]["status"] == "open"


def test_older_roadmaps_no_longer_show_the_skipped_note(client, db, as_user):
    from sqlalchemy import select

    from app.db.models import Roadmap
    h = as_user("associate@demo.talentpath.dev")
    client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["angular"]}, headers=h)
    sid = client.get("/api/goals/active", headers=h).json()["diagnostic"]["session_id"]
    _answer_all(client, h, sid, correct_for=set())
    road = db.scalars(select(Roadmap).order_by(Roadmap.id.desc())).first()
    road.notes = ["Skipped 0 fully covered technologies and every concept you already demonstrated.", *road.notes]
    db.commit()
    notes = client.get("/api/roadmap", headers=h).json()["notes"]
    assert notes and not any(n.startswith("Skipped ") for n in notes)


def test_targeted_practice_is_not_a_plan_tip(client, db, as_user):
    from sqlalchemy import select

    from app.core import roadmap as roadmaps
    from app.db.models import Roadmap
    h = as_user("associate@demo.talentpath.dev")
    client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["angular"]}, headers=h)
    sid = client.get("/api/goals/active", headers=h).json()["diagnostic"]["session_id"]
    _answer_all(client, h, sid, correct_for=set())
    road = db.scalars(select(Roadmap).order_by(Roadmap.id.desc())).first()
    before = list(road.notes)
    concept = next(i.concept_id for i in roadmaps.items(db, road) if i.concept_id)
    item = roadmaps.insert_remediation(db, road, concept, "2 incorrect quiz answers")
    road.notes = [*road.notes, "Added targeted practice for Something: an older roadmap's line"]
    db.commit()
    out = client.get("/api/roadmap", headers=h).json()
    # the practice item is on the roadmap with its reason; the plan tips do not list it, old or new
    assert any(i["id"] == item.id and i["reason"] == "2 incorrect quiz answers" for i in out["items"])
    assert out["notes"] == [n for n in before if not n.startswith("Skipped ")]
