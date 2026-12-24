"""Skill levels an administrator grants by hand: shown as granted, never as verified, never counted by ranking."""
from sqlalchemy import select

from app.core import accounts
from app.core.profiling import latest_verified
from app.db.models import ProfileEvent, User


def _admin(client, db):
    raw = accounts.bootstrap_admin(db, "Admin@Virtusa.example")
    db.commit()
    r = client.post(f"/api/invites/token/{raw}/accept", json={"name": "Virtusa Admin", "password": "admin-pass-1",
                                                              "consent": True})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _uid(db, email):
    return db.scalar(select(User.id).where(User.email == email))


GRANT = {"technology_id": "python", "level": 3, "reason": "AWS-certified Python developer, interview checked"}


def test_admin_grants_a_skill_and_it_shows_as_granted_not_verified(client, db, as_user):
    admin = _admin(client, db)
    uid = _uid(db, "student@demo.talentpath.dev")
    r = client.post(f"/api/people/{uid}/grants", headers=admin, json=GRANT)
    assert r.status_code == 201, r.text
    assert r.json()["technology"] == "Python" and r.json()["level"] == 3

    profile = client.get("/api/me/skill-profile", headers=as_user("student@demo.talentpath.dev")).json()
    assert [(g["technology_id"], g["level"], g["reason"]) for g in profile["granted"]] == \
        [("python", 3, GRANT["reason"])]
    assert all(v["technology_id"] != "python" for v in profile["verified"])  # a grant is not a verification
    assert "python" not in latest_verified(db, uid)  # so candidate ranking, which reads only verifications, ignores it


def test_granting_is_written_to_the_account_log(client, db):
    admin = _admin(client, db)
    uid = _uid(db, "student@demo.talentpath.dev")
    client.post(f"/api/people/{uid}/grants", headers=admin, json=GRANT)
    actions = list(db.scalars(select(ProfileEvent.action).where(ProfileEvent.user_id == uid)))
    assert any(a.startswith("Skill granted by administrator: Python L3") for a in actions)


def test_only_administrators_may_grant(client, db, as_user):
    uid = _uid(db, "student@demo.talentpath.dev")
    for who in ("mentor@demo.talentpath.dev", "manager@demo.talentpath.dev", "student@demo.talentpath.dev"):
        r = client.post(f"/api/people/{uid}/grants", headers=as_user(who), json=GRANT)
        assert r.status_code == 403, (who, r.text)


def test_grant_rules(client, db):
    admin = _admin(client, db)
    uid = _uid(db, "student@demo.talentpath.dev")
    bad = [({**GRANT, "level": 5}, 422), ({**GRANT, "level": 0}, 422), ({**GRANT, "reason": "  "}, 422),
           ({**GRANT, "technology_id": "cobol-9000"}, 404)]
    for body, code in bad:
        assert client.post(f"/api/people/{uid}/grants", headers=admin, json=body).status_code == code, body
    tester = _uid(db, "tester@demo.talentpath.dev")
    assert client.post(f"/api/people/{tester}/grants", headers=admin, json=GRANT).status_code == 422
    assert client.post("/api/people/999999/grants", headers=admin, json=GRANT).status_code == 404


def test_granting_again_replaces_and_revoking_removes(client, db, as_user):
    admin = _admin(client, db)
    uid = _uid(db, "student@demo.talentpath.dev")
    client.post(f"/api/people/{uid}/grants", headers=admin, json=GRANT)
    second = client.post(f"/api/people/{uid}/grants", headers=admin, json={**GRANT, "level": 4}).json()
    student = as_user("student@demo.talentpath.dev")
    granted = client.get("/api/me/skill-profile", headers=student).json()["granted"]
    assert [(g["id"], g["level"]) for g in granted] == [(second["id"], 4)]

    assert client.delete(f"/api/people/{uid}/grants/{second['id']}", headers=admin).status_code == 204
    assert client.get("/api/me/skill-profile", headers=student).json()["granted"] == []
    assert client.delete(f"/api/people/{uid}/grants/{second['id']}", headers=admin).status_code == 404
