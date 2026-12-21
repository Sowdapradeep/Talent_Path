"""A mentor's view of a student: activity, stage, mistakes, improvement; and profile pictures."""
from __future__ import annotations

import base64
import struct
import zlib
from datetime import timedelta

from sqlalchemy import select

from app.api.security import hash_password
from app.core import activity, learner_progress, xapi
from app.db.models import Evidence, User, UserActivity, utcnow
from tests.conftest import DEMO_PASSWORD

MENTOR = "mentor@demo.talentpath.dev"      # college 1
MENTOR2 = "mentor2@demo.talentpath.dev"    # college 2
STUDENT = "student@demo.talentpath.dev"    # college 1


def _png(w: int = 2, h: int = 2) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    raw = b"".join(b"\x00" + b"\xff\x00\x00" * w for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def _url(raw: bytes, kind: str = "image/png") -> str:
    return f"data:{kind};base64,{base64.b64encode(raw).decode()}"


def _id(db, email: str) -> int:
    return db.scalar(select(User.id).where(User.email == email))


def _new_student(db, email="quiet@demo.example") -> int:
    s = User(email=email, name="Quiet Student", password_hash=hash_password(DEMO_PASSWORD), role="student",
             college_id=db.scalar(select(User.college_id).where(User.email == MENTOR)), is_synthetic=False)
    db.add(s)
    db.commit()
    return s.id


# ---------- activity and progress ----------

def test_mentor_sees_activity_stage_mistakes_and_improvement(client, db, as_user):
    sid = _id(db, STUDENT)
    as_user(STUDENT)  # signing in records the login
    now = utcnow()
    # two weeks of practice: mostly wrong a week ago, mostly right now; KeyError twice on dictionaries
    for days, concept, score, detail in [
        (8, "python.dicts", 0.0, {"error_type": "KeyError"}), (8, "python.dicts", 0.0, {"error_type": "KeyError"}),
        (8, "python.lists", 0.0, {}), (1, "python.lists", 1.0, {}), (1, "python.dicts", 1.0, {}),
        (0, "python.lists", 1.0, {}),
    ]:
        ev = xapi.record(db, user_id=sid, verb="executed", source="code_run", concept_id=concept, score=score,
                         detail=detail)
        ev.created_at = now - timedelta(days=days)
    db.commit()

    p = client.get(f"/api/people/{sid}", headers=as_user(MENTOR)).json()["progress"]
    a = p["activity"]
    assert a["last_login"] and a["last_seen"] and a["last_practice"]
    assert a["last_practised"]["concept_id"] == "python.lists" and a["last_practised"]["technology"]
    assert p["stage"]["stage"] in ("Learning", "Re-learning a weak topic", "Diagnostic", "Not started",
                                   "Independent assessment", "Viva", "Roadmap complete", "Verified")
    top = p["mistakes"][0]
    assert top["concept_id"] == "python.dicts" and top["kind"] == "KeyError" and top["mistakes"] >= 2
    imp = p["improvement"]
    assert imp["enough"] is True and imp["change"] > 0 and len(imp["weeks"]) == 8


def test_new_student_has_empty_activity_and_progress(client, db, as_user):
    sid = _new_student(db)
    p = client.get(f"/api/people/{sid}", headers=as_user(MENTOR)).json()["progress"]
    assert p["activity"] == {"last_login": None, "last_seen": None, "last_practice": None,
                             "last_practised": None, "current_module": None}
    assert p["stage"]["stage"] == "Not started"
    assert p["mistakes"] == []
    assert p["improvement"]["enough"] is False and p["improvement"]["change"] is None


def test_one_week_of_practice_is_not_enough_for_improvement(db):
    sid = _new_student(db)
    for s in (0.0, 1.0):
        xapi.record(db, user_id=sid, verb="answered", source="quiz", concept_id="python.basics", score=s)
    db.commit()
    imp = learner_progress.improvement_out(db, db.get(User, sid))
    assert imp["enough"] is False and sum(w["answers"] for w in imp["weeks"]) == 2


def test_hints_and_chat_are_not_counted_as_practice_or_mistakes(db):
    sid = _new_student(db)
    xapi.record(db, user_id=sid, verb="requested-hint", source="hint", concept_id="python.basics", score=0.0)
    xapi.record(db, user_id=sid, verb="asked", source="tutor", concept_id="python.basics")
    db.commit()
    u = db.get(User, sid)
    assert learner_progress.activity_out(db, u)["last_practice"] is None
    assert learner_progress.mistakes_out(db, u) == []


def test_mentor_of_another_college_cannot_open_the_student(client, db, as_user):
    sid = _id(db, STUDENT)
    assert client.get(f"/api/people/{sid}", headers=as_user(MENTOR2)).status_code == 403
    assert client.get(f"/api/people/{sid}", headers=as_user("student2@demo.talentpath.dev")).status_code == 403


def test_visits_are_noted_at_most_every_few_minutes(client, db, as_user):
    h = as_user(STUDENT)
    sid = _id(db, STUDENT)
    row = db.get(UserActivity, sid)
    db.refresh(row)
    first = row.last_seen_at
    client.get("/api/me", headers=h)
    db.refresh(row)
    assert row.last_seen_at == first  # within five minutes: not written again
    row.last_seen_at = first - timedelta(minutes=10)
    db.commit()
    client.get("/api/me", headers=h)
    db.refresh(row)
    assert row.last_seen_at > first - timedelta(minutes=10)


# ---------- profile pictures ----------

def test_profile_picture_is_saved_shown_and_removed(client, db, as_user):
    h = as_user(MENTOR)
    url = _url(_png())
    r = client.put("/api/me/avatar", json={"image": url}, headers=h)
    assert r.status_code == 200 and r.json()["avatar"] == url
    assert client.get("/api/me", headers=h).json()["avatar"] == url      # kept after reload
    mid = _id(db, MENTOR)
    assert client.get(f"/api/people/{mid}", headers=h).json()["person"]["avatar"] == url
    assert client.delete("/api/me/avatar", headers=h).json() == {"avatar": None}
    assert client.get("/api/me", headers=h).json()["avatar"] is None


def test_profile_picture_validation(client, as_user):
    h = as_user(MENTOR)

    def put(image):
        return client.put("/api/me/avatar", json={"image": image}, headers=h)

    assert put(_url(b"GIF89a....", "image/gif")).status_code == 422                     # type not allowed
    assert put(_url(b"not really a png at all", "image/png")).status_code == 422          # wrong contents
    assert put("data:image/png;base64,@@@notbase64").status_code == 422                  # unreadable
    assert put(_url(_png(5000, 1))).status_code == 422                                    # too wide
    big = _png() + b"\x00" * (513 * 1024)
    r = put(_url(big))
    assert r.status_code == 422 and "512 KB" in r.json()["message"]
    assert put("").status_code == 422


def test_avatar_reader_knows_jpeg_and_webp_sizes():
    jpeg = (b"\xff\xd8\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00" + b"\x00" * 9
            + b"\xff\xc0" + struct.pack(">HBHH", 17, 8, 40, 30) + b"\x00" * 12)
    assert activity._size("image/jpeg", jpeg) == (30, 40)
    vp8x = b"RIFF" + b"\x00" * 4 + b"WEBP" + b"VP8X" + b"\x00" * 8 + (63).to_bytes(3, "little") + (31).to_bytes(3, "little")
    assert activity._size("image/webp", vp8x) == (64, 32)


def test_signing_in_records_the_login(client, db):
    r = client.post("/api/auth/login", json={"email": STUDENT, "password": DEMO_PASSWORD})
    assert r.status_code == 200
    row = db.get(UserActivity, _id(db, STUDENT))
    assert row is not None and row.last_login_at is not None
    assert db.scalar(select(Evidence.id).limit(1)) is not None  # seeded practice exists alongside


# ---------- manager demand ----------

def test_project_demand_counts_only_the_managers_own_projects(client, db, as_user):
    from datetime import date

    from app.core import talent_selection
    from app.db.models import Project
    h = as_user("manager@demo.talentpath.dev")
    before = {r["technology_id"]: r["projects_requiring"] for r in client.get("/api/manager/workforce", headers=h).json()["demand_vs_supply"]}
    own = db.scalar(select(User).where(User.email == "manager@demo.talentpath.dev"))
    other = User(email="other.manager@demo.example", name="Other Manager", password_hash=hash_password(DEMO_PASSWORD),
                 role="manager", is_synthetic=False)
    db.add(other)
    db.commit()
    # another manager's project does not change this manager's demand
    talent_selection.create_project(db, other, name="Other team", role_id=None, start_date=date.today(),
                                    duration_weeks=4, location="Chennai", headcount=1,
                                    requirements=[{"technology_id": "sql", "required_level": 1}])
    db.commit()
    after = {r["technology_id"]: r["projects_requiring"] for r in client.get("/api/manager/workforce", headers=h).json()["demand_vs_supply"]}
    assert after == before
    # the manager's own project does
    talent_selection.create_project(db, own, name="Own team", role_id=None, start_date=date.today(),
                                    duration_weeks=4, location="Chennai", headcount=1,
                                    requirements=[{"technology_id": "sql", "required_level": 1}])
    db.commit()
    mine = {r["technology_id"]: r["projects_requiring"] for r in client.get("/api/manager/workforce", headers=h).json()["demand_vs_supply"]}
    assert mine.get("sql", 0) == before.get("sql", 0) + 1
    own_projects = db.scalars(select(Project).where(Project.manager_id == own.id)).all()
    assert sum(1 for _ in own_projects) == len(client.get("/api/manager/projects", headers=h).json())


# ---------- last sign-in on lists ----------

def test_student_lists_show_last_sign_in(client, as_user):
    from app.seed import DEMO_PASSWORD
    r = client.post("/api/auth/login", json={"email": "student@demo.talentpath.dev", "password": DEMO_PASSWORD})
    assert r.status_code == 200, r.text
    mentor = as_user("mentor@demo.talentpath.dev")
    students = {s["name"]: s for s in client.get("/api/college/students", headers=mentor).json()}
    signed_in = [s for s in students.values() if s["last_login"]]
    assert signed_in and all(s["last_login"].endswith("Z") for s in signed_in)
    people = client.get("/api/people", headers=mentor).json()
    me = next(p for p in people if p["email"] == "student@demo.talentpath.dev")
    assert me["last_login"] and me["last_login"].endswith("Z")
    assert all("last_login" in p for p in people)
