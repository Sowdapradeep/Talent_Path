"""Smoke test against a running server: python scripts/smoke.py [base_url]
Walks: login → recommendations → goal → diagnostic → roadmap → studio run → tutor."""
import sys

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
c = httpx.Client(base_url=BASE, timeout=30)


def login(email):
    r = c.post("/api/auth/login", json={"email": email, "password": "talentpath123"})
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['token']}"}


print("health:", c.get("/health").json())
h = login("associate@demo.talentpath.dev")
recs = c.get("/api/recommendations", headers=h).json()
print("recommended:", [t["technology_id"] for t in recs["technologies"]])
c.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["python"]}, headers=h).raise_for_status()
goal = c.get("/api/goals/active", headers=h).json()
sid = goal["diagnostic"]["session_id"]
state = c.get(f"/api/diagnostic/{sid}", headers=h).json()
n = 0
while state.get("item"):
    item = state["item"]
    out = c.post(f"/api/diagnostic/{sid}/answer", json={"item_id": item["id"], "choice": 0}, headers=h).json()
    n += 1
    state = {"item": None if out["done"] else out["next"]}
print("diagnostic answered:", n)
rm = c.get("/api/roadmap", headers=h).json()
print("roadmap items:", len(rm["items"]), "| notes:", rm["notes"])
run = c.post("/api/studio/run", json={"problem_id": "py.char-count", "code": "print('a:1')"}, headers=h).json()
print("run:", run["run"]["status"], f"{run['run']['passed']}/{run['run']['total']}")
tutor = c.post("/api/studio/tutor", json={"concept_id": "python.dicts", "problem_id": "py.char-count",
                                          "message": "why is it wrong?"}, headers=h).json()
print("tutor:", tutor["reply"][:120].replace("\n", " "), "...")
print("agents:", [a["name"] for a in c.get("/a2a/agents").json()])
print("SMOKE OK")
