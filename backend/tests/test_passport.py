from io import BytesIO

import pyotp
from pypdf import PdfWriter

from app.seed import DEMO_PASSWORD

ROOT = "/api/passport"


def identity(client, as_user, role):
    h = as_user(f"{role}@demo.talentpath.dev")
    uid = client.get("/api/me", headers=h).json()["id"]
    return h, f"{ROOT}/person/{uid}"


def test_sections(client, as_user):
    student, url = identity(client, as_user, "student")
    mentor, _ = identity(client, as_user, "mentor")
    p = client.get(url, headers=student).json()
    def put(key, row, expected=200, h=student):
        body = {"revision": p["revision"], "rows": [row]}
        res = client.put(url+"/"+key, headers=h, json=body)
        assert res.status_code == expected, res.text
        if expected == 200:
            p.update(res.json())
    put("Introduction", {"About me": "Software engineer with 2 years of practice", "Mobile number": "+14155552671"})
    put("Links", {"GitHub":"https://github.com.invalid/person"}, 422)
    put("Education", {"University":"University", "Registration number":"AB-12","Degree":"BSc","Semester":"3","Admission year":"2025","Graduation year":"2023"},422)
    put("Projects", {"Title":"Project","Start date":"2026-01-01","End date":"2025-10-01"},422)
    put("Assignment", {"Assigned mentor":"Ada"}, 403)
    put("Assignment", {"Assigned mentor":"Ada"}, h=mentor)
    put("Preferences", {"Portfolio visibility":"Managed viewers"})
    shared = client.get(url, headers=mentor).json()["data"]["Introduction"][0]
    assert shared == {"About me": "Software engineer with 2 years of practice"}
    assert client.get(url, headers=student).json()["completion"] > 0


def test_allocation(client, as_user):
    employee, url = identity(client, as_user, "associate")
    manager, _ = identity(client, as_user, "manager")
    revision = client.get(url, headers=manager).json()["revision"]
    body = {"revision":revision, "rows":[{"Status":"Allocated","Allocation percentage":"80","Current project":"TalentPath","Start date":"2026-01-01"}]}
    assert client.put(url+"/Allocation", headers=employee,json=body).status_code == 403
    assert client.put(url+"/Allocation", headers=manager,json=body).status_code == 200
    assert client.put(url+"/Allocation", headers=manager,json=body).status_code == 409
    assert client.get("/api/me", headers=employee).json()["current_project"] == "TalentPath"
    assert client.put("/api/me/profile", headers=employee,json={"bench_days":99}).status_code == 403


def test_files(client, as_user):
    h,_ = identity(client, as_user, "student")
    other,_ = identity(client, as_user, "mentor")
    url = ROOT+"/documents"
    pdf = PdfWriter()
    pdf.add_blank_page(100, 100)
    out = BytesIO()
    pdf.write(out)
    for raw, status in [(b"invalid",422),(out.getvalue(),200)]:
        res = client.post(url+"/Resume", headers=h,files={"file":("cv.pdf",raw,"application/pdf")})
        assert res.status_code == status, res.text
    path = url+"/"+str(client.get(url,headers=h).json()[0]["id"])
    assert client.get(path, headers=other).status_code == 404
    assert client.delete(path, headers=other).status_code == 404
    assert client.get(path,headers=h).content == out.getvalue()
    assert client.delete(path,headers=h).status_code == 200


def test_factor_and_logout(client, as_user):
    h,_ = identity(client, as_user, "student")
    url = ROOT+"/security/"
    body = {"password":DEMO_PASSWORD}
    secret = client.post(url+"setup", headers=h,json=body).json()["secret"]
    code = pyotp.TOTP(secret)
    assert client.post(url+"enable",headers=h,json={**body,"code":code.now()}).status_code == 200
    assert client.get("/api/me",headers=h).status_code == 401
    login = {**body,"email":"student@demo.talentpath.dev"}
    assert client.post("/api/auth/login",json=login).status_code == 422
    assert client.post("/api/auth/login",json={**login,"otp":code.now()}).status_code == 200


def test_authenticator_setup_and_recovery(client, as_user):
    h, profile = identity(client, as_user, "student")
    url = ROOT + "/security/"
    body = {"password": DEMO_PASSWORD}
    setup = client.post(url+"setup", headers=h, json=body)
    assert setup.headers["cache-control"] == "no-store"
    auth = pyotp.parse_uri(setup.json()["uri"])
    assert auth.issuer == "TalentPath" and auth.name == "student@demo.talentpath.dev"
    assert client.post(url+"cancel", headers=h, json=body).is_success
    assert client.post(url+"enable", headers=h, json={**body,"code":auth.now()}).status_code == 422
    setup = client.post(url+"setup", headers=h, json=body).json()
    codes = setup["codes"]
    assert len(set(codes)) == 8
    assert client.post(url+"enable",headers=h,json={**body,"code":pyotp.parse_uri(setup["uri"]).now()}).is_success
    login = {**body,"email":"student@demo.talentpath.dev"}
    def sign(code):
        return client.post("/api/auth/login",json={**login,"otp":code})
    assert sign("").json()["error"] == "otp_required"
    res = sign(codes[0])
    assert res.is_success
    assert sign(codes[0]).json()["error"] == "otp_invalid"
    new = {"Authorization":"Bearer "+res.json()["token"]}
    profile_data = client.get(profile, headers=new)
    assert profile_data.json()["factor"] and "_recovery" not in profile_data.text
    assert client.get(url.rstrip("/"),headers=new).json()["remaining_codes"] == 7
    replacement = client.post(url+"regenerate",headers=new,json={**body,"otp":codes[1]}).json()["codes"]
    assert sign(codes[2]).status_code == 422
    assert client.post(url+"disable",headers=new,json={**body,"otp":replacement[0]}).is_success
    assert sign("").is_success


def test_each_introduction_field_has_its_own_rule(client, as_user):
    student, url = identity(client, as_user, "student")
    rev = lambda: client.get(url, headers=student).json()["revision"]  # noqa: E731
    put = lambda row: client.put(url + "/Introduction", headers=student, json={"revision": rev(), "rows": [row]})  # noqa: E731
    for row, words in [({"Country": "dxfcbnk;!@#$^OP7845"}, "from the suggestions"), ({"Country": "Indiaa"}, "from the suggestions"),
                       ({"Mobile number": "+911234"}, "not a valid number"),
                       ({"About me": "dxfcbnk;!@#$^OP7845"}, "words and numbers"),
                       ({"Mobile number": "awsedrghjkml!@#$%^&*()_89456"}, "digits only"),
                       ({"Mobile number": "9876543210"}, "digits only")]:
        r = put(row)
        assert r.status_code == 422 and words in r.json()["message"], (row, r.text)
    ok = {"About me": "Final year student, 3 projects.", "Country": "India",
          "Mobile number": "+919876543210"}
    assert put(ok).status_code == 200
    # an old row that still carries removed fields (Headline, Preferred language, Time zone) saves without them
    assert put({**ok, "Headline": "Old headline", "Preferred language": "Tamil", "Time zone": "Asia/Gaza"}).status_code == 200
    assert not {"Preferred language", "Time zone"} & set(client.get(url, headers=student).json()["data"]["Introduction"][0])
    assert put({**ok, "Country": "united arab emirates"}).status_code == 200  # saved with its proper name
    assert client.get(url, headers=student).json()["data"]["Introduction"][0]["Country"] == "United Arab Emirates"
    saved = client.get(url, headers=student).json()["data"]["Introduction"][0]
    assert "Headline" not in saved
    assert "Headline" not in client.get(url, headers=student).json()["schema"]["Introduction"]


def test_other_passport_text_fields_refuse_symbols(client, as_user):
    student, url = identity(client, as_user, "student")
    rev = client.get(url, headers=student).json()["revision"]
    r = client.put(url + "/Projects", headers=student, json={"revision": rev, "rows": [
        {"Title": "Shop@#$%", "Start date": "2026-01-01"}]})
    assert r.status_code == 422 and "Title" in r.json()["message"]
    r = client.put(url + "/Projects", headers=student, json={"revision": rev, "rows": [
        {"Title": "C++ inventory app 2", "Technologies": "C#, Node.js", "Start date": "2026-01-01",
         "Description": "Built the API; tested it (90% coverage)!"}]})
    assert r.status_code == 200, r.text


def test_name_is_saved_from_first_middle_and_last(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    r = client.put("/api/me/profile", json={"first_name": "Raja", "middle_name": "Ganapathi", "last_name": "M"}, headers=h)
    assert r.status_code == 200 and r.json()["name"] == "Raja Ganapathi M"
    assert client.put("/api/me/profile", json={"first_name": "Raja", "last_name": "M1"}, headers=h).status_code == 422
    assert client.put("/api/me/profile", json={"first_name": "", "last_name": "Kumar"}, headers=h).status_code == 422
    assert client.put("/api/me/profile", json={"first_name": "Priya"}, headers=h).json()["name"] == "Priya"


def test_managers_keep_the_associate_career_details(client, as_user):
    manager, url = identity(client, as_user, "manager")
    assert "Career" in client.get(url, headers=manager).json()["schema"]
    r = client.put("/api/me/profile", json={"experience_years": 9, "skill_cluster": "Java full stack"}, headers=manager)
    assert r.status_code == 200, r.text
    rev = client.get(url, headers=manager).json()["revision"]
    r = client.put(url + "/Career", headers=manager, json={"revision": rev, "rows": [
        {"Primary skill": "Java", "Relevant experience (years)": "6", "Preferred career path": "Delivery leadership"}]})
    assert r.status_code == 200, r.text


def test_active_sessions_are_for_administrators_only(client, as_user, db):
    student, _ = identity(client, as_user, "student")
    info = client.get(ROOT + "/security", headers=student).json()
    assert info["sessions"] == [] and info["history"] == []
    from app.core import accounts
    raw = accounts.bootstrap_admin(db, "Admin@Virtusa.example")
    db.commit()
    token = client.post(f"/api/invites/token/{raw}/accept", json={"name": "Virtusa Admin", "password": "admin-pass-1",
                                                                  "consent": True}).json()["token"]
    info = client.get(ROOT + "/security", headers={"Authorization": f"Bearer {token}"}).json()
    assert info["sessions"] and any(s["current"] for s in info["sessions"])


def test_country_list_gives_names_codes_and_mobile_lengths(client, as_user):
    h, _ = identity(client, as_user, "student")
    rows = {c["code"]: c for c in client.get(ROOT + "/countries", headers=h).json()}
    assert rows["IN"] == {"code": "IN", "name": "India", "dial": "+91", "lengths": [10], "main": True}
    assert rows["US"]["main"] and not rows["CA"]["main"] and rows["CA"]["dial"] == "+1"
    assert len(rows) > 200


def test_students_have_internship_instead_of_career(client, as_user, db):
    from app.db.models import Passport, User
    student, url = identity(client, as_user, "student")
    schema = client.get(url, headers=student).json()["schema"]
    assert "Internship" in schema and "Career" not in schema
    # answers saved in the old Career section show up as Internship, and the next save still works
    uid = client.get("/api/me", headers=student).json()["id"]
    record = db.get(Passport, uid) or Passport(user_id=uid, sections={}, pending={})
    record.sections = {**(record.sections or {}), "Career": [{"Target role": "Data analyst", "Available for internships": "No"}]}
    db.add(record)
    db.commit()
    p = client.get(url, headers=student).json()
    assert p["data"]["Internship"] == [{"Preferred role": "Data analyst", "Looking for an internship": "No"}]
    r = client.put(url + "/Internship", headers=student, json={"revision": p["revision"], "rows": [
        {"Looking for an internship": "Yes", "Preferred role": "Data analyst", "Available from": "2027-05-01"}]})
    assert r.status_code == 200, r.text
    db.expire_all()
    assert "Career" not in db.get(Passport, uid).sections
    r = client.put(url + "/Internship", headers=student, json={"revision": r.json()["revision"], "rows": [
        {"Looking for an internship": "Yes", "Preferred role": "Data@analyst"}]})
    assert r.status_code == 422


def test_administrator_profile_has_only_what_an_admin_needs(client, db):
    from app.core import accounts
    raw = accounts.bootstrap_admin(db, "Admin@Virtusa.example")
    db.commit()
    h = {"Authorization": "Bearer " + client.post(f"/api/invites/token/{raw}/accept", json={
        "name": "Virtusa Admin", "password": "admin-pass-1", "consent": True}).json()["token"]}
    uid = client.get("/api/me", headers=h).json()["id"]
    p = client.get(f"{ROOT}/person/{uid}", headers=h).json()
    assert list(p["schema"]) == ["Introduction"] and "About me" not in p["schema"]["Introduction"]
    assert set(p["missing"]) <= {"Name", "Email", "Location", "Country", "Mobile number"}
    assert client.put("/api/me/profile", json={"daily_learning_hours": 3}, headers=h).status_code == 422
    assert client.put("/api/me/profile", json={"current_location": "Chennai"}, headers=h).status_code == 200
    about = client.get(f"/api/people/{uid}", headers=h).json()["about"]
    assert "daily_learning_hours" not in about and about["current_location"] == "Chennai"
    r = client.post(ROOT + "/documents/Resume", headers=h, files={"file": ("cv.pdf", b"%PDF-1.4", "application/pdf")})
    assert r.status_code == 403


def test_next_skills_to_verify_are_named_not_ids(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    client.post("/api/goals", json={"entry_option": "technology", "technology_ids": ["java"], "knows_it": False}, headers=h)
    me = client.get("/api/me", headers=h).json()["id"]
    from app.core import passport
    from app.db.models import User
    with client.app.state.session_factory() as db:
        r = passport.report(db, db.get(User, me))
    assert "Java" in r["gaps"] and "java" not in r["gaps"]


def test_a_saved_preferred_language_or_time_zone_is_no_longer_shown(client, as_user, db):
    student, url = identity(client, as_user, "student")
    from app.db.models import User
    from app.core import passport
    user = db.query(User).filter_by(email="student@demo.talentpath.dev").one()
    record = passport.get_record(db, user)  # a profile saved before these fields were removed
    record.sections = {**(record.sections or {}), "Introduction": [{"Country": "India", "Preferred language": "Tamil", "Time zone": "Asia/Gaza"}]}
    db.add(record)
    db.commit()
    shown = client.get(url, headers=student).json()
    assert shown["data"]["Introduction"] == [{"Country": "India"}]
    assert "Preferred language" not in shown["schema"]["Introduction"] and "Time zone" not in shown["schema"]["Introduction"]


def test_education_years_end_at_2030(client, as_user):
    student, url = identity(client, as_user, "student")
    schema = client.get(url, headers=student).json()["schema"]["Education"]
    assert "Admission year*:1950-2030" in schema and "Graduation year*:1951-2030" in schema
    rev = client.get(url, headers=student).json()["revision"]
    row = {"University": "Anna University", "Registration number": "REG2024", "Degree": "BE", "Semester": "8",
           "Admission year": "2026", "Graduation year": "2031"}
    r = client.put(url + "/Education", headers=student, json={"revision": rev, "rows": [row]})
    assert r.status_code == 422 and "2030" in r.json()["message"], r.text
