"""Critical component C03: role capabilities, college scoping and the Assessment Mode lock."""

from tests.conftest import reach_assessment


def test_mentor_sees_only_own_college_students(client, as_user):
    h = as_user("mentor@demo.talentpath.dev")
    students = client.get("/api/college/students", headers=h).json()
    names = {s["name"] for s in students}
    assert names == {"Asha (synthetic student)", "Bala (synthetic student)"}


def test_mentor_cannot_open_student_from_other_college(client, as_user):
    h = as_user("mentor@demo.talentpath.dev")
    other = as_user("student3@demo.talentpath.dev")
    other_id = client.get("/api/me", headers=other).json()["id"]
    r = client.get(f"/api/college/students/{other_id}", headers=h)
    assert r.status_code == 403 and r.json()["error"] == "user_out_of_scope"


def test_manager_sees_only_authorized_colleges(client, as_user):
    h = as_user("manager@demo.talentpath.dev")
    rows = client.get("/api/manager/colleges/compare", headers=h).json()
    assert len(rows) == 2
    r = client.get("/api/college/analytics/3", headers=h)
    assert r.status_code == 403 and r.json()["error"] == "college_out_of_scope"


def test_students_and_associates_cannot_use_manager_features(client, as_user):
    for email in ("student@demo.talentpath.dev", "associate@demo.talentpath.dev", "mentor@demo.talentpath.dev"):
        r = client.get("/api/manager/associates", headers=as_user(email))
        assert r.status_code == 403


def test_all_roles_can_learn(client, as_user):
    for email in ("student@demo.talentpath.dev", "mentor@demo.talentpath.dev", "associate@demo.talentpath.dev",
                  "manager@demo.talentpath.dev"):
        r = client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["python"]},
                        headers=as_user(email))
        assert r.status_code == 201, r.text


def test_assessment_mode_disables_tutor_hints_and_practice(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    reach_assessment(client, h, "python")
    assert client.post("/api/assessments", json={"technology_id": "python"}, headers=h).status_code == 201
    r = client.post("/api/studio/tutor", json={"concept_id": "python.dicts", "message": "help"}, headers=h)
    assert r.status_code == 403 and r.json()["error"] == "assessment_mode_active"
    r = client.post("/api/studio/hint", json={"concept_id": "python.dicts", "problem_id": "py.char-count"}, headers=h)
    assert r.status_code == 403
    r = client.post("/api/studio/run", json={"problem_id": "py.char-count", "code": "print(1)"}, headers=h)
    assert r.status_code == 403


def test_hidden_tests_never_reach_the_client(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    reach_assessment(client, h, "python")
    s = client.post("/api/assessments", json={"technology_id": "python"}, headers=h).json()
    for p in s["problems"]:
        assert all(not t.get("hidden") for t in p["tests"])
        assert p["hidden_test_count"] >= 1
    r = client.post(f"/api/assessments/{s['id']}/submit",
                    json={"problem_id": s["problems"][0]["id"], "code": "print('x')"}, headers=h)
    for t in r.json()["run"]["tests"]:
        if t["hidden"]:
            assert t["input"] is None and t["expected"] is None and t["actual"] is None


def test_self_registration_cannot_create_privileged_roles(client):
    r = client.post("/api/auth/register", json={"email": "x@y.dev", "name": "X", "password": "password123",
                                                 "role": "manager"})
    assert r.status_code == 422
