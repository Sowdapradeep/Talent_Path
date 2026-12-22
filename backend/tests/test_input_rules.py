"""Negative tests for every form: wrong input is refused with a clear message, real input is accepted.

The rules live in app/core/validation.py; the website checks the same ones (frontend/src/lib/validate.ts).
"""
from datetime import date, timedelta

import pytest

from app.core import accounts

MANAGER = "manager@demo.talentpath.dev"
STUDENT = "student@demo.talentpath.dev"
MENTOR = "mentor@demo.talentpath.dev"

BAD_NAMES = ["Ravi123", "12345", "@@@", "   ", "Ravi_Kumar", "<b>Ravi</b>"]
GOOD_NAMES = ["O'Brien", "R. K. Sharma", "Anne-Marie", "கவிராஜ் சுந்தர்", "राजा गणपति"]


def _admin(client, db):
    raw = accounts.bootstrap_admin(db, "Admin@Virtusa.example")
    db.commit()
    r = client.post(f"/api/invites/token/{raw}/accept", json={"name": "Virtusa Admin", "password": "admin-pass-1",
                                                              "consent": True})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _invite(client, admin, email, role="student", **extra):
    r = client.post("/api/invites", json={"email": email, "role": role, **extra}, headers=admin)
    assert r.status_code == 201, r.text
    return r.json()["link"].rsplit("/", 1)[1]


def _refused(r, words: str):
    assert r.status_code == 422, r.text
    assert words.lower() in r.json()["message"].lower(), r.json()["message"]


# ---------- names (bugs 1, 2) ----------

@pytest.mark.parametrize("bad", BAD_NAMES)
def test_a_name_with_digits_or_symbols_is_refused_everywhere(client, db, as_user, bad):
    admin = _admin(client, db)
    raw = _invite(client, admin, "named@example.com", college_id=1)
    r = client.post(f"/api/invites/token/{raw}/accept", json={"name": bad, "password": "pass1234", "consent": True})
    assert r.status_code == 422, r.text
    assert "name" in r.json()["message"].lower()
    r = client.put("/api/me/profile", json={"name": bad}, headers=as_user(STUDENT))
    assert r.status_code == 422, r.text


@pytest.mark.parametrize("good", GOOD_NAMES)
def test_real_names_in_any_language_are_accepted(client, as_user, good):
    r = client.put("/api/me/profile", json={"name": f"  {good}  "}, headers=as_user(STUDENT))
    assert r.status_code == 200, r.text
    assert r.json()["name"] == good  # trimmed


def test_extra_spaces_in_a_name_are_tidied_on_every_path(client, db):
    admin = _admin(client, db)
    raw = _invite(client, admin, "spaces@example.com", college_id=1)
    r = client.post(f"/api/invites/token/{raw}/accept", json={"name": "  Asha   Kumar ", "password": "pass1234",
                                                              "consent": True})
    assert r.status_code == 201, r.text
    assert r.json()["user"]["name"] == "Asha Kumar"


# ---------- colleges and short descriptive text (bugs 3, 4, 5) ----------

def test_college_names_need_real_words(client, db):
    admin = _admin(client, db)
    for bad in ("123", "!!!", "  ", "College <script>"):
        _refused(client.post("/api/colleges", json={"name": bad}, headers=admin), "college name")
    r = client.post("/api/colleges", json={"name": "St. Joseph's College (Trichy)", "city": " Tiruchirappalli "},
                    headers=admin)
    assert r.status_code == 201, r.text
    assert r.json()["city"] == "Tiruchirappalli"
    _refused(client.post("/api/colleges", json={"name": "Another College", "city": "12345"}, headers=admin), "words")


def test_profile_text_fields_need_words_and_refuse_angle_brackets(client, as_user):
    h = as_user(STUDENT)
    for field in ("department", "career_goal", "current_location", "permanent_location"):
        _refused(client.put("/api/me/profile", json={field: "...."}, headers=h), "words")
        # locations allow only address characters, so their message names those (< and > included)
        _refused(client.put("/api/me/profile", json={field: "Data <b>science</b>"}, headers=h),
                 "location may use" if field.endswith("location") else "< and >")
    r = client.put("/api/me/profile", json={"department": "  Computer   Science ", "current_location": ""}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["department"] == "Computer Science"


def test_locations_refuse_at_signs_and_other_symbols_but_keep_real_addresses(client, as_user):
    h = as_user(STUDENT)
    for field in ("current_location", "permanent_location"):
        for bad in ("@", "Chennai@home", "Madurai $", "Coimbatore 100%"):
            _refused(client.put("/api/me/profile", json={field: bad}, headers=h), "location may use")
    address = "No. 12/4, Anna Nagar (West), Chennai - 600040 #3"
    r = client.put("/api/me/profile", json={"permanent_location": address, "current_location": "Bengaluru"}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["permanent_location"] == address
    mh = as_user(MANAGER)
    _refused(client.post("/api/manager/projects", json=_project(location="Pune@office"), headers=mh), "location may use")


def test_employee_ids_are_letters_digits_and_hyphens(client, db):
    admin = _admin(client, db)
    for i, bad in enumerate(("V 123", "V@123", "x", "A" * 21)):
        raw = _invite(client, admin, f"emp{i}@example.com", role="associate")
        r = client.post(f"/api/invites/token/{raw}/accept", json={"name": "Asha Kumar", "password": "pass1234",
                                                                  "consent": True, "employee_id": bad})
        _refused(r, "employee id")
    raw = _invite(client, admin, "emp-ok@example.com", role="associate")
    r = client.post(f"/api/invites/token/{raw}/accept", json={"name": "Asha Kumar", "password": "pass1234",
                                                              "consent": True, "employee_id": "VIR-10234"})
    assert r.status_code == 201, r.text


# ---------- projects (bugs 6, 7, 8, 20) ----------

def _project(**over):
    body = {"name": "Angular migration", "start_date": (date.today() + timedelta(days=14)).isoformat(),
            "duration_weeks": 4, "location": "Chennai", "headcount": 1,
            "requirements": [{"technology_id": "python", "required_level": 2}]}
    return {**body, **over}


def test_project_input_needs_real_text_a_recent_date_and_few_requirements(client, as_user):
    h = as_user(MANAGER)
    _refused(client.post("/api/manager/projects", json=_project(location=" "), headers=h), "location")
    _refused(client.post("/api/manager/projects", json=_project(location="123"), headers=h), "words")
    _refused(client.post("/api/manager/projects", json=_project(name="   x  "), headers=h), "name")
    old = (date.today() - timedelta(days=31)).isoformat()
    _refused(client.post("/api/manager/projects", json=_project(start_date=old), headers=h), "30 days")
    many = [{"technology_id": f"t{i}", "required_level": 1} for i in range(21)]
    _refused(client.post("/api/manager/projects", json=_project(requirements=many), headers=h), "too many")
    r = client.post("/api/manager/projects", json=_project(name="  Angular   migration "), headers=h)
    assert r.status_code == 201, r.text
    assert r.json()["name"] == "Angular migration"
    pid = r.json()["id"]
    _refused(client.post(f"/api/manager/projects/{pid}/select", json={"user_ids": list(range(101))}, headers=h),
             "too many")


# ---------- free text that can't be blank (bugs 9-13) ----------

def test_help_queries_and_replies_cannot_be_only_spaces(client, as_user):
    h = as_user(STUDENT)
    _refused(client.post("/api/queries", json={"subject": "     ", "body": "Roadmap is empty"}, headers=h), "subject")
    _refused(client.post("/api/queries", json={"subject": "Roadmap empty", "body": "      "}, headers=h), "empty")
    r = client.post("/api/queries", json={"subject": "  Roadmap empty ", "body": "It is empty."}, headers=h)
    assert r.status_code == 201, r.text
    assert r.json()["subject"] == "Roadmap empty"
    _refused(client.post(f"/api/queries/{r.json()['id']}/messages", json={"body": "   "}, headers=h), "empty")


def test_mentor_feedback_cannot_be_only_spaces(client, as_user):
    r = client.post("/api/college/escalations/1/feedback", json={"feedback": "   "}, headers=as_user(MENTOR))
    _refused(r, "empty")


def test_an_ai_catalog_wish_needs_words(client, as_user):
    h = as_user(STUDENT)
    for bad in ("!!", "12", "  a  "):
        _refused(client.post("/api/catalog/requests", json={"kind": "technology", "wish": bad}, headers=h), "words")


# ---------- passwords (bugs 14, 15, 16) ----------

def test_new_passwords_need_a_letter_and_a_number_and_fit_bcrypt(client, db):
    admin = _admin(client, db)
    for i, (bad, words) in enumerate((("aaaaaaaa", "letter and one number"), ("12345678", "letter and one number"),
                                      ("a1" * 40, "too long"), ("அ" * 25 + "1", "too long"))):
        raw = _invite(client, admin, f"pw{i}@example.com", college_id=1)
        r = client.post(f"/api/invites/token/{raw}/accept", json={"name": "Asha Kumar", "password": bad,
                                                                  "consent": True})
        _refused(r, words)


def test_the_email_cannot_be_the_password(client, db):
    admin = _admin(client, db)
    raw = _invite(client, admin, "same1@example.com", college_id=1)
    r = client.post(f"/api/invites/token/{raw}/accept", json={"name": "Asha Kumar", "password": "same1@example.com",
                                                              "consent": True})
    assert r.status_code == 422, r.text
    assert "email address as your password" in r.json()["message"]


def test_sign_in_refuses_a_huge_password_without_hashing_it(client):
    r = client.post("/api/auth/login", json={"email": STUDENT, "password": "x" * 129})
    _refused(r, "too long")


# ---------- interests: words only ----------

@pytest.mark.parametrize("bad", ["esrdtfg@#$%89456", "web3", "C++", "AI/ML", "12"])
def test_interests_are_words_only(client, as_user, bad):
    h = as_user(STUDENT)
    _refused(client.put("/api/me/profile", json={"interests": [bad]}, headers=h), "words only")


def test_interests_in_words_are_saved(client, as_user):
    h = as_user(STUDENT)
    r = client.put("/api/me/profile", json={"interests": ["web apps", "data science", "இணையம்"]}, headers=h)
    assert r.status_code == 200, r.text


# ---------- list sizes (bugs 17-19) ----------

def test_lists_have_sensible_limits(client, db, as_user):
    h = as_user(STUDENT)
    _refused(client.put("/api/me/profile", json={"interests": ["x" * 81]}, headers=h), "too long")
    _refused(client.post("/api/goals", json={"entry_option": "technology", "technology_ids": [f"t{i}" for i in range(11)]},
                         headers=h), "too many")
    admin = _admin(client, db)
    _refused(client.post("/api/invites", json={"email": "m@example.com", "role": "manager",
                                                "manager_college_ids": list(range(51))}, headers=admin), "too many")


# ---------- clear messages (bug 22, 23) ----------

def test_errors_name_the_field_instead_of_a_generic_failure(client, as_user):
    r = client.post("/api/queries", json={"subject": "ab", "body": "Something"}, headers=as_user(STUDENT))
    assert r.status_code == 422
    assert r.json()["message"] == "Subject is too short (at least 3 characters)"


def test_a_name_saved_before_the_rule_does_not_block_other_changes(client, as_user):
    h = as_user(STUDENT)
    me = client.get("/api/me", headers=h).json()
    assert "(" in me["name"]  # the demo names predate the rule, e.g. "Asha (synthetic student)"
    r = client.put("/api/me/profile", json={"department": "ECE"}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["name"] == me["name"]


def test_a_manager_invite_needs_at_least_one_college(client, as_user, db):
    from tests.test_every_endpoint import _admin
    h = _admin(client, db)
    r = client.post("/api/invites", json={"email": "m.none@example.com", "role": "manager"}, headers=h)
    assert r.status_code == 422 and r.json()["error"] == "manager_needs_college"
    assert "at least one college" in r.json()["message"]
    r = client.post("/api/invites/bulk", json={"emails": "a@example.com", "role": "manager"}, headers=h)
    assert r.status_code == 422


def test_number_limits_are_explained_in_words(client, as_user):
    h = as_user("manager@demo.talentpath.dev")
    from datetime import date, timedelta
    base = {"name": "QA project", "start_date": (date.today() + timedelta(days=14)).isoformat(), "location": "Chennai",
            "headcount": 1, "requirements": [{"technology_id": "python", "required_level": 2}]}
    r = client.post("/api/manager/projects", json={**base, "duration_weeks": 1000}, headers=h)
    assert r.status_code == 422 and r.json()["message"] == "Weeks must be 260 or less"
    r = client.post("/api/manager/projects", json={**base, "duration_weeks": 0}, headers=h)
    assert r.json()["message"] == "Weeks must be at least 1"


def test_a_refused_action_is_explained_in_plain_words(client, as_user):
    r = client.post("/api/manager/projects", json={}, headers=as_user("student@demo.talentpath.dev"))
    assert r.status_code in (403, 422)
    r = client.get("/api/manager/projects", headers=as_user("student@demo.talentpath.dev"))
    assert r.status_code == 403 and "Role '" not in r.json()["message"]
