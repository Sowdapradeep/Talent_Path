"""Certificates attached to skills claimed from a certificate."""
from io import BytesIO

from pypdf import PdfWriter

ROOT = "/api/passport"


def _pdf() -> bytes:
    w = PdfWriter()
    w.add_blank_page(100, 100)
    out = BytesIO()
    w.write(out)
    return out.getvalue()


def _upload(client, h, name="AWS Cloud Practitioner", issuer="Amazon", day="2026-06-01", raw=None):
    return client.post(ROOT + "/certificates", headers=h,
                       data={"certificate": name, "issuer": issuer, "issue_date": day},
                       files={"file": ("aws.pdf", raw or _pdf(), "application/pdf")})


def test_upload_adds_the_file_and_a_credentials_entry(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    uid = client.get("/api/me", headers=h).json()["id"]
    r = _upload(client, h)
    assert r.status_code == 200, r.text
    fid = r.json()["id"]
    docs = client.get(ROOT + "/documents", headers=h).json()
    assert {"id": fid, "name": "aws.pdf", "kind": "Certificate"} in docs
    creds = client.get(f"{ROOT}/person/{uid}", headers=h).json()["data"]["Credentials"]
    assert creds[-1]["Certificate"] == "AWS Cloud Practitioner" and creds[-1]["Issuer"] == "Amazon"
    # A second one is appended, not replacing the first.
    assert _upload(client, h, name="Azure Fundamentals", issuer="Microsoft").status_code == 200
    creds = client.get(f"{ROOT}/person/{uid}", headers=h).json()["data"]["Credentials"]
    assert [c["Certificate"] for c in creds][-2:] == ["AWS Cloud Practitioner", "Azure Fundamentals"]


def test_upload_needs_valid_details_and_file(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    assert _upload(client, h, name="").status_code == 422
    assert _upload(client, h, day="2999-01-01").status_code == 422
    assert _upload(client, h, raw=b"not a pdf").status_code == 422
    assert _upload(client, h, name="asfxgh1234!@$%").status_code == 422  # letters, numbers and spaces only
    assert _upload(client, h, issuer="Amazon@AWS").status_code == 422
    assert client.get(ROOT + "/documents", headers=h).json() == []


def test_profile_certificate_needs_only_provider_name_and_file(client, as_user):
    h = as_user("associate@demo.talentpath.dev")
    r = client.post(ROOT + "/certificates", headers=h, data={"certificate": "Cloud Practitioner 2024", "issuer": "Amazon"},
                    files={"file": ("aws.pdf", _pdf(), "application/pdf")})
    assert r.status_code == 200, r.text
    assert r.json()["certification"] == "Cloud Practitioner 2024 · Amazon"
    assert "Cloud Practitioner 2024 · Amazon" in client.get("/api/me", headers=h).json()["certifications"]
    # it can be removed from the profile, and a hand-typed entry with symbols is refused
    assert client.put("/api/me/profile", json={"certifications": []}, headers=h).status_code == 200
    assert client.put("/api/me/profile", json={"certifications": ["asfxgh1234!@$%"]}, headers=h).status_code == 422


def test_claim_links_an_uploaded_certificate(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    uid = client.get("/api/me", headers=h).json()["id"]
    fid = _upload(client, h).json()["id"]
    r = client.put("/api/me/claims", headers=h, json=[
        {"technology_id": "python", "level": 3, "source": "certificate", "certificate_id": fid},
        {"technology_id": "java", "level": 1, "source": "self"}])
    assert r.status_code == 200, r.text
    claims = {c["technology_id"]: c for c in client.get("/api/me/claims", headers=h).json()}
    assert claims["python"]["certificate"] == {"id": fid, "name": "aws.pdf"}
    assert claims["java"]["certificate"] is None
    # The mentor who manages the student sees it and can open it; a mentor of another college can't.
    mentor = as_user("mentor@demo.talentpath.dev")
    person = client.get(f"/api/people/{uid}", headers=mentor).json()
    claimed = {c["technology_id"]: c for c in person["learning"]["claimed"]}
    assert claimed["python"]["certificate"]["id"] == fid
    assert client.get(f"{ROOT}/person/{uid}/certificates/{fid}", headers=mentor).content.startswith(b"%PDF-")
    other = as_user("mentor2@demo.talentpath.dev")
    assert client.get(f"{ROOT}/person/{uid}/certificates/{fid}", headers=other).status_code == 403
    # Deleting the document removes the link from the claim.
    assert client.delete(f"{ROOT}/documents/{fid}", headers=h).status_code == 200
    claims = {c["technology_id"]: c for c in client.get("/api/me/claims", headers=h).json()}
    assert claims["python"]["certificate"] is None


def test_claim_refuses_someone_elses_or_wrong_document(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    other = as_user("student2@demo.talentpath.dev")
    theirs = _upload(client, other).json()["id"]
    r = client.put("/api/me/claims", headers=h, json=[
        {"technology_id": "python", "level": 3, "source": "certificate", "certificate_id": theirs}])
    assert r.status_code == 422
    mine = _upload(client, h).json()["id"]
    r = client.put("/api/me/claims", headers=h, json=[
        {"technology_id": "python", "level": 3, "source": "self", "certificate_id": mine}])
    assert r.status_code == 422
    resume = client.post(ROOT + "/documents/Resume", headers=h,
                         files={"file": ("cv.pdf", _pdf(), "application/pdf")}).json()["id"]
    r = client.put("/api/me/claims", headers=h, json=[
        {"technology_id": "python", "level": 3, "source": "certificate", "certificate_id": resume}])
    assert r.status_code == 422
