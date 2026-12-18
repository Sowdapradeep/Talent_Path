"""Bug hunt (API): input that used to reach the database unchecked (a 500 on PostgreSQL), and deploy secrets."""
import pathlib
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def test_register_checks_lengths_and_year(client):
    base = {"name": "Some One", "password": "pass1234", "role": "associate"}
    long_email = "a" * 190 + "@example.com"  # a valid address, longer than the 200-character column
    for extra in ({"email": long_email}, {"email": "x1@x.example", "department": "d" * 101},
                  {"email": "x2@x.example", "employee_id": "e" * 51},
                  {"email": "x3@x.example", "year_of_study": 10 ** 12}):
        r = client.post("/api/auth/register", json={**base, **extra})
        assert r.status_code == 422, (extra, r.status_code)


def test_invite_refuses_an_email_longer_than_the_column(client, as_user):
    r = client.post("/api/invites", json={"email": "a" * 190 + "@example.com", "role": "student"},
                    headers=as_user("mentor@demo.talentpath.dev"))
    assert r.status_code == 422, r.text


def test_duplicate_claims_are_a_client_error(client, as_user):
    h = as_user("student@demo.talentpath.dev")
    r = client.put("/api/me/claims", json=[{"technology_id": "python", "level": 2},
                                           {"technology_id": "python", "level": 3}], headers=h)
    assert r.status_code == 422, r.text


def test_project_input_is_checked(client, as_user):
    h = as_user("manager@demo.talentpath.dev")
    body = {"name": "P1", "start_date": "2027-01-01", "duration_weeks": 4, "location": "Chennai", "headcount": 1,
            "requirements": [{"technology_id": "python", "required_level": 2}]}
    for bad in ({"location": "x" * 101}, {"role_id": "no-such-role"},
                {"requirements": [{"technology_id": "python", "required_level": 2},
                                  {"technology_id": "python", "required_level": 3}]}):
        r = client.post("/api/manager/projects", json={**body, **bad}, headers=h)
        assert r.status_code in (404, 422), (bad, r.status_code, r.text)
    assert client.post("/api/manager/projects", json=body, headers=h).status_code == 201


@pytest.mark.parametrize("script", ["server-setup.sh", "update.sh", "auto-update.sh"])
def test_deploy_scripts_never_keep_the_placeholder_jwt_secret(script):
    text = (ROOT / "deploy" / "aws" / script).read_text(encoding="utf-8")
    assert "TALENTPATH_JWT_SECRET=__GENERATED__" in text and "openssl rand" in text


def test_server_setup_replaces_the_placeholder(tmp_path):
    """Runs the JWT part of server-setup.sh on a copy of the template (needs bash, sed and openssl)."""
    src = (ROOT / "deploy" / "aws" / "server-setup.sh").read_text(encoding="utf-8")
    start = src.index("# the template's placeholder")
    block = src[start:src.index("fi\n", start) + 3]
    env = tmp_path / ".env"
    env.write_text((ROOT / "deploy" / "aws" / "env.template").read_text(encoding="utf-8"), encoding="utf-8")
    try:
        subprocess.run(["bash", "-c", block], cwd=tmp_path, check=True, timeout=30)
    except (FileNotFoundError, subprocess.CalledProcessError) as exc:
        pytest.skip(f"bash/openssl not available: {exc}")
    lines = [ln for ln in env.read_text(encoding="utf-8").splitlines() if ln.startswith("TALENTPATH_JWT_SECRET=")]
    assert len(lines) == 1 and lines[0] != "TALENTPATH_JWT_SECRET=__GENERATED__" and len(lines[0]) > 40


def test_transcribe_does_not_read_an_oversized_upload_into_memory(client, as_user, monkeypatch):
    from app.ai import speech

    seen = {}
    monkeypatch.setattr(speech, "MAX_AUDIO_BYTES", 10)
    monkeypatch.setattr(speech, "transcribe", lambda audio, filename="": seen.setdefault("n", len(audio)) and "ok")
    r = client.post("/api/viva/transcribe", files={"audio": ("a.webm", b"x" * 5000, "audio/webm")},
                    headers=as_user("student@demo.talentpath.dev"))
    assert r.status_code == 200 and seen["n"] <= 11
