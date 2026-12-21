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
    put("Introduction", {"Headline": "Software engineer", "Mobile number": "+14155552671"})
    put("Links", {"GitHub":"https://github.com.invalid/person"}, 422)
    put("Education", {"University":"University", "Registration number":"AB-12","Degree":"BSc","Semester":"3","Admission year":"2025","Graduation year":"2023"},422)
    put("Projects", {"Title":"Project","Start date":"2026-01-01","End date":"2025-10-01"},422)
    put("Assignment", {"Assigned mentor":"Ada"}, 403)
    put("Assignment", {"Assigned mentor":"Ada"}, h=mentor)
    put("Preferences", {"Portfolio visibility":"Managed viewers"})
    shared = client.get(url, headers=mentor).json()["data"]["Introduction"][0]
    assert shared == {"Headline":"Software engineer"}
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
